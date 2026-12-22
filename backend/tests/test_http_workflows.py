from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Appointment, Clinic, DoctorProfile, User, UserRole
from app.models.appointment import AppointmentStatus


def test_http_login_tenant_access_and_ai_quota():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    password_hash = hash_password("FictionalPassword!123")
    with sessions() as db:
        first = Clinic(id=uuid4(), name="First test clinic", slug="first-test", timezone="UTC", is_active=True)
        second = Clinic(id=uuid4(), name="Second test clinic", slug="second-test", timezone="UTC", is_active=True)
        db.add_all([first, second])
        db.flush()
        def user(clinic, email, phone, role):
            return User(id=uuid4(), clinic_id=clinic.id, full_name="Fictional Test",
                        email=email, phone_number=phone, role=role, hashed_password=password_hash,
                        is_active=True, email_verified=True, phone_verified=True)
        doctor = user(first, "doctor1@example.test", "+919876543210", UserRole.DOCTOR)
        patient = user(first, "patient@example.test", "+919876543211", UserRole.PATIENT)
        other = user(second, "doctor2@example.test", "+919876543212", UserRole.DOCTOR)
        db.add_all([doctor, patient, other])
        db.flush()
        profile = DoctorProfile(id=uuid4(), clinic_id=first.id, user_id=doctor.id,
                                specialization="General Medicine", experience_years=1,
                                consultation_fee=10, is_active=True)
        db.add(profile)
        db.flush()
        appointment = Appointment(id=uuid4(), clinic_id=first.id, patient_id=patient.id,
                                  doctor_profile_id=profile.id, reference_code="CF-HTTP-TEST",
                                  specialization="General Medicine", duration_minutes=30,
                                  consultation_fee=10, status=AppointmentStatus.IN_CONSULTATION,
                                  appointment_at_utc=datetime.now(timezone.utc) + timedelta(hours=1))
        db.add(appointment)
        db.commit()
        appointment_id = appointment.id

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    try:
        with (
            patch("app.core.request_limits.engine", engine),
            patch.object(settings, "clinical_ai_enabled", True),
            patch.object(settings, "clinical_ai_daily_clinic_limit", 1),
            patch.object(settings, "clinical_ai_daily_global_limit", 2),
            patch("app.api.v1.endpoints.clinical_notes.generate_clinical_summary", return_value="Fictional draft") as generate,
            TestClient(app) as client,
        ):
            def login(email):
                response = client.post("/api/v1/auth/login", json={
                    "identifier": email, "password": "FictionalPassword!123",
                })
                assert response.status_code == 200, response.text
                return {"Authorization": f"Bearer {response.json()['access_token']}"}

            doctor_headers = login("doctor1@example.test")
            other_headers = login("doctor2@example.test")
            patient_headers = login("patient@example.test")
            path = f"/api/v1/appointments/{appointment_id}/clinical-note"
            assert client.get(path, headers=other_headers).status_code == 404
            assert client.get(path, headers=patient_headers).status_code == 403
            response = client.post(path + "/generate-summary", headers=doctor_headers,
                                   json={"chief_complaint": "Fictional test complaint"})
            assert response.status_code == 200, response.text
            response = client.post(path + "/generate-summary", headers=doctor_headers,
                                   json={"chief_complaint": "Fictional test complaint"})
            assert response.status_code == 429
            assert "retry-after" in response.headers
            generate.assert_called_once()
            changed = client.patch("/api/v1/auth/me/password", headers=patient_headers, json={
                "current_password": "FictionalPassword!123", "new_password": "NewFictionalPassword!456",
            })
            assert changed.status_code == 204
            assert client.get("/api/v1/auth/me", headers=patient_headers).status_code == 401
            assert client.post("/api/v1/auth/login", json={
                "identifier": "patient@example.test", "password": "NewFictionalPassword!456",
            }).status_code == 200
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
