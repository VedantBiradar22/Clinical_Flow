from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.services import otp_delivery


def test_twilio_verify_sends_sms_with_api_key_basic_auth():
    response = MagicMock()
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", "SK_TEST_KEY"),
        patch.object(settings, "twilio_api_key_secret", SecretStr("test-secret-value")),
        patch.object(settings, "twilio_auth_token", SecretStr("ignored-old-token")),
        patch("app.services.otp_delivery.httpx.post", return_value=response) as post,
    ):
        otp_delivery.send_sms_otp("+919515336075")

    post.assert_called_once()
    args, kwargs = post.call_args
    assert args[0] == "https://verify.twilio.com/v2/Services/VA_TEST_SERVICE/Verifications"
    assert kwargs["auth"] == ("SK_TEST_KEY", "test-secret-value")
    assert kwargs["data"] == {"To": "+919515336075", "Channel": "sms"}
    response.raise_for_status.assert_called_once_with()


def test_twilio_rejects_service_sid_misplaced_as_auth_token():
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", None),
        patch.object(settings, "twilio_api_key_secret", None),
        patch.object(settings, "twilio_auth_token", SecretStr("VA_TEST_SERVICE")),
        patch("app.services.otp_delivery.httpx.post") as post,
    ):
        with pytest.raises(RuntimeError, match="Verify Service SID"):
            otp_delivery.send_sms_otp("+919515336075")
    post.assert_not_called()


def test_twilio_can_use_auth_token_when_no_api_key_is_set():
    response = MagicMock()
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", None),
        patch.object(settings, "twilio_api_key_secret", None),
        patch.object(settings, "twilio_auth_token", SecretStr("actual-test-auth-token")),
        patch("app.services.otp_delivery.httpx.post", return_value=response) as post,
    ):
        otp_delivery.send_sms_otp("+919515336075")

    assert post.call_args.kwargs["auth"] == ("AC_TEST_ACCOUNT", "actual-test-auth-token")


def test_twilio_verification_check_returns_approved_status():
    response = MagicMock()
    response.json.return_value = {"status": "approved"}
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(settings, "twilio_account_sid", "AC_TEST_ACCOUNT"),
        patch.object(settings, "twilio_verify_service_sid", "VA_TEST_SERVICE"),
        patch.object(settings, "twilio_api_key_sid", "SK_TEST_KEY"),
        patch.object(settings, "twilio_api_key_secret", SecretStr("test-secret-value")),
        patch("app.services.otp_delivery.httpx.post", return_value=response) as post,
    ):
        result = otp_delivery.verify_sms_otp("+919515336075", "123456")

    assert result is True
    assert post.call_args.args[0].endswith("/VerificationCheck")
    assert post.call_args.kwargs["data"] == {"To": "+919515336075", "Code": "123456"}


def test_sms_delivery_is_disabled_without_making_http_requests():
    with (
        patch.object(settings, "sms_otp_enabled", False),
        patch("app.services.otp_delivery.httpx.post") as post,
    ):
        with pytest.raises(otp_delivery.SmsOtpDisabledError, match="temporarily disabled"):
            otp_delivery.send_sms_otp("+919515336075")
        with pytest.raises(otp_delivery.SmsOtpDisabledError, match="temporarily disabled"):
            otp_delivery.verify_sms_otp("+919515336075", "123456")
    post.assert_not_called()
