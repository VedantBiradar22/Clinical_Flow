"""Run against the disposable PostgreSQL security-test database only."""
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4


def run_otp_concurrency(client, clinic_id):
    from app.api.v1.endpoints import login_otp, password_reset, registration
    from app.core.security import hash_password
    from app.db.session import SessionLocal, set_tenant_scope
    from app.models import EmailOtpChallenge, PendingRegistration

    code = "482619"

    def add_challenge(module, purpose, contact):
        recipient = module._recipient_hash("email", contact)
        challenge_id = str(uuid4())
        with SessionLocal() as db:
            db.add(EmailOtpChallenge(
                id=challenge_id, recipient_hash=recipient, purpose=purpose,
                code_digest=module._code_digest(challenge_id, recipient, code),
                expires_at_epoch=int(time.time()) + 600, attempts=0,
            ))
            db.commit()

    def simultaneous(path, body):
        barrier = Barrier(6)

        def request(_):
            barrier.wait(timeout=15)
            return client.post(path, json=body).status_code

        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(request, range(6)))

    contact = "doctor1@example.test"
    add_challenge(login_otp, login_otp.PURPOSE, contact)
    statuses = simultaneous("/api/v1/auth/login/otp/verify",
                            {"channel": "email", "contact": contact, "code": code})
    assert sorted(statuses) == [200, 401, 401, 401, 401, 401], statuses

    add_challenge(password_reset, password_reset.RESET_PURPOSE, contact)
    statuses = simultaneous("/api/v1/auth/password-reset/complete", {
        "channel": "email", "contact": contact, "code": code,
        "new_password": "NewFictionalPassword!456",
    })
    assert sorted(statuses) == [200, 400, 400, 400, 400, 400], statuses

    contact = "new-patient@example.test"
    with SessionLocal() as db:
        set_tenant_scope(db, clinic_id)
        db.add(PendingRegistration(
            clinic_id=clinic_id, full_name="Fictional New Patient", email=contact,
            phone_number="+919876543299", hashed_password=hash_password("FictionalPassword!123"),
            verification_channel="email", expires_at_epoch=int(time.time()) + 600,
        ))
        db.commit()
    add_challenge(registration, registration.PURPOSE, contact)
    statuses = simultaneous("/api/v1/auth/registration/verify", {
        "channel": "email", "contact": contact, "code": code, "clinic_slug": "test-clinic-1",
    })
    assert sorted(statuses) == [200, 400, 400, 400, 400, 400], statuses

    add_challenge(login_otp, login_otp.PURPOSE, "doctor2@example.test")
    statuses = simultaneous("/api/v1/auth/login/otp/verify", {
        "channel": "email", "contact": "doctor2@example.test", "code": "000000",
    })
    assert statuses == [401] * 6, statuses
    assert client.post("/api/v1/auth/login/otp/verify", json={
        "channel": "email", "contact": "doctor2@example.test", "code": code,
    }).status_code == 401, "Concurrent invalid attempts must exhaust the code"


def run_delivery_concurrency(client):
    from app.api.v1.endpoints import login_otp, password_reset, registration

    def exercise(module, path, body, allowed_statuses):
        barrier = Barrier(6)

        def send_slowly(*_args):
            time.sleep(0.25)

        def request(_):
            barrier.wait(timeout=15)
            return client.post(path, json=body).status_code

        with patch.object(module, "send_email_otp", side_effect=send_slowly) as send:
            with ThreadPoolExecutor(max_workers=6) as pool:
                statuses = list(pool.map(request, range(6)))
            assert all(status in allowed_statuses for status in statuses), statuses
            assert send.call_count == 1, (path, send.call_count)

    exercise(login_otp, "/api/v1/auth/login/otp/request",
             {"channel": "email", "contact": "doctor2@example.test"}, {202})
    exercise(password_reset, "/api/v1/auth/password-reset/request",
             {"channel": "email", "contact": "doctor2@example.test"}, {200})
    exercise(registration, "/api/v1/auth/register", {
        "full_name": "Fictional Concurrent Patient", "email": "concurrent@example.test",
        "phone_number": "+919876543298", "password": "FictionalPassword!123",
        "clinic_slug": "test-clinic-1", "verification_channel": "email",
    }, {202, 429})


def run_booking_concurrency(client, clinic_id, doctor_id, patient_headers):
    from datetime import datetime, time as clock_time, timedelta, timezone
    from app.db.session import SessionLocal, set_tenant_scope
    from app.models import DoctorAvailability

    day = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    slot = datetime.combine(day, clock_time(10), tzinfo=timezone.utc)
    with SessionLocal() as db:
        set_tenant_scope(db, clinic_id)
        db.add(DoctorAvailability(
            clinic_id=clinic_id, doctor_profile_id=doctor_id, weekday=day.weekday(),
            start_time=clock_time(10), end_time=clock_time(11), slot_minutes=30,
            is_active=True,
        ))
        db.commit()
    barrier = Barrier(6)

    def request(_):
        barrier.wait(timeout=15)
        return client.post("/api/v1/appointments", headers=patient_headers, json={
            "doctor_profile_id": str(doctor_id), "appointment_at_utc": slot.isoformat(),
            "reason": "Fictional concurrent booking",
        }).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(request, range(6)))
    assert sorted(statuses) == [201, 409, 409, 409, 409, 409], statuses


def run_appointment_change_concurrency(client, doctor_id, patient_headers):
    from datetime import datetime, time as clock_time, timedelta, timezone

    day = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    original = datetime.combine(day, clock_time(10), tzinfo=timezone.utc)
    target = original + timedelta(minutes=30)
    visits = client.get("/api/v1/appointments/me", headers=patient_headers).json()
    visit = next(item for item in visits if item["doctor_profile_id"] == str(doctor_id)
                 and datetime.fromisoformat(item["appointment_at_utc"]) == original)
    barrier = Barrier(2)

    def request(kind):
        barrier.wait(timeout=15)
        if kind == "reschedule":
            return client.patch(f"/api/v1/appointments/{visit['id']}/reschedule", headers=patient_headers,
                                json={"appointment_at_utc": target.isoformat()}).status_code
        return client.post("/api/v1/appointments", headers=patient_headers, json={
            "doctor_profile_id": str(doctor_id), "appointment_at_utc": target.isoformat(),
            "reason": "Fictional concurrent appointment change",
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        rescheduled, booked = list(pool.map(request, ("reschedule", "book")))
    assert (rescheduled, booked) in ((200, 409), (409, 201)), (rescheduled, booked)
    response = client.post(f"/api/v1/appointments/{visit['id']}/cancel", headers=patient_headers)
    assert response.status_code == 200, response.status_code
    released = response.json()["appointment_at_utc"]
    response = client.post("/api/v1/appointments", headers=patient_headers, json={
        "doctor_profile_id": str(doctor_id), "appointment_at_utc": released,
        "reason": "Fictional rebooking after cancellation",
    })
    assert response.status_code == 201, response.status_code
