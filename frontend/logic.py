"""Pure, deterministic helpers: no Streamlit, no network. This is the part covered by unit tests.

Dictionaries keep the backend's camelCase keys (afterStepId, waitMinutes, runKey...) because
they are sent to and received from the API as they are.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

MAX_WORDS = 15  # SRD: a reminder is short enough to read at once
LIMITS = {"title": 30, "dosage": 30, "instruction": 80, "purpose": 60, "name": 40}
KINDS = ["medication", "item", "task"]
MED_TYPES = ["tablet", "capsule", "cream", "other"]
_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
_PHONE = re.compile(r"\+[1-9]\d{7,14}")


def word_count(*texts: str) -> int:
    return len(" ".join(texts).split())


# ---------- time ----------

def format_time(ms: float, time_zone: str) -> str:
    return datetime.fromtimestamp(ms / 1000, ZoneInfo(time_zone)).strftime("%H:%M")


def local_day(ms: float, time_zone: str) -> str:
    return datetime.fromtimestamp(ms / 1000, ZoneInfo(time_zone)).strftime("%Y-%m-%d")


def time_from_now(now_ms: float, minutes: int, time_zone: str) -> str:
    return format_time(now_ms + minutes * 60_000, time_zone)


def minutes_until(due_time, now_time):
    """Minutes from now_time to due_time (both HH:MM). None when invalid or already passed."""
    if not (isinstance(due_time, str) and isinstance(now_time, str)):
        return None
    if not (_TIME.fullmatch(due_time) and _TIME.fullmatch(now_time)):
        return None

    def to_min(s: str) -> int:
        return int(s[:2]) * 60 + int(s[3:])

    diff = to_min(due_time) - to_min(now_time)
    return None if diff < 0 else diff


# ---------- caregiver forms ----------

def make_step_id(title: str, existing_ids=()) -> str:
    text = unicodedata.normalize("NFD", str(title).lower())
    text = re.sub(r"[\u0300-\u036f]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:30] or "task"
    taken = set(existing_ids)
    new_id, n = text, 2
    while new_id in taken:
        new_id = f"{text}-{n}"
        n += 1
    return new_id


def _clean(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _to_int(value):
    """'30' -> 30, 30 -> 30, '1.5' / '' / None -> None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    try:
        number = float(str(value).strip())
    except ValueError:
        return None
    return int(number) if number.is_integer() else None


def validate_task_form(form: dict, steps=None) -> dict:
    """Mirrors the backend rules (src/domain/validation.mjs) so mistakes show before saving.
    The server still checks everything again."""
    steps = steps or []
    errors: list[str] = []
    kind = form.get("kind")
    title = _clean(form.get("title"))
    dosage = _clean(form.get("dosage"))
    instruction = _clean(form.get("instruction"))
    purpose = _clean(form.get("purpose"))
    med_type = form.get("type") if kind == "medication" else None

    if kind not in KINDS:
        errors.append("Choose what this is: medication, item or task.")
    if not title or len(title) > LIMITS["title"]:
        errors.append(f"The name must be 1 to {LIMITS['title']} characters.")
    if kind == "medication" and med_type not in MED_TYPES:
        errors.append("Choose the medication type.")
    if len(dosage) > LIMITS["dosage"] or len(instruction) > LIMITS["instruction"] or len(purpose) > LIMITS["purpose"]:
        errors.append("The dosage, instruction or purpose is too long.")
    words = word_count(title, (med_type or "") if kind == "medication" else "", dosage, instruction, purpose)
    if words > MAX_WORDS:
        errors.append(f"The reminder has {words} words. Keep it to {MAX_WORDS} or fewer so it can be read at once.")

    time = None
    after_step_id = None
    wait_minutes = None
    if form.get("when") == "after":
        after_step_id = form.get("afterStepId")
        if not any(s.get("id") == after_step_id for s in steps):
            errors.append("Choose which task this one follows.")
        minimum = 1 if kind == "medication" else 0
        wait_minutes = _to_int(form.get("waitMinutes"))
        if wait_minutes is None or wait_minutes < minimum or wait_minutes > 600:
            errors.append(f"The waiting time must be a whole number from {minimum} to 600 minutes.")
    else:
        time = form.get("time")
        if not (isinstance(time, str) and _TIME.fullmatch(time)):
            errors.append("Choose a time.")

    if errors:
        return {"ok": False, "errors": errors, "words": words}
    return {
        "ok": True,
        "errors": [],
        "words": words,
        "step": {
            "id": make_step_id(title, [s.get("id") for s in steps]),
            "kind": kind, "title": title, "type": med_type, "dosage": dosage,
            "instruction": instruction, "purpose": purpose,
            "time": time, "afterStepId": after_step_id, "waitMinutes": wait_minutes,
        },
    }


