from urllib.parse import urlparse, parse_qs
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request
from unittest.mock import patch

from app.api.v1.endpoints import auth, invitations, login_otp, password_reset, registration
from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.db.base import Base
from app.db.session import set_tenant_scope
from app.models import Clinic, DoctorProfile, User, UserRole
from app.models.clinic_invitation import ClinicInvitation
from app.models.pending_registration import PendingRegistration


@pytest.fixture
def auth_workspace():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    clinic = Clinic(id=uuid4(), name="Harbor Clinic", slug=f"harbor-{uuid4().hex[:8]}", timezone="Asia/Kolkata", is_active=True)
    db.add(clinic)
    db.commit()
    patient = User(
        id=uuid4(), clinic_id=clinic.id, full_name="Mina Patient",
        email=f"mina-{uuid4().hex[:6]}@clinic.test", phone_number="+919876543210",
        hashed_password=hash_password("InitialPassword!123"), role=UserRole.PATIENT,
        is_active=True, email_verified=True, phone_verified=True,
    )
    admin = User(
        id=uuid4(), clinic_id=clinic.id, full_name="Ari Admin",
        email=f"ari-{uuid4().hex[:6]}@clinic.test", phone_number="+919812345678",
        hashed_password=hash_password("InitialPassword!123"), role=UserRole.ADMIN,
        is_active=True, email_verified=True, phone_verified=True,
    )
    db.add_all([patient, admin])
    db.commit()
    result = {"engine": engine, "db": db, "clinic": clinic, "patient": patient, "admin": admin}
    try:
        yield result
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_verified_patient_email_password_reset_is_one_time(auth_workspace):
    db, user = auth_workspace["db"], auth_workspace["patient"]
    with (
        patch.object(password_reset, "_pepper", return_value=b"P" * 40),
        patch.object(password_reset.secrets, "randbelow", return_value=314159),
        patch.object(password_reset, "send_email_otp") as send_email,
    ):
        response = password_reset.request_password_reset(
            password_reset.PasswordResetRequest(channel="email", contact=user.email.upper()), db,
        )
        assert response.message == password_reset.GENERIC_REQUEST_MESSAGE
        send_email.assert_called_once_with(user.email, "314159")

        with pytest.raises(HTTPException) as wrong:
            password_reset.complete_password_reset(
                password_reset.PasswordResetComplete(
                    channel="email", contact=user.email, code="000000", new_password="NewPassword!456",
                ), db,
            )
        assert wrong.value.status_code == 400

        password_reset.complete_password_reset(
            password_reset.PasswordResetComplete(
                channel="email", contact=user.email, code="314159", new_password="NewPassword!456",
            ), db,
        )
        db.refresh(user)
        assert verify_password("NewPassword!456", user.hashed_password)
        assert user.token_version == 1
        assert not verify_password("InitialPassword!123", user.hashed_password)

        with pytest.raises(HTTPException) as replay:
            password_reset.complete_password_reset(
                password_reset.PasswordResetComplete(
                    channel="email", contact=user.email, code="314159", new_password="AnotherPassword!7",
                ), db,
            )
        assert replay.value.status_code == 400


def test_sms_password_reset_uses_twilio_verify_result(auth_workspace):
    db, user = auth_workspace["db"], auth_workspace["patient"]
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(password_reset, "send_sms_otp") as send_sms,
        patch.object(password_reset, "verify_sms_otp", return_value=True) as verify_sms,
    ):
        password_reset.request_password_reset(
            password_reset.PasswordResetRequest(channel="phone", contact=user.phone_number), db,
        )
        password_reset.request_password_reset(
            password_reset.PasswordResetRequest(channel="phone", contact=user.phone_number), db,
        )
        send_sms.assert_called_once_with(user.phone_number)
        password_reset.complete_password_reset(
            password_reset.PasswordResetComplete(
                channel="phone", contact=user.phone_number, code="123456", new_password="SmsPassword!456",
            ), db,
        )
        verify_sms.assert_called_once_with(user.phone_number, "123456")
        db.refresh(user)
        assert verify_password("SmsPassword!456", user.hashed_password)


