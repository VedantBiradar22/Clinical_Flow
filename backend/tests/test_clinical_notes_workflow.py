from datetime import datetime, timedelta, timezone
from uuid import uuid4
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.endpoints import admin_patients, clinical_notes, doctor_dashboard, patient_dashboard, patient_records
from app.db.base import Base
from app.db.session import set_tenant_scope
from app.models import Appointment, Clinic, ClinicalNote, DoctorProfile, User, UserRole
from app.models.appointment import AppointmentStatus
from app.models.clinical_note import ClinicalNoteStatus
from app.services.clinical_ai import ClinicalAIProviderError


@pytest.fixture
def note_workspace():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    clinic_a = Clinic(id=uuid4(), name="North Clinic", slug="north-clinic", timezone="Asia/Kolkata", is_active=True)
    clinic_b = Clinic(id=uuid4(), name="South Clinic", slug="south-clinic", timezone="Asia/Kolkata", is_active=True)
    db = Session()
    db.add_all([clinic_a, clinic_b])
    db.flush()

    def make_user(clinic, name, email, role):
        return User(
            id=uuid4(), clinic_id=clinic.id, full_name=name, email=email,
            phone_number=f"+9199{uuid4().hex[:10]}", hashed_password="test-hash",
            role=role, is_active=True, email_verified=True, phone_verified=True,
        )

    doctor = make_user(clinic_a, "Dr. Ada Doctor", "ada@north.test", UserRole.DOCTOR)
    receptionist = make_user(clinic_a, "Riya Receptionist", "riya@north.test", UserRole.RECEPTIONIST)
    patient = make_user(clinic_a, "Sam Patient", "sam@north.test", UserRole.PATIENT)
    other_patient = make_user(clinic_b, "Pat Patient", "pat@south.test", UserRole.PATIENT)
    other_doctor = make_user(clinic_b, "Dr. Other", "other@south.test", UserRole.DOCTOR)
    db.add_all([doctor, receptionist, patient, other_patient, other_doctor])
    db.flush()

    profile = DoctorProfile(
        id=uuid4(), clinic_id=clinic_a.id, user_id=doctor.id,
        specialization="General Medicine", experience_years=5,
        consultation_fee=40, is_active=True,
    )
    other_profile = DoctorProfile(
        id=uuid4(), clinic_id=clinic_b.id, user_id=other_doctor.id,
        specialization="Cardiology", experience_years=8,
        consultation_fee=60, is_active=True,
    )
    db.add_all([profile, other_profile])
    db.flush()

    appointment = Appointment(
        id=uuid4(), clinic_id=clinic_a.id, reference_code="CF-NOTE-001",
        patient_id=patient.id, doctor_profile_id=profile.id,
        specialization="General Medicine",
        appointment_at_utc=datetime.now(timezone.utc) + timedelta(hours=2),
        duration_minutes=30, consultation_fee=40,
        status=AppointmentStatus.IN_CONSULTATION,
    )
    other_appointment = Appointment(
        id=uuid4(), clinic_id=clinic_b.id, reference_code="CF-NOTE-002",
        patient_id=other_patient.id, doctor_profile_id=other_profile.id,
        specialization="Cardiology",
        appointment_at_utc=datetime.now(timezone.utc) + timedelta(hours=3),
        duration_minutes=30, consultation_fee=60,
        status=AppointmentStatus.IN_CONSULTATION,
    )
    db.add_all([appointment, other_appointment])
    db.commit()
    set_tenant_scope(db, clinic_a.id, actor_user_id=doctor.id)

    result = {
        "db": db, "engine": engine, "clinic": clinic_a, "doctor": doctor,
        "receptionist": receptionist, "patient": patient,
        "appointment": appointment, "other_appointment": other_appointment,
    }
    try:
        yield result
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def note_payload():
    return clinical_notes.ClinicalNoteSaveRequest(
        chief_complaint="Mild cough for two days.",
        patient_symptoms="Dry cough; no fever or shortness of breath.",
        examination_findings="Lungs clear on examination.",
        assessment="Clinician assessment to confirm.",
        treatment_plan="Plan to be documented by treating clinician.",
        follow_up_recommendations="Return if symptoms worsen.",
    )


