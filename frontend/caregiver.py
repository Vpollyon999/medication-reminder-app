"""Karim's screens: alerts, today's plan (add and remove tasks), emergency contacts, history.
The whole screen is a fragment that refreshes itself every 10 s without reloading the page."""
import datetime as dt
import time

import streamlit as st

from .api_client import ApiError
from .config import MAX_CONTACTS, PATIENT_NAME, POLL_SECONDS, TIME_ZONE
from .logic import (
    MAX_WORDS, MED_TYPES, alert_state, demo_routine, describe_when, event_line, format_time, is_done_today,
    remove_step, time_from_now, validate_contact_form, validate_task_form, word_count,
)
from .session import call, client, sign_out
from .ui import banner, chip, errors_html, esc, md

KIND_LABEL = {"medication": "Medication", "item": "Item", "task": "Task"}
KIND_OPTIONS = {"medication": "Medication", "item": "Item, for example glasses", "task": "Task"}
WHEN_OPTIONS = {"time": "At a set time", "after": "After another task"}
STATUS_LABEL = {"pending": "waiting to send", "sending": "sending", "sent": "sent", "simulated": "sent (test mode)",
                "cancelled": "cancelled", "failed": "failed"}


def _now_ms() -> int:
    return int(time.time() * 1000)


def _load() -> None:
    """Fetch everything the screen needs. On failure the last information received stays on screen."""
    data = call(lambda c: {
        "alerts": c.caregiver.alerts()["alerts"], "steps": c.caregiver.routine()["steps"],
        "contacts": c.caregiver.contacts()["contacts"], "events": c.caregiver.events()["events"],
    })
    if data is not None:
        st.session_state["cg"] = data
        st.session_state["error"] = ""


def _act(fn) -> None:
    call(fn)
    st.rerun(scope="fragment")


# ---------- alerts ----------

def _delivery_text(alert: dict) -> str:
    parts = [f"{'Call' if d.get('channel') == 'call' else 'Text'}: {STATUS_LABEL.get(d.get('status'), d.get('status'))}"
             for d in alert.get("deliveries") or [] if d.get("purpose") == "alert"]
    return " · ".join(parts)


def _alert_card(a: dict) -> None:
    status = alert_state(a)
    urgent = a.get("urgency") == "urgent"
    md(f'<article class="card alert{" u" if urgent else ""}{" good" if status == "answered" else ""}">'
       f'<div class="line"><span class="tag{" u" if urgent else ""}">{"Urgent" if urgent else "Normal"}</span>'
       f'<span class="muted">{esc(format_time(a["createdAt"], TIME_ZONE))}</span></div>'
       f'<p>{esc(a.get("message", ""))}</p>'
       + (f'<p class="ok">✓ {esc(PATIENT_NAME)} has now marked this done.</p>' if status == "answered" else "")
       + ('<p class="ok">✓ Acknowledged</p>' if status == "acknowledged" else "")
       + (f'<p class="muted">{esc(_delivery_text(a))}</p>' if _delivery_text(a) else "")
       + "</article>")
    if status in ("open", "calling") and st.button("I’m on it", key=f"ack_{a['id']}", type="primary"):
        _act(lambda c: c.caregiver.ack(a["id"]))
    if a.get("acknowledgedAt") or status == "answered":
        label, yes, no = st.columns([3, 1, 1])
        label.markdown("Was this alert needed?")
        for col, value, text in ((yes, True, "Yes"), (no, False, "No")):
            if col.button(text, key=f"rate_{a['id']}_{text}", type="primary" if a.get("necessary") is value else "secondary"):
                _act(lambda c, v=value: c.caregiver.rate(a["id"], v))


def _alerts(data: dict) -> None:
    md('<h2 class="sec">Alerts</h2>')
    alerts = data["alerts"]
    if not alerts:
        md(f'<div class="card muted">No alerts. {esc(PATIENT_NAME)} is on track.</div>')
    for a in alerts[:10]:
        _alert_card(a)


# ---------- plan ----------

