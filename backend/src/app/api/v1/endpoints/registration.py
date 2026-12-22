import hashlib
import hmac
import logging
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import LoginResponse, UserResponse
from app.core.config import settings
from app.core.contacts import normalize_phone_number
from app.core.security import create_access_token, hash_password
from app.db.session import get_db, set_auth_lookup, set_tenant_scope
from app.models.otp_challenge import EmailOtpChallenge
from app.models.pending_registration import PendingRegistration
from app.models.user import User, UserRole
from app.models.clinic import Clinic
from app.services.otp_coordination import try_lock_otp_delivery
from app.services.otp_delivery import send_email_otp, send_sms_otp, verify_sms_otp

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

PURPOSE = "registration"
CODE_LIFETIME_SECONDS = 10 * 60
PENDING_LIFETIME_SECONDS = 30 * 60
RESEND_COOLDOWN_SECONDS = 60
MAX_SENDS_PER_HOUR = 5
MAX_CODE_ATTEMPTS = 5

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

GENERIC_MESSAGE = "Verification code sent. Enter it below to finish creating your account."
INVALID_CODE_MESSAGE = "The verification code is invalid or expired."


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone_number: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["patient"] = "patient"
    clinic_slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    verification_channel: Literal["email", "phone"]


class RegistrationContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["email", "phone"]
    contact: str = Field(min_length=3, max_length=254)
    clinic_slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class RegistrationVerifyRequest(RegistrationContactRequest):
    code: str = Field(pattern=r"^\d{6}$")


class RegistrationMessage(BaseModel):
    message: str


class PublicClinicResponse(BaseModel):
    name: str
    slug: str


def _normalize_contact(channel: str, contact: str) -> str:
    value = contact.strip()

    if channel == "email":
        value = value.lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise HTTPException(status_code=422, detail="Enter a valid email address.")
        return value

    try:
        return normalize_phone_number(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid phone number, such as +919876543210.",
        ) from exc


def _pepper() -> bytes:
    return settings_otp_pepper()


def settings_otp_pepper() -> bytes:
    value = settings.otp_pepper.get_secret_value()
    if len(value) < 32:
        raise RuntimeError("OTP_PEPPER must contain at least 32 characters.")
    return value.encode("utf-8")


def _recipient_hash(channel: str, contact: str) -> str:
    value = f"{channel}:{contact}".encode("utf-8")
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()


def _code_digest(challenge_id: str, recipient_hash: str, code: str) -> str:
    value = f"{PURPOSE}:{challenge_id}:{recipient_hash}:{code}".encode("utf-8")
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()


def _created_at_epoch(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def _is_rate_limited(
    db: Session,
    recipient_hash: str,
    now: int,
) -> bool:
    recent = db.scalars(
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.recipient_hash == recipient_hash,
            EmailOtpChallenge.purpose == PURPOSE,
        )
        .order_by(EmailOtpChallenge.created_at.desc())
        .limit(MAX_SENDS_PER_HOUR)
    ).all()

    epochs = [_created_at_epoch(item.created_at) for item in recent]

    if epochs and now - epochs[0] < RESEND_COOLDOWN_SECONDS:
        return True

    return sum(now - created_at < 3600 for created_at in epochs) >= MAX_SENDS_PER_HOUR


def _send_registration_code(
    db: Session,
    channel: str,
    contact: str,
) -> str:
    now = int(time.time())

    # Each registration route sets tenant scope after resolving its clinic.
    recipient_hash = _recipient_hash(channel, contact)

    if not try_lock_otp_delivery(db, PURPOSE, recipient_hash) or _is_rate_limited(db, recipient_hash, now):
        return "rate_limited"

    challenge_id = str(uuid4())
    code = f"{secrets.randbelow(1_000_000):06d}"

    try:
        if channel == "email":
            send_email_otp(contact, code)
            digest = _code_digest(challenge_id, recipient_hash, code)
        else:
            # Twilio owns the SMS code. This random digest only records a
            # local send event so the API can enforce its resend cooldown.
            send_sms_otp(contact)
            random_value = secrets.token_bytes(32)
            digest = hmac.new(
                _pepper(),
                b"twilio-send-record:" + random_value,
                hashlib.sha256,
            ).hexdigest()
    except Exception:
        logger.error("Registration verification code could not be sent.")
        return "delivery_failed"

    previous = db.scalars(
        select(EmailOtpChallenge).where(
            EmailOtpChallenge.recipient_hash == recipient_hash,
            EmailOtpChallenge.purpose == PURPOSE,
            EmailOtpChallenge.consumed_at_epoch.is_(None),
        )
    ).all()

    for item in previous:
        item.consumed_at_epoch = now

    db.add(
        EmailOtpChallenge(
            id=challenge_id,
            recipient_hash=recipient_hash,
            purpose=PURPOSE,
            code_digest=digest,
            expires_at_epoch=now + CODE_LIFETIME_SECONDS,
            attempts=0,
        )
    )
    return "sent"


