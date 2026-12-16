from unittest.mock import patch

import pytest

from app.core.config import Settings
from app.services import otp_delivery


def test_production_requires_brevo_by_default():
    values = dict(
        app_env="production",
        database_url="postgresql+psycopg://example:example@localhost/test?sslmode=require",
        jwt_secret="j" * 40,
        otp_pepper="p" * 40,
        frontend_base_url="https://example.com",
        cors_origins="https://example.com",
        brevo_api_key=None,
        brevo_sender_email=None,
        _env_file=None,
    )
    with pytest.raises(ValueError, match="Brevo"):
        Settings(**values)
    assert not Settings(**values, email_delivery_enabled=False).email_delivery_enabled


def test_disabled_email_never_calls_provider():
    with patch.object(otp_delivery.settings, "email_delivery_enabled", False), patch.object(otp_delivery.httpx, "post") as post:
        with pytest.raises(RuntimeError, match="disabled"):
            otp_delivery.send_email_otp("test@example.com", "123456")
        with pytest.raises(RuntimeError, match="disabled"):
            otp_delivery.send_invitation_email("test@example.com", "Clinic", "doctor", "https://example.com")
        post.assert_not_called()
