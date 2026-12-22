import re
from datetime import time
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.security import hash_password
from app.db.session import get_db
from app.models.audit_event import AuditEvent
from app.models.doctor import DoctorAvailability, DoctorProfile
from app.models.user import User, UserRole

router = APIRouter(prefix="/admin/doctors", tags=["Administration"])

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


class AvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday: int = Field(ge=0, le=6, description="Monday=0 through Sunday=6")
    start_time: time
    end_time: time
    slot_minutes: int = Field(default=30, ge=5, le=240)

    @model_validator(mode="after")
    def validate_time_order(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be later than start_time")
        return self


class DoctorCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone_number: str = Field(min_length=8, max_length=20)
    initial_password: str = Field(min_length=12, max_length=128)
    contact_verified_by_admin: bool
    specialization: str = Field(min_length=2, max_length=100)
    experience_years: int = Field(ge=0, le=80)
    consultation_fee: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    bio: str | None = Field(default=None, max_length=1000)
    availability: list[AvailabilityInput] = Field(min_length=1, max_length=14)


class AvailabilityResponse(BaseModel):
    weekday: int
    start_time: time
    end_time: time
    slot_minutes: int


class DoctorAdminResponse(BaseModel):
    doctor_profile_id: UUID
    user_id: UUID
    full_name: str
    email: str
    phone_number: str
    specialization: str
    experience_years: int
    consultation_fee: Decimal
    availability: list[AvailabilityResponse]
    is_active: bool


class DoctorStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: bool


class DoctorAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    availability: list[AvailabilityInput] = Field(min_length=1, max_length=14)


def _require_admin(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Administrator access is required.",
        )


def _check_availability_overlaps(
    availability: list[AvailabilityInput],
) -> None:
    by_day: dict[int, list[tuple[time, time]]] = {}

    for item in availability:
        by_day.setdefault(item.weekday, []).append(
            (item.start_time, item.end_time)
        )

    for day, intervals in by_day.items():
        intervals.sort(key=lambda interval: interval[0])

        for previous, current in zip(intervals, intervals[1:]):
            if current[0] < previous[1]:
                raise HTTPException(
                    status_code=422,
                    detail=f"Availability periods overlap on weekday {day}.",
                )


def _doctor_response(
    profile: DoctorProfile,
    user: User,
    availability: list[DoctorAvailability],
) -> DoctorAdminResponse:
    return DoctorAdminResponse(
        doctor_profile_id=profile.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        specialization=profile.specialization,
        experience_years=profile.experience_years,
        consultation_fee=profile.consultation_fee,
        availability=[
            AvailabilityResponse(
                weekday=item.weekday,
                start_time=item.start_time,
                end_time=item.end_time,
                slot_minutes=item.slot_minutes,
            )
            for item in availability
        ],
        is_active=profile.is_active and user.is_active,
    )


@router.post("", response_model=DoctorAdminResponse, status_code=201)
def create_doctor(
    payload: DoctorCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorAdminResponse:
    _require_admin(current_user)

    full_name = payload.full_name.strip()
    email = payload.email.strip().lower()
    phone_number = payload.phone_number.strip()
    specialization = payload.specialization.strip()

    if not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")

    if not PHONE_PATTERN.fullmatch(phone_number):
        raise HTTPException(
            status_code=422,
            detail="Enter a phone number in international format, such as +919876543210.",
        )

    if not payload.contact_verified_by_admin:
        raise HTTPException(
            status_code=422,
            detail="Confirm the doctor's contact details before creating the account.",
        )

    _check_availability_overlaps(payload.availability)

    existing_user = db.scalar(
        select(User.id).where(
            or_(
                func.lower(User.email) == email,
                User.phone_number == phone_number,
            )
        )
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="That email address or phone number is already in use.",
        )

    # Assign UUIDs before linking the rows; SQLAlchemy defaults are otherwise
    # applied during flush, which is too late for these foreign-key values.
    doctor_user_id = uuid4()
    doctor_profile_id = uuid4()

    doctor_user = User(
        id=doctor_user_id,
        full_name=full_name,
        email=email,
        phone_number=phone_number,
        hashed_password=hash_password(payload.initial_password),
        role=UserRole.DOCTOR,
        is_active=True,
        email_verified=True,
        phone_verified=True,
    )

    profile = DoctorProfile(
        id=doctor_profile_id,
        user_id=doctor_user_id,
        specialization=specialization,
        experience_years=payload.experience_years,
        consultation_fee=payload.consultation_fee,
        bio=payload.bio.strip() if payload.bio else None,
        is_active=True,
    )

    availability_rows = [
        DoctorAvailability(
            doctor_profile_id=doctor_profile_id,
            weekday=item.weekday,
            start_time=item.start_time,
            end_time=item.end_time,
            slot_minutes=item.slot_minutes,
            is_active=True,
        )
        for item in payload.availability
    ]

    try:
        # Materialize each parent before inserting rows with scalar foreign keys.
        db.add(doctor_user)
        db.flush()
        db.add(profile)
        db.flush()
        db.add_all(availability_rows)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="The doctor account or profile already exists.",
        )

    return _doctor_response(profile, doctor_user, availability_rows)


@router.get("", response_model=list[DoctorAdminResponse])
def list_admin_doctors(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DoctorAdminResponse]:
    if current_user.role not in {UserRole.ADMIN, UserRole.RECEPTIONIST}:
        raise HTTPException(status_code=403, detail="Clinic staff access is required.")

    statement = select(DoctorProfile, User)
    if is_active is not None:
        statement = statement.where(
            DoctorProfile.is_active.is_(is_active), User.is_active.is_(is_active)
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(User.full_name.ilike(term), User.email.ilike(term), DoctorProfile.specialization.ilike(term))
        )
    rows = db.execute(
        statement.join(User, User.id == DoctorProfile.user_id)
        .order_by(User.full_name)
        .limit(limit)
        .offset(offset)
    ).all()

    profile_ids = [profile.id for profile, _ in rows]
    availability_rows = db.scalars(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_profile_id.in_(profile_ids))
        .order_by(DoctorAvailability.weekday, DoctorAvailability.start_time)
    ).all() if profile_ids else []
    availability_by_profile: dict[UUID, list[DoctorAvailability]] = {}
    for availability in availability_rows:
        availability_by_profile.setdefault(availability.doctor_profile_id, []).append(availability)
    return [
        _doctor_response(profile, user, availability_by_profile.get(profile.id, []))
        for profile, user in rows
    ]


