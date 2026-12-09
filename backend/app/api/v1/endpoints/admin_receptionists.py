import re
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.security import hash_password
from app.db.session import get_db
from app.models.user import User, UserRole

router = APIRouter(prefix="/admin/receptionists", tags=["Administration"])

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


class ReceptionistCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone_number: str = Field(min_length=8, max_length=20)
    initial_password: str = Field(min_length=12, max_length=128)
    contact_verified_by_admin: bool


class ReceptionistResponse(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone_number: str
    is_active: bool


class ReceptionistStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: bool


def _require_admin(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Administrator access is required.",
        )


@router.post("", response_model=ReceptionistResponse, status_code=201)
def create_receptionist(
    payload: ReceptionistCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReceptionistResponse:
    _require_admin(current_user)

    full_name = payload.full_name.strip()
    email = payload.email.strip().lower()
    phone_number = payload.phone_number.strip()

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
            detail="Confirm the receptionist's contact details before creating the account.",
        )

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

    receptionist = User(
        id=uuid4(),
        full_name=full_name,
        email=email,
        phone_number=phone_number,
        hashed_password=hash_password(payload.initial_password),
        role=UserRole.RECEPTIONIST,
        is_active=True,
        email_verified=True,
        phone_verified=True,
    )

    db.add(receptionist)

    try:
        db.commit()
        db.refresh(receptionist)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That email address or phone number is already in use.",
        )

    return ReceptionistResponse(
        id=receptionist.id,
        full_name=receptionist.full_name,
        email=receptionist.email,
        phone_number=receptionist.phone_number,
        is_active=receptionist.is_active,
    )


@router.get("", response_model=list[ReceptionistResponse])
def list_receptionists(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ReceptionistResponse]:
    _require_admin(current_user)

    statement = select(User).where(User.role == UserRole.RECEPTIONIST)
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(
            or_(User.full_name.ilike(term), User.email.ilike(term), User.phone_number.ilike(term))
        )
    users = db.scalars(
        statement.order_by(User.full_name).limit(limit).offset(offset)
    ).all()

    return [
        ReceptionistResponse(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone_number=user.phone_number,
            is_active=user.is_active,
        )
        for user in users
    ]


@router.patch("/{user_id}", response_model=ReceptionistResponse)
def update_receptionist_status(
    user_id: UUID,
    payload: ReceptionistStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReceptionistResponse:
    _require_admin(current_user)
    user = db.scalar(
        select(User).where(User.id == user_id, User.role == UserRole.RECEPTIONIST)
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Receptionist was not found.")
    user.is_active = payload.is_active
    db.commit()
    return ReceptionistResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        is_active=user.is_active,
    )
