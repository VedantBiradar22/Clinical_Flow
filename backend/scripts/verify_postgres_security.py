"""Exercise RLS using a disposable, empty local PostgreSQL database.

Set CLINICFLOW_PG_TEST_ADMIN_URL to a PostgreSQL URL for the database
clinicflow_security_test on localhost. The server must have no clinicflow_app role.
Never point this script at a shared or production server.
"""
import os
import secrets
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url


def main():
    raw_url = os.environ.get("CLINICFLOW_PG_TEST_ADMIN_URL", "")
    parsed = urlsplit(raw_url)
    if (parsed.scheme != "postgresql" or parsed.hostname not in ("127.0.0.1", "localhost")
            or parsed.path != "/clinicflow_security_test" or parsed.query or parsed.fragment
            or not parsed.username):
        raise SystemExit("Provide a local PostgreSQL URL for clinicflow_security_test only.")
    backend = Path(__file__).resolve().parents[1]
    with psycopg.connect(raw_url, autocommit=True) as conn:
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'clinicflow_app'").fetchone():
            raise SystemExit("Use a fresh disposable server without the clinicflow_app role.")
        if conn.execute("SELECT 1 FROM pg_tables WHERE schemaname = 'public' LIMIT 1").fetchone():
            raise SystemExit("Use an empty disposable database.")

    password = secrets.token_urlsafe(32)
    admin_url = make_url(raw_url).set(drivername="postgresql+psycopg")
    runtime_url = admin_url.set(username="clinicflow_app", password=password)
    os.environ.update(APP_ENV="test", DATABASE_URL=runtime_url.render_as_string(hide_password=False),
                      MIGRATION_DATABASE_URL=admin_url.render_as_string(hide_password=False),
                      PYTHONPATH=str(backend / "src"),
                      JWT_SECRET=secrets.token_urlsafe(48), OTP_PEPPER=secrets.token_urlsafe(48),
                      CLINICAL_AI_ENABLED="false", TURNSTILE_ENABLED="false")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, check=True)
    with psycopg.connect(raw_url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE ROLE clinicflow_app LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB "
                             "NOCREATEROLE NOREPLICATION NOBYPASSRLS").format(sql.Literal(password)))
        conn.execute((backend / "scripts" / "runtime_role_grants.sql").read_text(encoding="utf-8"))

    sys.path.insert(0, str(backend / "src"))
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from fastapi.testclient import TestClient
    from app.core.config import settings
    from app.core.security import hash_password
    from app.db.session import set_tenant_scope
    from app.main import app
    from app.models import Appointment, Clinic, DoctorProfile, User, UserRole
    from app.models.appointment import AppointmentStatus

    admin = create_engine(admin_url, hide_parameters=True)
    with sessionmaker(bind=admin, expire_on_commit=False)() as db:
        clinics = [Clinic(id=uuid4(), name=f"Test clinic {n}", slug=f"test-clinic-{n}",
                          timezone="UTC", is_active=True) for n in (1, 2)]
        db.add_all(clinics)
        db.commit()
        password_hash = hash_password("FictionalPassword!123")
        for n, clinic in enumerate(clinics, 1):
            set_tenant_scope(db, clinic.id)
            doctor = User(id=uuid4(), clinic_id=clinic.id, full_name="Fictional Doctor",
                          email=f"doctor{n}@example.test", phone_number=f"+91987654321{n}",
                          role=UserRole.DOCTOR, hashed_password=password_hash, is_active=True,
                          email_verified=True, phone_verified=True)
            patient = User(id=uuid4(), clinic_id=clinic.id, full_name="Fictional Patient",
                           email=f"patient{n}@example.test", phone_number=f"+91987654323{n}",
                           role=UserRole.PATIENT, hashed_password=password_hash, is_active=True,
                           email_verified=True, phone_verified=True)
            db.add_all([doctor, patient])
            db.flush()
            profile = DoctorProfile(id=uuid4(), clinic_id=clinic.id, user_id=doctor.id,
                                    specialization="General Medicine", experience_years=1,
                                    consultation_fee=10, is_active=True)
            db.add(profile)
            db.flush()
            appointment = Appointment(id=uuid4(), clinic_id=clinic.id, patient_id=patient.id,
                                      doctor_profile_id=profile.id, reference_code=f"CF-TEST-{n}",
                                      specialization="General Medicine", duration_minutes=30,
                                      consultation_fee=10, status=AppointmentStatus.IN_CONSULTATION,
                                      appointment_at_utc=datetime.now(timezone.utc) + timedelta(hours=1))
            db.add(appointment)
            db.commit()
            if n == 1:
                first_id = appointment.id
                first_profile = profile.id
        first_clinic = clinics[0].id
    admin.dispose()

    with psycopg.connect(runtime_url.set(drivername="postgresql").render_as_string(hide_password=False)) as conn:
        role = conn.execute("SELECT rolsuper, rolbypassrls, rolcreaterole FROM pg_roles "
                            "WHERE rolname = current_user").fetchone()
        assert role == (False, False, False)
        assert conn.execute("SELECT count(*) FROM appointments").fetchone()[0] == 0
        conn.execute("SELECT set_config('app.clinic_id', %s, true)", (str(first_clinic),))
        assert conn.execute("SELECT count(*) FROM appointments").fetchone()[0] == 1
        conn.commit()
        assert conn.execute("SELECT count(*) FROM appointments").fetchone()[0] == 0
        conn.rollback()
        for statement in ("CREATE TABLE unauthorized_test (id integer)",
                          "UPDATE audit_events SET action = action WHERE false",
                          "DELETE FROM audit_events WHERE false",
                          "UPDATE platform_audit_events SET action = action WHERE false",
                          "DELETE FROM platform_audit_events WHERE false",
                          "UPDATE platform_admins SET is_active = false WHERE false",
                          "DELETE FROM platform_admins WHERE false",
                          "INSERT INTO platform_admins (id) SELECT NULL WHERE false"):
            try:
                conn.execute(statement)
            except psycopg.errors.InsufficientPrivilege:
                conn.rollback()
            else:
                raise AssertionError("Runtime role has excessive privileges")

    with (patch.object(settings, "clinical_ai_enabled", True),
          patch("app.api.v1.endpoints.clinical_notes.generate_clinical_summary", return_value="Fictional draft"),
          TestClient(app) as client):
        def login(email):
            response = client.post("/api/v1/auth/login", json={"identifier": email, "password": "FictionalPassword!123"})
            assert response.status_code == 200
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        doctor = login("doctor1@example.test")
        other = login("doctor2@example.test")
        patient = login("patient1@example.test")
        path = f"/api/v1/appointments/{first_id}/clinical-note"
        assert client.get(path, headers=other).status_code == 404
        assert client.get(path, headers=patient).status_code == 403
        assert client.post(path + "/generate-summary", headers=doctor,
                           json={"chief_complaint": "Fictional test complaint"}).status_code == 200
        from verify_concurrency import (run_appointment_change_concurrency, run_booking_concurrency,
                                        run_delivery_concurrency, run_otp_concurrency)
        run_booking_concurrency(client, first_clinic, first_profile, patient)
        run_appointment_change_concurrency(client, first_profile, patient)
        run_delivery_concurrency(client)
        assert client.patch("/api/v1/auth/me/password", headers=patient, json={
            "current_password": "FictionalPassword!123", "new_password": "NewFictionalPassword!456",
        }).status_code == 204
        assert client.get("/api/v1/auth/me", headers=patient).status_code == 401
        run_otp_concurrency(client, first_clinic)
    print("PostgreSQL role, RLS, authorization, concurrent booking and OTP checks passed. AI provider mocked.")


if __name__ == "__main__":
    main()
