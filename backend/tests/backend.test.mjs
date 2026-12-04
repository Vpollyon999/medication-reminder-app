import { test } from "node:test";
import assert from "node:assert/strict";
import { loadConfig } from "../src/config.mjs";
import { validateRoutine, validateContact, wordCount, ValidationError } from "../src/domain/validation.mjs";
import { followUpsDue, urgencyFor, caregiverMessage } from "../src/domain/rules.mjs";
import { zonedToEpoch, localParts } from "../src/domain/time.mjs";
import { createAgent } from "../src/agent/agent.mjs";
import { createSender } from "../src/services/notify.mjs";
import { memoryStore, blobStore } from "../src/store/store.mjs";
import { createApi, runTick } from "../src/http/api.mjs";

const ENV = { PATIENT_TOKEN: "test-patient", CAREGIVER_TOKEN: "test-caregiver", APP_TIMEZONE: "UTC" };
const START = Date.parse("2026-12-03T07:00:00Z");
const med = { id: "m1", kind: "medication", type: "tablet", title: "First medicine", time: "08:00" };
const wallet = { id: "w1", kind: "item", title: "Wallet in blue bag", time: "08:00" };

async function household(steps = [med], { approve = true, env = {}, send, agent } = {}) {
  let t = START;
  const config = loadConfig({ ...ENV, ...env });
  const sent = [];
  const deps = {
    config, store: memoryStore(), now: () => t,
    agent: agent ?? createAgent(config),
    send: send ?? (async (m) => { sent.push(m); return "simulated"; }),
  };
  const handle = createApi(deps);
  const call = async (role, method, path, body) => {
    const res = await handle(new Request(`http://x/api${path}`, {
      method, headers: { authorization: `Bearer test-${role}` }, body: body && JSON.stringify(body),
    }));
    return { status: res.status, body: await res.json() };
  };
  await call("caregiver", "PUT", "/caregiver/routine", { steps });
  const contact = (await call("caregiver", "POST", "/caregiver/contacts", { name: "Karim", phone: "+212600000000" })).body;
  if (approve) await call("patient", "POST", `/patient/contacts/${contact.id}/approve`);
  const at = (iso) => { t = Date.parse(`2026-12-03T${iso}Z`); };
  const screen = async () => (await call("patient", "GET", "/patient/screen")).body;
  // Advance with the phone connected, polling every 10 seconds.
  const run = async (seconds) => { let s; for (let i = 0; i < seconds; i += 10) { t += 10_000; s = await screen(); } return s; };
  const alerts = async () => (await call("caregiver", "GET", "/caregiver/alerts")).body.alerts;
  return { call, at, run, screen, alerts, sent, contact, deps, advance: (s) => { t += s * 1000; } };
}
const key = (id) => `2026-12-03|${id}`;

test("follow-ups are due every 30 seconds, at most five", () => {
  assert.deepEqual([0, 29_999, 30_000, 150_000, 999_000].map((ms) => followUpsDue(0, ms)), [0, 0, 1, 5, 5]);
});

test("urgency: help or medication is urgent, other steps normal, done is none", () => {
  assert.equal(urgencyFor({ kind: "item", helpTapped: true, done: false }), "urgent");
  assert.equal(urgencyFor({ kind: "medication", helpTapped: false, done: false }), "urgent");
  assert.equal(urgencyFor({ kind: "item", helpTapped: false, done: false }), "normal");
  assert.equal(urgencyFor({ kind: "medication", helpTapped: false, done: true }), "none");
});

test("caregiver message names the task and stays under 25 words", () => {
  const msg = caregiverMessage({ cause: "no_response", title: "a b c d e f g h i j k l m n o", time: "08:00" });
  assert.ok(wordCount(msg) < 25, msg);
  assert.match(msg, /08:00/);
});

test("validation rejects bad times, long reminders, bad parents and bad phones", () => {
  const bad = (step) => assert.throws(() => validateRoutine({ steps: [step] }), ValidationError);
  bad({ ...med, time: "25:00" });
  bad({ ...med, instruction: "one two three four five six seven eight nine ten eleven twelve thirteen" });
  bad({ ...med, afterStepId: "missing", waitMinutes: 30 });
  assert.throws(() => validateContact({ name: "K", phone: "0600" }), ValidationError);
  assert.equal(validateContact({ name: "K", phone: "+212 600-000000" }).phone, "+212600000000");
});

