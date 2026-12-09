# ClinicFlow Project Handoff

Updated: 9 December 2026  
Purpose: transfer the current project, local setup, test state, and safe next steps to another developer.

## 1. Project in one paragraph

ClinicFlow is a React and FastAPI clinic operations prototype. Patients can register, book appointments, and view their health-visit history. Receptionists manage check-in and queues. Doctors review patient records and create clinical notes with an optional AI-generated draft. Clinic administrators manage clinic staff and appointments. A platform operator can manage clinics. Data is scoped by clinic, and audit events record sensitive operational changes.

This is a development prototype. It has not been deployed to AWS and must not be represented as production-ready or compliant without the remaining review and deployment work in section 10.

## 2. Work completed over the project

### UI and frontend

The original Stitch designs established a white, teal, Inter-based healthcare SaaS design system with reusable cards, buttons, inputs, badges, navigation, tables, and dialogs. The React/Vite frontend contains the designed public, auth, patient, receptionist, doctor, clinic-admin, and platform-admin workflows.

Primary screens:

- Landing page, login, registration, and password recovery.
- Patient overview, appointment booking, booking confirmation, appointment list/history, profile, and settings.
- Receptionist overview, live patient queue, appointment management, patient directory, and doctor directory.
- Doctor overview, patient records, medical history, and clinical notes.
- Clinic admin overview, staff and roles, audit logs, clinic settings, doctor/receptionist management, appointment management, and invitation acceptance.
- Platform clinic directory and platform activity.

The front end uses route-level code splitting. The most recent Vite build completed successfully; the main JavaScript bundle is 226.75 kB raw and 71.29 kB gzip, with the clinical-notes page chunk 10.28 kB raw and 3.38 kB gzip. A bundle-size result is not a measured 3G load-time result.

### API, identity, and operational flows

The backend is FastAPI with SQLAlchemy, Pydantic settings, Alembic migrations, and separate API endpoint, model, repository/service, and test modules.

Implemented workflows include:

- Patient email or SMS verification during patient registration.
- Email or SMS login using verified contacts.
- Password reset by email or SMS with one-time-code checks.
- Clinic staff invitation and one-time acceptance for doctors and receptionists.
- Clinic-owned doctor, receptionist, appointment, queue, record, and settings operations.
- Queue state transitions with receptionist/doctor role checks.
- Clinical-note drafts, edits, save/review state, and explicit doctor approval.
- Clinic and platform audit events.
- Clinic-scoped API queries and PostgreSQL row-level-security migration support.

Patient accounts self-register. Doctors and receptionists are onboarded by clinic invitation; they should not self-register as staff.

### AI clinical notes

Clinical AI is explicitly configured to use Gemini or Groq; the service does not automatically fall back between vendors. AI summaries remain drafts until the assigned doctor reviews and approves them. Provider errors do not expose provider response bodies or API keys to the user interface.

A live provider call using fictional synthetic text succeeded in this work session and returned all five expected sections: Chief Complaint, Clinical Findings, Assessment, Treatment Plan, and Follow-up Recommendations. Automated provider tests use mocks. Do not send real patient information to an AI provider without the clinic’s privacy, legal, and vendor approvals.

### Multi-clinic scale target and data

The demo seeder creates 12 independent fictional clinics. Each has 15 patients, 6 doctors, 2 receptionists, 1 clinic administrator, 24 appointments, availability slots, clinical-note examples, and audit events. This fits the requested 10–20 clinics, 10–20 patients, and 5–7 doctors per clinic. The local monorepo demo database has been migrated and seeded. The database is excluded from Git.

A tenant-isolation test suite exercises 50 clinics and cross-clinic access denials. This is an authorization correctness test, not a 50-clinic concurrency or load test.

## 3. Repository structure

The working repository is D:\CLINICAL\clinicflow:

- frontend/ — React/Vite application.
- backend/ — FastAPI application, migrations, seed utility, and tests.
- docs/ — provider notes and this handoff.
- .github/workflows/tests.yml — CI checks for backend tests and frontend build.
- README.md and .gitignore — setup and repository rules.

The earlier D:\CLINICAL\clinicflow-frontend and D:\CLINICAL\clinicflow-backend folders remain as local source backups. Continue changes in D:\CLINICAL\clinicflow so the files being edited match the GitHub repository. The existing frontend dependency folder was moved into frontend/node_modules to avoid using duplicate disk space; Git ignores it. Python dependencies are reused from the existing backend virtual environment at D:\CLINICAL\clinicflow-backend\.venv.

The local backend/.env contains machine-local credentials and generated secrets. It is ignored by Git and is not part of the handoff or repository. Never copy secret values into source, PDF, screenshots, GitHub, or chat.

## 4. Database

Development uses local SQLite. The demo database is backend/clinicflow_demo.db; it is synthetic and ignored by Git. Schema changes are managed by Alembic, currently at migration head c31b70a44d61.

The production direction is PostgreSQL. A PostgreSQL RLS migration exists, but it has not been validated against a deployed PostgreSQL instance in this project session. Verify tenant policies, database role ownership, and migration/rollback behavior against a disposable PostgreSQL test environment before AWS.

The demo database contains:

- 12 clinics
- 180 patients
- 72 doctors
- 24 receptionists
- 12 clinic administrators
- 288 appointments
- 108 clinical notes
- 360 doctor availability slots
- 1 platform owner

