# ClinicFlow demo database

This creates fictional local data for demonstrating and checking the multi-clinic application. It does not send OTPs or email, and it does not touch any AWS database.

The default dataset contains 12 clinics. Each clinic has 15 patients, 6 doctors, 2 receptionists, 1 clinic administrator, 24 appointments, doctor availability, draft clinical notes, and clinic-scoped audit events.

## Create the demo database

Run in PowerShell:

~~~
Set-Location 'D:\CLINICAL\clinicflow\backend'
if (-not (Test-Path .env)) { .\scripts\init_local_env.ps1 }
$python = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
& $python .\scripts\seed_demo_data.py
if ($LASTEXITCODE -ne 0) { throw 'Demo data seeding failed.' }
~~~

For a clean machine, create a Python virtual environment inside backend and install requirements-dev.txt first. On this PC, the existing D:\CLINICAL\clinicflow-backend\.venv can be reused to save disk space.

The seeder is guarded: it accepts only the local clinicflow_demo.db file, refuses APP_ENV=production, refuses arbitrary existing data, and never deletes records. The database file is ignored by Git.

## Start the API

~~~
Set-Location 'D:\CLINICAL\clinicflow\backend'
$python = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

Development API docs: http://127.0.0.1:8000/docs

## Demo sign-in

All demo accounts use the same local-only password: ClinicFlowDemo!2026.

- Platform owner: platform.admin@clinicflow.test
- Clinic 01 administrator: admin.demo01.01@clinicflow.test
- Clinic 01 doctor: doctor.demo01.01@clinicflow.test
- Clinic 01 receptionist: reception.demo01.01@clinicflow.test
- Clinic 01 patient: patient.demo01.01@clinicflow.test

Other clinic users use demo02, demo03, and later clinic numbers. Every person and note is fictional. Do not deploy this database or password to AWS.

## Verification

Run backend tests from backend using the Python environment described above. The suite covers tenant isolation at 50 clinics, demo data, registration/login/reset OTP flows (provider calls mocked), clinic/staff onboarding, role permissions, appointment booking, queue lifecycle, clinical note review, and AI provider responses.
