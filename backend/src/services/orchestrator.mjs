// Owns the state. Every function here is synchronous and takes `now`, so it is testable.
import { randomUUID } from "node:crypto";
import { judge, caregiverMessage, followUpsDue, CALL_AFTER_MS } from "../domain/rules.mjs";
import { localParts, zonedToEpoch } from "../domain/time.mjs";

const DAY_MS = 24 * 3600_000;
const KEEP_MS = 30 * DAY_MS;
const ACTIVE = ["reminding", "escalated"];

export const emptyState = () => ({
  routine: [], contacts: [], runs: {}, alerts: [], outbox: [], events: [], deviceSeenAt: null,
});

function log(state, now, type, data = {}) {
  state.events.push({ at: now, type, ...data });
  if (state.events.length > 1000) state.events.splice(0, state.events.length - 1000);
}

export class NotFound extends Error {}
export class Conflict extends Error {}

export function setRoutine(state, steps, now) {
  const old = new Map(state.routine.map((s) => [s.id, s]));
  const sameSchedule = (a, b) => a && a.time === b.time && a.afterStepId === b.afterStepId && a.waitMinutes === b.waitMinutes;
  state.routine = steps.map((s) => ({ ...s, createdAt: sameSchedule(old.get(s.id), s) ? old.get(s.id).createdAt : now }));
  const ids = new Set(steps.map((s) => s.id));
  for (const [key, run] of Object.entries(state.runs)) {
    // Not-yet-started runs are rebuilt from the new schedule on the next tick.
    if (run.status === "upcoming" || (!ids.has(run.stepId) && run.status !== "done")) delete state.runs[key];
  }
  log(state, now, "routine_saved", { steps: steps.length });
}

export function addContact(state, { name, phone }, now) {
  const contact = { id: randomUUID(), name, phone, approved: false };
  state.contacts.push(contact);
  log(state, now, "contact_proposed", { contactId: contact.id });
  return contact;
}

// Only the person using the app can approve or remove who gets alerted (PRD PG4, N3).
export function setContactApproval(state, contactId, approved, now) {
  const contact = state.contacts.find((c) => c.id === contactId);
  if (!contact) throw new NotFound("Contact not found.");
  contact.approved = approved;
  if (!approved) {
    for (const m of state.outbox) {
      if (m.contactId === contactId && m.status === "pending") m.status = "cancelled";
    }
  } else {
    // Alerts raised while nobody was approved are sent to the new contact if still open.
    for (const alert of state.alerts) {
      const run = state.runs[alert.runKey];
      if (alert.noApprovedContact && !alert.acknowledgedAt && run?.status !== "done" && now - alert.createdAt < DAY_MS) {
        queue(state, alert, "sms", alert.message, contact, now);
        alert.noApprovedContact = false;
      }
    }
  }
  log(state, now, approved ? "contact_approved" : "contact_removed", { contactId });
  return contact;
}

function queue(state, alert, channel, body, contact, now, purpose = "alert") {
  state.outbox.push({
    id: randomUUID(), alertId: alert.id, contactId: contact.id, channel, purpose, body,
    status: "pending", attempts: 0, createdAt: now, claimedAt: null,
  });
}

function raiseAlert(state, run, step, cause, urgency, now, config) {
  const time = localParts(run.startedAt, config.timeZone).time;
  const alert = {
    id: randomUUID(), runKey: run.key, stepId: run.stepId, title: step.title, kind: step.kind, cause, urgency,
    message: caregiverMessage({ cause, title: step.title, time }),
    createdAt: now, acknowledgedAt: null, calledAt: null, answeredAt: null, necessary: null,
    noApprovedContact: false,
  };
  state.alerts.push(alert);
  const approved = state.contacts.filter((c) => c.approved);
  alert.noApprovedContact = approved.length === 0;
  approved.forEach((c) => queue(state, alert, "sms", alert.message, c, now));
  log(state, now, "alert_raised", { runKey: run.key, urgency, cause, recipients: approved.map((c) => c.id) });
  return alert;
}

