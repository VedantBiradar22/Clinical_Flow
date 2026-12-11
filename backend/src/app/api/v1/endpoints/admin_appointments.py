from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.clinic import Clinic
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/admin/appointments", tags=["Administration"])


class AppointmentHistoryItem(BaseModel):
    appointment_id: str
    reference_code: str
    patient_name: str
    doctor_name: str
    specialization: str
    appointment_at_utc: datetime
    status: str
    reason: str | None
    queue_number: int | None


class AppointmentHistoryPage(BaseModel):
    items: list[AppointmentHistoryItem]
    total: int
    limit: int
    offset: int
    has_more: bool


@router.get("", response_model=AppointmentHistoryPage)
def list_clinic_appointments(
    search: str | None = Query(default=None, max_length=100),
    status: AppointmentStatus | None = Query(default=None),
    appointment_date: date | None = Query(default=None, alias="date"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AppointmentHistoryPage:
    if current_user.role not in {UserRole.ADMIN, UserRole.RECEPTIONIST}:
        raise HTTPException(status_code=403, detail="Clinic staff access is required.")

    clinic = db.get(Clinic, current_user.clinic_id)
    try:
        clinic_zone = ZoneInfo(clinic.timezone if clinic else "UTC")
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=500, detail="Clinic timezone is invalid.") from exc

    patient = aliased(User)
    doctor_user = aliased(User)
    base = (
        select(Appointment, patient, DoctorProfile, doctor_user)
        .join(patient, patient.id == Appointment.patient_id)
        .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_profile_id)
        .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
    )
    filters: list[Any] = []
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Appointment.reference_code.ilike(term),
                patient.full_name.ilike(term),
                doctor_user.full_name.ilike(term),
            )
        )
    if status:
        filters.append(Appointment.status == status)
    if appointment_date:
        local_start = datetime.combine(appointment_date, time.min, tzinfo=clinic_zone)
        local_end = datetime.combine(
            appointment_date + timedelta(days=1), time.min, tzinfo=clinic_zone
        )
        filters.extend(
            [
                Appointment.appointment_at_utc >= local_start.astimezone(timezone.utc),
                Appointment.appointment_at_utc < local_end.astimezone(timezone.utc),
            ]
        )

    count_statement = select(func.count()).select_from(Appointment)
    if search and search.strip():
        count_statement = (
            select(func.count())
            .select_from(Appointment)
            .join(patient, patient.id == Appointment.patient_id)
            .join(DoctorProfile, DoctorProfile.id == Appointment.doctor_profile_id)
            .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
        )
    for condition in filters:
        base = base.where(condition)
        count_statement = count_statement.where(condition)

    total = db.scalar(count_statement) or 0
    rows = db.execute(
        base.order_by(Appointment.appointment_at_utc.desc(), Appointment.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items = [
        AppointmentHistoryItem(
            appointment_id=str(appointment.id),
            reference_code=appointment.reference_code,
            patient_name=patient_user.full_name,
            doctor_name=doctor_user_row.full_name,
            specialization=appointment.specialization,
            appointment_at_utc=appointment.appointment_at_utc,
            status=appointment.status.value,
            reason=appointment.reason,
            queue_number=appointment.queue_number,
        )
        for appointment, patient_user, _profile, doctor_user_row in rows
    ]
    return AppointmentHistoryPage(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )
