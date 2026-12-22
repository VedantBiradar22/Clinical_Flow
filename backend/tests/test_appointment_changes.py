from datetime import datetime, time, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.endpoints import appointments, doctor_dashboard, patient_dashboard, queue
from app.api.v1.endpoints.auth import get_current_user
from app.db.base import Base
from app.db.session import get_db, set_tenant_scope
from app.models import Appointment, AuditEvent, Clinic, DoctorAvailability, DoctorProfile, User, UserRole
from app.models.appointment import AppointmentStatus


@pytest.fixture
def workspace():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    at = datetime.combine(day, time(10), tzinfo=timezone.utc)
    with sessions() as db:
        clinic = Clinic(id=uuid4(), name="Test Clinic", slug="test-clinic", timezone="UTC", is_active=True)
        other = Clinic(id=uuid4(), name="Other Clinic", slug="other-clinic", timezone="UTC", is_active=True)
        db.add_all([clinic, other])
        db.flush()

        def user(clinic_id, role, name):
            value = User(id=uuid4(), clinic_id=clinic_id, full_name=name, email=f"{name}@example.test",
                         phone_number=f"+1{uuid4().int % 10**10:010d}", hashed_password="unused",
                         role=role, is_active=True, email_verified=True, phone_verified=True)
            db.add(value)
            return value

        doctor = user(clinic.id, UserRole.DOCTOR, "doctor")
        receptionist = user(clinic.id, UserRole.RECEPTIONIST, "receptionist")
        patient = user(clinic.id, UserRole.PATIENT, "patient")
        peer = user(clinic.id, UserRole.PATIENT, "peer")
        outsider = user(other.id, UserRole.PATIENT, "outsider")
        db.flush()
        profile = DoctorProfile(id=uuid4(), clinic_id=clinic.id, user_id=doctor.id,
                                specialization="General Medicine", experience_years=2,
                                consultation_fee=100, is_active=True)
        db.add(profile)
        db.flush()
        db.add(DoctorAvailability(clinic_id=clinic.id, doctor_profile_id=profile.id,
                                  weekday=day.weekday(), start_time=time(9), end_time=time(13),
                                  slot_minutes=30, is_active=True))
        def visit(patient_id, start, reference):
            return Appointment(id=uuid4(), clinic_id=clinic.id, patient_id=patient_id,
                               doctor_profile_id=profile.id, reference_code=reference,
                               specialization="General Medicine", appointment_at_utc=start,
                               duration_minutes=30, consultation_fee=100, status=AppointmentStatus.CONFIRMED)
        first = visit(patient.id, at, "CF-FIRST")
        second = visit(peer.id, at + timedelta(hours=1), "CF-SECOND")
        db.add_all([first, second])
        db.commit()

    current = {"user": patient}
    def get_test_db():
        with sessions() as db:
            set_tenant_scope(db, current["user"].clinic_id, actor_user_id=current["user"].id)
            yield db

    app = FastAPI()
    app.include_router(appointments.router, prefix="/api/v1")
    app.include_router(queue.router, prefix="/api/v1")
    app.include_router(doctor_dashboard.router, prefix="/api/v1")
    app.include_router(patient_dashboard.router, prefix="/api/v1")
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    with TestClient(app) as client:
        yield dict(client=client, current=current, patient=patient, peer=peer, outsider=outsider,
                   doctor=doctor, receptionist=receptionist, first=first.id, second=second.id,
                   profile=profile.id, at=at, sessions=sessions)
    engine.dispose()


def test_cancel_releases_slot_and_is_idempotent(workspace):
    w = workspace
    client = w["client"]
    path = f"/api/v1/appointments/{w['first']}/cancel"
    assert client.post(path).json()["status"] == "cancelled"
    assert client.post(path).status_code == 200
    slots = client.get(f"/api/v1/doctors/{w['profile']}/slots", params={"date": str(w["at"].date())}).json()
    assert w["at"] in {datetime.fromisoformat(slot["starts_at_utc"]) for slot in slots}
    response = client.post("/api/v1/appointments", json={"doctor_profile_id": str(w["profile"]),
                           "appointment_at_utc": w["at"].isoformat()})
    assert response.status_code == 201
    with w["sessions"]() as db:
        actions = db.scalars(select(AuditEvent.action).where(AuditEvent.resource_id == str(w["first"]))).all()
        assert actions.count("appointment.cancelled") == 1


