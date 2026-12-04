"""Sign in with an access code, find out whether it is Nora's or Karim's, show the right screens."""
import streamlit as st

from .api_client import ApiClient, ApiError
from .config import BACKEND_URL, CAREGIVER_NAME, PATIENT_NAME, REQUEST_TIMEOUT
from .ui import errors_html, esc, inject_base_css, md


def detect_role(token: str) -> str:
    """A patient code can read the patient screen. A caregiver code is refused there with 403,
    which proves the code is valid."""
    api = ApiClient(BACKEND_URL, token, timeout=REQUEST_TIMEOUT)
    try:
        api.patient.screen()
        return "patient"
    except ApiError as err:
        if err.status == 403:
            return "caregiver"
        raise


def show_login() -> None:
    message = st.session_state.pop("login_message", "")
    md('<div class="center"><div class="ico">💊</div><h1 class="big">fekerni</h1>'
       '<p class="txt">Medicine reminders, with someone who cares nearby.</p></div>')
    with st.form("login"):
        code = st.text_input("Access code", type="password", autocomplete="current-password",
                             help=f"Use {PATIENT_NAME}’s code to see her reminders, or {CAREGIVER_NAME}’s code to manage them.")
        submitted = st.form_submit_button("Sign in", use_container_width=True)
    problem = message
    if submitted:
        token = code.strip()
        if not token:
            problem = "Enter your access code."
        else:
            try:
                role = detect_role(token)
            except ApiError as err:
                problem = ("That access code is not right. Check it and try again." if err.status == 401
                           else "Cannot reach the server. Check your connection." if err.status == 0
                           else err.message)
            else:
                st.session_state.update(token=token, role=role)
                st.rerun()
    if problem:
        md(errors_html([problem]))
    md(f'<p class="muted">Use {esc(PATIENT_NAME)}’s code to see her reminders, or {esc(CAREGIVER_NAME)}’s code to manage them.</p>')


def run() -> None:
    st.set_page_config(page_title="FEKERNI", page_icon="💊", layout="centered")
    inject_base_css()
    role = st.session_state.get("role")
    if role == "patient":
        from .patient import patient_view

        patient_view()
    elif role == "caregiver":
        from .caregiver import caregiver_view

        caregiver_view()
    else:
        show_login()
