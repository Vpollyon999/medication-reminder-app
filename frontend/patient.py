"""Nora's screens: reminder, follow-up, help, waiting, all done, contacts, message box.
The whole screen is a fragment that refreshes itself every 10 s without reloading the page."""
import time

import streamlit as st

from .config import CAREGIVER_NAME, PATIENT_NAME, POLL_SECONDS, TIME_ZONE
from .i18n import LANGS, t
from .logic import format_time, minutes_until, patient_phase
from .session import call, sign_out
from .styles import LTR_CSS, RTL_CSS
from .ui import banner, chip, css, esc, md

REPLY_KEYS = {"needs_help": "rHelp", "medical_question": "rMedical", "claims_done": "rDone", "other": "rOther"}


def _now_ms() -> int:
    return int(time.time() * 1000)


def _label(run: dict, x) -> str:
    return x(run.get("type") or "other") if run.get("kind") == "medication" else x(run.get("kind", "task"))


def _act(fn) -> None:
    """Run an action, keep the screen it returns, and redraw straight away."""
    screen = call(fn)
    if screen is not None:
        st.session_state["p_screen"] = screen
        st.session_state["error"] = ""
    st.rerun(scope="fragment")


def _hero(run: dict, view: dict, x) -> str:
    index = next((i for i, r in enumerate(view["today"]) if r["runKey"] == run["runKey"]), -1) + 1
    chips = chip(_label(run, x)) + (chip(run["dosage"]) if run.get("dosage") else "")
    return (
        f'<div class="hero{" cream" if run.get("type") == "cream" else ""}">'
        + (chip(f"{index} {x('of')} {view['total']}") if index else "")
        + f'<h1 class="big">{esc(run["title"])}</h1><div>{chips}</div>'
        + (f'<p class="txt">{esc(run["instruction"])}</p>' if run.get("instruction") else "")
        + (f'<p class="muted">{esc(run["purpose"])}</p>' if run.get("purpose") else "")
        + "</div>"
    )


def _reminder(view: dict, approved: list, x) -> None:
    run = view["current"]
    if view["phase"] == "follow_up":
        due = f" · {run['dueTime']}" if run.get("dueTime") else ""
        md(f'<div class="banner" role="status">🔔 {esc(x("again"))}{esc(due)}</div>')
    if view["phase"] == "help":
        md('<div class="center"><div class="ico">📞</div>'
           f'<h1 class="big">{esc(x("youAsked"))}</h1>'
           f'<p class="txt">{esc(x("told") if approved else x("callContact"))}</p>'
           f'<p class="muted">{esc(run["title"])}</p></div>')
    else:
        md(_hero(run, view, x))
    help_asked = view["phase"] == "help"
    done_col, help_col = st.columns(2)
    if done_col.button(f"✓ {x('done')}", key="btn_done", use_container_width=True):
        _act(lambda c: c.patient.done(run["runKey"]))
    if help_col.button(f"✓ {x('asked')}" if help_asked else f"⛑ {x('help')}", key="btn_help",
                       disabled=help_asked, use_container_width=True):
        _act(lambda c: c.patient.help(run["runKey"]))


def _rows(view: dict, x) -> str:
    now_key = (view.get("current") or view.get("next") or {}).get("runKey")
    out = []
    for i, r in enumerate(view["today"], start=1):
        end = '<span class="ok">✓</span>' if r.get("status") == "done" else f'<span>{esc(r.get("dueTime") or x("later"))}</span>'
        out.append(
            f'<div class="row{" now" if r["runKey"] == now_key else ""}"><span><b>{esc(r["title"])}</b><br>'
            f'<span class="muted">{i} {esc(x("of"))} {view["total"]} · {esc(_label(r, x))}</span></span>{end}</div>'
        )
    return "".join(out)


