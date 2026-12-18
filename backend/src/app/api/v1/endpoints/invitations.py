import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import get_db, set_auth_lookup, set_tenant_scope
from app.models.audit_event import AuditEvent
from app.models.clinic import Clinic
from app.models.clinic_invitation import ClinicInvitation
from app.models.doctor import DoctorProfile
from app.models.user import User, UserRole
from app.services.otp_delivery import send_invitation_email

router = APIRouter(tags=["Clinic Invitations"])
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def _digest(token: str) -> str:
    return hashlib.sha256((settings.otp_pepper.get_secret_value() + token).encode("utf-8")).hexdigest()


class InvitationInfo(BaseModel):
    clinic_name: str
    email: str
    role: str
    expires_at: datetime
    valid: bool


class InvitationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=200)
    full_name: str = Field(min_length=2, max_length=120)
    phone_number: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=12, max_length=128)
    specialization: str | None = Field(default=None, max_length=100)


class InvitationAcceptResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, str]


class StaffInvitationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    role: str = Field(pattern="^(admin|doctor|receptionist)$")
    specialization: str | None = Field(default=None, max_length=100)


class StaffInvitationResponse(BaseModel):
    id: UUID
    email: str
    role: str
    expires_at: datetime
    delivery_sent: bool


class PendingInvitationItem(BaseModel):
    id: UUID
    email: str
    role: str
    expires_at: datetime
    accepted_at: datetime | None


class StaffItem(BaseModel):
    id: UUID
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class StaffRoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(admin|doctor|receptionist)$")
    specialization: str | None = Field(default=None, max_length=100)


def _admin(user: User) -> None:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Clinic administrator access is required.")


@router.get("/auth/invitations/{token}", response_model=InvitationInfo)
def inspect_invitation(token: str, db: Session = Depends(get_db)) -> InvitationInfo:
    set_auth_lookup(db, True)
    invitation = db.scalar(select(ClinicInvitation).where(ClinicInvitation.token_hash == _digest(token)))
    set_auth_lookup(db, False)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation link is invalid or has already been used.")
    clinic = db.get(Clinic, invitation.clinic_id)
    if clinic is None:
        raise HTTPException(status_code=404, detail="The clinic for this invitation was not found.")
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    valid = invitation.accepted_at is None and expires_at > datetime.now(timezone.utc)
    return InvitationInfo(clinic_name=clinic.name, email=invitation.email, role=invitation.role, expires_at=expires_at, valid=valid)


@router.post("/auth/invitations/accept", response_model=InvitationAcceptResponse)
def accept_invitation(payload: InvitationAcceptRequest, db: Session = Depends(get_db)) -> InvitationAcceptResponse:
    set_auth_lookup(db, True)
    invitation = db.scalar(select(ClinicInvitation).where(ClinicInvitation.token_hash == _digest(payload.token)))
    set_auth_lookup(db, False)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation link is invalid or has already been used.")
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if invitation.accepted_at is not None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="This invitation has expired or was already accepted.")
    try:
        role = UserRole(invitation.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="This invitation has an invalid role.") from exc
    if not PHONE_RE.fullmatch(payload.phone_number.strip()):
        raise HTTPException(status_code=422, detail="Use international phone format, for example +919876543210.")
    clinic = db.get(Clinic, invitation.clinic_id, with_for_update=True)
    if clinic is None:
        raise HTTPException(status_code=404, detail="The clinic for this invitation was not found.")
    if clinic.status == "inactive" or (clinic.status == "active" and not clinic.is_active):
        raise HTTPException(status_code=403, detail="This clinic is inactive. Contact the platform administrator.")
    if clinic.status == "pending" and not (
        role == UserRole.ADMIN and clinic.owner_email
        and invitation.email.lower() == clinic.owner_email.lower()
    ):
        raise HTTPException(status_code=403, detail="The clinic owner must complete setup first.")
    if role == UserRole.DOCTOR and not (payload.specialization or "").strip():
        raise HTTPException(status_code=422, detail="Enter the doctor's specialization.")

    set_auth_lookup(db, True)
    duplicate = db.scalar(select(User.id).where(or_(func.lower(User.email) == invitation.email.lower(), User.phone_number == payload.phone_number.strip())))
    set_auth_lookup(db, False)
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="This email address or phone number already has an account.")

    clinic_id = invitation.clinic_id
    user = User(
        id=uuid4(), clinic_id=clinic_id, full_name=payload.full_name.strip(),
        email=invitation.email.lower(), phone_number=payload.phone_number.strip(),
        hashed_password=hash_password(payload.password), role=role,
        is_active=True, email_verified=True, phone_verified=False,
    )
    set_tenant_scope(db, clinic_id, actor_user_id=user.id, request_id=str(uuid4()))
    db.add(user)
    db.flush()
    if role == UserRole.DOCTOR:
        db.add(DoctorProfile(
            id=uuid4(), clinic_id=clinic_id, user_id=user.id,
            specialization=payload.specialization.strip(), experience_years=0,
            consultation_fee=0, is_active=True,
        ))
    # Materialize the user before the audit row references its user_id.
    # SQLAlchemy does not infer ORM unit-of-work ordering from scalar IDs alone.
    db.flush()
    invitation.accepted_at = datetime.now(timezone.utc)
    if clinic.status == "pending" and role == UserRole.ADMIN:
        clinic.is_active = True
        clinic.status = "active"
    db.add(AuditEvent(
        clinic_id=clinic_id, actor_user_id=user.id, action="invitation.accepted",
        resource_type="user", resource_id=str(user.id), outcome="success",
        request_id=db.info.get("request_id", str(uuid4())),
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The account could not be created because its email or phone is already used.") from exc
    return InvitationAcceptResponse(
        access_token=create_access_token(str(user.id), str(clinic_id)),
        user={"id": str(user.id), "full_name": user.full_name, "email": user.email, "phone_number": user.phone_number, "role": role.value},
    )


@router.post("/admin/invitations", response_model=StaffInvitationResponse, status_code=201)
def create_staff_invitation(
    payload: StaffInvitationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StaffInvitationResponse:
    _admin(current_user)
    email = payload.email.strip().lower()
    if not EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if payload.role == "doctor" and not (payload.specialization or "").strip():
        raise HTTPException(status_code=422, detail="Enter the doctor's specialization.")
    set_auth_lookup(db, True)
    existing = db.scalar(select(User.id).where(func.lower(User.email) == email))
    set_auth_lookup(db, False)
    if existing is not None:
        raise HTTPException(status_code=409, detail="This email address already has a ClinicFlow account.")

    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=72)
    invitation = ClinicInvitation(
        id=uuid4(), clinic_id=current_user.clinic_id, email=email, role=payload.role,
        token_hash=_digest(token), specialization=payload.specialization.strip() if payload.specialization else None,
        expires_at=expires_at, created_by_user_id=current_user.id,
    )
    db.add(invitation)
    try:
        db.commit()
        db.refresh(invitation)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An invitation for this email could not be created.") from exc
    clinic = db.get(Clinic, current_user.clinic_id)
    invite_url = f"{settings.frontend_base_url.rstrip('/')}/?screen=accept-invitation&token={token}"
    sent = True
    try:
        send_invitation_email(email, clinic.name if clinic else "your clinic", payload.role.replace("_", " ").title(), invite_url)
    except Exception:
        sent = False
    return StaffInvitationResponse(id=invitation.id, email=invitation.email, role=invitation.role, expires_at=expires_at, delivery_sent=sent)


@router.get("/admin/invitations", response_model=list[PendingInvitationItem])
def list_staff_invitations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PendingInvitationItem]:
    _admin(current_user)
    rows = db.scalars(
        select(ClinicInvitation)
        .order_by(ClinicInvitation.created_at.desc())
        .limit(50)
    ).all()
    return [PendingInvitationItem(id=row.id, email=row.email, role=row.role, expires_at=row.expires_at, accepted_at=row.accepted_at) for row in rows]


@router.get("/admin/staff", response_model=list[StaffItem])
def list_clinic_staff(
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=10000),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[StaffItem]:
    _admin(current_user)
    statement = select(User).where(User.role.in_([UserRole.ADMIN, UserRole.DOCTOR, UserRole.RECEPTIONIST]))
    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(User.full_name.ilike(term), User.email.ilike(term)))
    users = db.scalars(statement.order_by(User.full_name).limit(limit).offset(offset)).all()
    return [StaffItem(id=user.id, full_name=user.full_name, email=user.email, role=user.role.value, is_active=user.is_active, created_at=user.created_at) for user in users]


