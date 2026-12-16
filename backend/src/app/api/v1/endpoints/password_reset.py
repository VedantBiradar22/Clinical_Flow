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
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.contacts import normalize_phone_number
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import get_db, set_auth_lookup, set_tenant_scope
from app.models.otp_challenge import EmailOtpChallenge
from app.models.user import User
from app.services.otp_coordination import try_lock_otp_delivery
from app.services.otp_delivery import (
    send_email_otp,
    send_sms_otp,
    verify_sms_otp,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

RESET_PURPOSE = "password_reset"
OTP_TTL_SECONDS = 10 * 60
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_SENDS_PER_HOUR = 5
OTP_MAX_ATTEMPTS = 5

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

GENERIC_REQUEST_MESSAGE = (
    "If a verified account matches those details, a verification code will be sent."
)
INVALID_CODE_MESSAGE = "The verification code is invalid or expired."


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["email", "phone"]
    contact: str = Field(min_length=3, max_length=254)


class PasswordResetComplete(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["email", "phone"]
    contact: str = Field(min_length=3, max_length=254)
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)


class PasswordResetMessage(BaseModel):
    message: str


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
            detail="Enter a valid phone number, such as +919515336075.",
        ) from exc


def _user_can_reset_password(user: User | None, channel: str) -> bool:
    return bool(
        user is not None
        and user.is_active
        and getattr(user, f"{channel}_verified", False)
    )


def _find_user(db: Session, channel: str, contact: str) -> User | None:
    if channel == "email":
        return db.scalar(
            select(User).where(User.email == contact)
        )

    return db.scalar(
        select(User).where(User.phone_number == contact)
    )


def _pepper() -> bytes:
    value = settings.otp_pepper.get_secret_value()
    if len(value) < 32:
        raise RuntimeError("OTP_PEPPER must contain at least 32 characters.")
    return value.encode("utf-8")


def _recipient_hash(channel: str, contact: str) -> str:
    value = f"{channel}:{contact}".encode("utf-8")
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()


def _code_digest(
    challenge_id: str,
    recipient_hash: str,
    code: str,
) -> str:
    value = f"{RESET_PURPOSE}:{challenge_id}:{recipient_hash}:{code}".encode("utf-8")
    return hmac.new(_pepper(), value, hashlib.sha256).hexdigest()


def _created_at_epoch(value: datetime) -> int:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def _send_is_rate_limited(
    db: Session,
    recipient_hash: str,
    now: int,
) -> bool:
    recent = db.scalars(
        select(EmailOtpChallenge)
        .where(
            EmailOtpChallenge.recipient_hash == recipient_hash,
            EmailOtpChallenge.purpose == RESET_PURPOSE,
        )
        .order_by(EmailOtpChallenge.created_at.desc())
        .limit(OTP_MAX_SENDS_PER_HOUR)
    ).all()

    epochs = [_created_at_epoch(item.created_at) for item in recent]

    if epochs and now - epochs[0] < OTP_RESEND_COOLDOWN_SECONDS:
        return True

    sends_in_last_hour = sum(now - created_at < 3600 for created_at in epochs)
    return sends_in_last_hour >= OTP_MAX_SENDS_PER_HOUR


