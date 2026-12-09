from unittest.mock import patch

import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.services import otp_delivery


def test_twilio_uses_api_key_authentication_when_configured():
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", "SK_TEST_KEY"),
        patch.object(settings, "twilio_api_key_secret", SecretStr("test-secret-value")),
        patch.object(settings, "twilio_auth_token", SecretStr("ignored-old-token")),
        patch.object(otp_delivery, "TwilioClient") as client_factory,
    ):
        client, service_sid = otp_delivery._twilio_client()

    client_factory.assert_called_once_with(
        "SK_TEST_KEY", "test-secret-value", account_sid="AC_TEST_ACCOUNT"
    )
    assert client is client_factory.return_value
    assert service_sid == "VA_TEST_SERVICE"


def test_twilio_rejects_service_sid_misplaced_as_auth_token():
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", None),
        patch.object(settings, "twilio_api_key_secret", None),
        patch.object(settings, "twilio_auth_token", SecretStr("VA_TEST_SERVICE")),
    ):
        with pytest.raises(RuntimeError, match="Verify Service SID"):
            otp_delivery._twilio_client()


def test_twilio_can_use_a_valid_auth_token_when_no_api_key_is_set():
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", None),
        patch.object(settings, "twilio_api_key_secret", None),
        patch.object(settings, "twilio_auth_token", SecretStr("actual-test-auth-token")),
        patch.object(otp_delivery, "TwilioClient") as client_factory,
    ):
        client, service_sid = otp_delivery._twilio_client()

    client_factory.assert_called_once_with("AC_TEST_ACCOUNT", "actual-test-auth-token")
    assert client is client_factory.return_value
    assert service_sid == "VA_TEST_SERVICE"


def test_sms_delivery_is_disabled_without_calling_twilio():
    with (
        patch.object(settings, "sms_otp_enabled", False),
        patch.object(otp_delivery, "TwilioClient") as client_factory,
    ):
        with pytest.raises(otp_delivery.SmsOtpDisabledError, match="temporarily disabled"):
            otp_delivery.send_sms_otp("+919515336075")
        with pytest.raises(otp_delivery.SmsOtpDisabledError, match="temporarily disabled"):
            otp_delivery.verify_sms_otp("+919515336075", "123456")

    client_factory.assert_not_called()