def validate_contact_form(form: dict, contacts=None, max_contacts: int = 3) -> dict:
    contacts = contacts or []
    errors: list[str] = []
    name = _clean(form.get("name"))
    phone = re.sub(r"[\s.-]", "", _clean(form.get("phone")))
    if len(contacts) >= max_contacts:
        errors.append(f"You can add up to {max_contacts} contacts.")
    if not name or len(name) > LIMITS["name"]:
        errors.append(f"The name must be 1 to {LIMITS['name']} characters.")
    if not _PHONE.fullmatch(phone):
        errors.append("The phone number must start with + and the country code, for example +2126XXXXXXXX.")
    if errors:
        return {"ok": False, "errors": errors}
    return {"ok": True, "errors": [], "contact": {"name": name, "phone": phone}}


def remove_step(steps: list[dict], step_id: str) -> dict:
    if any(s.get("afterStepId") == step_id for s in steps):
        return {"ok": False, "error": "Another task waits for this one. Remove that task first."}
    left = [s for s in steps if s.get("id") != step_id]
    if not left:
        return {"ok": False, "error": "Keep at least one task. Add another before removing this one."}
    return {"ok": True, "steps": left}


def describe_when(step: dict, steps=None) -> str:
    steps = steps or []
    if step.get("afterStepId") is None:
        return step.get("time") or ""
    parent = next((s for s in steps if s.get("id") == step["afterStepId"]), None)
    return f"{step.get('waitMinutes')} min after {parent['title'] if parent else 'the previous task'}"


def demo_routine(now_ms: float, time_zone: str) -> list[dict]:
    """A ready-made routine so a tester can see a reminder within minutes."""
    return [
        {
            "id": "morning-tablet", "kind": "medication", "title": "Morning tablet", "type": "tablet",
            "dosage": "1 tablet", "instruction": "Take it as your doctor said.", "purpose": "It helps your treatment.",
            "time": time_from_now(now_ms, 2, time_zone), "afterStepId": None, "waitMinutes": None,
        },
        {
            "id": "skin-cream", "kind": "medication", "title": "Skin cream", "type": "cream", "dosage": "",
            "instruction": "Apply it as your doctor said.", "purpose": "For your skin.",
            "time": None, "afterStepId": "morning-tablet", "waitMinutes": 1,
        },
    ]


# ---------- patient screen ----------

def patient_phase(screen) -> dict:
    """Turns the backend's screen into one of: reminder, follow_up, help, empty, all_done, waiting, idle."""
    screen = screen or {}
    today = screen.get("today") or []
    done_count = sum(1 for r in today if r.get("status") == "done")
    base = {"today": today, "doneCount": done_count, "total": len(today)}
    if screen.get("current"):
        return {**base, "phase": screen.get("screen"), "current": screen["current"]}
    if not today:
        return {**base, "phase": "empty"}
    if done_count == len(today):
        return {**base, "phase": "all_done"}
    nxt = next((r for r in today if r.get("status") == "upcoming"), None)
    if nxt:
        return {**base, "phase": "waiting", "next": nxt, "started": done_count > 0}
    return {**base, "phase": "idle"}


# ---------- caregiver alerts and history ----------

def alert_state(alert: dict) -> str:
    if alert.get("stepStatus") == "done":
        return "answered"
    if alert.get("acknowledgedAt"):
        return "acknowledged"
    if alert.get("calledAt"):
        return "calling"
    return "open"


def is_done_today(events, step_id: str, now_ms: float, time_zone: str) -> bool:
    day = local_day(now_ms, time_zone)
    return any(
        e.get("type") == "done"
        and isinstance(e.get("runKey"), str)
        and e["runKey"].endswith(f"|{step_id}")
        and local_day(e["at"], time_zone) == day
        for e in events
    )


EVENT_TEXT = {
    "reminder_started": "reminder sent",
    "done": "done",
    "help": "help requested",
    "alert_raised": "alert sent to your contacts",
    "acknowledged": "alert acknowledged",
    "call_queued": "automatic call started",
}


def event_line(event: dict, title_of, time_zone: str):
    text = EVENT_TEXT.get(event.get("type"))
    if not text:
        return None
    title = title_of(event["runKey"]) if event.get("runKey") else None
    return f"{format_time(event['at'], time_zone)} {title + ': ' if title else ''}{text}"