@router.post(
    "/password-reset/request",
    response_model=PasswordResetMessage,
)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> PasswordResetMessage:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS password reset is temporarily disabled. Use a verified email address.",
        )

    contact = _normalize_contact(payload.channel, payload.contact)
    set_auth_lookup(db, True)
    user = _find_user(db, payload.channel, contact)
    set_auth_lookup(db, False)
    if user is not None:
        set_tenant_scope(db, user.clinic_id, actor_user_id=user.id)

    if not _user_can_reset_password(user, payload.channel):
        return PasswordResetMessage(message=GENERIC_REQUEST_MESSAGE)

    try:
        now = int(time.time())
        recipient_hash = _recipient_hash(payload.channel, contact)

        if not try_lock_otp_delivery(db, RESET_PURPOSE, recipient_hash) or _send_is_rate_limited(db, recipient_hash, now):
            return PasswordResetMessage(message=GENERIC_REQUEST_MESSAGE)

        challenge_id = str(uuid4())
        if payload.channel == "email":
            code = f"{secrets.randbelow(1_000_000):06d}"
            send_email_otp(contact, code)
            digest = _code_digest(challenge_id, recipient_hash, code)
        else:
            send_sms_otp(contact)
            digest = hmac.new(_pepper(), secrets.token_bytes(32), hashlib.sha256).hexdigest()

        open_challenges = db.scalars(
            select(EmailOtpChallenge).where(
                EmailOtpChallenge.recipient_hash == recipient_hash,
                EmailOtpChallenge.purpose == RESET_PURPOSE,
                EmailOtpChallenge.consumed_at_epoch.is_(None),
            )
        ).all()

        for challenge in open_challenges:
            challenge.consumed_at_epoch = now

        db.add(
            EmailOtpChallenge(
                id=challenge_id,
                recipient_hash=recipient_hash,
                purpose=RESET_PURPOSE,
                code_digest=digest,
                expires_at_epoch=now + OTP_TTL_SECONDS,
                attempts=0,
            )
        )
        db.commit()

    except Exception:
        db.rollback()
        logger.error("Password reset code delivery or storage failed.")

    return PasswordResetMessage(message=GENERIC_REQUEST_MESSAGE)


@router.post(
    "/password-reset/complete",
    response_model=PasswordResetMessage,
)
def complete_password_reset(
    payload: PasswordResetComplete,
    db: Session = Depends(get_db),
) -> PasswordResetMessage:
    if payload.channel == "phone" and not settings.sms_otp_enabled:
        raise HTTPException(
            status_code=503,
            detail="SMS password reset is temporarily disabled. Use a verified email address.",
        )

    contact = _normalize_contact(payload.channel, payload.contact)
    set_auth_lookup(db, True)
    user = _find_user(db, payload.channel, contact)
    set_auth_lookup(db, False)
    if user is not None:
        set_tenant_scope(db, user.clinic_id, actor_user_id=user.id)

    if not _user_can_reset_password(user, payload.channel):
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    if payload.channel == "phone":
        try:
            is_valid = verify_sms_otp(contact, payload.code)
        except Exception:
            logger.error("Twilio Verify could not check the reset code.")
            is_valid = False

        if not is_valid:
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

    else:
        recipient_hash = _recipient_hash("email", contact)
        # Keep verification and password replacement in one locked transaction.
        challenge = db.scalar(
            select(EmailOtpChallenge)
            .where(
                EmailOtpChallenge.recipient_hash == recipient_hash,
                EmailOtpChallenge.purpose == RESET_PURPOSE,
                EmailOtpChallenge.consumed_at_epoch.is_(None),
            )
            .order_by(EmailOtpChallenge.created_at.desc())
            .with_for_update()
        )
        now = int(time.time())

        if challenge is None:
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        if challenge.expires_at_epoch <= now or challenge.attempts >= OTP_MAX_ATTEMPTS:
            challenge.consumed_at_epoch = now
            db.commit()
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        expected_digest = _code_digest(
            challenge.id,
            recipient_hash,
            payload.code,
        )

        if not hmac.compare_digest(challenge.code_digest, expected_digest):
            challenge.attempts += 1
            if challenge.attempts >= OTP_MAX_ATTEMPTS:
                challenge.consumed_at_epoch = now
            db.commit()
            raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)

        challenge.consumed_at_epoch = now

    if user is None:
        raise HTTPException(status_code=400, detail=INVALID_CODE_MESSAGE)
    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1
    db.commit()

    return PasswordResetMessage(
        message="Your password has been reset. You can now sign in."
    )
