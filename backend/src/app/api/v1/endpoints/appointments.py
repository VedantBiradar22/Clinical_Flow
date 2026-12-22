from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.clinic_context import get_clinic_timezone
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.audit_event import AuditEvent
from app.models.doctor import DoctorAvailability, DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(tags=["Doctors", "Appointments"])


class DoctorSummary(BaseModel):
    doctor_profile_id: UUID
    full_name: str
    specialization: str
    experience_years: int
    consultation_fee: Decimal


class AvailableSlot(BaseModel):
    starts_at_utc: datetime
    local_time: str
    duration_minutes: int


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doctor_profile_id: UUID
    # Send an ISO 8601 datetime that includes a timezone offset.
    appointment_at_utc: datetime
    reason: str | None = Field(default=None, max_length=1000)


class AppointmentReschedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    appointment_at_utc: datetime


class AppointmentResponse(BaseModel):
    id: UUID
    reference_code: str
    doctor_profile_id: UUID
    doctor_name: str
    specialization: str
    appointment_at_utc: datetime
    clinic_timezone: str
    duration_minutes: int
    status: AppointmentStatus
    reason: str | None
    consultation_fee: Decimal
    queue_number: int | None


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _occupied_intervals(db: Session, doctor_id: UUID, start: datetime, end: datetime,
                        exclude_id: UUID | None = None) -> list[tuple[datetime, datetime]]:
    # Bookable periods are at most four hours. Include the preceding day for
    # appointments that cross midnight after a schedule change.
    statement = select(Appointment.appointment_at_utc, Appointment.duration_minutes).where(
        Appointment.doctor_profile_id == doctor_id,
        Appointment.status != AppointmentStatus.CANCELLED,
        Appointment.appointment_at_utc >= start - timedelta(days=1),
        Appointment.appointment_at_utc < end,
    )
    if exclude_id is not None:
        statement = statement.where(Appointment.id != exclude_id)
    rows = db.execute(statement).all()
    return [(_as_utc(at), _as_utc(at) + timedelta(minutes=minutes)) for at, minutes in rows]


def _overlaps(start: datetime, end: datetime, occupied: list[tuple[datetime, datetime]]) -> bool:
    return any(start < booked_end and booked_start < end for booked_start, booked_end in occupied)


def _require_patient(user: User) -> None:
    if user.role != UserRole.PATIENT:
        raise HTTPException(
            status_code=403,
            detail="Only patient accounts can book appointments.",
        )


def _find_matching_slot_duration(
    db: Session,
    doctor_profile_id: UUID,
    appointment_at_utc: datetime,
    clinic_tz: ZoneInfo,
) -> int | None:
    local_start = appointment_at_utc.astimezone(clinic_tz)

    schedules = db.scalars(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_profile_id == doctor_profile_id,
            DoctorAvailability.weekday == local_start.weekday(),
            DoctorAvailability.is_active.is_(True),
        )
    ).all()

    for schedule in schedules:
        schedule_start = datetime.combine(
            local_start.date(),
            schedule.start_time,
        ).replace(tzinfo=clinic_tz)
        schedule_end = datetime.combine(
            local_start.date(),
            schedule.end_time,
        ).replace(tzinfo=clinic_tz)

        duration = schedule.slot_minutes
        offset_seconds = (local_start - schedule_start).total_seconds()

        if offset_seconds < 0:
            continue

        if offset_seconds % (duration * 60) != 0:
            continue

        if local_start + timedelta(minutes=duration) > schedule_end:
            continue

        return duration

    return None


def _appointment_response(
    appointment: Appointment,
    doctor_profile: DoctorProfile,
    doctor_user: User,
    clinic_tz: ZoneInfo,
) -> AppointmentResponse:
    return AppointmentResponse(
        id=appointment.id,
        reference_code=appointment.reference_code,
        doctor_profile_id=doctor_profile.id,
        doctor_name=doctor_user.full_name,
        specialization=appointment.specialization,
        appointment_at_utc=_as_utc(appointment.appointment_at_utc),
        clinic_timezone=clinic_tz.key,
        duration_minutes=appointment.duration_minutes,
        status=appointment.status,
        reason=appointment.reason,
        consultation_fee=appointment.consultation_fee,
        queue_number=appointment.queue_number,
    )


@router.get("/doctors", response_model=list[DoctorSummary])
def list_doctors(
    specialization: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DoctorSummary]:
    statement = (
        select(DoctorProfile, User)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            DoctorProfile.is_active.is_(True),
            User.is_active.is_(True),
            User.role == UserRole.DOCTOR,
        )
        .order_by(User.full_name)
    )

    if specialization:
        statement = statement.where(
            DoctorProfile.specialization.ilike(f"%{specialization.strip()}%")
        )

    rows = db.execute(statement).all()

    return [
        DoctorSummary(
            doctor_profile_id=profile.id,
            full_name=user.full_name,
            specialization=profile.specialization,
            experience_years=profile.experience_years,
            consultation_fee=profile.consultation_fee,
        )
        for profile, user in rows
    ]


