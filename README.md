# ClinicFlow

ClinicFlow is a multi-tenant healthcare SaaS prototype for appointment booking, clinic queues, staff workflows, and clinician-reviewed AI clinical-note drafts.

## Repository layout

- frontend/ — React + Vite application.
- backend/ — FastAPI API, SQLAlchemy models, Alembic migrations, demo seeder, and tests.
- docs/ — project overview and transfer guide.
- .github/workflows/tests.yml — frontend build and backend test checks on pushes and pull requests.

The earlier standalone project folders remain untouched as source backups. Use this repository as the working copy from now on so future changes can be committed and pushed together.

## Run locally on this PC

Git intentionally excludes local .venv, node_modules, .env files, and database files. To conserve disk, the existing frontend node_modules folder was moved into this checkout and remains ignored by Git. The old frontend folder keeps the source backup; use this repository for future work.

### Backend

~~~
Set-Location 'D:\CLINICAL\clinicflow\backend'
$python = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

The local demo database has been migrated and seeded. To recreate it from a fresh checkout, read backend/docs/DEMO_DATA.md. The first local environment file can be created by running backend/scripts/init_local_env.ps1. Provider keys remain in backend/.env, which Git ignores.

### Frontend

~~~
Set-Location 'D:\CLINICAL\clinicflow\frontend'
npm run dev -- --host 127.0.0.1
~~~

Frontend: http://127.0.0.1:5173. API docs: http://127.0.0.1:8000/docs.

### Install from scratch on another machine

Backend: use Python 3.12, create backend/.venv, install backend/requirements-dev.txt, create a local .env with backend/scripts/init_local_env.ps1, run Alembic migrations, then seed only a local demo database.

Frontend: run npm ci in frontend, then npm run dev. Never commit provider credentials or demo databases.

## Checks

From backend: python -m pytest -q
From frontend: npm ci followed by npm run build

## Current status and limitations

The project is a local development prototype. AWS deployment is not configured or performed. Review docs/PROJECT_HANDOFF.md before deployment. AI is disabled by default in .env.example; AI output remains a draft until the assigned doctor reviews and approves it.
