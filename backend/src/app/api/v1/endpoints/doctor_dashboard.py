from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.auth import get_current_user
from app.core.clinic_context import get_clinic_timezone
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/doctor", tags=["Doctor"])


class DoctorQueueItem(BaseModel):
    appointment_id: UUID
    patient_id: UUID
    reference_code: str
    queue_number: int | None
    patient_name: str
    appointment_at_utc: datetime
    checked_in_at_utc: datetime | None
    reason: str | None
    status: AppointmentStatus
    waiting_minutes: int | None


class DoctorDashboardResponse(BaseModel):
    doctor_name: str
    specialization: str
    appointments_today: int
    currently_waiting: int
    completed_consultations: int
    upcoming_appointments: int
    queue: list[DoctorQueueItem]


class DoctorPatientItem(BaseModel):
    patient_id: UUID
    patient_name: str
    email: str
    phone_number: str
    last_visit_at_utc: datetime
    visit_count: int


class DoctorPatientsResponse(BaseModel):
    items: list[DoctorPatientItem]
    total: int


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@router.get("/dashboard", response_model=DoctorDashboardResponse)
def get_doctor_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorDashboardResponse:
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=403,
            detail="Doctor account access is required.",
        )

    profile = db.scalar(
        select(DoctorProfile).where(
            DoctorProfile.user_id == current_user.id,
            DoctorProfile.is_active.is_(True),
        )
    )

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="An active doctor profile was not found.",
        )

    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    today_local = datetime.now(clinic_tz).date()
    start_local = datetime.combine(today_local, time.min).replace(tzinfo=clinic_tz)
    next_day_local = datetime.combine(
        today_local + timedelta(days=1),
        time.min,
    ).replace(tzinfo=clinic_tz)

    start_utc = start_local.astimezone(timezone.utc)
    next_day_utc = next_day_local.astimezone(timezone.utc)
    now_utc = datetime.now(timezone.utc)

    today_filter = (
        Appointment.doctor_profile_id == profile.id,
        Appointment.appointment_at_utc >= start_utc,
        Appointment.appointment_at_utc < next_day_utc,
    )

    appointments_today = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(*today_filter)
    ) or 0

    currently_waiting = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            *today_filter,
            Appointment.status.in_(
                [
                    AppointmentStatus.CHECKED_IN,
                    AppointmentStatus.WAITING,
                ]
            ),
        )
    ) or 0

    completed_consultations = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            *today_filter,
            Appointment.status == AppointmentStatus.COMPLETED,
        )
    ) or 0

    upcoming_appointments = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.doctor_profile_id == profile.id,
            Appointment.appointment_at_utc >= now_utc,
            Appointment.status.in_(
                [
                    AppointmentStatus.BOOKED,
                    AppointmentStatus.CONFIRMED,
                ]
            ),
        )
    ) or 0

    patient_user = aliased(User)

    queue_rows = db.execute(
        select(Appointment, patient_user)
        .join(patient_user, patient_user.id == Appointment.patient_id)
        .where(
            *today_filter,
            Appointment.status.notin_(
                [
                    AppointmentStatus.CANCELLED,
                    AppointmentStatus.NO_SHOW,
                ]
            ),
        )
        .order_by(
            Appointment.checked_in_at_utc.is_(None),
            Appointment.checked_in_at_utc,
            Appointment.appointment_at_utc,
        )
    ).all()

    clinic_checkins = db.execute(
        select(Appointment.id, Appointment.checked_in_at_utc)
        .where(
            Appointment.appointment_at_utc >= start_utc,
            Appointment.appointment_at_utc < next_day_utc,
            Appointment.checked_in_at_utc.is_not(None),
        )
        .order_by(
            Appointment.checked_in_at_utc,
            Appointment.id,
        )
    ).all()

    queue_numbers = {
        appointment_id: number
        for number, (appointment_id, _) in enumerate(clinic_checkins, start=1)
    }

    queue: list[DoctorQueueItem] = []

    for appointment, patient in queue_rows:
        checked_in = (
            _as_utc(appointment.checked_in_at_utc)
            if appointment.checked_in_at_utc
            else None
        )
        waiting_minutes = (
            max(0, int((now_utc - checked_in).total_seconds() // 60))
            if checked_in
            else None
        )

        queue.append(
            DoctorQueueItem(
                appointment_id=appointment.id,
                patient_id=patient.id,
                reference_code=appointment.reference_code,
                queue_number=queue_numbers.get(appointment.id),
                patient_name=patient.full_name,
                appointment_at_utc=_as_utc(appointment.appointment_at_utc),
                checked_in_at_utc=checked_in,
                reason=appointment.reason,
                status=appointment.status,
                waiting_minutes=waiting_minutes,
            )
        )

    return DoctorDashboardResponse(
        doctor_name=current_user.full_name,
        specialization=profile.specialization,
        appointments_today=appointments_today,
        currently_waiting=currently_waiting,
        completed_consultations=completed_consultations,
        upcoming_appointments=upcoming_appointments,
        queue=queue,
    )


@router.get("/patients", response_model=DoctorPatientsResponse)
def list_doctor_patients(
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorPatientsResponse:
    """List only patients with an appointment assigned to the signed-in doctor."""
    if current_user.role != UserRole.DOCTOR:
        raise HTTPException(
            status_code=403,
            detail="Doctor account access is required.",
        )

    profile = db.scalar(
        select(DoctorProfile).where(
            DoctorProfile.user_id == current_user.id,
            DoctorProfile.clinic_id == current_user.clinic_id,
            DoctorProfile.is_active.is_(True),
        )
    )
    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="An active doctor profile was not found.",
        )

    patient = aliased(User)
    conditions = [
        Appointment.clinic_id == current_user.clinic_id,
        Appointment.doctor_profile_id == profile.id,
        patient.clinic_id == current_user.clinic_id,
        patient.role == UserRole.PATIENT,
    ]
    if search and search.strip():
        term = f"%{search.strip()}%"
        conditions.append(
            (patient.full_name.ilike(term))
            | (patient.email.ilike(term))
            | (patient.phone_number.ilike(term))
        )

    grouped = (
        select(
            patient.id.label("patient_id"),
            patient.full_name.label("patient_name"),
            patient.email.label("email"),
            patient.phone_number.label("phone_number"),
            func.max(Appointment.appointment_at_utc).label("last_visit_at_utc"),
            func.count(Appointment.id).label("visit_count"),
        )
        .join(Appointment, Appointment.patient_id == patient.id)
        .where(*conditions)
        .group_by(patient.id, patient.full_name, patient.email, patient.phone_number)
        .subquery()
    )

    total = db.scalar(select(func.count()).select_from(grouped)) or 0
    rows = db.execute(
        select(grouped)
        .order_by(grouped.c.last_visit_at_utc.desc(), grouped.c.patient_name.asc())
        .limit(limit)
        .offset(offset)
    ).mappings().all()

    return DoctorPatientsResponse(
        items=[DoctorPatientItem(**row) for row in rows],
        total=total,
    )