function ensureRuns(state, now, config) {
  const { date } = localParts(now, config.timeZone);
  for (const step of state.routine) {
    const key = `${date}|${step.id}`;
    if (state.runs[key]) continue;
    let dueAt = null;
    if (step.afterStepId === null) {
      dueAt = zonedToEpoch(date, step.time, config.timeZone);
      if (step.createdAt > dueAt + 60_000) continue; // added after today's time: start tomorrow
    }
    state.runs[key] = {
      key, date, stepId: step.id, status: "upcoming", dueAt, startedAt: null,
      followUps: 0, restarted: false, helpAt: null, doneAt: null,
    };
  }
}

export function tick(state, now, config) {
  ensureRuns(state, now, config);
  const raised = [];
  const steps = new Map(state.routine.map((s) => [s.id, s]));

  const today = localParts(now, config.timeZone).date;
  for (const run of Object.values(state.runs)) {
    const step = steps.get(run.stepId);
    if (!step) continue;
    if (run.status === "upcoming") {
      // Never fire yesterday's reminder today. A follow-on step may cross midnight, until noon.
      const expired = run.date !== today &&
        (step.afterStepId === null || now > zonedToEpoch(run.date, "12:00", config.timeZone) + DAY_MS);
      if (expired) {
        delete state.runs[run.key];
        continue;
      }
      if (step.afterStepId !== null) {
        const parent = state.runs[`${run.date}|${step.afterStepId}`];
        run.dueAt = parent?.status === "done" ? parent.doneAt + step.waitMinutes * 60_000 : null;
      }
      // One instruction at a time: wait while another step is being reminded.
      const busy = Object.values(state.runs).some((r) => r.status === "reminding" && r.helpAt === null);
      if (run.dueAt !== null && now >= run.dueAt && !busy) {
        run.status = "reminding";
        run.startedAt = now;
        log(state, now, "reminder_started", { runKey: run.key });
      }
      continue;
    }
    if (run.status !== "reminding" || run.helpAt !== null) continue;

    const verdict = judge({ run, kind: step.kind, now, deviceSeenAt: state.deviceSeenAt });
    if (verdict.action === "wait" && verdict.followUps > run.followUps) {
      run.followUps = verdict.followUps;
      log(state, now, "follow_up", { runKey: run.key, number: run.followUps });
    } else if (verdict.action === "restart") {
      run.restarted = true;
      run.startedAt = now;
      run.followUps = 0;
      log(state, now, "cannot_tell_resend", { runKey: run.key });
    } else if (verdict.action === "escalate") {
      run.status = "escalated";
      run.followUps = followUpsDue(run.startedAt, now);
      raised.push(raiseAlert(state, run, step, "no_response", verdict.urgency, now, config));
    }
  }

  // Not acknowledged in time: call the approved contact (SRD F.R.3 A.C.5).
  for (const alert of state.alerts) {
    const answered = state.runs[alert.runKey]?.status === "done";
    const age = now - alert.createdAt;
    if (alert.acknowledgedAt || alert.calledAt || answered || age < CALL_AFTER_MS || age > DAY_MS) continue;
    const approved = state.contacts.filter((c) => c.approved);
    if (!approved.length) continue;
    alert.calledAt = now;
    approved.forEach((c) => queue(state, alert, "call", alert.message, c, now));
    log(state, now, "call_queued", { alertId: alert.id });
  }

  prune(state, now);
  return raised;
}

function prune(state, now) {
  const old = now - KEEP_MS;
  for (const [key, run] of Object.entries(state.runs)) {
    if (Date.parse(run.date) < old) delete state.runs[key];
    // A reminder nobody can answer any more must not block the next day.
    else if (run.status === "reminding" && now - run.startedAt > 24 * 3600_000) run.status = "escalated";
  }
  state.alerts = state.alerts.filter((a) => a.createdAt >= old);
  state.outbox = state.outbox.filter((m) => m.createdAt >= old);
  state.events = state.events.filter((e) => e.at >= old);
}

