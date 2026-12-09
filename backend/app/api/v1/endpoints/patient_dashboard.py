from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/patient", tags=["Patient"])


class PatientProfileSummary(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone_number: str


class DashboardAppointment(BaseModel):
    id: UUID
    reference_code: str
    doctor_name: str
    specialization: str
    appointment_at_utc: datetime
    status: AppointmentStatus


class PatientDashboardStats(BaseModel):
    upcoming_appointments: int
    completed_visits_last_12_months: int


class PatientDashboardResponse(BaseModel):
    profile: PatientProfileSummary
    stats: PatientDashboardStats
    next_appointment: DashboardAppointment | None
    recent_appointments: list[DashboardAppointment]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _make_appointment_card(
    appointment: Appointment,
    doctor: User,
) -> DashboardAppointment:
    return DashboardAppointment(
        id=appointment.id,
        reference_code=appointment.reference_code,
        doctor_name=doctor.full_name,
        specialization=appointment.specialization,
        appointment_at_utc=_as_utc(appointment.appointment_at_utc),
        status=appointment.status,
    )


@router.get("/dashboard", response_model=PatientDashboardResponse)
def get_patient_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientDashboardResponse:
    if current_user.role != UserRole.PATIENT:
        raise HTTPException(
            status_code=403,
            detail="Patient account access is required.",
        )

    now_utc = datetime.now(timezone.utc)
    year_ago_utc = now_utc - timedelta(days=365)

    upcoming_statuses = [
        AppointmentStatus.BOOKED,
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.CHECKED_IN,
        AppointmentStatus.WAITING,
        AppointmentStatus.IN_CONSULTATION,
    ]

    upcoming_count = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.patient_id == current_user.id,
            Appointment.appointment_at_utc >= now_utc,
            Appointment.status.in_(upcoming_statuses),
        )
    ) or 0

    completed_count = db.scalar(
        select(func.count())
        .select_from(Appointment)
        .where(
            Appointment.patient_id == current_user.id,
            Appointment.status == AppointmentStatus.COMPLETED,
            Appointment.appointment_at_utc >= year_ago_utc,
            Appointment.appointment_at_utc < now_utc,
        )
    ) or 0

    doctor_user = User

    upcoming_rows = db.execute(
        select(Appointment, doctor_user)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
        .where(
            Appointment.patient_id == current_user.id,
            Appointment.appointment_at_utc >= now_utc,
            Appointment.status.in_(upcoming_statuses),
        )
        .order_by(Appointment.appointment_at_utc.asc())
    ).all()

    recent_rows = db.execute(
        select(Appointment, doctor_user)
        .join(
            DoctorProfile,
            DoctorProfile.id == Appointment.doctor_profile_id,
        )
        .join(doctor_user, doctor_user.id == DoctorProfile.user_id)
        .where(Appointment.patient_id == current_user.id)
        .order_by(Appointment.appointment_at_utc.desc())
        .limit(5)
    ).all()

    next_appointment = None
    if upcoming_rows:
        appointment, doctor = upcoming_rows[0]
        next_appointment = _make_appointment_card(appointment, doctor)

    return PatientDashboardResponse(
        profile=PatientProfileSummary(
            id=current_user.id,
            full_name=current_user.full_name,
            email=current_user.email,
            phone_number=current_user.phone_number,
        ),
        stats=PatientDashboardStats(
            upcoming_appointments=upcoming_count,
            completed_visits_last_12_months=completed_count,
        ),
        next_appointment=next_appointment,
        recent_appointments=[
            _make_appointment_card(appointment, doctor)
            for appointment, doctor in recent_rows
        ],
    )