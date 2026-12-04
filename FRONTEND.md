# FEKERNI frontend (Python / Streamlit)

The screens for Nora (patient) and Karim (caregiver), written in Python with Streamlit.
It talks to the FEKERNI backend API over HTTP (see `backend/BACKEND.md`). Merge this file into the team README.

## Run
    pip install -r requirements.txt
    export BACKEND_URL=http://localhost:8787     # where the backend API runs (see .env.example)
    streamlit run app.py                          # http://localhost:8501

Sign in with one of the two access codes. The code decides which screens you get: the patient code opens Nora's
screens, the caregiver code opens Karim's. Codes are typed at sign-in and kept only in the browser tab's session,
never in the code or the repo.

On a host (Streamlit Community Cloud, Hugging Face Spaces, Render...) set `BACKEND_URL` in the host's
secrets/environment variables. The frontend calls the backend from the server, so no CORS setup is needed.

## Test
    pytest

Runs `tests/test_frontend_logic.py` (form checks, schedule text, screen selection, translations) and
`tests/test_api_client.py` (error handling, no server needed).

## Layout
- `app.py` entry point
- `frontend/main.py` sign-in and role detection
- `frontend/patient.py` Nora: reminder, follow-up, help, waiting, all done, contacts, message box
- `frontend/caregiver.py` Karim: alerts, plan, add and remove tasks, contacts, history
- `frontend/logic.py` pure functions (validation, screen choice, formatting), covered by unit tests
- `frontend/api_client.py` every backend call; `frontend/i18n.py` English, French, Arabic (right-to-left) for Nora
- `frontend/styles.py` design tokens from the Figma prototype; `frontend/ui.py` HTML helpers that escape all text

## How it connects to the backend
| Screen | Calls |
|---|---|
| Nora, every 10 s | `GET /api/patient/screen` |
| Done, Help | `POST /api/patient/steps/{runKey}/done`, `/help` |
| Message box | `POST /api/patient/reply` |
| Approve or remove a contact | `POST /api/patient/contacts/{id}/approve`, `/remove` |
| Karim, every 10 s | `GET /api/caregiver/alerts`, `/routine`, `/contacts`, `/events` |
| Add or remove a task | `PUT /api/caregiver/routine` |
| Add a contact | `POST /api/caregiver/contacts` |
| I'm on it, rating | `POST /api/caregiver/alerts/{id}/ack`, `/rate` |

## Notes for testing
1. Set `PATIENT_TOKEN` and `CAREGIVER_TOKEN` on the backend. Give the graders both codes.
2. Open the app in two browser windows. Sign in as the caregiver in one and as the patient in the other.
3. Caregiver: tap **Add demo routine**. The first reminder starts 2 minutes later, the second 1 minute after the first is done.
4. Caregiver: **Add contact** with Karim and `+212612345678`. Patient: tap **Yes, add** (nobody is alerted before the patient approves).
5. Patient: when the reminder appears, tap **Done** or **Help**. The caregiver sees the alert within 10 s and can tap **I'm on it**.
6. Do nothing for 30 s to see "Reminder again". After 3 minutes an urgent alert reaches the caregiver, and 2 minutes later the automatic call starts if nobody tapped **I'm on it**.
7. Patient: open **Write a message**, type `I feel dizzy`. It raises the help screen.
8. Try FR and ع (Arabic) on Nora's screen.

Time is real (the Figma prototype simulates it), so escalation takes real minutes.
Without Twilio keys, texts and calls are recorded as "sent (test mode)".

## Known limits
- Refreshing the browser tab signs you out (the code lives in the Streamlit session only).
- Only the patient can remove a contact (backend rule). Karim sees the status but has no remove button.
- Task names and instructions are shown as typed; only the interface text is translated.
- Light theme only (palette from Figma).