def _plan(data: dict) -> None:
    md("<h2 class=\"sec\">Today’s plan</h2>")
    steps = data["steps"]
    if not steps:
        md(f'<div class="card muted">No tasks yet. Add {esc(PATIENT_NAME)}’s first task, or start with a demo routine.</div>')
        if st.button("Add demo routine (first reminder in 2 minutes)", key="demo", type="primary"):
            _save_steps(demo_routine(_now_ms(), TIME_ZONE))
        return
    for step in steps:
        done = is_done_today(data["events"], step["id"], _now_ms(), TIME_ZONE)
        info, button = st.columns([3, 1])
        info.markdown(f"<b>{esc(step['title'])}</b> {'<span class=\"ok\">✓</span>' if done else ''}<br><span class=\"muted\">{esc(KIND_LABEL.get(step['kind'], step['kind']))} · {esc(describe_when(step, steps))}</span>", unsafe_allow_html=True)
        if button.button("Remove", key=f"rm_{step['id']}", use_container_width=True):
            check = remove_step(steps, step["id"])
            if check["ok"]:
                st.session_state["confirm_remove"] = step["id"]
            else:
                st.session_state["error"] = check["error"]
            st.rerun(scope="fragment")
        if st.session_state.get("confirm_remove") == step["id"]:
            st.warning(f"Remove “{step['title']}” from the plan?")
            yes, no = st.columns(2)
            if yes.button("Yes, remove", key=f"rm_yes_{step['id']}", type="primary"):
                st.session_state.pop("confirm_remove", None)
                _save_steps(remove_step(steps, step["id"])["steps"])
            if no.button("Cancel", key=f"rm_no_{step['id']}"):
                st.session_state.pop("confirm_remove", None)
                st.rerun(scope="fragment")


def _save_steps(steps: list) -> None:
    call(lambda c: c.caregiver.save_routine(steps))
    st.rerun(scope="fragment")


def _set_soon(key: str) -> None:  # button callback: runs before the widgets are drawn again
    hh, mm = time_from_now(_now_ms(), 2, TIME_ZONE).split(":")
    st.session_state[key] = dt.time(int(hh), int(mm))


def _task_form(steps: list) -> None:
    state = st.session_state
    n = state.get("form_n", 0)  # a new number gives every field a fresh, empty state after saving
    k = lambda name: f"t_{name}_{n}"  # noqa: E731
    with st.expander("＋ Add task"):
        title = st.text_input("Name", max_chars=30, key=k("title"), placeholder="For example: Evening tablet")
        kind = st.selectbox("This is a", list(KIND_OPTIONS), format_func=KIND_OPTIONS.get, key=k("kind"))
        med_type = st.selectbox("Medication type", MED_TYPES, format_func=str.capitalize, key=k("type")) if kind == "medication" else None
        dosage = st.text_input("Dosage (optional)", max_chars=30, key=k("dosage"), placeholder="1 tablet")
        instruction = st.text_input("Instruction (optional)", max_chars=80, key=k("instruction"), placeholder="Take it as your doctor said.")
        purpose = st.text_input("Why it matters (optional)", max_chars=60, key=k("purpose"), placeholder="It helps your treatment.")
        words = word_count(title, med_type or "", dosage, instruction, purpose)
        st.caption(f"{words} of {MAX_WORDS} words in the reminder")
        when = st.selectbox("When", list(WHEN_OPTIONS) if steps else ["time"], format_func=WHEN_OPTIONS.get, key=k("when"))
        time_value, after_id, wait = None, None, None
        if when == "time":
            time_value = st.time_input("Time", value=dt.time(20, 0), step=60, key=k("time"))
            st.button("Set to 2 minutes from now", key=k("soon"), on_click=_set_soon, args=(k("time"),))
        else:
            after_id = st.selectbox("Follows", [s["id"] for s in steps],
                                    format_func=lambda i: next(s["title"] for s in steps if s["id"] == i), key=k("after"))
            wait = st.number_input("Wait (minutes)", min_value=0, max_value=600, value=30, step=1, key=k("wait"))
        if state.get("task_errors"):
            md(errors_html(state["task_errors"]))
        if st.button("Save task", key=k("save"), type="primary"):
            check = validate_task_form({
                "title": title, "kind": kind, "type": med_type, "dosage": dosage, "instruction": instruction,
                "purpose": purpose, "when": when, "time": time_value.strftime("%H:%M") if time_value else None,
                "afterStepId": after_id, "waitMinutes": wait,
            }, steps)
            if not check["ok"]:
                state["task_errors"] = check["errors"]
                st.rerun(scope="fragment")
            try:
                client().caregiver.save_routine([*steps, check["step"]])
            except ApiError as err:
                if err.status == 401:
                    sign_out("Your access code was not accepted.")
                state["task_errors"] = err.details or ["No connection. Try again." if err.status == 0 else err.message]
                st.rerun(scope="fragment")
            state["task_errors"] = []
            state["form_n"] = n + 1
            st.rerun(scope="fragment")