@router.put("/{doctor_profile_id}/availability", response_model=DoctorAdminResponse)
def update_doctor_availability(
    doctor_profile_id: UUID,
    payload: DoctorAvailabilityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorAdminResponse:
    _require_admin(current_user)
    profile = db.scalar(select(DoctorProfile).where(
        DoctorProfile.id == doctor_profile_id,
        DoctorProfile.clinic_id == current_user.clinic_id,
    ).with_for_update())
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor was not found.")
    user = db.get(User, profile.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Doctor account was not found.")
    _check_availability_overlaps(payload.availability)
    previous = db.scalars(select(DoctorAvailability).where(
        DoctorAvailability.doctor_profile_id == profile.id,
        DoctorAvailability.clinic_id == current_user.clinic_id,
    )).all()
    for row in previous:
        db.delete(row)
    db.flush()
    availability = [DoctorAvailability(
        clinic_id=current_user.clinic_id,
        doctor_profile_id=profile.id,
        weekday=item.weekday,
        start_time=item.start_time,
        end_time=item.end_time,
        slot_minutes=item.slot_minutes,
        is_active=True,
    ) for item in payload.availability]
    db.add_all(availability)
    db.add(AuditEvent(
        clinic_id=current_user.clinic_id, actor_user_id=current_user.id,
        action="doctor.availability.updated", resource_type="doctor_profile",
        resource_id=str(profile.id), outcome="success",
        request_id=db.info.get("request_id", str(uuid4())),
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The schedule could not be saved. Please retry.") from exc
    return _doctor_response(profile, user, availability)


@router.patch("/{doctor_profile_id}", response_model=DoctorAdminResponse)
def update_doctor_status(
    doctor_profile_id: UUID,
    payload: DoctorStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DoctorAdminResponse:
    _require_admin(current_user)
    profile = db.get(DoctorProfile, doctor_profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor was not found.")
    user = db.get(User, profile.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Doctor account was not found.")
    profile.is_active = payload.is_active
    user.is_active = payload.is_active
    db.commit()
    availability = db.scalars(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_profile_id == profile.id)
        .order_by(DoctorAvailability.weekday, DoctorAvailability.start_time)
    ).all()
    return _doctor_response(profile, user, availability)
