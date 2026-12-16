import re
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.contacts import normalize_phone_number
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db, set_auth_lookup, set_tenant_scope
from app.models.user import User
from app.models.clinic import Clinic
from app.models.audit_event import AuditEvent

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    phone_number: str
    role: str
    email_verified: bool
    phone_verified: bool


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


def _normalize_identifier(identifier: str) -> tuple[str, str]:
    value = identifier.strip()

    if "@" in value:
        value = value.lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise HTTPException(status_code=422, detail="Enter a valid email address.")
        return "email", value

    try:
        value = normalize_phone_number(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid email or phone number, such as +919515336075.",
        ) from exc

    return "phone", value


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    try:
        claims = decode_access_token(credentials.credentials)
        user_id = UUID(claims["sub"])
        token_clinic_id = UUID(claims["clinic_id"])
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        raise unauthorized

    # Set the scope before the first tenant-owned query. The signed token is
    # the source of scope; callers cannot choose a clinic in request data.
    set_tenant_scope(db, token_clinic_id)
    user = db.get(User, user_id)
    if (user is None or user.clinic_id != token_clinic_id or not user.is_active
            or claims.get("ver", 0) != user.token_version):
        raise unauthorized

    clinic = db.get(Clinic, user.clinic_id)
    if clinic is None or not clinic.is_active:
        raise unauthorized

    supplied_request_id = request.headers.get("x-request-id", "")
    request_id = (
        supplied_request_id
        if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_request_id)
        else str(uuid4())
    )
    set_tenant_scope(db, user.clinic_id, actor_user_id=user.id, request_id=request_id)

    return user


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    channel, identifier = _normalize_identifier(payload.identifier)
    set_auth_lookup(db, True)

    if channel == "email":
        user = db.scalar(
            select(User).where(func.lower(User.email) == identifier)
        )
    else:
        user = db.scalar(
            select(User).where(User.phone_number == identifier)
        )

    set_auth_lookup(db, False)

    invalid_credentials = HTTPException(
        status_code=401,
        detail="The sign-in details are incorrect or the account is inactive.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if (
        user is None
        or not user.is_active
        or not getattr(user, f"{channel}_verified", False)
    ):
        if user is not None:
            set_tenant_scope(db, user.clinic_id)
            db.add(
                AuditEvent(
                    clinic_id=user.clinic_id,
                    action="auth.login_failed",
                    resource_type="user",
                    resource_id=str(user.id),
                    outcome="denied",
                    request_id=str(uuid4()),
                )
            )
            db.commit()
        raise invalid_credentials

    if not verify_password(payload.password, user.hashed_password):
        set_tenant_scope(db, user.clinic_id)
        db.add(
            AuditEvent(
                clinic_id=user.clinic_id,
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                outcome="denied",
                request_id=str(uuid4()),
            )
        )
        db.commit()
        raise invalid_credentials

    supplied_request_id = request.headers.get("x-request-id", "")
    request_id = (
        supplied_request_id
        if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied_request_id)
        else str(uuid4())
    )
    set_tenant_scope(db, user.clinic_id, actor_user_id=user.id, request_id=request_id)
    db.add(
        AuditEvent(
            clinic_id=user.clinic_id,
            actor_user_id=user.id,
            action="auth.login_succeeded",
            resource_type="user",
            resource_id=str(user.id),
            request_id=request_id,
        )
    )
    db.commit()

    return LoginResponse(
        access_token=create_access_token(str(user.id), str(user.clinic_id), user.token_version),
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    full_name = payload.full_name.strip()
    if len(full_name) < 2:
        raise HTTPException(status_code=422, detail="Enter a name with at least two characters.")
    current_user.full_name = full_name
    db.commit()
    db.refresh(current_user)
    return UserResponse.model_validate(current_user)


@router.patch("/me/password", status_code=204)
def change_my_password(
    payload: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="The current password is incorrect.")
    if verify_password(payload.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=422,
            detail="Choose a new password that differs from your current password.",
        )

    current_user.hashed_password = hash_password(payload.new_password)
    current_user.token_version += 1
    db.add(
        AuditEvent(
            clinic_id=current_user.clinic_id,
            actor_user_id=current_user.id,
            action="auth.password_changed",
            resource_type="user",
            resource_id=str(current_user.id),
            request_id=db.info.get("request_id", str(uuid4())),
            outcome="success",
        )
    )
    db.commit()