# ---------- contacts ----------

def _contacts(data: dict) -> None:
    state = st.session_state
    contacts = data["contacts"]
    md(f'<h2 class="sec">Emergency contacts ({len(contacts)} of {MAX_CONTACTS})</h2>')
    if not contacts:
        md('<div class="card muted">No contacts yet. Alerts have nobody to reach until one is approved.</div>')
    for c in contacts:
        md(f'<div class="row"><span><b>{esc(c["name"])}</b><br><span class="muted">'
           f'{"Approved" if c["approved"] else "Waiting for " + esc(PATIENT_NAME) + "’s approval"}</span></span></div>')
    if len(contacts) >= MAX_CONTACTS:
        return
    n = state.get("contact_n", 0)
    with st.expander("＋ Add contact"):
        name = st.text_input("Name", max_chars=40, key=f"c_name_{n}")
        phone = st.text_input("Phone number", key=f"c_phone_{n}", placeholder="+2126XXXXXXXX",
                              help=f"{PATIENT_NAME} has to approve this person before they receive alerts.")
        if state.get("contact_errors"):
            md(errors_html(state["contact_errors"]))
        if st.button("Send for approval", key=f"c_send_{n}", type="primary"):
            check = validate_contact_form({"name": name, "phone": phone}, contacts, MAX_CONTACTS)
            if not check["ok"]:
                state["contact_errors"] = check["errors"]
                st.rerun(scope="fragment")
            try:
                client().caregiver.add_contact(check["contact"]["name"], check["contact"]["phone"])
            except ApiError as err:
                if err.status == 401:
                    sign_out("Your access code was not accepted.")
                state["contact_errors"] = err.details or ["No connection. Try again." if err.status == 0 else err.message]
                st.rerun(scope="fragment")
            state["contact_errors"] = []
            state["contact_n"] = n + 1
            st.rerun(scope="fragment")


# ---------- history ----------

def _history(data: dict) -> None:
    md('<h2 class="sec">History</h2>')
    title_of = lambda run_key: next((s["title"] for s in data["steps"] if s["id"] == str(run_key).split("|")[-1]), None)  # noqa: E731
    lines = [line for e in reversed(data["events"]) if (line := event_line(e, title_of, TIME_ZONE))][:6]
    md("".join(f'<p class="muted">{esc(line)}</p>' for line in lines) if lines else '<p class="muted">Nothing yet.</p>')


@st.fragment(run_every=POLL_SECONDS)
def caregiver_view() -> None:
    state = st.session_state
    _load()
    data = state.get("cg")

    md(f'<div class="topbar"><span class="brand">fekerni</span>{chip("Caregiver")}</div>')
    if st.button("Sign out", key="signout"):
        sign_out()
    if state.get("offline"):
        md(banner("No connection. Showing the last information received.", red=True))
    elif state.get("error"):
        md(banner(state["error"]))
    if data is None:
        md('<div class="card muted">Loading…</div>')
        return
    for a in data["alerts"]:
        if alert_state(a) == "calling":
            md(f'<div class="call" role="alert">📞 Calling you now: {esc(PATIENT_NAME)} hasn’t responded.</div>')
    _alerts(data)
    _plan(data)
    _task_form(data["steps"])
    _contacts(data)
    _history(data)