def structured_summary():
    return (
        "Chief Complaint:\\nMild cough for two days.\\n\\n"
        "Clinical Findings:\\nDry cough reported; lungs clear.\\n\\n"
        "Assessment:\\nClinician assessment to confirm.\\n\\n"
        "Treatment Plan:\\nPlan documented by clinician.\\n\\n"
        "Follow-up Recommendations:\\nReturn if symptoms worsen."
    ).replace("\\n", "\n")


def test_ai_draft_edit_approval_and_later_note_change(note_workspace):
    db = note_workspace["db"]
    doctor = note_workspace["doctor"]
    appointment_id = note_workspace["appointment"].id

    with patch.object(clinical_notes, "generate_clinical_summary", return_value=structured_summary()):
        draft = clinical_notes.generate_summary(appointment_id, note_payload(), db, doctor)

    assert draft.status == ClinicalNoteStatus.PENDING_REVIEW
    assert draft.ai_summary.startswith("Chief Complaint:")
    assert draft.approved_by_user_id is None
    assert draft.approved_at is None

    edited = clinical_notes.save_edited_summary(
        draft.id,
        clinical_notes.ClinicalNoteSummaryUpdate(summary=structured_summary() + "\\nClinician edit."),
        db,
        doctor,
    )
    assert edited.status == ClinicalNoteStatus.PENDING_REVIEW
    assert edited.approved_by_user_id is None

    approved = clinical_notes.approve_clinical_note(draft.id, db, doctor)
    assert approved.status == ClinicalNoteStatus.APPROVED
    assert approved.approved_by_user_id == doctor.id
    assert approved.approved_at is not None

    patient_view = patient_records.get_my_patient_record(db, note_workspace["patient"])
    assert patient_view.visit_history[0].appointment_id == note_workspace["appointment"].id
    assert patient_view.visit_history[0].clinical_note.ai_summary == approved.ai_summary

    saved = clinical_notes.save_clinical_note(appointment_id, note_payload(), db, doctor)
    assert saved.status == ClinicalNoteStatus.DRAFT
    assert saved.ai_summary is None
    assert saved.approved_by_user_id is None
    assert saved.approved_at is None

    patient_view = patient_records.get_my_patient_record(db, note_workspace["patient"])
    assert patient_view.visit_history[0].clinical_note is None


def test_provider_failure_preserves_clinician_note_as_unapproved_draft(note_workspace):
    db = note_workspace["db"]
    with patch.object(clinical_notes, "generate_clinical_summary", side_effect=ClinicalAIProviderError("provider unavailable")):
        with pytest.raises(HTTPException) as raised:
            clinical_notes.generate_summary(
                note_workspace["appointment"].id,
                note_payload(), db, note_workspace["doctor"],
            )

    assert raised.value.status_code == 502
    note = db.scalar(select(ClinicalNote).where(ClinicalNote.appointment_id == note_workspace["appointment"].id))
    assert note is not None
    assert note.chief_complaint == "Mild cough for two days."
    assert note.status == ClinicalNoteStatus.DRAFT
    assert note.ai_summary is None
    assert note.approved_by_user_id is None


def test_receptionist_cannot_generate_doctor_clinical_note(note_workspace):
    with pytest.raises(HTTPException) as raised:
        clinical_notes.generate_summary(
            note_workspace["appointment"].id,
            note_payload(), note_workspace["db"], note_workspace["receptionist"],
        )
    assert raised.value.status_code == 403


def test_patient_cannot_approve_clinical_note(note_workspace):
    db = note_workspace["db"]
    with patch.object(clinical_notes, "generate_clinical_summary", return_value=structured_summary()):
        draft = clinical_notes.generate_summary(
            note_workspace["appointment"].id,
            note_payload(), db, note_workspace["doctor"],
        )

    with pytest.raises(HTTPException) as raised:
        clinical_notes.approve_clinical_note(draft.id, db, note_workspace["patient"])
    assert raised.value.status_code == 403


def test_doctor_cannot_access_another_clinics_appointment_note(note_workspace):
    with pytest.raises(HTTPException) as raised:
        clinical_notes.generate_summary(
            note_workspace["other_appointment"].id,
            note_payload(), note_workspace["db"], note_workspace["doctor"],
        )
    assert raised.value.status_code == 404


def test_unstarted_appointment_cannot_generate_note(note_workspace):
    appointment = note_workspace["appointment"]
    appointment.status = AppointmentStatus.BOOKED
    note_workspace["db"].commit()
    with pytest.raises(HTTPException) as raised:
        clinical_notes.generate_summary(
            appointment.id, note_payload(), note_workspace["db"], note_workspace["doctor"],
        )
    assert raised.value.status_code == 409
