from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.core.config import settings
from app.core.request_limits import consume_request
from app.models.appointment import Appointment, AppointmentStatus
from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole
from app.services.clinical_ai import (
    ClinicalAIConfigurationError,
    ClinicalAIInputError,
    ClinicalAIProviderError,
    generate_clinical_summary,
)

router = APIRouter(tags=["Clinical Notes"])


class ClinicalNoteSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chief_complaint: str | None = Field(default=None, max_length=5000)
    patient_symptoms: str | None = Field(default=None, max_length=10000)
    examination_findings: str | None = Field(default=None, max_length=10000)
    assessment: str | None = Field(default=None, max_length=10000)
    treatment_plan: str | None = Field(default=None, max_length=10000)
    follow_up_recommendations: str | None = Field(default=None, max_length=10000)


class ClinicalNoteSummaryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=20000)


class ClinicalNoteResponse(BaseModel):
    id: UUID
    appointment_id: UUID
    patient_id: UUID
    doctor_profile_id: UUID
    chief_complaint: str | None
    patient_symptoms: str | None
    examination_findings: str | None
    assessment: str | None
    treatment_plan: str | None
    follow_up_recommendations: str | None
    ai_summary: str | None
    status: ClinicalNoteStatus
    approved_by_user_id: UUID | None
    approved_at: datetime | None


def _require_assigned_doctor(
    db: Session,
    appointment_id: UUID,
    current_user: User,
    *,
    require_in_consultation: bool,
) -> Appointment:
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=403,
            detail="Doctor account access is required.",
        )

    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment was not found.")

    profile = db.scalar(
        select(DoctorProfile).where(
            DoctorProfile.id == appointment.doctor_profile_id,
            DoctorProfile.user_id == current_user.id,
        )
    )

    if profile is None:
        raise HTTPException(status_code=404, detail="Appointment was not found.")

    if (
        require_in_consultation
        and appointment.status != AppointmentStatus.IN_CONSULTATION
    ):
        raise HTTPException(
            status_code=409,
            detail="Start the consultation before working on clinical notes.",
        )

    return appointment


def _get_or_create_note(
    db: Session,
    appointment: Appointment,
) -> ClinicalNote:
    note = db.scalar(
        select(ClinicalNote).where(
            ClinicalNote.appointment_id == appointment.id
        )
    )

    if note is not None:
        return note

    note = ClinicalNote(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_profile_id=appointment.doctor_profile_id,
        status=ClinicalNoteStatus.DRAFT,
    )
    db.add(note)
    return note


def _apply_payload(
    note: ClinicalNote,
    payload: ClinicalNoteSaveRequest,
) -> None:
    note.chief_complaint = payload.chief_complaint
    note.patient_symptoms = payload.patient_symptoms
    note.examination_findings = payload.examination_findings
    note.assessment = payload.assessment
    note.treatment_plan = payload.treatment_plan
    note.follow_up_recommendations = payload.follow_up_recommendations


def _invalidate_summary(note: ClinicalNote) -> None:
    note.ai_summary = None
    note.status = ClinicalNoteStatus.DRAFT
    note.approved_by_user_id = None
    note.approved_at = None


def _note_response(note: ClinicalNote) -> ClinicalNoteResponse:
    return ClinicalNoteResponse(
        id=note.id,
        appointment_id=note.appointment_id,
        patient_id=note.patient_id,
        doctor_profile_id=note.doctor_profile_id,
        chief_complaint=note.chief_complaint,
        patient_symptoms=note.patient_symptoms,
        examination_findings=note.examination_findings,
        assessment=note.assessment,
        treatment_plan=note.treatment_plan,
        follow_up_recommendations=note.follow_up_recommendations,
        ai_summary=note.ai_summary,
        status=note.status,
        approved_by_user_id=note.approved_by_user_id,
        approved_at=note.approved_at,
    )


