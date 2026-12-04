// The hard rules (SRD F.R.2 and F.R.3, PRD section 5). No AI in this file.
export const FOLLOW_UP_EVERY_MS = 30_000;
export const FOLLOW_UP_MAX = 5; // at 30, 60, 90, 120 and 150 seconds
export const ESCALATE_AFTER_MS = 180_000;
export const CALL_AFTER_MS = 120_000;
export const DEVICE_STALE_MS = 45_000;

export function followUpsDue(startedAt, now) {
  return Math.max(0, Math.min(FOLLOW_UP_MAX, Math.floor((now - startedAt) / FOLLOW_UP_EVERY_MS)));
}

export function urgencyFor({ kind, helpTapped, done }) {
  if (helpTapped) return "urgent";
  if (done) return "none";
  return kind === "medication" ? "urgent" : "normal";
}

// What should happen to a step that is currently being reminded?
export function judge({ run, kind, now, deviceSeenAt }) {
  if (run.status !== "reminding") return { action: "none" };
  if (now - run.startedAt < ESCALATE_AFTER_MS) {
    return { action: "wait", followUps: followUpsDue(run.startedAt, now) };
  }
  // "I can't tell": the phone went silent, so resend and restart once (SRD test case 3).
  const connected = deviceSeenAt !== null && now - deviceSeenAt <= DEVICE_STALE_MS;
  if (!connected && !run.restarted) return { action: "restart" };
  return { action: "escalate", urgency: urgencyFor({ kind, helpTapped: false, done: false }) };
}

const NAME_LIMIT = 30;
// Under 25 words, names the task, never gives medical advice (SRD criterion 5).
export function caregiverMessage({ cause, title, time }) {
  const task = title.slice(0, NAME_LIMIT).split(/\s+/).slice(0, 6).join(" ");
  if (cause === "help") return `FEKERNI: help requested at the ${time} reminder "${task}". Please check in.`;
  if (cause === "answered") return `FEKERNI: "${task}" (${time} reminder) has now been marked done.`;
  return `FEKERNI: no response to the ${time} reminder "${task}". Please check in.`;
}