@router.get(
    "/doctors/{doctor_profile_id}/slots",
    response_model=list[AvailableSlot],
)
def list_available_slots(
    doctor_profile_id: UUID,
    appointment_date: date = Query(alias="date"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AvailableSlot]:
    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)

    profile = db.get(DoctorProfile, doctor_profile_id)
    if profile is None or not profile.is_active:
        raise HTTPException(status_code=404, detail="Doctor was not found.")

    local_day_start = datetime.combine(
        appointment_date,
        time.min,
    ).replace(tzinfo=clinic_tz)
    next_local_day_start = datetime.combine(
        appointment_date + timedelta(days=1),
        time.min,
    ).replace(tzinfo=clinic_tz)

    utc_day_start = local_day_start.astimezone(timezone.utc)
    utc_next_day_start = next_local_day_start.astimezone(timezone.utc)

    occupied = _occupied_intervals(db, doctor_profile_id, utc_day_start, utc_next_day_start)

    schedules = db.scalars(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_profile_id == doctor_profile_id,
            DoctorAvailability.weekday == appointment_date.weekday(),
            DoctorAvailability.is_active.is_(True),
        )
    ).all()

    now_utc = datetime.now(timezone.utc)
    slots_by_utc: dict[datetime, AvailableSlot] = {}

    for schedule in schedules:
        cursor = datetime.combine(
            appointment_date,
            schedule.start_time,
        ).replace(tzinfo=clinic_tz)
        local_end = datetime.combine(
            appointment_date,
            schedule.end_time,
        ).replace(tzinfo=clinic_tz)

        while cursor + timedelta(minutes=schedule.slot_minutes) <= local_end:
            start_utc = cursor.astimezone(timezone.utc)

            end_utc = start_utc + timedelta(minutes=schedule.slot_minutes)
            if start_utc > now_utc and not _overlaps(start_utc, end_utc, occupied):
                slots_by_utc[start_utc] = AvailableSlot(
                    starts_at_utc=start_utc,
                    local_time=cursor.strftime("%I:%M %p"),
                    duration_minutes=schedule.slot_minutes,
                )

            cursor += timedelta(minutes=schedule.slot_minutes)

    return [slots_by_utc[key] for key in sorted(slots_by_utc)]


@router.post("/appointments", response_model=AppointmentResponse, status_code=201)
def book_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentResponse:
    _require_patient(current_user)

    if (
        payload.appointment_at_utc.tzinfo is None
        or payload.appointment_at_utc.utcoffset() is None
    ):
        raise HTTPException(
            status_code=422,
            detail="appointment_at_utc must include a timezone offset.",
        )

    appointment_at_utc = payload.appointment_at_utc.astimezone(timezone.utc)

    if appointment_at_utc <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=422,
            detail="Choose an appointment time in the future.",
        )

    result = db.execute(
        select(DoctorProfile, User)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            DoctorProfile.id == payload.doctor_profile_id,
            DoctorProfile.is_active.is_(True),
            User.is_active.is_(True),
            User.role == UserRole.DOCTOR,
        )
        .with_for_update(of=DoctorProfile)
    ).first()

    if result is None:
        raise HTTPException(status_code=404, detail="Doctor was not found.")

    doctor_profile, doctor_user = result
    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    duration = _find_matching_slot_duration(
        db,
        doctor_profile.id,
        appointment_at_utc,
        clinic_tz,
    )

    if duration is None:
        raise HTTPException(
            status_code=422,
            detail="The selected time is not in this doctor's availability.",
        )

    end_utc = appointment_at_utc + timedelta(minutes=duration)
    occupied = _occupied_intervals(db, doctor_profile.id, appointment_at_utc, end_utc)
    if _overlaps(appointment_at_utc, end_utc, occupied):
        raise HTTPException(
            status_code=409,
            detail="That appointment slot is no longer available.",
        )

    appointment = Appointment(
        reference_code=f"CF-APT-{UUID(bytes=__import__('os').urandom(16)).hex[:12].upper()}",
        patient_id=current_user.id,
        doctor_profile_id=doctor_profile.id,
        specialization=doctor_profile.specialization,
        appointment_at_utc=appointment_at_utc,
        duration_minutes=duration,
        reason=payload.reason.strip() if payload.reason else None,
        consultation_fee=doctor_profile.consultation_fee,
        status=AppointmentStatus.CONFIRMED,
    )

    db.add(appointment)

    try:
        db.commit()
        db.refresh(appointment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That appointment slot is no longer available.",
        )

    return _appointment_response(appointment, doctor_profile, doctor_user, clinic_tz)