def test_reschedule_validates_slot_and_preserves_reference(workspace):
    w = workspace
    client = w["client"]
    path = f"/api/v1/appointments/{w['first']}/reschedule"
    assert client.patch(path, json={"appointment_at_utc": "2030-01-01T10:00:00"}).status_code == 422
    assert client.patch(path, json={"appointment_at_utc": (w["at"] + timedelta(hours=1)).isoformat()}).status_code == 409
    assert client.patch(path, json={"appointment_at_utc": (w["at"] + timedelta(minutes=7)).isoformat()}).status_code == 422
    assert client.patch(path, json={"appointment_at_utc": w["at"].isoformat(), "clinic_id": "x"}).status_code == 422
    new_time = w["at"] + timedelta(minutes=30)
    response = client.patch(path, json={"appointment_at_utc": new_time.isoformat()})
    assert response.status_code == 200
    assert response.json()["reference_code"] == "CF-FIRST"
    assert response.json()["clinic_timezone"] == "UTC"
    assert datetime.fromisoformat(response.json()["appointment_at_utc"]) == new_time
    slots = client.get(f"/api/v1/doctors/{w['profile']}/slots", params={"date": str(w["at"].date())}).json()
    assert w["at"] in {datetime.fromisoformat(slot["starts_at_utc"]) for slot in slots}
    with w["sessions"]() as db:
        assert db.scalar(select(AuditEvent.id).where(AuditEvent.action == "appointment.rescheduled",
                         AuditEvent.resource_id == str(w["first"]))) is not None


def test_changes_require_owner_and_changeable_status(workspace):
    w = workspace
    client = w["client"]
    cancel = f"/api/v1/appointments/{w['first']}/cancel"
    reschedule = f"/api/v1/appointments/{w['first']}/reschedule"
    for user, status in ((w["peer"], 404), (w["outsider"], 404), (w["doctor"], 403)):
        w["current"]["user"] = user
        assert client.post(cancel).status_code == status
        assert client.patch(reschedule, json={"appointment_at_utc": w["at"].isoformat()}).status_code == status
    w["current"]["user"] = w["patient"]
    with w["sessions"]() as db:
        db.get(Appointment, w["first"]).status = AppointmentStatus.CHECKED_IN
        db.commit()
    assert client.post(cancel).status_code == 409
    assert client.patch(reschedule, json={"appointment_at_utc": w["at"].isoformat()}).status_code == 409


def test_changes_propagate_to_patient_reception_and_doctor(workspace, monkeypatch):
    w = workspace
    client = w["client"]

    class ClinicClock(datetime):
        @classmethod
        def now(cls, tz=None):
            instant = w["at"] - timedelta(hours=2)
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(doctor_dashboard, "datetime", ClinicClock)
    new_time = w["at"] + timedelta(minutes=30)
    path = f"/api/v1/appointments/{w['first']}"
    assert client.patch(path + "/reschedule", json={"appointment_at_utc": new_time.isoformat()}).status_code == 200
    patient_rows = client.get("/api/v1/appointments/me").json()
    assert datetime.fromisoformat(next(row for row in patient_rows if row["id"] == str(w["first"]))["appointment_at_utc"]) == new_time

    day = str(new_time.date())
    w["current"]["user"] = w["receptionist"]
    reception_rows = client.get("/api/v1/queue", params={"date": day}).json()
    assert datetime.fromisoformat(next(row for row in reception_rows if row["appointment_id"] == str(w["first"]))["appointment_at_utc"]) == new_time
    w["current"]["user"] = w["doctor"]
    doctor_rows = client.get("/api/v1/doctor/dashboard").json()["queue"]
    assert datetime.fromisoformat(next(row for row in doctor_rows if row["appointment_id"] == str(w["first"]))["appointment_at_utc"]) == new_time

    w["current"]["user"] = w["patient"]
    assert client.post(path + "/cancel").status_code == 200
    w["current"]["user"] = w["receptionist"]
    reception_rows = client.get("/api/v1/queue", params={"date": day}).json()
    assert next(row for row in reception_rows if row["appointment_id"] == str(w["first"]))["status"] == "cancelled"
    w["current"]["user"] = w["doctor"]
    doctor_rows = client.get("/api/v1/doctor/dashboard").json()["queue"]
    assert all(row["appointment_id"] != str(w["first"]) for row in doctor_rows)
