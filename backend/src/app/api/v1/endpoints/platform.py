import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_platform_access_token, decode_access_token, hash_password, verify_password
from app.db.session import get_db, set_platform_scope, set_tenant_scope
from app.models.audit_event import AuditEvent
from app.models.clinic import Clinic
from app.models.clinic_invitation import ClinicInvitation
from app.models.doctor import DoctorProfile
from app.models.platform_admin import PlatformAdmin
from app.models.platform_audit_event import PlatformAuditEvent
from app.models.user import User, UserRole
from app.services.otp_delivery import send_invitation_email

router = APIRouter(prefix="/platform", tags=["ClinicFlow Platform"])
bearer = HTTPBearer(auto_error=False)


class PlatformLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class PlatformAdminResponse(BaseModel):
    id: UUID
    full_name: str
    email: str
    role: str = "platform_admin"


class PlatformLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: PlatformAdminResponse


class ClinicCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=160)
    registration_number: str = Field(min_length=3, max_length=80)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    phone_number: str = Field(min_length=8, max_length=20)
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    owner_email: str

    @field_validator("owner_email")
    @classmethod
    def valid_owner_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid owner email address.")
        return value


class ClinicStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(active|inactive|pending)$")


class ClinicDirectoryItem(BaseModel):
    id: UUID
    name: str
    slug: str
    registration_number: str | None
    city: str | None
    state: str | None
    phone_number: str | None
    owner_email: str | None
    timezone: str
    status: str
    doctor_count: int
    patient_count: int
    created_at: datetime
    invitation_sent: bool | None = None
    owner_setup_pending: bool = False


class ClinicDirectoryPage(BaseModel):
    items: list[ClinicDirectoryItem]
    total: int
    limit: int
    offset: int
    stats: dict[str, int]


class PlatformAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_admin_id: UUID | None
    action: str
    resource_type: str
    resource_id: str
    outcome: str
    request_id: str
    created_at: datetime


def get_current_platform_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> PlatformAdmin:
    unauthorized = HTTPException(status_code=401, detail="Platform administrator sign-in is required.")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        claims = decode_access_token(credentials.credentials)
        if claims.get("scope") != "platform_admin":
            raise unauthorized
        admin_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        raise unauthorized
    admin = db.get(PlatformAdmin, admin_id)
    if admin is None or not admin.is_active:
        raise unauthorized
    set_platform_scope(db, True)
    return admin


@router.post("/auth/login", response_model=PlatformLoginResponse)
def platform_login(payload: PlatformLoginRequest, db: Session = Depends(get_db)) -> PlatformLoginResponse:
    admin = db.scalar(select(PlatformAdmin).where(func.lower(PlatformAdmin.email) == payload.email))
    if admin is None or not admin.is_active or not verify_password(payload.password, admin.hashed_password):
        db.add(PlatformAuditEvent(
            actor_admin_id=admin.id if admin else None, action="platform.login_failed",
            resource_type="platform_admin", resource_id=str(admin.id) if admin else "unknown",
            outcome="denied", request_id=str(uuid4()),
        ))
        db.commit()
        raise HTTPException(status_code=401, detail="The platform sign-in details are incorrect.")
    db.add(PlatformAuditEvent(
        actor_admin_id=admin.id, action="platform.login_succeeded",
        resource_type="platform_admin", resource_id=str(admin.id),
        outcome="success", request_id=str(uuid4()),
    ))
    db.commit()
    return PlatformLoginResponse(
        access_token=create_platform_access_token(str(admin.id)),
        user=PlatformAdminResponse(id=admin.id, full_name=admin.full_name, email=admin.email),
    )


def _slug_for(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:52] or "clinic"
    return f"{base}-{secrets.token_hex(3)}"


def _token_digest(token: str) -> str:
    return hashlib.sha256((settings.otp_pepper.get_secret_value() + token).encode("utf-8")).hexdigest()


