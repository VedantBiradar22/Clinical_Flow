from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/patients", tags=["Patient Records"])

ACTIVE_APPOINTMENT_STATUSES = [
    AppointmentStatus.BOOKED,
    AppointmentStatus.CONFIRMED,
    AppointmentStatus.CHECKED_IN,
    AppointmentStatus.WAITING,
    AppointmentStatus.IN_CONSULTATION,
]


class PatientSummary(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone_number: str


class ClinicalNoteSnapshot(BaseModel):
    status: ClinicalNoteStatus
    chief_complaint: str | None
    patient_symptoms: str | None
    examination_findings: str | None
    assessment: str | None
    treatment_plan: str | None
    follow_up_recommendations: str | None
    ai_summary: str | None


class VisitHistoryItem(BaseModel):
    appointment_id: UUID
    reference_code: str
    doctor_name: str
    specialization: str
    appointment_at_utc: datetime
    status: AppointmentStatus
    reason: str | None
    clinical_note: ClinicalNoteSnapshot | None


class PatientRecordResponse(BaseModel):
    patient: PatientSummary
    current_appointment: VisitHistoryItem | None
    visit_history: list[VisitHistoryItem]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _visit_item(
    appointment: Appointment,
    doctor: User,
    note: ClinicalNote | None,
    *,
    show_unapproved_notes: bool,
) -> VisitHistoryItem:
    visible_note = note

    if (
        note is not None
        and not show_unapproved_notes
        and note.status != ClinicalNoteStatus.APPROVED
    ):
        visible_note = None

    note_snapshot = None
    if visible_note is not None:
        note_snapshot = ClinicalNoteSnapshot(
            status=visible_note.status,
            chief_complaint=visible_note.chief_complaint,
            patient_symptoms=visible_note.patient_symptoms,
            examination_findings=visible_note.examination_findings,
            assessment=visible_note.assessment,
            treatment_plan=visible_note.treatment_plan,
            follow_up_recommendations=visible_note.follow_up_recommendations,
            ai_summary=visible_note.ai_summary,
        )

    return VisitHistoryItem(
        appointment_id=appointment.id,
        reference_code=appointment.reference_code,
        doctor_name=doctor.full_name,
        specialization=appointment.specialization,
        appointment_at_utc=_as_utc(appointment.appointment_at_utc),
        status=appointment.status,
        reason=appointment.reason,
        clinical_note=note_snapshot,
    )


def _current_visit(visits: list[VisitHistoryItem], now: datetime) -> VisitHistoryItem | None:
    # An active consultation/queue entry takes precedence over future bookings.
    for status in (AppointmentStatus.IN_CONSULTATION, AppointmentStatus.WAITING, AppointmentStatus.CHECKED_IN):
        queued = [visit for visit in visits if visit.status == status]
        if queued:
            return min(queued, key=lambda visit: visit.appointment_at_utc)
    upcoming = [visit for visit in visits if visit.status in (AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED)
                and _as_utc(visit.appointment_at_utc) >= now]
    return min(upcoming, key=lambda visit: visit.appointment_at_utc, default=None)


def _load_record(
    patient_id: UUID,
    db: Session,
    *,
    show_unapproved_notes: bool,
) -> PatientRecordResponse:
    patient = db.get(User, patient_id)

    if patient is None or patient.role != UserRole.PATIENT:
        raise HTTPException(status_code=404, detail="Patient record was not found.")

    doctor_user = aliased(User)

    rows = db.execute(
        select(Appointment, doctor_user, ClinicalNote)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
        .outerjoin(
            ClinicalNote,
            ClinicalNote.appointment_id == Appointment.id,
        )
        .where(Appointment.patient_id == patient_id)
        .order_by(Appointment.appointment_at_utc.desc())
        .limit(100)
    ).all()

    visits = [
        _visit_item(
            appointment,
            doctor,
            note,
            show_unapproved_notes=show_unapproved_notes,
        )
        for appointment, doctor, note in rows
    ]

    current_appointment = _current_visit(visits, datetime.now(timezone.utc))

    return PatientRecordResponse(
        patient=PatientSummary(
            id=patient.id,
            full_name=patient.full_name,
            email=patient.email,
            phone_number=patient.phone_number,
        ),
        current_appointment=current_appointment,
        visit_history=visits,
    )


@router.get("/record", response_model=PatientRecordResponse)
def get_my_patient_record(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientRecordResponse:
    if current_user.role != UserRole.PATIENT:
        raise HTTPException(
            status_code=403,
            detail="Patient account access is required.",
        )

    return _load_record(
        current_user.id,
        db,
        show_unapproved_notes=False,
    )


@router.get("/{patient_id}/record", response_model=PatientRecordResponse)
def get_patient_record_for_doctor(
    patient_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientRecordResponse:
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=403,
            detail="Doctor account access is required.",
        )

    has_care_relationship = db.scalar(
        select(Appointment.id)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .where(
            Appointment.patient_id == patient_id,
            DoctorProfile.user_id == current_user.id,
        )
        .limit(1)
    )

    if has_care_relationship is None:
        raise HTTPException(
            status_code=404,
            detail="Patient record was not found.",
        )

    return _load_record(
        patient_id,
        db,
        show_unapproved_notes=True,
    )