def _home(view: dict, x) -> None:
    hour = int(format_time(_now_ms(), TIME_ZONE)[:2])
    md(f'<p class="greet">{esc(x("hiMorning") if hour < 12 else x("hi"))}</p>')
    if view["phase"] == "empty":
        md(f'<div class="hero"><h1 class="big">{esc(x("emptyTitle"))}</h1><p class="txt">{esc(x("emptyText"))}</p></div>')
        return
    if view["phase"] == "all_done":
        md(f'<div class="hero ok-bg"><h1 class="big">✓ {esc(x("all"))}</h1><p>{esc(x("everything"))}</p></div>')
    elif view["phase"] == "waiting":
        nxt = view["next"]
        left = minutes_until(nxt["dueTime"], format_time(_now_ms(), TIME_ZONE)) if nxt.get("dueTime") else None
        when = f'{x("wait") if view["started"] else x("at")} {nxt["dueTime"]}' if nxt.get("dueTime") else x("later")
        md(f'<div class="hero{" cream" if view["started"] else ""}">'
           + chip(f"{view['today'].index(nxt) + 1} {x('of')} {view['total']}")
           + f'<h1 class="big">{esc(nxt["title"])}</h1><b>{esc(when)}</b>'
           + (f'<div>{esc(x("inMin", n=left))}</div>' if left else "")
           + f'<p class="muted inherit">{esc(x("nothing"))}</p></div>')
    md(f'<b>{esc(x("today"))}</b>' + _rows(view, x))
    if view["phase"] != "all_done":
        md(f'<p class="muted center">{esc(x("remind"))}</p>')


def _contacts(contacts: list, x) -> None:
    if not contacts:
        return
    md(f'<b>{esc(x("contactsTitle"))}</b>')
    for c in contacts:
        info, button = st.columns([3, 2])
        info.markdown(f"<b>{esc(c['name'])}</b><br><span class=\"muted\">{esc(x('approvedC') if c['approved'] else x('waitingOk'))}</span>", unsafe_allow_html=True)
        if c["approved"]:
            if button.button(x("removeC"), key=f"c_remove_{c['id']}", use_container_width=True):
                _act(lambda cl, cid=c["id"]: (cl.patient.remove(cid), cl.patient.screen())[1])
        elif button.button(x("approve"), key=f"c_approve_{c['id']}", type="primary", use_container_width=True):
            _act(lambda cl, cid=c["id"]: (cl.patient.approve(cid), cl.patient.screen())[1])


def _message_box(x) -> None:
    with st.expander(x("write")):
        with st.form("reply_form", clear_on_submit=True):
            text = st.text_input(x("write"), max_chars=300, placeholder=x("placeholder"), label_visibility="collapsed")
            sent = st.form_submit_button(x("send"))
        if st.session_state.get("reply_note"):
            md(f'<p class="txt" role="status">{esc(st.session_state["reply_note"])}</p>')
    if sent and text.strip():
        result = call(lambda c: c.patient.reply(text.strip()))
        if result:
            st.session_state["reply_note"] = (
                x("callContact") if result.get("intent") == "needs_help" and not result.get("contactNotified")
                else x(REPLY_KEYS.get(result.get("intent"), "rOther"))
            )
        st.rerun(scope="fragment")


def _tools(lang: str, x) -> None:
    cols = st.columns([1, 1, 1, 2])
    for col, (code, info) in zip(cols, LANGS.items()):
        if col.button(info["short"], key=f"lang_{code}", type="primary" if code == lang else "secondary",
                      help=info["label"], use_container_width=True):
            st.session_state["lang"] = code
            st.rerun(scope="fragment")
    if cols[3].button(x("signOut"), key="signout", use_container_width=True):
        sign_out()


@st.fragment(run_every=POLL_SECONDS)
def patient_view() -> None:
    state = st.session_state
    lang = state.get("lang", "en")
    x = lambda key, **kw: t(lang, key, name=PATIENT_NAME, caregiver=CAREGIVER_NAME, **kw)  # noqa: E731
    css(RTL_CSS if LANGS[lang]["dir"] == "rtl" else LTR_CSS)

    screen = call(lambda c: c.patient.screen())
    if screen is not None:
        state["p_screen"] = screen
        state["error"] = ""
    screen = state.get("p_screen")

    view = patient_phase(screen) if screen else None
    contacts = (screen or {}).get("contacts", [])
    approved = [c for c in contacts if c["approved"]]
    reminding = bool(view) and view["phase"] in ("reminder", "follow_up", "help")

    lead = chip(f"{view['current'].get('dueTime') or ''} · 💊") if reminding else '<span class="brand">fekerni</span>'
    md(f'<div class="topbar">{lead}{chip(approved[0]["name"] if approved else x("noContact"))}</div>')
    if not reminding:
        _tools(lang, x)

    if state.get("offline"):
        md(banner(x("off"), red=True))
    elif state.get("error"):
        md(banner(state["error"]))

    if not view:
        md(f'<p class="center muted">{esc(x("loading"))}</p>')
        if st.button(x("retry"), key="retry"):
            st.rerun(scope="fragment")
        return
    if reminding:
        _reminder(view, approved, x)
    else:
        _home(view, x)
    _message_box(x)
    if not reminding:
        _contacts(contacts, x)
