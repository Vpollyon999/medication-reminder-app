"""Sign-in state and the one wrapper every screen uses to call the backend."""
import streamlit as st

from .api_client import ApiClient, ApiError
from .config import BACKEND_URL, REQUEST_TIMEOUT

SESSION_KEYS = ("token", "role", "p_screen", "cg", "offline", "error", "reply_note", "confirm_remove",
                "task_errors", "contact_errors", "form_n", "contact_n")


def client() -> ApiClient:
    return ApiClient(BACKEND_URL, st.session_state.get("token", ""), timeout=REQUEST_TIMEOUT)


def sign_out(message: str = "") -> None:
    for key in SESSION_KEYS:
        st.session_state.pop(key, None)
    st.session_state["login_message"] = message
    st.rerun()


def call(fn):
    """Run fn(client). Returns the result, or None after recording what went wrong in session_state."""
    state = st.session_state
    try:
        result = fn(client())
        state["offline"] = False
        return result
    except ApiError as err:
        if err.status == 401:
            sign_out("Your access code was not accepted.")  # st.rerun() stops the script here
        if err.status == 0:
            state["offline"] = True
        else:
            state["error"] = err.message
        return None