def test_email_login_otp_sends_verifies_and_cannot_be_replayed(auth_workspace):
    db, user = auth_workspace["db"], auth_workspace["patient"]
    sent_codes = []
    with (
        patch.object(login_otp, "_pepper", return_value=b"L" * 40),
        patch.object(login_otp.secrets, "randbelow", return_value=246810),
        patch.object(login_otp, "send_email_otp", side_effect=lambda address, code: sent_codes.append((address, code))),
    ):
        response = login_otp.request_login_otp(
            login_otp.OtpRequest(channel="email", contact=user.email.upper()), db,
        )
        assert response.message == login_otp.GENERIC_REQUEST_MESSAGE
        assert sent_codes == [(user.email, "246810")]

        result = login_otp.verify_login_otp(
            login_otp.OtpVerifyRequest(channel="email", contact=user.email, code="246810"), db,
        )
        assert result.user.id == user.id
        with pytest.raises(HTTPException) as replay:
            login_otp.verify_login_otp(
                login_otp.OtpVerifyRequest(channel="email", contact=user.email, code="246810"), db,
            )
        assert replay.value.status_code == 401


def test_phone_login_otp_accepts_indian_local_number_and_uses_twilio(auth_workspace):
    db, user = auth_workspace["db"], auth_workspace["patient"]
    with (
        patch.object(settings, "sms_otp_enabled", True),
        patch.object(login_otp, "_pepper", return_value=b"P" * 40),
        patch.object(login_otp, "send_sms_otp") as send_sms,
        patch.object(login_otp, "verify_sms_otp", return_value=True) as verify_sms,
    ):
        response = login_otp.request_login_otp(
            login_otp.OtpRequest(channel="phone", contact="98765 43210"), db,
        )
        assert response.message == login_otp.GENERIC_REQUEST_MESSAGE
        send_sms.assert_called_once_with(user.phone_number)

        result = login_otp.verify_login_otp(
            login_otp.OtpVerifyRequest(channel="phone", contact="9876543210", code="135790"), db,
        )
        assert result.user.id == user.id
        verify_sms.assert_called_once_with(user.phone_number, "135790")


def test_sms_otp_endpoints_fail_clearly_while_sms_is_disabled(auth_workspace):
    db, clinic, user = auth_workspace["db"], auth_workspace["clinic"], auth_workspace["patient"]
    with (
        patch.object(settings, "sms_otp_enabled", False),
        patch.object(registration, "send_sms_otp") as registration_sms,
        patch.object(login_otp, "send_sms_otp") as login_sms,
        patch.object(password_reset, "send_sms_otp") as reset_sms,
    ):
        with pytest.raises(HTTPException) as registration_error:
            registration.register(
                registration.RegistrationRequest(
                    full_name="SMS Test Patient", email="sms-test@clinic.test", phone_number="9515336075",
                    password="PatientPassword!123", clinic_slug=clinic.slug, verification_channel="phone",
                ), db,
            )
        assert registration_error.value.status_code == 503

        with pytest.raises(HTTPException) as login_error:
            login_otp.request_login_otp(
                login_otp.OtpRequest(channel="phone", contact=user.phone_number), db,
            )
        assert login_error.value.status_code == 503

        with pytest.raises(HTTPException) as reset_error:
            password_reset.request_password_reset(
                password_reset.PasswordResetRequest(channel="phone", contact=user.phone_number), db,
            )
        assert reset_error.value.status_code == 503

    registration_sms.assert_not_called()
    login_sms.assert_not_called()
    reset_sms.assert_not_called()


def test_login_otp_request_does_not_disclose_unknown_account(auth_workspace):
    db = auth_workspace["db"]
    with patch.object(login_otp, "send_email_otp") as send_email:
        response = login_otp.request_login_otp(
            login_otp.OtpRequest(channel="email", contact="unknown@clinic.test"), db,
        )
    assert response.message == login_otp.GENERIC_REQUEST_MESSAGE
    send_email.assert_not_called()


def test_registration_delivery_failure_is_clear_and_does_not_stage_account(auth_workspace):
    db, clinic = auth_workspace["db"], auth_workspace["clinic"]
    with (
        patch.object(registration, "_pepper", return_value=b"R" * 40),
        patch.object(registration, "send_email_otp", side_effect=RuntimeError("provider unavailable")),
        pytest.raises(HTTPException) as failure,
    ):
        registration.register(
            registration.RegistrationRequest(
                full_name="New Patient", email="new-patient@clinic.test", phone_number="9515336075",
                password="PatientPassword!123", clinic_slug=clinic.slug, verification_channel="email",
            ), db,
        )
    assert failure.value.status_code == 503
    assert "couldn't send" in failure.value.detail.lower()
    assert db.scalar(select(PendingRegistration).where(PendingRegistration.email == "new-patient@clinic.test")) is None


def test_registration_duplicate_shows_neutral_recovery_action(auth_workspace):
    db, clinic, user = auth_workspace["db"], auth_workspace["clinic"], auth_workspace["patient"]
    with patch.object(registration, "send_email_otp") as send_email, pytest.raises(HTTPException) as failure:
        registration.register(
            registration.RegistrationRequest(
                full_name="Existing Patient", email=user.email, phone_number="9515336075",
                password="PatientPassword!123", clinic_slug=clinic.slug, verification_channel="email",
            ), db,
        )
    assert failure.value.status_code == 409
    assert "sign in or reset" in failure.value.detail.lower()
    send_email.assert_not_called()


