import httpx
from pydantic import SecretStr
from urllib.parse import quote

from app.core.config import settings

SMS_OTP_DISABLED_MESSAGE = "SMS verification is temporarily disabled. Use email verification instead."


class SmsOtpDisabledError(RuntimeError):
    pass


def _ensure_sms_otp_enabled() -> None:
    if not settings.sms_otp_enabled:
        raise SmsOtpDisabledError(SMS_OTP_DISABLED_MESSAGE)


def _ensure_email_delivery_enabled() -> None:
    if not settings.email_delivery_enabled:
        raise RuntimeError("Email delivery is disabled.")


def _secret_value(value: SecretStr | None, setting_name: str) -> str:
    if value is None or not value.get_secret_value().strip():
        raise RuntimeError(f"{setting_name} is not configured.")
    return value.get_secret_value()


def send_email_otp(recipient: str, code: str) -> None:
    _ensure_email_delivery_enabled()
    api_key = _secret_value(settings.brevo_api_key, "BREVO_API_KEY")
    sender_email = (settings.brevo_sender_email or "").strip()

    if not sender_email:
        raise RuntimeError("BREVO_SENDER_EMAIL is not configured.")

    response = httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={
            "api-key": api_key,
            "accept": "application/json",
            "content-type": "application/json",
        },
        json={
            "sender": {
                "name": settings.brevo_sender_name,
                "email": sender_email,
            },
            "to": [{"email": recipient}],
            "subject": "Your ClinicFlow verification code",
            "textContent": (
                f"Your ClinicFlow verification code is {code}. "
                "It expires in 10 minutes. Do not share this code."
            ),
        },
        timeout=10.0,
    )
    response.raise_for_status()


def send_invitation_email(recipient: str, clinic_name: str, role: str, invite_url: str) -> None:
    _ensure_email_delivery_enabled()
    api_key = _secret_value(settings.brevo_api_key, "BREVO_API_KEY")
    sender_email = (settings.brevo_sender_email or "").strip()
    if not sender_email:
        raise RuntimeError("BREVO_SENDER_EMAIL is not configured.")

    response = httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": api_key, "accept": "application/json", "content-type": "application/json"},
        json={
            "sender": {"name": settings.brevo_sender_name, "email": sender_email},
            "to": [{"email": recipient}],
            "subject": f"Join {clinic_name} on ClinicFlow",
            "textContent": (
                f"You have been invited to join {clinic_name} as {role}. "
                f"Accept the invitation within 72 hours: {invite_url}"
            ),
        },
        timeout=10.0,
    )
    response.raise_for_status()


def _twilio_request_auth() -> tuple[tuple[str, str], str]:
    _ensure_sms_otp_enabled()
    account_sid = (settings.twilio_account_sid or "").strip()
    service_sid = (settings.twilio_verify_service_sid or "").strip()
    if not account_sid or not service_sid:
        raise RuntimeError("Twilio Verify settings are not fully configured.")

    api_key_sid = (settings.twilio_api_key_sid or "").strip()
    api_key_secret = settings.twilio_api_key_secret
    if api_key_sid or api_key_secret is not None:
        if not api_key_sid or api_key_secret is None or not api_key_secret.get_secret_value().strip():
            raise RuntimeError("Set both TWILIO_API_KEY_SID and TWILIO_API_KEY_SECRET.")
        return (api_key_sid, api_key_secret.get_secret_value()), service_sid

    auth_token = _secret_value(settings.twilio_auth_token, "TWILIO_AUTH_TOKEN")
    if auth_token.strip() == service_sid:
        raise RuntimeError(
            "TWILIO_AUTH_TOKEN contains the Verify Service SID. Configure a rotated Twilio API key or the actual Auth Token."
        )
    return (account_sid, auth_token), service_sid


def send_sms_otp(phone_e164: str) -> None:
    auth, service_sid = _twilio_request_auth()
    response = httpx.post(
        f"https://verify.twilio.com/v2/Services/{quote(service_sid, safe='')}/Verifications",
        data={"To": phone_e164, "Channel": "sms"},
        auth=auth,
        timeout=15.0,
    )
    response.raise_for_status()


def verify_sms_otp(phone_e164: str, code: str) -> bool:
    auth, service_sid = _twilio_request_auth()
    response = httpx.post(
        f"https://verify.twilio.com/v2/Services/{quote(service_sid, safe='')}/VerificationCheck",
        data={"To": phone_e164, "Code": code},
        auth=auth,
        timeout=15.0,
    )
    response.raise_for_status()
    return response.json().get("status") == "approved"
