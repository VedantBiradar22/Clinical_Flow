from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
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
