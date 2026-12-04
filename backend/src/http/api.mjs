// Web-standard Request -> Response, shared by the local server and Netlify.
import { timingSafeEqual, createHash } from "node:crypto";
import { validateRoutine, validateContact, ValidationError } from "../domain/validation.mjs";
import * as core from "../services/orchestrator.mjs";
import { dispatch } from "../services/notify.mjs";
import { REPLIES } from "../agent/safety.mjs";

const MAX_BODY = 20_000;

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

const json = (status, body) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store" },
});

const digest = (s) => createHash("sha256").update(s).digest();

function roleOf(req, config) {
  if (!config.patientToken || !config.caregiverToken) {
    throw new HttpError(503, "Server is missing PATIENT_TOKEN or CAREGIVER_TOKEN.");
  }
  const given = digest((req.headers.get("authorization") ?? "").replace(/^Bearer /, ""));
  if (timingSafeEqual(given, digest(config.patientToken))) return "patient";
  if (timingSafeEqual(given, digest(config.caregiverToken))) return "caregiver";
  throw new HttpError(401, "Missing or wrong access token.");
}

async function readBody(req) {
  const raw = await req.text();
  if (raw.length > MAX_BODY) throw new HttpError(413, "Request is too large.");
  try {
    const body = JSON.parse(raw || "{}");
    if (body && typeof body === "object") return body;
  } catch { /* handled below */ }
  throw new HttpError(400, "Body must be a JSON object.");
}

export async function runTick({ store, agent, send, config, now = () => Date.now() }) {
  const raised = await store.update((s) => core.tick(s, now(), config));
  await dispatch(store, send, now);
  await annotate({ store, agent, now }, raised);
}

// Runs after the alert has gone out, so a slow model never delays it.
async function annotate({ store, agent, now }, raised) {
  for (const alert of raised) {
    const suggestion = await agent.suggestJudgement({
      stepKind: alert.kind,
      confirmed: false, helpTapped: false, secondsSinceReminder: 180,
    });
    if (!suggestion) continue;
    await store.update((s) => {
      s.events.push({
        at: now(), type: "model_suggestion", runKey: alert.runKey, ...suggestion,
        ruleUrgency: alert.urgency, agrees: suggestion.urgency === alert.urgency,
      });
    });
  }
}

export function createApi({ store, agent, send, config, now = () => Date.now() }) {
  const deps = { store, agent, send, config, now };
  const act = async (fn) => {
    const result = await store.update((s) => fn(s, now()));
    await dispatch(store, send, now);
    return result;
  };

  // [method, path, role, handler]
  const routes = [
    ["GET", /^\/api\/patient\/screen$/, "patient", async () => {
      await store.update((s) => { s.deviceSeenAt = now(); });
      await runTick(deps);
      return store.update((s) => core.patientScreen(s, now(), config));
    }],
    ["POST", /^\/api\/patient\/steps\/([^/]+)\/done$/, "patient", async (_, key) => {
      await act((s, t) => core.markDone(s, key, t, config));
      await runTick(deps); // the next step may start now
      return store.update((s) => core.patientScreen(s, now(), config));
    }],
    ["POST", /^\/api\/patient\/steps\/([^/]+)\/help$/, "patient", async (_, key) => {
      await act((s, t) => core.markHelp(s, key, t, config));
      return store.update((s) => core.patientScreen(s, now(), config));
    }],
    ["POST", /^\/api\/patient\/reply$/, "patient", async (body) => {
      const reply = typeof body.text === "string" ? body.text.trim().slice(0, 300) : "";
      if (!reply) throw new HttpError(400, "text is required.");
      const { intent, source } = await agent.classifyReply(reply);
      const helped = await act((s, t) => {
        s.events.push({ at: t, type: "reply", intent, source }); // the words are not stored
        const current = core.patientScreen(s, t, config).current;
        if (intent !== "needs_help" || !current) return false;
        core.markHelp(s, current.runKey, t, config);
        return s.contacts.some((c) => c.approved); // never claim someone was told if nobody can be
      });
      const message = intent === "needs_help" && !helped ? "Please call your contact." : REPLIES[intent];
      return { intent, message, contactNotified: helped };
    }],
    ["POST", /^\/api\/patient\/contacts\/([^/]+)\/(approve|remove)$/, "patient", async (_, id, verb) => {
      const c = await act((s, t) => core.setContactApproval(s, id, verb === "approve", t));
      return { id: c.id, name: c.name, approved: c.approved };
    }],

    ["GET", /^\/api\/caregiver\/routine$/, "caregiver", () => store.update((s) => ({ steps: s.routine }))],
    ["PUT", /^\/api\/caregiver\/routine$/, "caregiver", async (body) => {
      const steps = validateRoutine(body);
      await store.update((s) => core.setRoutine(s, steps, now()));
      return { saved: steps.length };
    }],
    ["GET", /^\/api\/caregiver\/contacts$/, "caregiver", () => store.update((s) => ({ contacts: s.contacts }))],
    ["POST", /^\/api\/caregiver\/contacts$/, "caregiver", (body) => {
      const contact = validateContact(body);
      return store.update((s) => core.addContact(s, contact, now()));
    }],
    ["GET", /^\/api\/caregiver\/alerts$/, "caregiver", async () => {
      await runTick(deps);
      return store.update((s) => ({
        alerts: [...s.alerts].reverse().map((a) => ({
          ...a,
          stepStatus: s.runs[a.runKey]?.status ?? null,
          deliveries: s.outbox.filter((m) => m.alertId === a.id)
            .map(({ channel, purpose, status }) => ({ channel, purpose, status })),
        })),
      }));
    }],
    ["POST", /^\/api\/caregiver\/alerts\/([^/]+)\/ack$/, "caregiver", (_, id) => act((s, t) => core.acknowledge(s, id, t))],
    ["POST", /^\/api\/caregiver\/alerts\/([^/]+)\/rate$/, "caregiver", (body, id) => {
      if (typeof body.necessary !== "boolean") throw new HttpError(400, "necessary must be true or false.");
      return store.update((s) => core.rateAlert(s, id, body.necessary, now()));
    }],
    ["GET", /^\/api\/caregiver\/events$/, "caregiver", () => store.update((s) => ({ events: s.events.slice(-200) }))],
  ];

  return async function handle(req) {
    try {
      const path = new URL(req.url).pathname;
      if (req.method === "GET" && path === "/api/health") {
        return json(200, { ok: true, ai: agent.enabled ? "model" : "rules-only", sms: config.sms.enabled ? "twilio" : "simulated" });
      }
      const role = roleOf(req, config);
      for (const [method, pattern, needed, handler] of routes) {
        const match = path.match(pattern);
        if (!match || req.method !== method) continue;
        if (role !== needed) throw new HttpError(403, `Only the ${needed} can do this.`);
        const body = method === "GET" ? {} : await readBody(req);
        return json(200, await handler(body, ...match.slice(1).map(decodeURIComponent)));
      }
      throw new HttpError(404, "Unknown route.");
    } catch (err) {
      if (err instanceof ValidationError) return json(422, { error: "Invalid input.", details: err.errors });
      if (err instanceof core.NotFound) return json(404, { error: err.message });
      if (err instanceof core.Conflict) return json(409, { error: err.message });
      if (err instanceof HttpError) return json(err.status, { error: err.message });
      if (err instanceof URIError) return json(400, { error: "Bad address." });
      console.error(err);
      return json(500, { error: "Something went wrong." });
    }
  };
}