@router.get("/appointments/me", response_model=list[AppointmentResponse])
def list_my_appointments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AppointmentResponse]:
    _require_patient(current_user)

    rows = db.execute(
        select(Appointment, DoctorProfile, User)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .join(User, User.id == DoctorProfile.user_id)
        .where(Appointment.patient_id == current_user.id)
        .order_by(Appointment.appointment_at_utc.desc())
    ).all()

    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    return [
        _appointment_response(appointment, profile, doctor_user, clinic_tz)
        for appointment, profile, doctor_user in rows
    ]


def _lock_owned_appointment(db: Session, user: User, appointment_id: UUID) -> tuple[Appointment, DoctorProfile, User]:
    _require_patient(user)
    # Booking and rescheduling take the doctor lock first, then the visit lock.
    doctor_id = db.scalar(select(Appointment.doctor_profile_id).where(
        Appointment.id == appointment_id, Appointment.patient_id == user.id,
        Appointment.clinic_id == user.clinic_id,
    ))
    if doctor_id is None:
        raise HTTPException(status_code=404, detail="Appointment was not found.")
    doctor = db.execute(select(DoctorProfile, User).join(User, User.id == DoctorProfile.user_id)
        .where(DoctorProfile.id == doctor_id, DoctorProfile.clinic_id == user.clinic_id)
        .with_for_update(of=DoctorProfile)).first()
    appointment = db.scalar(select(Appointment).where(
        Appointment.id == appointment_id, Appointment.patient_id == user.id,
        Appointment.clinic_id == user.clinic_id,
    ).with_for_update().execution_options(populate_existing=True))
    if doctor is None or appointment is None or appointment.doctor_profile_id != doctor_id:
        raise HTTPException(status_code=404, detail="Appointment was not found.")
    return appointment, doctor[0], doctor[1]


def _require_changeable(appointment: Appointment) -> None:
    if appointment.status not in {AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED}:
        raise HTTPException(status_code=409, detail="Only booked or confirmed appointments can be changed.")
    if _as_utc(appointment.appointment_at_utc) <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="Past appointments cannot be changed.")


def _record_change(db: Session, user: User, appointment: Appointment, action: str) -> None:
    db.add(AuditEvent(clinic_id=user.clinic_id, actor_user_id=user.id, action=action,
                      resource_type="appointments", resource_id=str(appointment.id),
                      request_id=db.info.get("request_id") or str(uuid4()), outcome="success"))


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> AppointmentResponse:
    appointment, profile, doctor = _lock_owned_appointment(db, current_user, appointment_id)
    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    if appointment.status == AppointmentStatus.CANCELLED:
        return _appointment_response(appointment, profile, doctor, clinic_tz)
    _require_changeable(appointment)
    appointment.status = AppointmentStatus.CANCELLED
    _record_change(db, current_user, appointment, "appointment.cancelled")
    db.commit()
    return _appointment_response(appointment, profile, doctor, clinic_tz)


@router.patch("/appointments/{appointment_id}/reschedule", response_model=AppointmentResponse)
def reschedule_appointment(
    appointment_id: UUID, payload: AppointmentReschedule,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> AppointmentResponse:
    appointment, profile, doctor = _lock_owned_appointment(db, current_user, appointment_id)
    clinic_tz = get_clinic_timezone(db, current_user.clinic_id)
    _require_changeable(appointment)
    value = payload.appointment_at_utc
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(status_code=422, detail="appointment_at_utc must include a timezone offset.")
    start = value.astimezone(timezone.utc)
    if start <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Choose an appointment time in the future.")
    if not profile.is_active or not doctor.is_active or doctor.role != UserRole.DOCTOR:
        raise HTTPException(status_code=409, detail="This clinician is no longer available.")
    if start == _as_utc(appointment.appointment_at_utc):
        return _appointment_response(appointment, profile, doctor, clinic_tz)
    duration = _find_matching_slot_duration(db, profile.id, start, clinic_tz)
    if duration is None:
        raise HTTPException(status_code=422, detail="The selected time is not in this doctor's availability.")
    end = start + timedelta(minutes=duration)
    if _overlaps(start, end, _occupied_intervals(db, profile.id, start, end, exclude_id=appointment.id)):
        raise HTTPException(status_code=409, detail="That appointment slot is no longer available.")
    appointment.appointment_at_utc = start
    appointment.duration_minutes = duration
    _record_change(db, current_user, appointment, "appointment.rescheduled")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That appointment slot is no longer available.")
    return _appointment_response(appointment, profile, doctor, clinic_tz)