@router.patch("/admin/staff/{user_id}/role", response_model=StaffItem)
def update_staff_role(
    user_id: UUID,
    payload: StaffRoleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StaffItem:
    _admin(current_user)
    if user_id == current_user.id:
        raise HTTPException(status_code=409, detail="You cannot change your own clinic role.")
    member = db.get(User, user_id)
    if member is None or member.role == UserRole.PATIENT:
        raise HTTPException(status_code=404, detail="Clinic staff member not found.")
    new_role = UserRole(payload.role)
    if member.role == UserRole.ADMIN and new_role != UserRole.ADMIN:
        admin_count = db.scalar(select(func.count(User.id)).where(User.role == UserRole.ADMIN, User.is_active.is_(True))) or 0
        if admin_count <= 1:
            raise HTTPException(status_code=409, detail="The clinic must keep at least one active administrator.")
    profile = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == member.id))
    if new_role == UserRole.DOCTOR:
        if not (payload.specialization or (profile.specialization if profile else "")).strip():
            raise HTTPException(status_code=422, detail="Enter the doctor's specialization.")
        if profile is None:
            profile = DoctorProfile(user_id=member.id, specialization=payload.specialization.strip(), experience_years=0, consultation_fee=0, is_active=True)
            db.add(profile)
        else:
            profile.specialization = payload.specialization.strip() if payload.specialization else profile.specialization
            profile.is_active = True
    elif profile is not None:
        profile.is_active = False
    member.role = new_role
    db.commit()
    db.refresh(member)
    return StaffItem(id=member.id, full_name=member.full_name, email=member.email, role=member.role.value, is_active=member.is_active, created_at=member.created_at)


class StaffStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: bool


@router.patch("/admin/staff/{user_id}/status", response_model=StaffItem)
def update_staff_status(
    user_id: UUID,
    payload: StaffStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StaffItem:
    _admin(current_user)
    if user_id == current_user.id and not payload.is_active:
        raise HTTPException(status_code=409, detail="You cannot deactivate your own clinic account.")
    member = db.get(User, user_id)
    if member is None or member.role == UserRole.PATIENT:
        raise HTTPException(status_code=404, detail="Clinic staff member not found.")
    if member.role == UserRole.ADMIN and not payload.is_active:
        admin_count = db.scalar(select(func.count(User.id)).where(User.role == UserRole.ADMIN, User.is_active.is_(True))) or 0
        if admin_count <= 1:
            raise HTTPException(status_code=409, detail="The clinic must keep at least one active administrator.")
    member.is_active = payload.is_active
    db.commit()
    return StaffItem(id=member.id, full_name=member.full_name, email=member.email, role=member.role.value, is_active=member.is_active, created_at=member.created_at)
