from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.auth import get_current_user
from app.core.clinic_context import get_clinic_timezone
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/queue", tags=["Patient Queue"])


class QueueItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    appointment_id: UUID
    reference_code: str
    queue_number: int | None
    patient_name: str
    doctor_profile_id: UUID
    doctor_name: str
    specialization: str
    appointment_at_utc: datetime
    checked_in_at_utc: datetime | None
    status: AppointmentStatus
    reason: str | None
    waiting_minutes: int | None


class QueueStatusUpdate(BaseModel):
    status: AppointmentStatus


class QueueStatusResponse(BaseModel):
    appointment_id: UUID
    status: AppointmentStatus
    message: str


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _day_bounds_utc(day: date, clinic_tz: ZoneInfo) -> tuple[datetime, datetime]:
    start_local = datetime.combine(day, time.min).replace(tzinfo=clinic_tz)
    end_local = datetime.combine(
        day + timedelta(days=1),
        time.min,
    ).replace(tzinfo=clinic_tz)

    return (
        start_local.astimezone(timezone.utc),
        end_local.astimezone(timezone.utc),
    )


def _require_queue_staff(user: User) -> None:
    if user.role not in {
        UserRole.ADMIN,
        UserRole.RECEPTIONIST,
        UserRole.DOCTOR,
    }:
        raise HTTPException(
            status_code=403,
            detail="Clinic staff access is required.",
        )


@router.get("", response_model=list[QueueItemResponse])
def list_queue(
    appointment_date: date | None = Query(default=None, alias="date"),
    doctor_profile_id: UUID | None = None,
    status: AppointmentStatus | None = None,
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[QueueItemResponse]:
    _require_queue_staff(current_user)

    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    target_day = appointment_date or datetime.now(clinic_tz).date()
    day_start_utc, next_day_start_utc = _day_bounds_utc(target_day, clinic_tz)

    patient_user = aliased(User)
    doctor_user = aliased(User)

    statement = (
        select(Appointment, patient_user, DoctorProfile, doctor_user)
        .join(patient_user, patient_user.id == Appointment.patient_id)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
        .where(
            Appointment.appointment_at_utc >= day_start_utc,
            Appointment.appointment_at_utc < next_day_start_utc,
        )
    )

    if doctor_profile_id is not None:
        statement = statement.where(
            Appointment.doctor_profile_id == doctor_profile_id
        )

    if current_user.role == UserRole.DOCTOR:
        statement = statement.where(DoctorProfile.user_id == current_user.id)

    if status is not None:
        statement = statement.where(Appointment.status == status)

    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                patient_user.full_name.ilike(term),
                doctor_user.full_name.ilike(term),
                Appointment.reference_code.ilike(term),
            )
        )

    statement = statement.order_by(
        Appointment.checked_in_at_utc.is_(None),
        Appointment.checked_in_at_utc,
        Appointment.appointment_at_utc,
    )

    rows = db.execute(statement).all()

    # Derive queue positions from check-in order rather than doing a
    # race-prone "max(queue_number) + 1" write during check-in.
    checkin_rows = db.execute(
        select(Appointment.id, Appointment.checked_in_at_utc)
        .where(
            Appointment.appointment_at_utc >= day_start_utc,
            Appointment.appointment_at_utc < next_day_start_utc,
            Appointment.checked_in_at_utc.is_not(None),
        )
        .order_by(
            Appointment.checked_in_at_utc,
            Appointment.id,
        )
    ).all()

    queue_numbers = {
        appointment_id: index
        for index, (appointment_id, _) in enumerate(checkin_rows, start=1)
    }

    now_utc = datetime.now(timezone.utc)
    results: list[QueueItemResponse] = []

    for appointment, patient, profile, doctor in rows:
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

        results.append(
            QueueItemResponse(
                appointment_id=appointment.id,
                reference_code=appointment.reference_code,
                queue_number=queue_numbers.get(appointment.id),
                patient_name=patient.full_name,
                doctor_profile_id=profile.id,
                doctor_name=doctor.full_name,
                specialization=appointment.specialization,
                appointment_at_utc=_as_utc(appointment.appointment_at_utc),
                checked_in_at_utc=checked_in,
                status=appointment.status,
                reason=appointment.reason,
                waiting_minutes=waiting_minutes,
            )
        )

    return results


@router.patch(
    "/{appointment_id}/status",
    response_model=QueueStatusResponse,
)
def update_queue_status(
    appointment_id: UUID,
    payload: QueueStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueStatusResponse:
    _require_queue_staff(current_user)

    appointment = db.scalar(
        select(Appointment)
        .where(Appointment.id == appointment_id)
        .with_for_update()
    )

    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment was not found.")

    profile = db.get(DoctorProfile, appointment.doctor_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor profile was not found.")

    if (
        current_user.role == UserRole.DOCTOR
        and profile.user_id != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="Doctors can only update their own patients.",
        )

    current_status = appointment.status
    next_status = payload.status
    is_admin = current_user.role == UserRole.ADMIN
    is_receptionist = current_user.role == UserRole.RECEPTIONIST
    is_doctor = current_user.role == UserRole.DOCTOR

    allowed = False

    if next_status == AppointmentStatus.CHECKED_IN:
        allowed = (
            current_status
            in {AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED}
            and (is_admin or is_receptionist)
        )
    elif next_status == AppointmentStatus.WAITING:
        allowed = (
            current_status == AppointmentStatus.CHECKED_IN
            and (is_admin or is_receptionist)
        )
    elif next_status == AppointmentStatus.IN_CONSULTATION:
        allowed = (
            current_status
            in {AppointmentStatus.CHECKED_IN, AppointmentStatus.WAITING}
            and (is_admin or is_receptionist or is_doctor)
        )
    elif next_status == AppointmentStatus.COMPLETED:
        allowed = (
            current_status == AppointmentStatus.IN_CONSULTATION
            and (is_admin or is_receptionist or is_doctor)
        )

    if not allowed:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change appointment from {current_status.value} "
            f"to {next_status.value}.",
        )

    now_utc = datetime.now(timezone.utc)
    appointment.status = next_status

    if next_status == AppointmentStatus.CHECKED_IN:
        appointment.checked_in_at_utc = now_utc
    elif next_status == AppointmentStatus.IN_CONSULTATION:
        appointment.started_at_utc = now_utc
    elif next_status == AppointmentStatus.COMPLETED:
        appointment.completed_at_utc = now_utc

    db.commit()

    return QueueStatusResponse(
        appointment_id=appointment.id,
        status=appointment.status,
        message="Queue status updated.",
    )