def _find_pending(
    db: Session,
    channel: str,
    contact: str,
    now: int,
    *,
    for_update: bool = False,
) -> PendingRegistration | None:
    column = (
        PendingRegistration.email
        if channel == "email"
        else PendingRegistration.phone_number
    )

    statement = (
        select(PendingRegistration)
        .where(
            column == contact,
            PendingRegistration.verification_channel == channel,
            PendingRegistration.expires_at_epoch > now,
        )
        .order_by(PendingRegistration.created_at.desc())
    )
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def _verify_email_code(
    db: Session,
    contact: str,
    code: str,
) -> bool:
    recipient_hash = _recipient_hash("email", contact)
    # Hold the code lock until the registration transaction commits.
    challenge = db.scalar(
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.recipient_hash == recipient_hash,
            EmailOtpChallenge.purpose == PURPOSE,
            EmailOtpChallenge.consumed_at_epoch.is_(None),
        )
        .order_by(EmailOtpChallenge.created_at.desc())
        .with_for_update()
    )
    now = int(time.time())

    if challenge is None:
        return False

    if challenge.expires_at_epoch <= now or challenge.attempts >= MAX_CODE_ATTEMPTS:
        challenge.consumed_at_epoch = now
        db.commit()
        return False

    expected = _code_digest(challenge.id, recipient_hash, code)

    if not hmac.compare_digest(challenge.code_digest, expected):
        challenge.attempts += 1
        if challenge.attempts >= MAX_CODE_ATTEMPTS:
            challenge.consumed_at_epoch = now
        db.commit()
        return False

    challenge.consumed_at_epoch = now
    return True


@router.post(
    "/register",
    response_model=RegistrationMessage,
    status_code=202,
)
def register(
    payload: RegistrationRequest,
    db: Session = Depends(get_db),
) -> RegistrationMessage:
    if payload.verification_channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS verification is temporarily disabled. Choose email verification to register.",
        )

    if payload.role != "patient":
        raise HTTPException(
            status_code=403,
            detail="Doctor and receptionist accounts must be created by a clinic administrator.",
        )

    clinic = db.scalar(
        select(Clinic).where(
            Clinic.slug == payload.clinic_slug,
            Clinic.is_active.is_(True),
        )
    )
    if clinic is None:
        raise HTTPException(status_code=422, detail="Select an active clinic.")

    email = _normalize_contact("email", payload.email)
    phone_number = _normalize_contact("phone", payload.phone_number)
    channel = payload.verification_channel
    contact = email if channel == "email" else phone_number
    now = int(time.time())

    # Contact identifiers are globally unique, so check globally before
    # applying the selected clinic's tenant scope.
    set_auth_lookup(db, True)
    existing_user = db.scalar(
        select(User.id).where(
            or_(
                func.lower(User.email) == email,
                User.phone_number == phone_number,
            )
        )
    )
    set_auth_lookup(db, False)

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "We couldn't start registration with these details. If you already "
                "have an account, sign in or reset your password; otherwise check "
                "the details and try again."
            ),
        )

    # Pending registrations are always scoped to the selected active clinic.
    set_tenant_scope(db, clinic.id)

    # Pending rows match either contact, even when verification uses only one.
    # Lock both before replacing a row so requests using different channels
    # cannot delete each other's pending registration.
    for recipient_hash in sorted((_recipient_hash("email", email), _recipient_hash("phone", phone_number))):
        if not try_lock_otp_delivery(db, PURPOSE, recipient_hash):
            raise HTTPException(status_code=429, detail="Please wait 60 seconds before requesting another code.",
                                headers={"Retry-After": "60"})

    expired_or_duplicate = db.scalars(
        select(PendingRegistration).where(
            PendingRegistration.clinic_id == clinic.id,
            or_(
                PendingRegistration.email == email,
                PendingRegistration.phone_number == phone_number,
                PendingRegistration.expires_at_epoch <= now,
            ),
        )
    ).all()
    for previous in expired_or_duplicate:
        db.delete(previous)

    pending = PendingRegistration(
        clinic_id=clinic.id,
        full_name=payload.full_name.strip(),
        email=email,
        phone_number=phone_number,
        hashed_password=hash_password(payload.password),
        verification_channel=channel,
        expires_at_epoch=now + PENDING_LIFETIME_SECONDS,
    )

    send_result = _send_registration_code(db, channel, contact)
    if send_result != "sent":
        db.rollback()
        if send_result == "rate_limited":
            raise HTTPException(
                status_code=429,
                detail="Please wait 60 seconds before requesting another code.",
                headers={"Retry-After": "60"},
            )
        raise HTTPException(
            status_code=503,
            detail="We couldn't send the verification code. Check the details and try again shortly.",
        )

    db.add(pending)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                "We couldn't complete registration with these details. If you already "
                "have an account, sign in or reset your password; otherwise restart "
                "registration and try again."
            ),
        )

    return RegistrationMessage(message=GENERIC_MESSAGE)


