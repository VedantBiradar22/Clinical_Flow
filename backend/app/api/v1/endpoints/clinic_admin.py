from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db, set_tenant_scope
from app.models.appointment import Appointment, AppointmentStatus
from app.models.audit_event import AuditEvent
from app.models.clinic import Clinic
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/clinic", tags=["Clinic Administration"])


class ClinicSummary(BaseModel):
    id: UUID
    name: str
    registration_number: str | None
    city: str | None
    state: str | None
    timezone: str
    status: str


class ClinicDashboardAppointment(BaseModel):
    id: UUID
    patient_name: str
    doctor_name: str
    appointment_time: datetime
    status: str


class ClinicQueueItem(BaseModel):
    queue_number: int | None
    patient_name: str
    doctor_name: str
    appointment_time: datetime
    status: str
    wait_minutes: int


class ClinicActivityItem(BaseModel):
    id: UUID
    actor_name: str | None
    action: str
    resource_type: str
    resource_id: str
    created_at: datetime


class ClinicDashboardResponse(BaseModel):
    clinic: ClinicSummary
    counts: dict[str, int]
    appointments: list[ClinicDashboardAppointment]
    waiting_queue: list[ClinicQueueItem]
    activities: list[ClinicActivityItem]


class ClinicSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    registration_number: str | None
    city: str | None
    state: str | None
    phone_number: str | None
    owner_email: str | None
    timezone: str
    status: str


class ClinicSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=160)
    registration_number: str | None = Field(default=None, max_length=80)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    phone_number: str | None = Field(default=None, max_length=20)
    owner_email: str | None = Field(default=None, max_length=254)
    timezone: str = Field(min_length=1, max_length=64)


def _admin(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Clinic administrator access is required.")


def _clinic(db: Session, user: User) -> Clinic:
    clinic = db.get(Clinic, user.clinic_id)
    if clinic is None or not clinic.is_active:
        raise HTTPException(status_code=403, detail="Clinic is inactive.")
    return clinic


def _as_local(value: datetime, zone: ZoneInfo) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(zone)


@router.get("/dashboard", response_model=ClinicDashboardResponse)
def clinic_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicDashboardResponse:
    _admin(current_user)
    clinic = _clinic(db, current_user)
    try:
        zone = ZoneInfo(clinic.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=500, detail="Clinic timezone is invalid.") from exc

    today = datetime.now(zone).date()
    start_utc = datetime.combine(today, time.min, tzinfo=zone).astimezone(timezone.utc)
    end_utc = datetime.combine(today + timedelta(days=1), time.min, tzinfo=zone).astimezone(timezone.utc)
    patients = db.scalar(select(func.count(User.id)).where(User.role == UserRole.PATIENT)) or 0
    doctors = db.scalar(select(func.count(DoctorProfile.id)).where(DoctorProfile.is_active.is_(True))) or 0
    active_staff = db.scalar(select(func.count(User.id)).where(User.role.in_([UserRole.ADMIN, UserRole.DOCTOR, UserRole.RECEPTIONIST]), User.is_active.is_(True))) or 0
    todays_total = db.scalar(select(func.count(Appointment.id)).where(Appointment.appointment_at_utc >= start_utc, Appointment.appointment_at_utc < end_utc)) or 0
    waiting_now = db.scalar(select(func.count(Appointment.id)).where(Appointment.status.in_([AppointmentStatus.CHECKED_IN, AppointmentStatus.WAITING]))) or 0
    completed_today = db.scalar(select(func.count(Appointment.id)).where(Appointment.completed_at_utc >= start_utc, Appointment.completed_at_utc < end_utc)) or 0

    patient = aliased(User)
    doctor = aliased(User)
    joined = (
        select(Appointment, patient, doctor)
        .join(patient, patient.id == Appointment.patient_id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_profile_id)
        .join(doctor, doctor.id == DoctorProfile.user_id)
    )
    appointment_rows = db.execute(
        joined.where(Appointment.appointment_at_utc >= start_utc, Appointment.appointment_at_utc < end_utc)
        .order_by(Appointment.appointment_at_utc, Appointment.id).limit(8)
    ).all()
    queue_rows = db.execute(
        joined.where(Appointment.status.in_([AppointmentStatus.CHECKED_IN, AppointmentStatus.WAITING, AppointmentStatus.IN_CONSULTATION]))
        .order_by(Appointment.queue_number.is_(None), Appointment.queue_number, Appointment.appointment_at_utc)
        .limit(8)
    ).all()
    audit_actor = aliased(User)
    activity_rows = db.execute(
        select(AuditEvent, audit_actor.full_name)
        .outerjoin(audit_actor, audit_actor.id == AuditEvent.actor_user_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(8)
    ).all()
    now_utc = datetime.now(timezone.utc)

    return ClinicDashboardResponse(
        clinic=ClinicSummary(
            id=clinic.id, name=clinic.name, registration_number=clinic.registration_number,
            city=clinic.city, state=clinic.state, timezone=clinic.timezone, status=clinic.status,
        ),
        counts={
            "patients": patients,
            "doctors": doctors,
            "appointments_today": todays_total,
            "waiting_now": waiting_now,
            "completed_today": completed_today,
            "active_staff": active_staff,
        },
        appointments=[ClinicDashboardAppointment(
            id=appt.id, patient_name=patient_user.full_name, doctor_name=doctor_user.full_name,
            appointment_time=_as_local(appt.appointment_at_utc, zone), status=appt.status.value,
        ) for appt, patient_user, doctor_user in appointment_rows],
        waiting_queue=[ClinicQueueItem(
            queue_number=appt.queue_number, patient_name=patient_user.full_name,
            doctor_name=doctor_user.full_name, appointment_time=_as_local(appt.appointment_at_utc, zone),
            status=appt.status.value,
            wait_minutes=max(0, int((now_utc - (appt.checked_in_at_utc or appt.appointment_at_utc).replace(tzinfo=timezone.utc)).total_seconds() // 60)),
        ) for appt, patient_user, doctor_user in queue_rows],
        activities=[ClinicActivityItem(
            id=event.id, actor_name=actor_name, action=event.action,
            resource_type=event.resource_type, resource_id=event.resource_id, created_at=event.created_at,
        ) for event, actor_name in activity_rows],
    )


@router.get("/settings", response_model=ClinicSettingsResponse)
def get_clinic_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicSettingsResponse:
    _admin(current_user)
    clinic = _clinic(db, current_user)
    return ClinicSettingsResponse.model_validate(clinic)


@router.patch("/settings", response_model=ClinicSettingsResponse)
def update_clinic_settings(
    payload: ClinicSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClinicSettingsResponse:
    _admin(current_user)
    clinic = _clinic(db, current_user)
    if payload.owner_email and "@" not in payload.owner_email:
        raise HTTPException(status_code=422, detail="Enter a valid contact email.")
    if payload.phone_number and not payload.phone_number.startswith("+"):
        raise HTTPException(status_code=422, detail="Use international phone format, such as +919876543210.")
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=422, detail="Choose a valid IANA timezone.") from exc
    for field, value in payload.model_dump().items():
        setattr(clinic, field, value.strip() if isinstance(value, str) else value)
    set_tenant_scope(db, clinic.id, actor_user_id=current_user.id, request_id=str(uuid4()))
    db.add(AuditEvent(
        clinic_id=clinic.id, actor_user_id=current_user.id,
        action="clinic.settings_updated", resource_type="clinic",
        resource_id=str(clinic.id), outcome="success", request_id=db.info["request_id"],
    ))
    db.commit()
    db.refresh(clinic)
    return ClinicSettingsResponse.model_validate(clinic)