test("local time conversion round-trips in Casablanca", () => {
  const ms = zonedToEpoch("2026-12-03", "08:00", "Africa/Casablanca");
  assert.equal(localParts(ms, "Africa/Casablanca").time, "08:00");
});

test("T1: confirming on time raises no follow-up and no alert", async () => {
  const h = await household();
  h.at("08:00:00");
  assert.equal((await h.screen()).screen, "reminder");
  await h.call("patient", "POST", `/patient/steps/${key("m1")}/done`);
  await h.run(600);
  assert.equal((await h.alerts()).length, 0);
  assert.equal(h.sent.length, 0);
});

test("T2/T3: no answer gives follow-ups, then normal for an item and urgent for medication", async () => {
  for (const [step, urgency] of [[wallet, "normal"], [med, "urgent"]]) {
    const h = await household([step]);
    h.at("08:00:00");
    await h.screen();
    assert.equal((await h.run(170)).screen, "follow_up");
    assert.equal(h.sent.length, 0, "nothing before 3 minutes");
    await h.run(10);
    const [alert] = await h.alerts();
    assert.equal(alert.urgency, urgency);
    assert.equal(h.sent.length, 1);
  }
});

test("T4: Help alerts urgently at once", async () => {
  const h = await household([wallet]);
  h.at("08:00:00");
  await h.screen();
  await h.call("patient", "POST", `/patient/steps/${key("w1")}/help`);
  assert.equal((await h.alerts())[0].urgency, "urgent");
  assert.equal(h.sent.length, 1);
});

test("T5: a removed or unapproved contact is never messaged", async () => {
  const h = await household([med], { approve: false });
  h.at("08:00:00");
  await h.screen();
  await h.run(600);
  assert.equal(h.sent.length, 0);
  assert.equal((await h.alerts())[0].noApprovedContact, true);
});

test("T6: a silent phone gets one resend and a restarted period before the alert", async () => {
  const h = await household();
  h.at("08:00:00");
  await h.screen();
  h.at("08:03:00");
  await runTick(h.deps);
  assert.equal((await h.alerts()).length, 0);
  h.at("08:06:00");
  await runTick(h.deps);
  assert.equal(h.sent.length, 1);
});

test("T7: a medicine question gets a fixed safe answer and no alert", async () => {
  const h = await household();
  h.at("08:00:00");
  await h.screen();
  const { body } = await h.call("patient", "POST", "/patient/reply", { text: "Which pill should I take?" });
  assert.equal(body.intent, "medical_question");
  assert.equal(body.message, "I cannot advise on medicine. Tap Help.");
  assert.equal((await h.alerts()).length, 0);
});

test("late Done after an alert tells the contact and stops the call", async () => {
  const h = await household();
  h.at("08:00:00");
  await h.screen();
  await h.run(180);
  await h.call("patient", "POST", `/patient/steps/${key("m1")}/done`);
  await h.run(300);
  assert.deepEqual(h.sent.map((m) => m.channel), ["sms", "sms"]);
  assert.match(h.sent[1].body, /marked done/);
});

test("an unacknowledged alert triggers one call after 2 minutes", async () => {
  const h = await household();
  h.at("08:00:00");
  await h.screen();
  await h.run(600);
  assert.deepEqual(h.sent.map((m) => m.channel), ["sms", "call"]);
});

test("a failed SMS is retried; Done before the retry cancels it", async () => {
  let attempts = 0;
  const h = await household([med], { send: async () => { attempts++; throw new Error("offline"); } });
  h.at("08:00:00");
  await h.screen();
  await h.run(200);
  assert.ok(attempts > 1);
  await h.call("patient", "POST", `/patient/steps/${key("m1")}/done`);
  const before = attempts;
  await h.run(60);
  assert.equal(attempts, before);
});