const findRun = (state, runKey) => (Object.hasOwn(state.runs, runKey) ? state.runs[runKey] : undefined);

function activeRun(state, runKey) {
  const run = findRun(state, runKey);
  if (!run) throw new NotFound("Step not found.");
  if (run.status === "upcoming") throw new Conflict("This step is not due yet.");
  return run;
}

export function markDone(state, runKey, now, config) {
  if (findRun(state, runKey)?.status === "done") return findRun(state, runKey); // double tap is harmless
  const run = activeRun(state, runKey);
  run.status = "done";
  run.doneAt = now;
  log(state, now, "done", { runKey });
  for (const alert of state.alerts.filter((a) => a.runKey === runKey)) {
    const messages = state.outbox.filter((m) => m.alertId === alert.id && m.purpose === "alert");
    // Cancel anything not yet sent; never alert about a step already done (C3).
    messages.filter((m) => m.status === "pending").forEach((m) => { m.status = "cancelled"; });
    const told = new Set(messages.filter((m) => ["sending", "sent", "simulated"].includes(m.status)).map((m) => m.contactId));
    alert.answeredAt = now;
    const body = caregiverMessage({
      cause: "answered", title: alert.title, time: localParts(run.startedAt, config.timeZone).time,
    });
    state.contacts.filter((c) => c.approved && told.has(c.id))
      .forEach((c) => queue(state, alert, "sms", body, c, now, "answered"));
  }
  return run;
}

export function markHelp(state, runKey, now, config) {
  const run = activeRun(state, runKey);
  if (run.status === "done") throw new Conflict("This step is already done.");
  if (run.helpAt !== null) return null;
  const step = state.routine.find((s) => s.id === run.stepId);
  if (!step) throw new NotFound("Step not found.");
  run.helpAt = now;
  log(state, now, "help", { runKey });
  return raiseAlert(state, run, step, "help", "urgent", now, config);
}

export function acknowledge(state, alertId, now) {
  const alert = state.alerts.find((a) => a.id === alertId);
  if (!alert) throw new NotFound("Alert not found.");
  alert.acknowledgedAt ??= now;
  state.outbox.filter((m) => m.alertId === alertId && m.channel === "call" && m.status === "pending")
    .forEach((m) => { m.status = "cancelled"; });
  log(state, now, "acknowledged", { alertId });
  return alert;
}

export function rateAlert(state, alertId, necessary, now) {
  const alert = state.alerts.find((a) => a.id === alertId);
  if (!alert) throw new NotFound("Alert not found.");
  alert.necessary = necessary;
  log(state, now, "rated", { alertId, necessary });
  return alert;
}

// What the patient's phone should show right now.
export function patientScreen(state, now, config) {
  const steps = new Map(state.routine.map((s) => [s.id, s]));
  const runs = Object.values(state.runs).filter((r) => steps.has(r.stepId));
  const view = (run) => {
    const s = steps.get(run.stepId);
    return {
      runKey: run.key, status: run.status, kind: s.kind, title: s.title, type: s.type, dosage: s.dosage,
      instruction: s.instruction, purpose: s.purpose,
      dueTime: run.dueAt === null ? null : localParts(run.dueAt, config.timeZone).time,
      followUps: run.followUps, helpAsked: run.helpAt !== null,
    };
  };
  const current = runs.filter((r) => ACTIVE.includes(r.status) && now - r.startedAt < DAY_MS / 2)
    .sort((a, b) => (a.status === "reminding" ? 0 : 1) - (b.status === "reminding" ? 0 : 1) || b.startedAt - a.startedAt)[0];
  const today = localParts(now, config.timeZone).date;
  return {
    screen: !current ? "home" : current.helpAt !== null ? "help" : current.followUps > 0 || current.status === "escalated" ? "follow_up" : "reminder",
    current: current ? view(current) : null,
    today: runs.filter((r) => r.date === today).sort((a, b) => (a.dueAt ?? Infinity) - (b.dueAt ?? Infinity)).map(view),
    contacts: state.contacts.map(({ id, name, approved }) => ({ id, name, approved })),
  };
}