def _get_owned_note(
    db: Session,
    note_id: UUID,
    current_user: User,
) -> ClinicalNote:
    note = db.get(ClinicalNote, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Clinical note was not found.")

    appointment = _require_assigned_doctor(
        db,
        note.appointment_id,
        current_user,
        require_in_consultation=False,
    )

    if note.doctor_profile_id != appointment.doctor_profile_id:
        raise HTTPException(status_code=404, detail="Clinical note was not found.")

    return note


@router.put(
    "/appointments/{appointment_id}/clinical-note",
    response_model=ClinicalNoteResponse,
)
def save_clinical_note(
    appointment_id: UUID,
    payload: ClinicalNoteSaveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicalNoteResponse:
    appointment = _require_assigned_doctor(
        db,
        appointment_id,
        current_user,
        require_in_consultation=True,
    )

    note = _get_or_create_note(db, appointment)
    _apply_payload(note, payload)
    _invalidate_summary(note)

    try:
        db.commit()
        db.refresh(note)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A clinical note already exists for this appointment.",
        )

    return _note_response(note)


@router.get(
    "/appointments/{appointment_id}/clinical-note",
    response_model=ClinicalNoteResponse,
)
def get_clinical_note(
    appointment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicalNoteResponse:
    _require_assigned_doctor(
        db,
        appointment_id,
        current_user,
        require_in_consultation=False,
    )

    note = db.scalar(
        select(ClinicalNote).where(
            ClinicalNote.appointment_id == appointment_id
        )
    )

    if note is None:
        raise HTTPException(status_code=404, detail="Clinical note was not found.")

    return _note_response(note)


@router.post(
    "/appointments/{appointment_id}/clinical-note/generate-summary",
    response_model=ClinicalNoteResponse,
)
def generate_summary(
    appointment_id: UUID,
    payload: ClinicalNoteSaveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicalNoteResponse:
    appointment = _require_assigned_doctor(
        db,
        appointment_id,
        current_user,
        require_in_consultation=True,
    )

    note = _get_or_create_note(db, appointment)
    _apply_payload(note, payload)
    _invalidate_summary(note)

    # Keep the clinician's draft even if the AI provider is unavailable.
    try:
        db.commit()
        db.refresh(note)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A clinical note already exists for this appointment.",
        )

    if settings.clinical_ai_enabled:
        try:
            for subject, bucket, limit in (
                (str(current_user.clinic_id), "clinical-ai-clinic-day", settings.clinical_ai_daily_clinic_limit),
                ("global", "clinical-ai-global-day", settings.clinical_ai_daily_global_limit),
            ):
                retry = consume_request(subject, bucket, limit, window_seconds=86400, bind=db.get_bind())
                if retry:
                    raise HTTPException(
                        status_code=429, detail="The daily clinical AI request limit was reached.",
                        headers={"Retry-After": str(retry)},
                    )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=503, detail="Clinical AI limits are temporarily unavailable.") from None

    try:
        summary = generate_clinical_summary(
            chief_complaint=note.chief_complaint,
            patient_symptoms=note.patient_symptoms,
            examination_findings=note.examination_findings,
            assessment=note.assessment,
            treatment_plan=note.treatment_plan,
            follow_up_recommendations=note.follow_up_recommendations,
        )
    except ClinicalAIConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except ClinicalAIInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except ClinicalAIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    note.ai_summary = summary
    note.status = ClinicalNoteStatus.PENDING_REVIEW
    note.approved_by_user_id = None
    note.approved_at = None

    try:
        db.commit()
        db.refresh(note)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="The generated summary could not be saved.",
        )

    return _note_response(note)


@router.put(
    "/clinical-notes/{note_id}/summary",
    response_model=ClinicalNoteResponse,
)
def save_edited_summary(
    note_id: UUID,
    payload: ClinicalNoteSummaryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicalNoteResponse:
    note = _get_owned_note(db, note_id, current_user)

    if note.status != ClinicalNoteStatus.PENDING_REVIEW or not note.ai_summary:
        raise HTTPException(
            status_code=409,
            detail="Only a generated summary pending review can be edited.",
        )

    edited_summary = payload.summary.strip()
    if not edited_summary:
        raise HTTPException(status_code=422, detail="The summary cannot be empty.")

    note.ai_summary = edited_summary
    note.approved_by_user_id = None
    note.approved_at = None

    try:
        db.commit()
        db.refresh(note)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="The edited summary could not be saved.",
        )

    return _note_response(note)


@router.post(
    "/clinical-notes/{note_id}/approve",
    response_model=ClinicalNoteResponse,
)
def approve_clinical_note(
    note_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicalNoteResponse:
    note = _get_owned_note(db, note_id, current_user)

    if note.status != ClinicalNoteStatus.PENDING_REVIEW or not note.ai_summary:
        raise HTTPException(
            status_code=409,
            detail="Only a generated summary pending review can be approved.",
        )

    note.status = ClinicalNoteStatus.APPROVED
    note.approved_by_user_id = current_user.id
    note.approved_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(note)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="The clinical note approval could not be saved.",
        )

    return _note_response(note)