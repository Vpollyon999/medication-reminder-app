# Medication Reminder App (FEKERNI)

A medication reminder app that reminds the patient to take a dose, alerts a caregiver after missed reminders, and uses an AI model to read the patient's replies. An orchestrator in our own code decides the next step, enforces limits, and keeps safety rules that the AI cannot override.

## Live app
- Frontend (Streamlit): https://medication-reminder.streamlit.app/
- Backend (Netlify): https://medication-reminder-app-l4f1.netlify.app (health check: /api/health)

## Figma prototype
https://www.figma.com/proto/05dH5gxKWxTwRf1a7oDtEb/FEKERNI-lowfi-prototype?page-id=42%3A2&node-id=44-892&starting-point-node-id=44%3A892&scaling=scale-down&content-scaling=fixed&show-proto-sidebar=1

## Demo video
https://drive.google.com/file/d/1mP_ZhicZbeKcLCZvp2lbddy_JCQgng6Z/view?usp=sharing

The video (3 to 5 minutes) shows the core features: the caregiver sets up the routine and a contact, the patient approves the contact, the reminder appears, and the patient taps Done or Help, which raises the caregiver alert.

## Project structure
- app.py : the Streamlit app (entry point)
- frontend/ : Streamlit screens and API client
- backend/ : Node.js API (reminders, alerts, AI layer), see backend/BACKEND.md
- tests/ : frontend unit tests (pytest)
- backend/tests/ : backend unit tests (npm test)
- docs/ : testing report and screenshots
- requirements.txt : Python libraries
- .env.example : example environment variables (no real keys)

## How to run the frontend
1. Clone the repo: `git clone https://github.com/Vpollyon999/medication-reminder-app.git`
2. Go into the folder: `cd medication-reminder-app`
3. Install the libraries: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `BACKEND_URL` to the backend address
5. Start the app: `streamlit run app.py`

## How to run the backend
1. `cd backend`
2. `npm install`
3. Copy `.env.example` to `.env` and set `PATIENT_TOKEN` and `CAREGIVER_TOKEN`
4. `npm start` (the API runs on http://localhost:8787/api/health)

## How to run the tests
- Frontend, from the project root: `pytest`
- Backend, from `backend/`: `npm test`
- Both also run automatically on every push through GitHub Actions.

## Notes for testing
- The app has two roles, the patient and the caregiver. Open it in two browser windows, one per role.
- Each role signs in with its own access code. The codes are not stored in this repository. They are given in the Canvas submission.
- Caregiver: add the demo routine, then add a contact. Patient: approve the contact.
- Patient: tap Done or Help when the reminder appears. Help raises an urgent alert for the caregiver.
- SMS and calls run in test mode (shown as "simulated").
- The testing report and screenshots are in the docs/ folder.

## Team
- Doae Souiss: Figma prototype
- Hiba El Adraoui: Frontend
- Sara Benslimane: Backend and logic
- Zaynab Fenjiro: Testing and code quality
- Ihssane El Omari: Repo, hosting and submission