@router.get("/antibot", include_in_schema=False)
def human_verification_config() -> dict:
    return {
        "enabled": settings.turnstile_enabled,
        "site_key": settings.turnstile_site_key if settings.turnstile_enabled else None,
    }


@router.get("/clinics", response_model=list[PublicClinicResponse])
def list_public_clinics(db: Session = Depends(get_db)) -> list[PublicClinicResponse]:
    rows = db.scalars(
        select(Clinic)
        .where(Clinic.is_active.is_(True))
        .order_by(Clinic.name)
        .limit(200)
    ).all()
    return [PublicClinicResponse(name=clinic.name, slug=clinic.slug) for clinic in rows]


@router.post(
    "/registration/resend",
    response_model=RegistrationMessage,
    status_code=202,
)
def resend_registration_code(
    payload: RegistrationContactRequest,
    db: Session = Depends(get_db),
) -> RegistrationMessage:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS verification is temporarily disabled. Use email verification instead.",
        )

    clinic = db.scalar(
        select(Clinic).where(
            Clinic.slug == payload.clinic_slug,
            Clinic.is_active.is_(True),
        )
    )
    if clinic is None:
        raise HTTPException(status_code=400, detail="Could not resend the code. Restart registration or sign in.")
    set_tenant_scope(db, clinic.id)
    contact = _normalize_contact(payload.channel, payload.contact)
    now = int(time.time())
    if not try_lock_otp_delivery(db, PURPOSE, _recipient_hash(payload.channel, contact)):
        raise HTTPException(status_code=429, detail="Please wait 60 seconds before requesting another code.",
                            headers={"Retry-After": "60"})
    pending = _find_pending(db, payload.channel, contact, now)

    if pending is None:
        raise HTTPException(status_code=400, detail="Could not resend the code. Restart registration or sign in.")

    send_result = _send_registration_code(db, payload.channel, contact)
    if send_result != "sent":
        db.rollback()
        if send_result == "rate_limited":
            raise HTTPException(
                status_code=429,
                detail="Please wait 60 seconds before requesting another code.",
                headers={"Retry-After": "60"},
            )
        raise HTTPException(
            status_code=503,
            detail="We couldn't send the verification code. Try again shortly.",
        )

    db.commit()
    return RegistrationMessage(message=GENERIC_MESSAGE)


@router.post(
    "/registration/verify",
    response_model=LoginResponse,
)
def verify_registration(
    payload: RegistrationVerifyRequest,
    db: Session = Depends(get_db),
) -> LoginResponse:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS verification is temporarily disabled. Use email verification instead.",
        )

    clinic = db.scalar(
        select(Clinic).where(
            Clinic.slug == payload.clinic_slug,
            Clinic.is_active.is_(True),
        )
    )
    if clinic is None:
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)
    # The clinic lookup above may already have opened a PostgreSQL transaction.
    # Set the tenant scope through the helper so it also applies the transaction-
    # local app.clinic_id required by PostgreSQL row-level security.
    set_tenant_scope(db, clinic.id)
    contact = _normalize_contact(payload.channel, payload.contact)
    now = int(time.time())
    pending = _find_pending(db, payload.channel, contact, now, for_update=True)

    if pending is None or pending.expires_at_epoch <= int(time.time()):
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    if payload.channel == "email":
        is_valid = _verify_email_code(db, contact, payload.code)
    else:
        try:
            is_valid = verify_sms_otp(contact, payload.code)
        except Exception:
            logger.error("Twilio Verify could not check the registration code.")
            is_valid = False

    if not is_valid:
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    existing_user = db.scalar(
        select(User.id).where(
            or_(
                func.lower(User.email) == pending.email,
                User.phone_number == pending.phone_number,
            )
        )
    )

    if existing_user is not None:
        db.delete(pending)
        db.commit()
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    user = User(
        clinic_id=pending.clinic_id,
        full_name=pending.full_name,
        email=pending.email,
        phone_number=pending.phone_number,
        hashed_password=pending.hashed_password,
        role=UserRole.PATIENT,
        is_active=True,
        email_verified=payload.channel == "email",
        phone_verified=payload.channel == "phone",
    )

    set_tenant_scope(db, pending.clinic_id, actor_user_id=user.id)
    db.add(user)
    db.delete(pending)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    return LoginResponse(
        access_token=create_access_token(str(user.id), str(user.clinic_id)),
        user=UserResponse.model_validate(user),
    )
