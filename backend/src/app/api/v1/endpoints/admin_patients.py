from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, UserRole

router = APIRouter(prefix="/admin/patients", tags=["Administration"])


class PatientDirectoryItem(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone_number: str
    is_active: bool
    created_at: datetime
    last_visit_at: datetime | None


class PatientDirectoryPage(BaseModel):
    items: list[PatientDirectoryItem]
    total: int
    limit: int
    offset: int
    has_more: bool


@router.get("", response_model=PatientDirectoryPage)
def list_clinic_patients(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientDirectoryPage:
    if current_user.role not in {UserRole.ADMIN, UserRole.RECEPTIONIST}:
        raise HTTPException(status_code=403, detail="Clinic staff access is required.")

    completed_visits = (
        select(
            Appointment.patient_id.label("patient_id"),
            func.max(func.coalesce(Appointment.completed_at_utc, Appointment.appointment_at_utc)).label("last_visit_at"),
        )
        .where(
            Appointment.clinic_id == current_user.clinic_id,
            Appointment.status == AppointmentStatus.COMPLETED,
        )
        .group_by(Appointment.patient_id)
        .subquery()
    )
    statement = (
        select(User, completed_visits.c.last_visit_at)
        .outerjoin(completed_visits, completed_visits.c.patient_id == User.id)
        .where(
            User.clinic_id == current_user.clinic_id,
            User.role == UserRole.PATIENT,
        )
    )
    count_statement = select(func.count(User.id)).where(
        User.clinic_id == current_user.clinic_id,
        User.role == UserRole.PATIENT,
    )

    if search and search.strip():
        term = f"%{search.strip()}%"
        condition = or_(
            User.full_name.ilike(term),
            User.email.ilike(term),
            User.phone_number.ilike(term),
        )
        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
        count_statement = count_statement.where(User.is_active.is_(is_active))

    total = db.scalar(count_statement) or 0
    rows = db.execute(
        statement.order_by(User.created_at.desc(), User.id).limit(limit).offset(offset)
    ).all()
    items = [
        PatientDirectoryItem(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone_number=user.phone_number,
            is_active=user.is_active,
            created_at=user.created_at,
            last_visit_at=last_visit_at,
        )
        for user, last_visit_at in rows
    ]
    return PatientDirectoryPage(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
    )