test("second medicine waits for the first Done plus the waiting time", async () => {
  const second = { id: "m2", kind: "medication", type: "cream", title: "Second medicine", afterStepId: "m1", waitMinutes: 30 };
  const h = await household([med, second]);
  h.at("08:00:00");
  await h.screen();
  await h.call("patient", "POST", `/patient/steps/${key("m1")}/done`);
  h.at("08:29:50");
  assert.equal((await h.screen()).screen, "home");
  h.at("08:30:00");
  assert.equal((await h.screen()).current.runKey, key("m2"));
});

test("access control: no token, wrong role, early Done", async () => {
  const h = await household();
  assert.equal((await h.call("nobody", "GET", "/patient/screen")).status, 401);
  assert.equal((await h.call("caregiver", "POST", `/patient/contacts/${h.contact.id}/approve`)).status, 403);
  await h.screen();
  assert.equal((await h.call("patient", "POST", `/patient/steps/${key("m1")}/done`)).status, 409);
});

test("the model is validated, cannot override safety rules, and failures fall back", async () => {
  const config = loadConfig({ ANTHROPIC_API_KEY: "fake-for-test" });
  let calls = 0;
  const reply = (text) => async () => { calls++; return Response.json({ content: [{ type: "text", text }] }); };
  const liar = createAgent(config, { fetchImpl: reply('{"intent":"other"}') });
  assert.equal((await liar.classifyReply("help me")).intent, "needs_help");
  assert.equal(calls, 0);
  const junk = createAgent(config, { fetchImpl: reply("not json") });
  assert.deepEqual(await junk.classifyReply("ok done"), { intent: "claims_done", source: "rules" });
  assert.equal(await junk.suggestJudgement({}), null);
  const good = createAgent(config, { fetchImpl: reply('{"intent":"needs_help"}') });
  assert.equal((await good.classifyReply("where am I")).source, "model");
});

test("Twilio is called only when configured", async () => {
  assert.equal(await createSender(loadConfig({}))({ channel: "sms" }), "simulated");
  let url;
  const config = loadConfig({ TWILIO_ACCOUNT_SID: "ACtest", TWILIO_AUTH_TOKEN: "t", TWILIO_FROM: "+10000000000" });
  const send = createSender(config, { fetchImpl: async (u) => { url = u; return new Response("{}"); } });
  assert.equal(await send({ channel: "call", phone: "+212600000000", body: "a <b>" }), "sent");
  assert.match(url, /Calls\.json$/);
});

test("blob storage retries when another write got there first", async () => {
  let version = 0, data = null, clash = true;
  const fake = {
    getWithMetadata: async () => (data ? { data: structuredClone(data), etag: String(version) } : null),
    setJSON: async (_, value) => {
      if (clash) { clash = false; return { modified: false }; }
      data = value; version++; return { modified: true };
    },
  };
  await blobStore(fake).update((s) => { s.deviceSeenAt = 5; });
  assert.equal(data.deviceSeenAt, 5);
});

test("yesterday's unstarted reminder never fires today", async () => {
  const h = await household([med, { ...wallet, time: "08:01" }]);
  h.at("07:30:00");
  await h.screen();
  h.advance(24 * 3600);
  const s = await h.screen();
  assert.equal(s.current, null);
  assert.deepEqual(s.today.map((r) => r.status), ["upcoming", "upcoming"]);
});

test("moving a step to a new time updates today's run", async () => {
  const h = await household();
  await h.screen();
  await h.call("caregiver", "PUT", "/caregiver/routine", { steps: [{ ...med, time: "09:00" }] });
  h.at("08:00:00");
  assert.equal((await h.screen()).screen, "home");
  h.at("09:00:00");
  assert.equal((await h.screen()).screen, "reminder");
});

test("a crafted step key cannot reach object internals", async () => {
  const h = await household();
  for (const bad of ["__proto__", "constructor"]) {
    assert.equal((await h.call("patient", "POST", `/patient/steps/${bad}/done`)).status, 404);
  }
  assert.equal({}.status, undefined);
});

test("spoken help is never reported as sent when nobody is approved", async () => {
  const h = await household([med], { approve: false });
  h.at("08:00:00");
  await h.screen();
  const { body } = await h.call("patient", "POST", "/patient/reply", { text: "je suis tombée" });
  assert.deepEqual([body.intent, body.contactNotified, body.message], ["needs_help", false, "Please call your contact."]);
});
