# Medication Reminder App

A medication reminder app that reminds the patient to take a dose, alerts a caregiver after missed reminders, and uses an AI model to read the patient's replies. An orchestrator in our own code decides the next step, enforces limits (max 3 reminders), and requires the caregiver's approval for anything that can't be undone, like ordering a refill.

## Live app
- Frontend (Streamlit): https://medication-reminder.streamlit.app/
- Backend API (Netlify): https://medication-reminder-app-l4f1.netlify.app

## Figma prototype
https://www.figma.com/proto/05dH5gxKWxTwRf1a7oDtEb/FEKERNI-lowfi-prototype?page-id=42%3A2&node-id=44-892&starting-point-node-id=44%3A892&scaling=scale-down&content-scaling=fixed&show-proto-sidebar=1 ](https://www.figma.com/proto/05dH5gxKWxTwRf1a7oDtEb/FEKERNI-lowfi-prototype?page-id=52%3A2&node-id=54-381&starting-point-node-id=54%3A381&scaling=scale-down&content-scaling=fixed&show-proto-sidebar=1

## Project structure
- app.py : the Streamlit app (entry point)
- frontend/ : screens and user flows (Streamlit)
- backend/ : orchestrator, tools and logic (Netlify functions)
  - backend/src/ : core logic
  - backend/netlify/functions/ : API endpoints
  - backend/tests/ : backend unit tests
- tests/ : frontend unit tests
- docs/ : testing notes
- requirements.txt : Python libraries
- .env.example : example of the environment variables (no real keys)

## How to run
1. Clone the repo: `git clone https://github.com/Vpollyon999/medication-reminder-app.git`
2. Go into the folder: `cd medication-reminder-app`
3. Install the libraries: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in your own values (never commit `.env`)
5. Start the app: `streamlit run app.py`

## Backend connection
The Streamlit frontend talks to the backend through the `BACKEND_URL` setting.
- Hosted: `BACKEND_URL` is set in the Streamlit app's Secrets (value: the backend URL above, no slash at the end).
- Locally: set `BACKEND_URL` in your `.env` file (see `.env.example`).

The backend reads its access tokens (`PATIENT_TOKEN`, `CAREGIVER_TOKEN`) from environment variables. No token or key is stored in this repo.

## How to run the tests
Frontend, from the project root:

`pytest`

Backend, from inside the `backend/` folder:

`cd backend`
`npm install`
`npm test`

## Team
- Doae Souiss: Figma prototype
- Hiba El Adraoui: Frontend
- Sara Benslimane: Backend and logic
- Zaynab Fenjiro: Testing and code quality
- Ihssane El Omari: Repo, hosting and submission
