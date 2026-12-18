from datetime import datetime, time, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import AuditEvent, Clinic, DoctorProfile, User, UserRole
from app.models.doctor import DoctorAvailability


def test_admin_can_configure_invited_doctor_availability_with_tenant_isolation():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as db:
        clinic = Clinic(id=uuid4(), name="Schedule clinic", slug="schedule-clinic", timezone="UTC", is_active=True)
        other = Clinic(id=uuid4(), name="Other clinic", slug="other-schedule", timezone="UTC", is_active=True)
        db.add_all([clinic, other])
        db.flush()

        def user(tenant, role, suffix, phone):
            return User(id=uuid4(), clinic_id=tenant.id, full_name=f"Test {suffix}",
                        email=f"{suffix}@example.test", phone_number=phone,
                        role=role, hashed_password="unused", is_active=True,
                        email_verified=True, phone_verified=True)

        admin = user(clinic, UserRole.ADMIN, "admin", "+12025550121")
        doctor = user(clinic, UserRole.DOCTOR, "doctor", "+12025550122")
        patient = user(clinic, UserRole.PATIENT, "patient", "+12025550123")
        other_admin = user(other, UserRole.ADMIN, "other", "+12025550124")
        db.add_all([admin, doctor, patient, other_admin])
        db.flush()
        profile = DoctorProfile(id=uuid4(), clinic_id=clinic.id, user_id=doctor.id,
                                specialization="General Medicine", experience_years=0,
                                consultation_fee=0, is_active=True)
        db.add(profile)
        db.commit()
        profile_id = profile.id

        def headers(member):
            return {"Authorization": f"Bearer {create_access_token(str(member.id), str(member.clinic_id))}"}

        admin_headers, patient_headers, other_headers = headers(admin), headers(patient), headers(other_admin)

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    try:
        with patch("app.core.request_limits.engine", engine), TestClient(app) as client:
            day = (datetime.now(timezone.utc) + timedelta(days=7)).date()
            path = f"/api/v1/admin/doctors/{profile_id}/availability"
            period = {"weekday": day.weekday(), "start_time": "09:00:00", "end_time": "11:00:00", "slot_minutes": 30}
            payload = {"availability": [period]}
            assert client.put(path, json=payload).status_code == 401
            assert client.put(path, headers=patient_headers, json=payload).status_code == 403
            assert client.put(path, headers=other_headers, json=payload).status_code == 404
            response = client.put(path, headers=admin_headers, json=payload)
            assert response.status_code == 200, response.text
            assert len(response.json()["availability"]) == 1
            invalid = {"availability": [period, {**period, "start_time": "10:00:00", "end_time": "12:00:00"}]}
            assert client.put(path, headers=admin_headers, json=invalid).status_code == 422
            assert client.put(path, headers=admin_headers, json={"availability": []}).status_code == 422
            slots = client.get(f"/api/v1/doctors/{profile_id}/slots", params={"date": str(day)}, headers=patient_headers)
            assert slots.status_code == 200, slots.text
            assert len(slots.json()) == 4
            at_nine = datetime.combine(day, time(9), tzinfo=timezone.utc)
            booking = client.post("/api/v1/appointments", headers=patient_headers, json={
                "doctor_profile_id": str(profile_id), "appointment_at_utc": at_nine.isoformat(),
            })
            assert booking.status_code == 201, booking.text
            shifted = {"availability": [{**period, "start_time": "09:15:00", "end_time": "11:15:00"}]}
            assert client.put(path, headers=admin_headers, json=shifted).status_code == 200
            slots = client.get(f"/api/v1/doctors/{profile_id}/slots", params={"date": str(day)}, headers=patient_headers)
            assert len(slots.json()) == 3
            overlap = client.post("/api/v1/appointments", headers=patient_headers, json={
                "doctor_profile_id": str(profile_id), "appointment_at_utc": (at_nine + timedelta(minutes=15)).isoformat(),
            })
            assert overlap.status_code == 409
            with sessions() as db:
                assert len(db.scalars(select(DoctorAvailability)).all()) == 1
                assert len(db.scalars(select(AuditEvent).where(AuditEvent.action == "doctor.availability.updated")).all()) == 2
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