@router.get("/clinics", response_model=ClinicDirectoryPage)
def list_platform_clinics(
    search: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, pattern="^(active|pending|inactive)$"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    db: Session = Depends(get_db),
    _admin: PlatformAdmin = Depends(get_current_platform_admin),
) -> ClinicDirectoryPage:
    set_platform_scope(db, True)
    statement = select(Clinic)
    count_statement = select(func.count()).select_from(Clinic)
    if search and search.strip():
        term = f"%{search.strip()}%"
        predicate = or_(Clinic.name.ilike(term), Clinic.slug.ilike(term), Clinic.city.ilike(term))
        statement = statement.where(predicate)
        count_statement = count_statement.where(predicate)
    if status:
        predicate = Clinic.status == status
        statement = statement.where(predicate)
        count_statement = count_statement.where(predicate)
    total = db.scalar(count_statement) or 0
    status_counts = dict(db.execute(select(Clinic.status, func.count(Clinic.id)).group_by(Clinic.status)).all())
    clinics = db.scalars(statement.order_by(Clinic.created_at.desc()).limit(limit).offset(offset)).all()
    clinic_ids = [clinic.id for clinic in clinics]
    doctors = dict(db.execute(
        select(DoctorProfile.clinic_id, func.count(DoctorProfile.id))
        .where(DoctorProfile.clinic_id.in_(clinic_ids), DoctorProfile.is_active.is_(True))
        .group_by(DoctorProfile.clinic_id)
    ).all()) if clinic_ids else {}
    patients = dict(db.execute(
        select(User.clinic_id, func.count(User.id))
        .where(User.clinic_id.in_(clinic_ids), User.role == UserRole.PATIENT)
        .group_by(User.clinic_id)
    ).all()) if clinic_ids else {}
    owner_invites = db.execute(select(
        ClinicInvitation.clinic_id, ClinicInvitation.email, ClinicInvitation.accepted_at,
    ).where(ClinicInvitation.clinic_id.in_(clinic_ids), ClinicInvitation.role == UserRole.ADMIN.value)).all() if clinic_ids else []
    pending_owners = {(cid, email.lower()) for cid, email, accepted in owner_invites if accepted is None}
    accepted_owners = {(cid, email.lower()) for cid, email, accepted in owner_invites if accepted is not None}
    return ClinicDirectoryPage(
        items=[ClinicDirectoryItem(
            id=clinic.id, name=clinic.name, slug=clinic.slug,
            registration_number=clinic.registration_number, city=clinic.city,
            state=clinic.state, phone_number=clinic.phone_number,
            owner_email=clinic.owner_email, timezone=clinic.timezone,
            status=clinic.status, doctor_count=doctors.get(clinic.id, 0),
            patient_count=patients.get(clinic.id, 0), created_at=clinic.created_at,
            owner_setup_pending=clinic.status == "pending" or bool(clinic.owner_email and
                (clinic.id, clinic.owner_email.lower()) in pending_owners - accepted_owners),
        ) for clinic in clinics],
        total=total, limit=limit, offset=offset,
        stats={"total": sum(status_counts.values()), "active": status_counts.get("active", 0), "pending": status_counts.get("pending", 0), "inactive": status_counts.get("inactive", 0)},
    )


@router.get("/activity", response_model=list[PlatformAuditResponse])
def list_platform_activity(
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = Query(default=None),
    action: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    _admin: PlatformAdmin = Depends(get_current_platform_admin),
) -> list[PlatformAuditResponse]:
    statement = select(PlatformAuditEvent)
    if before is not None:
        statement = statement.where(PlatformAuditEvent.created_at < before)
    if action:
        statement = statement.where(PlatformAuditEvent.action == action)
    rows = db.scalars(statement.order_by(PlatformAuditEvent.created_at.desc(), PlatformAuditEvent.id.desc()).limit(limit)).all()
    return [PlatformAuditResponse.model_validate(row) for row in rows]