from datetime import time
from zoneinfo import ZoneInfo

from app.api.v1.endpoints import appointments, queue
from app.models.doctor import DoctorAvailability


def test_patient_can_book_only_an_available_future_slot(note_workspace):
    db = note_workspace["db"]
    clinic = note_workspace["clinic"]
    doctor_profile = db.get(DoctorProfile, note_workspace["appointment"].doctor_profile_id)
    patient = note_workspace["patient"]
    local_now = datetime.now(ZoneInfo(clinic.timezone))
    appointment_local = (local_now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    db.add(DoctorAvailability(
        id=uuid4(), clinic_id=clinic.id, doctor_profile_id=doctor_profile.id,
        weekday=appointment_local.weekday(), start_time=time(9, 0), end_time=time(12, 0),
        slot_minutes=30, is_active=True,
    ))
    db.commit()
    set_tenant_scope(db, clinic.id, actor_user_id=patient.id)
    payload = appointments.AppointmentCreate(
        doctor_profile_id=doctor_profile.id,
        appointment_at_utc=appointment_local.astimezone(timezone.utc),
        reason="Routine follow-up",
    )

    result = appointments.book_appointment(payload, db, patient)
    assert result.status == AppointmentStatus.CONFIRMED
    assert result.doctor_profile_id == doctor_profile.id

    dashboard = patient_dashboard.get_patient_dashboard(db, patient)
    my_appointments = appointments.list_my_appointments(db, patient)
    patient_history = patient_records.get_my_patient_record(db, patient)
    assert dashboard.stats.upcoming_appointments == 2
    assert dashboard.next_appointment.id == note_workspace["appointment"].id
    assert any(item.id == result.id for item in dashboard.recent_appointments)
    assert any(item.id == result.id for item in my_appointments)
    assert any(item.appointment_id == result.id for item in patient_history.visit_history)

    with pytest.raises(HTTPException) as duplicate:
        appointments.book_appointment(payload, db, patient)
    assert duplicate.value.status_code == 409

    invalid_slot = appointments.AppointmentCreate(
        doctor_profile_id=doctor_profile.id,
        appointment_at_utc=appointment_local.replace(minute=15).astimezone(timezone.utc),
    )
    with pytest.raises(HTTPException) as invalid:
        appointments.book_appointment(invalid_slot, db, patient)
    assert invalid.value.status_code == 422


def test_only_patient_accounts_can_book(note_workspace):
    appointment = note_workspace["appointment"]
    doctor_profile = note_workspace["db"].get(DoctorProfile, appointment.doctor_profile_id)
    payload = appointments.AppointmentCreate(
        doctor_profile_id=doctor_profile.id,
        appointment_at_utc=datetime.now(timezone.utc) + timedelta(days=2),
    )
    with pytest.raises(HTTPException) as raised:
        appointments.book_appointment(payload, note_workspace["db"], note_workspace["receptionist"])
    assert raised.value.status_code == 403


def test_receptionist_and_assigned_doctor_complete_queue_lifecycle(note_workspace):
    db = note_workspace["db"]
    appointment = note_workspace["appointment"]
    receptionist = note_workspace["receptionist"]
    doctor = note_workspace["doctor"]
    appointment.status = AppointmentStatus.BOOKED
    db.commit()

    checked_in = queue.update_queue_status(
        appointment.id,
        queue.QueueStatusUpdate(status=AppointmentStatus.CHECKED_IN),
        db,
        receptionist,
    )
    assert checked_in.status == AppointmentStatus.CHECKED_IN
    waiting = queue.update_queue_status(
        appointment.id,
        queue.QueueStatusUpdate(status=AppointmentStatus.WAITING),
        db,
        receptionist,
    )
    assert waiting.status == AppointmentStatus.WAITING
    started = queue.update_queue_status(
        appointment.id,
        queue.QueueStatusUpdate(status=AppointmentStatus.IN_CONSULTATION),
        db,
        doctor,
    )
    assert started.status == AppointmentStatus.IN_CONSULTATION
    completed = queue.update_queue_status(
        appointment.id,
        queue.QueueStatusUpdate(status=AppointmentStatus.COMPLETED),
        db,
        doctor,
    )
    assert completed.status == AppointmentStatus.COMPLETED


def test_invalid_queue_transition_is_rejected_without_changing_status(note_workspace):
    appointment = note_workspace["appointment"]
    appointment.status = AppointmentStatus.BOOKED
    note_workspace["db"].commit()
    with pytest.raises(HTTPException) as raised:
        queue.update_queue_status(
            appointment.id,
            queue.QueueStatusUpdate(status=AppointmentStatus.COMPLETED),
            note_workspace["db"], note_workspace["receptionist"],
        )
    assert raised.value.status_code == 409
    assert note_workspace["db"].get(Appointment, appointment.id).status == AppointmentStatus.BOOKED


def test_patient_cannot_access_staff_queue(note_workspace):
    with pytest.raises(HTTPException) as raised:
        queue.list_queue(
            None, None, None, None,
            note_workspace["db"], note_workspace["patient"],
        )
    assert raised.value.status_code == 403


def test_patient_directory_is_clinic_scoped_and_staff_only(note_workspace):
    db = note_workspace["db"]
    clinic = note_workspace["clinic"]
    admin = User(
        id=uuid4(), clinic_id=clinic.id, full_name="Alex Clinic Admin",
        email=f"admin-{uuid4().hex[:8]}@north.test", phone_number=f"+9198{uuid4().hex[:10]}",
        hashed_password="test-hash", role=UserRole.ADMIN,
        is_active=True, email_verified=True, phone_verified=True,
    )
    db.add(admin)
    db.commit()
    set_tenant_scope(db, clinic.id, actor_user_id=admin.id)

    page = admin_patients.list_clinic_patients(
        search=None, is_active=None, limit=50, offset=0, db=db, current_user=admin,
    )
    assert page.total == 1
    assert [item.id for item in page.items] == [note_workspace["patient"].id]
    assert not page.has_more

    with pytest.raises(HTTPException) as raised:
        admin_patients.list_clinic_patients(
            search=None, is_active=None, limit=50, offset=0,
            db=db, current_user=note_workspace["doctor"],
        )
    assert raised.value.status_code == 403


def test_doctor_patient_directory_is_limited_to_assigned_care(note_workspace):
    db = note_workspace["db"]
    clinic = note_workspace["clinic"]
    doctor = note_workspace["doctor"]
    other_patient = User(
        id=uuid4(), clinic_id=clinic.id, full_name="Taylor Unassigned",
        email=f"taylor-{uuid4().hex[:8]}@north.test",
        phone_number=f"+9197{uuid4().hex[:10]}", hashed_password="test-hash",
        role=UserRole.PATIENT, is_active=True,
        email_verified=True, phone_verified=True,
    )
    other_doctor = User(
        id=uuid4(), clinic_id=clinic.id, full_name="Dr. Other North",
        email=f"doctor-{uuid4().hex[:8]}@north.test",
        phone_number=f"+9196{uuid4().hex[:10]}", hashed_password="test-hash",
        role=UserRole.DOCTOR, is_active=True,
        email_verified=True, phone_verified=True,
    )
    db.add_all([other_patient, other_doctor])
    db.flush()
    other_profile = DoctorProfile(
        id=uuid4(), clinic_id=clinic.id, user_id=other_doctor.id,
        specialization="Cardiology", experience_years=7,
        consultation_fee=60, is_active=True,
    )
    db.add(other_profile)
    db.flush()
    db.add(Appointment(
        id=uuid4(), clinic_id=clinic.id, reference_code=f"CF-{uuid4().hex[:10]}",
        patient_id=other_patient.id, doctor_profile_id=other_profile.id,
        specialization="Cardiology",
        appointment_at_utc=datetime.now(timezone.utc) - timedelta(days=3),
        duration_minutes=30, consultation_fee=60,
        status=AppointmentStatus.COMPLETED,
    ))
    db.commit()

    page = doctor_dashboard.list_doctor_patients(
        search=None, limit=100, offset=0, db=db, current_user=doctor,
    )
    assert page.total == 1
    assert [item.patient_id for item in page.items] == [note_workspace["patient"].id]
    assert page.items[0].visit_count == 1

    searched = doctor_dashboard.list_doctor_patients(
        search="Sam Patient", limit=100, offset=0, db=db, current_user=doctor,
    )
    assert searched.total == 1

    with pytest.raises(HTTPException) as raised:
        doctor_dashboard.list_doctor_patients(
            search=None, limit=100, offset=0,
            db=db, current_user=note_workspace["patient"],
        )
    assert raised.value.status_code == 403