def test_registration_cooldown_is_reported_without_staging_code(auth_workspace):
    db, clinic = auth_workspace["db"], auth_workspace["clinic"]
    with (
        patch.object(registration, "_pepper", return_value=b"R" * 40),
        patch.object(registration, "_is_rate_limited", return_value=True),
        patch.object(registration, "send_email_otp") as send_email,
        pytest.raises(HTTPException) as failure,
    ):
        registration.register(
            registration.RegistrationRequest(
                full_name="Rate Limit Patient", email="rate-limit@clinic.test", phone_number="9515336075",
                password="PatientPassword!123", clinic_slug=clinic.slug, verification_channel="email",
            ), db,
        )
    assert failure.value.status_code == 429
    assert failure.value.headers["Retry-After"] == "60"
    send_email.assert_not_called()


def test_unknown_or_unverified_reset_requests_do_not_send_codes(auth_workspace):
    db, user = auth_workspace["db"], auth_workspace["patient"]
    user.email_verified = False
    db.commit()
    with patch.object(password_reset, "send_email_otp") as send_email:
        for address in ("unknown@clinic.test", user.email):
            response = password_reset.request_password_reset(
                password_reset.PasswordResetRequest(channel="email", contact=address), db,
            )
            assert response.message == password_reset.GENERIC_REQUEST_MESSAGE
        send_email.assert_not_called()


def test_patient_email_registration_sends_otp_then_allows_verified_login(auth_workspace):
    db, clinic = auth_workspace["db"], auth_workspace["clinic"]
    codes = []
    with (
        patch.object(registration, "_pepper", return_value=b"R" * 40),
        patch.object(registration.secrets, "randbelow", return_value=852741),
        patch.object(registration, "send_email_otp", side_effect=lambda email, code: codes.append((email, code))),
    ):
        registration.register(
            registration.RegistrationRequest(
                full_name="Noah NewPatient", email="noah@clinic.test", phone_number="9515336075",
                password="PatientPassword!123", clinic_slug=clinic.slug, verification_channel="email",
            ), db,
        )
        assert codes == [("noah@clinic.test", "852741")]
        with patch.object(registration, "set_tenant_scope", wraps=set_tenant_scope) as set_scope:
            login_response = registration.verify_registration(
                registration.RegistrationVerifyRequest(
                    channel="email", contact="noah@clinic.test", clinic_slug=clinic.slug, code="852741",
                ), db,
            )

        # Verification must set the tenant on the active PostgreSQL transaction,
        # not only in SQLAlchemy's in-memory session info, before loading pending data.
        assert (db, clinic.id) in [call.args[:2] for call in set_scope.call_args_list]

    assert login_response.user.role == UserRole.PATIENT.value
    assert login_response.user.email_verified is True
    assert login_response.user.phone_verified is False
    created_user = db.get(User, login_response.user.id)
    assert created_user.phone_number == "+919515336075"
    login_request = Request({"type": "http", "method": "POST", "path": "/auth/login", "headers": []})
    signed_in = auth.login(auth.LoginRequest(identifier="NOAH@CLINIC.TEST", password="PatientPassword!123"), login_request, db)
    assert signed_in.user.id == login_response.user.id
    with pytest.raises(HTTPException) as unverified_phone:
        auth.login(auth.LoginRequest(identifier="+919812345678", password="PatientPassword!123"), login_request, db)
    assert unverified_phone.value.status_code == 401