No real patient data was used to create this demo dataset.

## 5. Authentication and outbound services

Email verification and reset email use Brevo. SMS verification uses Twilio Verify. Provider API requests are not part of the automated test suite; the registration, reset, and login paths are covered with mocked delivery/verification.

The developer reported successful receipt of a Brevo registration/reset email during an earlier manual check. This session did not send a real OTP. Twilio credentials and provider keys must be configured in local backend/.env to use the matching channel.

Secrets were previously pasted into the chat during setup. Rotate the Gemini, Twilio, and Brevo credentials before public sharing or production, then update only the local ignored .env or AWS Secrets Manager. Do not put credentials in GitHub Actions or code unless stored in GitHub Actions Secrets for a specifically reviewed workflow.

## 6. Verification completed

Most recent checks against the new monorepo source:

- Backend: 41 pytest tests passed (12.42 seconds).
- Frontend: Vite production build passed.
- Demo database: Alembic migrated successfully; the seeder reported the counts above.
- Gemini: one live call with entirely fictional input succeeded and contained every required section.
- Clinical note approval remains an explicit action and is covered by workflow tests.
- Clinic/staff/doctor creation insert ordering issues found during broader tests were corrected and regression-tested.

Coverage includes tenant isolation, demo-data setup, OTP and password-reset flows with mocked providers, invitation acceptance, clinic/staff onboarding, role-based clinic operations, appointment booking, queue transitions, clinical-note draft/edit/approve behavior, and AI provider parsing/error mapping.

These checks are not a security certification or exhaustive browser end-to-end suite. There is no completed PostgreSQL integration run, dependency/security audit report, penetration test, or load/performance test in this handoff.

## 7. Start and test on this PC

Open two terminals in VS Code.

Backend terminal:

~~~
Set-Location 'D:\CLINICAL\clinicflow\backend'
$python = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

Frontend terminal:

~~~
Set-Location 'D:\CLINICAL\clinicflow\frontend'
npm run dev -- --host 127.0.0.1
~~~

Use http://127.0.0.1:5173 for the app and http://127.0.0.1:8000/docs for development API documentation.

Backend test suite:

~~~
Set-Location 'D:\CLINICAL\clinicflow\backend'
$python = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
& $python -m pytest -q
~~~

Frontend build:

~~~
Set-Location 'D:\CLINICAL\clinicflow\frontend'
npm run build
~~~

On another PC, create a Python 3.12 virtual environment and install backend/requirements-dev.txt; run npm ci from frontend. Use backend/scripts/init_local_env.ps1 to create safe local-only JWT/OTP secrets and the isolated demo SQLite configuration. Then run Alembic migrations and backend/scripts/seed_demo_data.py as documented in backend/docs/DEMO_DATA.md.

Demo credentials are documented there and use reserved .test addresses. They are only for local demonstration. Never deploy the demo password or database.

## 8. GitHub usage

The requested private repository is intended to be github.com/VedantBiradar22/clinicflow. Confirm the repository link after the initial upload is completed.

From D:\CLINICAL\clinicflow, the normal update loop is:

~~~
git status
git add .
git commit -m "Describe the change"
git push
~~~

Before each commit, verify backend/.env, frontend/.env.local, all database files, node_modules, and .venv remain ignored. CI runs backend tests and the frontend production build on pushes and pull requests. CI does not deploy to AWS.

## 9. AI provider data notes

Provider plans and data terms change. Check account-specific terms before use:

- Gemini API pricing/data-use policy: https://ai.google.dev/gemini-api/docs/pricing
- Gemini API model list: https://ai.google.dev/gemini-api/docs/models
- Groq data handling: https://console.groq.com/docs/your-data
- Groq model catalog: https://console.groq.com/docs/models

The currently documented Gemini free tier may use submitted content to improve Google products; paid-tier terms differ. Groq documents temporary retention for some operational/security purposes and offers account-specific data controls. Treat both providers as external processors. Use only fictional or properly de-identified samples unless an approved agreement and clinic policy allow otherwise.

## 10. Before production or AWS

Complete these steps before real clinics or patient data. Do not consider the app production-ready until every item below is complete:

1. Rotate any provider keys exposed during setup; put replacement values in AWS Secrets Manager.
2. Validate all migrations and clinic isolation on a disposable PostgreSQL database with RLS enabled; enforce least-privilege service roles and database TLS.
3. Decide the production hosting shape (for example, private RDS PostgreSQL, a managed API service, and static frontend hosting/CDN); configure TLS, exact CORS origins, secret rotation, backups, restore tests, monitoring, and alerting.
4. Add production auth protections: rate limiting for login and OTP endpoints, session/token revocation strategy, MFA policy for staff/admins, audit retention, and abuse controls.
5. Run dependency scanning, static security checks, threat modeling, and an external security review. Validate privacy, retention, and applicable healthcare compliance with qualified reviewers.
6. Add browser end-to-end tests for all roles and a performance test for 50 clinics. Measure real page/API performance on a constrained 3G profile and low-end phone; the under-two-second target has not yet been measured.
7. Test backups/restore, queue concurrency, appointment double-booking under concurrent requests, email/SMS delivery failures, and incident recovery.
8. Replace demo/local identity and clinic settings with production onboarding, domain verification, staff invitation policy, and operational support procedures.