@router.post("/clinics", response_model=ClinicDirectoryItem, status_code=201)
def create_platform_clinic(
    payload: ClinicCreateRequest,
    db: Session = Depends(get_db),
    admin: PlatformAdmin = Depends(get_current_platform_admin),
) -> ClinicDirectoryItem:
    set_platform_scope(db, True)
    clinic = Clinic(
        id=uuid4(), name=payload.name.strip(), slug=_slug_for(payload.name),
        registration_number=payload.registration_number.strip(), city=payload.city.strip(),
        state=payload.state.strip(), phone_number=payload.phone_number.strip(),
        owner_email=payload.owner_email, timezone=payload.timezone.strip(),
        status="pending", is_active=False,
    )
    token = secrets.token_urlsafe(32)
    invitation = ClinicInvitation(
        id=uuid4(), clinic_id=clinic.id, email=payload.owner_email,
        role=UserRole.ADMIN.value, token_hash=_token_digest(token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=72),
    )
    db.add(clinic)
    try:
        # Persist the parent clinic before its invitation and tenant audit rows.
        db.flush()
        set_tenant_scope(db, clinic.id)
        db.add(invitation)
        db.add(AuditEvent(
            clinic_id=clinic.id, action="clinic.created", resource_type="clinic",
            resource_id=str(clinic.id), outcome="success", request_id=str(uuid4()),
        ))
        db.add(PlatformAuditEvent(
            actor_admin_id=admin.id, action="clinic.created", resource_type="clinic",
            resource_id=str(clinic.id), outcome="success", request_id=str(uuid4()),
        ))
        db.commit()
        db.refresh(clinic)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A clinic with that registration number already exists.") from exc

    invite_url = f"{settings.frontend_base_url.rstrip('/')}/?screen=accept-invitation&token={token}"
    invite_sent = True
    try:
        send_invitation_email(payload.owner_email, clinic.name, "Clinic Admin", invite_url)
    except Exception:
        invite_sent = False

    return ClinicDirectoryItem(
        id=clinic.id, name=clinic.name, slug=clinic.slug,
        registration_number=clinic.registration_number, city=clinic.city,
        state=clinic.state, phone_number=clinic.phone_number,
        owner_email=clinic.owner_email, timezone=clinic.timezone,
        status=clinic.status, doctor_count=0, patient_count=0, created_at=clinic.created_at,
        invitation_sent=invite_sent, owner_setup_pending=True,
    )


@router.patch("/clinics/{clinic_id}/status", response_model=ClinicDirectoryItem)
def update_platform_clinic_status(
    clinic_id: UUID,
    payload: ClinicStatusRequest,
    db: Session = Depends(get_db),
    _admin: PlatformAdmin = Depends(get_current_platform_admin),
) -> ClinicDirectoryItem:
    set_platform_scope(db, True)
    clinic = db.get(Clinic, clinic_id, with_for_update=True)
    if clinic is None:
        raise HTTPException(status_code=404, detail="Clinic not found.")
    invitations = []
    if clinic.owner_email:
        invitations = db.scalars(select(ClinicInvitation).where(
            ClinicInvitation.clinic_id == clinic.id,
            func.lower(ClinicInvitation.email) == clinic.owner_email.lower(),
            ClinicInvitation.role == UserRole.ADMIN.value,
        )).all()
    owner_pending = bool(invitations and not any(invite.accepted_at for invite in invitations))
    if payload.status == "active" and (clinic.status == "pending" or owner_pending):
        raise HTTPException(status_code=409, detail="The clinic owner must accept the invitation first.")
    if payload.status == "pending" and not (clinic.status == "inactive" and owner_pending):
        raise HTTPException(status_code=409, detail="Only an inactive clinic awaiting owner setup can resume onboarding.")
    clinic.status = payload.status
    clinic.is_active = payload.status == "active"
    db.add(PlatformAuditEvent(
        actor_admin_id=_admin.id, action=f"clinic.{payload.status}",
        resource_type="clinic", resource_id=str(clinic.id),
        outcome="success", request_id=str(uuid4()),
    ))
    db.commit()
    return ClinicDirectoryItem(
        id=clinic.id, name=clinic.name, slug=clinic.slug,
        registration_number=clinic.registration_number, city=clinic.city,
        state=clinic.state, phone_number=clinic.phone_number,
        owner_email=clinic.owner_email, timezone=clinic.timezone,
        status=clinic.status, doctor_count=0, patient_count=0, created_at=clinic.created_at,
        owner_setup_pending=clinic.status == "pending" or owner_pending,
    )