def test_doctor_and_receptionist_join_by_clinic_admin_invitation(auth_workspace):
    db, admin, clinic = auth_workspace["db"], auth_workspace["admin"], auth_workspace["clinic"]
    set_tenant_scope(db, clinic.id, actor_user_id=admin.id)
    with patch.object(invitations, "send_invitation_email") as send_invite:
        doctor_invite = invitations.create_staff_invitation(
            invitations.StaffInvitationRequest(email="doctor@clinic.test", role="doctor", specialization="Cardiology"),
            db, admin,
        )
        invite_url = send_invite.call_args.args[3]
        doctor_token = parse_qs(urlparse(invite_url).query)["token"][0]
        doctor_result = invitations.accept_invitation(
            invitations.InvitationAcceptRequest(
                token=doctor_token, full_name="Dr. Nia", phone_number="+919811112222",
                password="InvitedDoctorPass!123", specialization="Cardiology",
            ), db,
        )
        assert doctor_result.user["role"] == "doctor"
        doctor = db.scalar(select(User).where(User.email == "doctor@clinic.test"))
        profile = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == doctor.id))
        assert profile is not None and profile.specialization == "Cardiology"
        with pytest.raises(HTTPException):
            invitations.accept_invitation(
                invitations.InvitationAcceptRequest(
                    token=doctor_token, full_name="Dr. Nia", phone_number="+919811112222",
                    password="InvitedDoctorPass!123", specialization="Cardiology",
                ), db,
            )

        receptionist_invite = invitations.create_staff_invitation(
            invitations.StaffInvitationRequest(email="desk@clinic.test", role="receptionist"), db, admin,
        )
        invite_url = send_invite.call_args.args[3]
        receptionist_token = parse_qs(urlparse(invite_url).query)["token"][0]
        receptionist_result = invitations.accept_invitation(
            invitations.InvitationAcceptRequest(
                token=receptionist_token, full_name="Rae Desk", phone_number="+919833334444",
                password="InvitedReceptionist!456",
            ), db,
        )
        assert receptionist_result.user["role"] == "receptionist"
        assert db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == UUID(receptionist_result.user["id"]))) is None
        assert doctor_invite.delivery_sent and receptionist_invite.delivery_sent
from app.api.v1.endpoints import admin_doctors, admin_receptionists, platform
from app.models import PlatformAdmin


def test_clinic_admin_can_create_manage_doctor_and_receptionist(auth_workspace):
    db, admin, clinic = auth_workspace["db"], auth_workspace["admin"], auth_workspace["clinic"]
    set_tenant_scope(db, clinic.id, actor_user_id=admin.id)
    doctor_payload = admin_doctors.DoctorCreateRequest(
        full_name="Dr. Directory Test", email="directory-doctor@clinic.test",
        phone_number="+919866660001", initial_password="DoctorInitial!123",
        contact_verified_by_admin=True, specialization="Dermatology",
        experience_years=6, consultation_fee="45.00", bio=None,
        availability=[admin_doctors.AvailabilityInput(
            weekday=1, start_time="09:00", end_time="12:00", slot_minutes=30,
        )],
    )
    created_doctor = admin_doctors.create_doctor(doctor_payload, db, admin)
    assert created_doctor.full_name == "Dr. Directory Test"
    assert created_doctor.specialization == "Dermatology"
    disabled_doctor = admin_doctors.update_doctor_status(
        created_doctor.doctor_profile_id,
        admin_doctors.DoctorStatusRequest(is_active=False), db, admin,
    )
    assert disabled_doctor.is_active is False

    receptionist_payload = admin_receptionists.ReceptionistCreateRequest(
        full_name="Rae Directory Test", email="directory-desk@clinic.test",
        phone_number="+919866660002", initial_password="ReceptionInitial!123",
        contact_verified_by_admin=True,
    )
    created_receptionist = admin_receptionists.create_receptionist(receptionist_payload, db, admin)
    assert created_receptionist.full_name == "Rae Directory Test"
    disabled_receptionist = admin_receptionists.update_receptionist_status(
        created_receptionist.id,
        admin_receptionists.ReceptionistStatusRequest(is_active=False), db, admin,
    )
    assert disabled_receptionist.is_active is False


def test_platform_create_clinic_invite_and_owner_accept_flow(auth_workspace):
    db = auth_workspace["db"]
    owner = PlatformAdmin(
        id=uuid4(), full_name="Platform Owner", email="owner@platform.test",
        hashed_password=hash_password("PlatformPass!2345"), is_active=True,
    )
    db.add(owner)
    db.commit()
    payload = platform.ClinicCreateRequest(
        name="Fresh Platform Clinic", registration_number=f"REG-{uuid4().hex[:8]}",
        city="Pune", state="Maharashtra", phone_number="+919855550001",
        timezone="Asia/Kolkata", owner_email="new-owner@fresh.test",
    )
    with patch.object(platform, "send_invitation_email") as send_invite:
        created = platform.create_platform_clinic(payload, db, owner)
        assert created.status == "pending"
        assert created.invitation_sent is True
        url = send_invite.call_args.args[3]
        token = parse_qs(urlparse(url).query)["token"][0]

    accepted = invitations.accept_invitation(
        invitations.InvitationAcceptRequest(
            token=token, full_name="Fresh Clinic Admin", phone_number="+919855550002",
            password="FreshClinicAdmin!2345",
        ), db,
    )
    assert accepted.user["role"] == "admin"
    clinic = db.get(Clinic, created.id)
    assert clinic is not None and clinic.status == "active" and clinic.is_active is True
