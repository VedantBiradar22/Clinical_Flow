"""Optional server-side verification for public email/OTP requests."""
from urllib.parse import urlsplit

import httpx

from app.core.config import settings

PROTECTED_PATHS = frozenset({
    "/api/v1/auth/register",
    "/api/v1/auth/registration/resend",
    "/api/v1/auth/login/otp/request",
    "/api/v1/auth/password-reset/request",
})


async def verify_human_token(token: str) -> bool:
    if not token or len(token) > 2048 or any(ord(char) < 32 for char in token):
        return False
    secret = settings.turnstile_secret_key
    if secret is None:
        raise RuntimeError("Turnstile is not configured.")
    async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
        response = await client.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={"secret": secret.get_secret_value(), "response": token},
        )
        response.raise_for_status()
        result = response.json()
    return (
        result.get("success") is True
        and result.get("action") == "auth"
        and result.get("hostname") == urlsplit(settings.frontend_base_url).hostname
    )
