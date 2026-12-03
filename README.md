# Medication Reminder App

A medication reminder app that reminds the patient to take a dose, alerts a caregiver after missed reminders, and uses an AI model to read the patient's replies. An orchestrator in our own code decides the next step, enforces limits (max 3 reminders), and requires the caregiver's approval for anything that can't be undone, like ordering a refill.

## Live app
https://medication-reminder.streamlit.app/

## Figma prototype
PASTE-FIGMA-LINK-HERE

## Project structure
- app.py : the Streamlit app (entry point)
- frontend/ : screens and user flows
- backend/ : orchestrator, tools and logic
- tests/ : automated unit tests
- docs/ : testing notes
- requirements.txt : Python libraries
- .env.example : example of the environment variables (no real keys)

## How to run
1. Clone the repo: `git clone https://github.com/Vpollyon999/medication-reminder-app.git`
2. Go into the folder: `cd medication-reminder-app`
3. Install the libraries: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in your own keys (never commit `.env`)
5. Start the app: `streamlit run app.py`

## How to run the tests
From the project root, run:

`pytest`

## Team
- Doae Souiss: Figma prototype
- Hiba El Adraoui: Frontend
- Sara Benslimane: Backend and logic
- Zaynab Fenjiro: Testing and code quality
- Ihssane El Omari: Repo, hosting and submission
