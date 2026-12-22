from unittest.mock import ANY, MagicMock, patch

from app.api.v1.endpoints import registration


def test_registration_email_otp_is_sent_and_challenge_is_staged() -> None:
    db = MagicMock()
    db.scalars.return_value.all.return_value = []

    with (
        patch.object(registration, "try_lock_otp_delivery", return_value=True),
        patch.object(registration, "_is_rate_limited", return_value=False),
        patch.object(registration, "send_email_otp") as send_email,
        patch.object(registration, "_code_digest", return_value="test-digest"),
    ):
        sent = registration._send_registration_code(db, "email", "patient@example.test")

    assert sent == "sent"
    send_email.assert_called_once_with("patient@example.test", ANY)
    db.add.assert_called_once()
    db.rollback.assert_not_called()


def test_registration_does_not_send_when_delivery_is_locked() -> None:
    db = MagicMock()
    with (
        patch.object(registration, "try_lock_otp_delivery", return_value=False),
        patch.object(registration, "send_email_otp") as send_email,
    ):
        assert registration._send_registration_code(db, "email", "patient@example.test") == "rate_limited"
    send_email.assert_not_called()
    db.add.assert_not_called()
