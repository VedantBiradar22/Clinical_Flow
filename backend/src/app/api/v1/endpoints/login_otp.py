import hashlib
import hmac
import logging
import secrets
import time
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import LoginResponse, UserResponse
from app.core.contacts import normalize_phone_number
from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db, set_auth_lookup, set_tenant_scope
from app.models.audit_event import AuditEvent
from app.models.otp_challenge import EmailOtpChallenge
from app.models.user import User
from app.services.otp_coordination import try_lock_otp_delivery
from app.services.otp_delivery import send_email_otp, send_sms_otp, verify_sms_otp

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/login/otp", tags=["Authentication"])

PURPOSE = "login"
OTP_TTL_SECONDS = 10 * 60
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_SENDS_PER_HOUR = 5
OTP_MAX_ATTEMPTS = 5
GENERIC_REQUEST_MESSAGE = (
    "If a verified account matches those details, a sign-in code will be sent."
)
INVALID_CODE_MESSAGE = "The sign-in code is invalid or expired. Request a new code and try again."


class OtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["email", "phone"]
    contact: str = Field(min_length=3, max_length=254)


class OtpVerifyRequest(OtpRequest):
    code: str = Field(pattern=r"^\d{6}$")


class OtpMessage(BaseModel):
    message: str


def _normalize_contact(channel: str, contact: str) -> str:
    value = contact.strip()
    if channel == "email":
        value = value.lower()
        if "@" not in value or len(value) > 254:
            raise HTTPException(status_code=422, detail="Enter a valid email address.")
        return value
    try:
        return normalize_phone_number(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid phone number, such as +919515336075.",
        ) from exc


def _pepper() -> bytes:
    value = settings.otp_pepper.get_secret_value()
    if len(value) < 32:
        raise RuntimeError("OTP_PEPPER must contain at least 32 characters.")
    return value.encode("utf-8")


def _recipient_hash(channel: str, contact: str) -> str:
    return hmac.new(
        _pepper(), f"{channel}:{contact}".encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _code_digest(challenge_id: str, recipient_hash: str, code: str) -> str:
    value = f"{PURPOSE}:{challenge_id}:{recipient_hash}:{code}".encode("utf-8")
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()


def _created_epoch(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def _send_is_rate_limited(db: Session, recipient_hash: str, now: int) -> bool:
    recent = db.scalars(
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.recipient_hash == recipient_hash,
            EmailOtpChallenge.purpose == PURPOSE,
        )
        .order_by(EmailOtpChallenge.created_at.desc())
        .limit(OTP_MAX_SENDS_PER_HOUR)
    ).all()
    epochs = [_created_epoch(item.created_at) for item in recent]
    if epochs and now - epochs[0] < OTP_RESEND_COOLDOWN_SECONDS:
        return True
    return sum(now - created_at < 3600 for created_at in epochs) >= OTP_MAX_SENDS_PER_HOUR


def _find_user(db: Session, channel: str, contact: str) -> User | None:
    if channel == "email":
        return db.scalar(select(User).where(func.lower(User.email) == contact))
    return db.scalar(select(User).where(User.phone_number == contact))


@router.post("/request", response_model=OtpMessage, status_code=202)
def request_login_otp(payload: OtpRequest, db: Session = Depends(get_db)) -> OtpMessage:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS sign-in is temporarily disabled. Choose email or use password sign-in.",
        )

    contact = _normalize_contact(payload.channel, payload.contact)
    set_auth_lookup(db, True)
    user = _find_user(db, payload.channel, contact)
    set_auth_lookup(db, False)

    # Keep the response identical for unknown, inactive, unverified, throttled,
    # and delivery-failure cases so the endpoint cannot be used to enumerate accounts.
    if user is not None and user.is_active and getattr(user, f"{payload.channel}_verified", False):
        set_tenant_scope(db, user.clinic_id, actor_user_id=user.id)
        now = int(time.time())
        recipient_hash = _recipient_hash(payload.channel, contact)

        if try_lock_otp_delivery(db, PURPOSE, recipient_hash) and not _send_is_rate_limited(db, recipient_hash, now):
            challenge_id = str(uuid4())
            email_code = f"{secrets.randbelow(1_000_000):06d}" if payload.channel == "email" else None
            try:
                if payload.channel == "email":
                    send_email_otp(contact, email_code)
                    digest = _code_digest(challenge_id, recipient_hash, email_code)
                else:
                    send_sms_otp(contact)
                    digest = hmac.new(
                        _pepper(), b"twilio-send-record:" + secrets.token_bytes(32), hashlib.sha256
                    ).hexdigest()

                previous = db.scalars(
                    select(EmailOtpChallenge).where(
                        EmailOtpChallenge.recipient_hash == recipient_hash,
                        EmailOtpChallenge.purpose == PURPOSE,
                        EmailOtpChallenge.consumed_at_epoch.is_(None),
                    )
                ).all()
                for challenge in previous:
                    challenge.consumed_at_epoch = now
                db.add(
                    EmailOtpChallenge(
                        id=challenge_id,
                        recipient_hash=recipient_hash,
                        purpose=PURPOSE,
                        code_digest=digest,
                        expires_at_epoch=now + OTP_TTL_SECONDS,
                        attempts=0,
                    )
                )
                db.commit()
            except Exception:
                db.rollback()
                logger.error("Login OTP delivery or challenge storage failed.")
    return OtpMessage(message=GENERIC_REQUEST_MESSAGE)


@router.post("/verify", response_model=LoginResponse)
def verify_login_otp(payload: OtpVerifyRequest, db: Session = Depends(get_db)) -> LoginResponse:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS sign-in is temporarily disabled. Choose email or use password sign-in.",
        )

    contact = _normalize_contact(payload.channel, payload.contact)
    set_auth_lookup(db, True)
    user = _find_user(db, payload.channel, contact)
    set_auth_lookup(db, False)

    if user is None or not user.is_active or not getattr(user, f"{payload.channel}_verified", False):
        raise HTTPException(status_code=401, detail=INVALID_CODE_MESSAGE)

    set_tenant_scope(db, user.clinic_id, actor_user_id=user.id)
    recipient_hash = _recipient_hash(payload.channel, contact)
    # Serialize verification so a code can be consumed only once.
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
    if challenge is None or challenge.expires_at_epoch <= now or challenge.attempts >= OTP_MAX_ATTEMPTS:
        if challenge is not None:
            challenge.consumed_at_epoch = now
            db.commit()
        raise HTTPException(status_code=401, detail=INVALID_CODE_MESSAGE)

    try:
        if payload.channel == "phone":
            is_valid = verify_sms_otp(contact, payload.code)
        else:
            expected = _code_digest(challenge.id, recipient_hash, payload.code)
            is_valid = hmac.compare_digest(challenge.code_digest, expected)
    except Exception:
        logger.error("Login OTP verification provider failed.")
        is_valid = False

    if not is_valid:
        challenge.attempts += 1
        if challenge.attempts >= OTP_MAX_ATTEMPTS:
            challenge.consumed_at_epoch = now
        db.add(
            AuditEvent(
                clinic_id=user.clinic_id,
                actor_user_id=user.id,
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                request_id=str(uuid4()),
                outcome="denied",
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail=INVALID_CODE_MESSAGE)

    challenge.consumed_at_epoch = now
    request_id = str(uuid4())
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
