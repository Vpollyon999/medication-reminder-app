// Deterministic input checks: the best targets for unit tests.
export const KINDS = ["medication", "item", "task"];
export const MED_TYPES = ["tablet", "capsule", "cream", "other"];
export const MAX_REMINDER_WORDS = 15;
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;
const PHONE = /^\+[1-9]\d{7,14}$/;
const ID = /^[A-Za-z0-9_-]{1,40}$/;

export class ValidationError extends Error {
  constructor(errors) {
    super(errors.join(" "));
    this.errors = errors;
  }
}

export function wordCount(...texts) {
  return texts.join(" ").trim().split(/\s+/).filter(Boolean).length;
}

const text = (v) => (typeof v === "string" ? v.trim() : "");

export function validateRoutine(input) {
  const errors = [];
  const steps = Array.isArray(input?.steps) ? input.steps : [];
  if (steps.length < 1 || steps.length > 20) errors.push("A routine needs 1 to 20 steps.");

  const seen = new Set();
  const clean = steps.slice(0, 20).map((raw, i) => {
    const n = `Step ${i + 1}:`;
    const s = {
      id: text(raw?.id),
      kind: raw?.kind,
      title: text(raw?.title),
      type: raw?.type ?? null,
      dosage: text(raw?.dosage),
      instruction: text(raw?.instruction),
      purpose: text(raw?.purpose),
      time: raw?.time ?? null,
      afterStepId: raw?.afterStepId ?? null,
      waitMinutes: raw?.waitMinutes ?? null,
    };
    if (!ID.test(s.id)) errors.push(`${n} id must be 1-40 letters, digits, - or _.`);
    else if (seen.has(s.id)) errors.push(`${n} id is used twice.`);
    if (!KINDS.includes(s.kind)) errors.push(`${n} kind must be ${KINDS.join(", ")}.`);
    if (!s.title || s.title.length > 30) errors.push(`${n} title must be 1-30 characters.`);
    if (s.kind === "medication" && !MED_TYPES.includes(s.type)) {
      errors.push(`${n} medication type must be ${MED_TYPES.join(", ")}.`);
    }
    if (s.dosage.length > 30 || s.instruction.length > 80 || s.purpose.length > 60) {
      errors.push(`${n} dosage, instruction or purpose is too long.`);
    }
    const typeWord = s.kind === "medication" ? s.type ?? "" : "";
    if (wordCount(s.title, typeWord, s.dosage, s.instruction, s.purpose) > MAX_REMINDER_WORDS) {
      errors.push(`${n} the reminder is over ${MAX_REMINDER_WORDS} words.`);
    }
    if (s.afterStepId !== null) {
      // Only an earlier step can be a parent, so cycles are impossible.
      if (!seen.has(s.afterStepId)) errors.push(`${n} afterStepId must name an earlier step.`);
      const min = s.kind === "medication" ? 1 : 0;
      if (!Number.isInteger(s.waitMinutes) || s.waitMinutes < min || s.waitMinutes > 600) {
        errors.push(`${n} waitMinutes must be a whole number from ${min} to 600.`);
      }
      s.time = null;
    } else {
      if (typeof s.time !== "string" || !TIME.test(s.time)) errors.push(`${n} time must be HH:MM.`);
      s.waitMinutes = null;
    }
    seen.add(s.id);
    return s;
  });

  if (errors.length) throw new ValidationError(errors);
  return clean;
}

export function validateContact(input) {
  const name = text(input?.name);
  const phone = text(input?.phone).replace(/[\s.-]/g, "");
  const errors = [];
  if (!name || name.length > 40) errors.push("Name must be 1-40 characters.");
  if (!PHONE.test(phone)) errors.push("Phone must be in international format, e.g. +2126XXXXXXXX.");
  if (errors.length) throw new ValidationError(errors);
  return { name, phone };
}
