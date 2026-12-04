# FEKERNI backend

Reminder engine, alerts and AI layer for the FEKERNI app. Merge this file into the team README.

## Run
    npm install
    cp .env.example .env    # set PATIENT_TOKEN and CAREGIVER_TOKEN
    npm start               # http://localhost:8787/api/health

## Test
    npm test

## Layout
- src/domain    hard rules and input validation (no AI)
- src/agent     model calls and the keyword safety guard
- src/services  orchestrator and notification delivery
- src/store     memory, file and Netlify Blobs storage
- src/http      API routes
- netlify       API function and one-minute scheduled function
- tests         automated tests

## API
Send `Authorization: Bearer <token>` on every call except health. Encode runKey with encodeURIComponent.

| Method and path | Who |
|---|---|
| GET /api/health | anyone |
| GET /api/patient/screen | patient (poll every 10 s) |
| POST /api/patient/steps/{runKey}/done, /help | patient |
| POST /api/patient/reply `{text}` | patient |
| POST /api/patient/contacts/{id}/approve, /remove | patient |
| GET, PUT /api/caregiver/routine `{steps}` | caregiver |
| GET, POST /api/caregiver/contacts `{name, phone}` | caregiver |
| GET /api/caregiver/alerts, /events | caregiver |
| POST /api/caregiver/alerts/{id}/ack, /rate `{necessary}` | caregiver |
