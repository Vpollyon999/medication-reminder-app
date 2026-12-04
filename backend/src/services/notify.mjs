// Delivers queued messages. Without Twilio variables, delivery is recorded as "simulated".
const MAX_ATTEMPTS = 5;
const LEASE_MS = 60_000;

const xml = (s) => s.replace(/[<>&'"]/g, (c) => `&#${c.charCodeAt(0)};`);

export function createSender(config, { fetchImpl = fetch } = {}) {
  return async function send({ channel, phone, body }) {
    if (!config.sms.enabled) return "simulated";
    const { accountSid, authToken, from } = config.sms;
    const resource = channel === "call" ? "Calls" : "Messages";
    const form = new URLSearchParams({ To: phone, From: from });
    if (channel === "call") form.set("Twiml", `<Response><Say>${xml(body)}</Say></Response>`);
    else form.set("Body", body);
    const res = await fetchImpl(`https://api.twilio.com/2010-04-01/Accounts/${accountSid}/${resource}.json`, {
      method: "POST",
      headers: { authorization: `Basic ${Buffer.from(`${accountSid}:${authToken}`).toString("base64")}` },
      body: form,
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) throw new Error(`Twilio returned ${res.status}`);
    return "sent";
  };
}

// Claim, send, then record, so two overlapping runs do not send the same message.
// If a run dies after sending but before recording, the message is sent again (never lost).
export async function dispatch(store, send, now = () => Date.now()) {
  const claimed = await store.update((state) => {
    const t = now();
    const out = [];
    for (const m of state.outbox) {
      const stale = m.status === "sending" && t - m.claimedAt > LEASE_MS;
      if (m.status !== "pending" && !stale) continue;
      const contact = state.contacts.find((c) => c.id === m.contactId);
      const alert = state.alerts.find((a) => a.id === m.alertId);
      const done = state.runs[alert?.runKey]?.status === "done";
      // Re-check at the moment of sending: approval (C2) and Done (C3).
      if (!contact?.approved || (done && m.purpose === "alert")) { m.status = "cancelled"; continue; }
      m.status = "sending";
      m.claimedAt = t;
      m.attempts += 1;
      out.push({ id: m.id, channel: m.channel, phone: contact.phone, body: m.body, attempts: m.attempts });
    }
    return out;
  });

  for (const m of claimed) {
    let status;
    try {
      status = await send(m);
    } catch (err) {
      console.error("delivery failed:", err.message);
      status = m.attempts >= MAX_ATTEMPTS ? "failed" : "pending"; // retried on the next tick
    }
    await store.update((state) => {
      const row = state.outbox.find((x) => x.id === m.id);
      if (row) row.status = status;
    });
  }
}
