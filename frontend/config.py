"""Frontend settings. No secrets here: access codes are typed by the person at sign-in."""
import os


def _setting(name: str, default: str) -> str:
    value = os.environ.get(name)
    if value:
        return value
    try:  # Streamlit secrets (for example on Streamlit Community Cloud)
        import streamlit as st

        return str(st.secrets.get(name, default))
    except Exception:  # no streamlit, or no secrets file
        return default


BACKEND_URL = _setting("BACKEND_URL", "http://localhost:8787").rstrip("/")
TIME_ZONE = _setting("APP_TIMEZONE", "Africa/Casablanca")  # same default as the backend
POLL_SECONDS = 10  # the backend asks the patient screen to be polled every 10 s
REQUEST_TIMEOUT = 10
MAX_CONTACTS = 3
PATIENT_NAME = "Nora"
CAREGIVER_NAME = "Karim"
