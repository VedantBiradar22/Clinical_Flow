import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import create_engine, select, update, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import TenantMismatchError
from starlette.requests import Request

from app.api.v1.endpoints.admin_appointments import list_clinic_appointments
from app.api.v1.endpoints.admin_audit import list_audit_events
from app.api.v1.endpoints.admin_doctors import DoctorStatusRequest, list_admin_doctors, update_doctor_status
from app.api.v1.endpoints.admin_receptionists import list_receptionists
from app.api.v1.endpoints.auth import get_current_user
from app.api.v1.endpoints.clinic_admin import clinic_dashboard, get_clinic_settings
from app.api.v1.endpoints.invitations import InvitationAcceptRequest, accept_invitation, list_staff_invitations
from app.api.v1.endpoints.platform import get_current_platform_admin, list_platform_clinics
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import set_tenant_scope
from app.models import Appointment, AuditEvent, Clinic, DoctorProfile, User, UserRole
from app.models.clinic_invitation import ClinicInvitation
from app.models.platform_admin import PlatformAdmin
from app.models.platform_audit_event import PlatformAuditEvent


class TenantIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(cls.engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(cls.engine)
        cls.SessionLocal = sessionmaker(bind=cls.engine, expire_on_commit=False)
        cls.test_data = cls._seed_data()
        cls.platform_admin = cls._seed_platform_admin()

    @classmethod
    def tearDownClass(cls) -> None:
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()

    @classmethod
    def _seed_data(cls) -> dict:
        rows = {}
        with cls.SessionLocal() as db:
            clinics = []
            users = []
            profiles = []
            appointments = []
            for index in range(50):
                clinic = Clinic(
                    id=uuid4(),
                    name=f"Clinic {index:02d}",
                    slug=f"clinic-{index:02d}",
                    timezone="Asia/Kolkata",
                    is_active=True,
                )
                clinics.append(clinic)
                db.add(clinic)
            db.flush()

            for index, clinic in enumerate(clinics):
                admin = User(
                    id=uuid4(), clinic_id=clinic.id,
                    full_name=f"Admin {index:02d}",
                    email=f"admin{index}@clinic.test",
                    phone_number=f"+91990000{index:04d}",
                    hashed_password="not-used-in-this-test",
                    role=UserRole.ADMIN, is_active=True,
                    email_verified=True, phone_verified=True,
                )
                doctor_user = User(
                    id=uuid4(), clinic_id=clinic.id,
                    full_name=f"Doctor {index:02d}",
                    email=f"doctor{index}@clinic.test",
                    phone_number=f"+91880000{index:04d}",
                    hashed_password="not-used-in-this-test",
                    role=UserRole.DOCTOR, is_active=True,
                    email_verified=True, phone_verified=True,
                )
                patient = User(
                    id=uuid4(), clinic_id=clinic.id,
                    full_name=f"Patient {index:02d}",
                    email=f"patient{index}@clinic.test",
                    phone_number=f"+91770000{index:04d}",
                    hashed_password="not-used-in-this-test",
                    role=UserRole.PATIENT, is_active=True,
                    email_verified=True, phone_verified=True,
                )
                profile = DoctorProfile(
                    id=uuid4(), clinic_id=clinic.id, user_id=doctor_user.id,
                    specialization="General Medicine", experience_years=4,
                    consultation_fee=50, is_active=True,
                )
                appointment = Appointment(
                    id=uuid4(), clinic_id=clinic.id,
                    reference_code=f"CF-TEST-{index:04d}",
                    patient_id=patient.id, doctor_profile_id=profile.id,
                    specialization="General Medicine",
                    appointment_at_utc=datetime.now(timezone.utc) + timedelta(days=1),
                    duration_minutes=30, consultation_fee=50,
                )
                users.extend([admin, doctor_user, patient])
                profiles.append(profile)
                appointments.append(appointment)
                rows[index] = {
                    "clinic_id": clinic.id,
                    "admin_id": admin.id,
                    "doctor_profile_id": profile.id,
                    "doctor_user_id": doctor_user.id,
                    "patient_id": patient.id,
                    "appointment_id": appointment.id,
                }
            db.add_all(users)
            db.flush()
            db.add_all(profiles)
            db.flush()
            db.add_all(appointments)
            db.commit()
        return rows

    @classmethod
    def _seed_platform_admin(cls) -> PlatformAdmin:
        admin = PlatformAdmin(
            id=uuid4(), full_name="Platform Owner", email="owner@clinicflow.test",
            hashed_password=hash_password("TestPlatformPassword!234"), is_active=True,
        )
        with cls.SessionLocal() as db:
            db.add(admin)
            db.commit()
        return admin

    def setUp(self) -> None:
        pass

    def _headers(self, index: int, role: UserRole = UserRole.ADMIN) -> dict[str, str]:
        data = self.test_data[index]
        if role == UserRole.ADMIN:
            user_id = data["admin_id"]
        elif role == UserRole.DOCTOR:
            user_id = data["doctor_user_id"]
        else:
            user_id = data["patient_id"]
        return {
            "Authorization": "Bearer " + create_access_token(
                str(user_id), str(data["clinic_id"])
            )
        }

    def _current_user(self, db: Session, index: int, role: UserRole = UserRole.ADMIN) -> User:
        token = self._headers(index, role)["Authorization"].split(" ", 1)[1]
        request = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        return get_current_user(request=request, credentials=credentials, db=db)

    def test_all_fifty_clinics_only_see_their_own_doctors(self) -> None:
        for index in range(50):
            with self.SessionLocal() as db:
                current_user = self._current_user(db, index)
                rows = list_admin_doctors(
                    search=None,
                    is_active=None,
                    limit=100,
                    offset=0,
                    db=db,
                    current_user=current_user,
                )
                self.assertEqual([row.full_name for row in rows], [f"Doctor {index:02d}"])

    def test_clinic_dashboard_counts_never_mix_the_fifty_clinics(self) -> None:
        for index in range(50):
            with self.SessionLocal() as db:
                current_user = self._current_user(db, index)
                result = clinic_dashboard(db, current_user)
                self.assertEqual(result.counts["patients"], 1)
                self.assertEqual(result.counts["doctors"], 1)
                self.assertEqual(result.counts["active_staff"], 2)
                self.assertEqual(result.clinic.name, f"Clinic {index:02d}")

    def test_platform_clinic_directory_can_aggregate_fifty_tenants(self) -> None:
        with self.SessionLocal() as db:
            page = list_platform_clinics(None, "active", 100, 0, db, self.platform_admin)
            seeded_clinics = [row for row in page.items if row.name.startswith("Clinic ")]
            self.assertGreaterEqual(page.total, 50)
            self.assertEqual(len(seeded_clinics), 50)
            self.assertTrue(all(row.doctor_count == 1 and row.patient_count == 1 for row in seeded_clinics))

    def test_clinic_token_cannot_be_used_as_platform_admin_token(self) -> None:
        with self.SessionLocal() as db:
            token = self._headers(0)["Authorization"].split(" ", 1)[1]
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
            with self.assertRaises(HTTPException) as raised:
                get_current_platform_admin(credentials, db)
            self.assertEqual(raised.exception.status_code, 401)

    def test_invitation_acceptance_activates_pending_clinic_and_is_one_time(self) -> None:
        clinic_id = uuid4()
        token = "unit-test-invite-token-" + str(uuid4())
        import hashlib
        digest = hashlib.sha256((settings.otp_pepper.get_secret_value() + token).encode()).hexdigest()
        with self.SessionLocal() as db:
            clinic = Clinic(id=clinic_id, name="Pending Clinic", slug=f"pending-{clinic_id.hex[:8]}", timezone="Asia/Kolkata", owner_email="owner@pending.test", is_active=False, status="pending")
            db.add(clinic)
            db.commit()
            set_tenant_scope(db, clinic_id)
            db.add(ClinicInvitation(
                id=uuid4(), clinic_id=clinic_id, email="owner@pending.test", role="admin",
                token_hash=digest, expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            ))
            db.commit()
        with self.SessionLocal() as db:
            response = accept_invitation(InvitationAcceptRequest(
                token=token, full_name="New Owner", phone_number="+919811223344",
                password="StrongTestPassword!123",
            ), db)
            self.assertEqual(response.user["role"], "admin")
            self.assertEqual(str(response.user["id"]), response.user["id"])
            clinic = db.get(Clinic, clinic_id)
            self.assertTrue(clinic.is_active)
            self.assertEqual(clinic.status, "active")
            with self.assertRaises(HTTPException) as raised:
                accept_invitation(InvitationAcceptRequest(
                    token=token, full_name="New Owner", phone_number="+919811223344",
                    password="StrongTestPassword!123",
                ), db)
            self.assertIn(raised.exception.status_code, {404, 410})

    def test_patient_cannot_read_clinic_settings(self) -> None:
        with self.SessionLocal() as db:
            patient = self._current_user(db, 0, UserRole.PATIENT)
            with self.assertRaises(HTTPException) as raised:
                get_clinic_settings(db, patient)
            self.assertEqual(raised.exception.status_code, 403)

    def test_appointment_and_audit_pages_are_clinic_scoped(self) -> None:
        with self.SessionLocal() as db_a, self.SessionLocal() as db_b:
            admin_a = self._current_user(db_a, 0)
            admin_b = self._current_user(db_b, 1)
            page_a = list_clinic_appointments(None, None, None, 50, 0, db_a, admin_a)
            page_b = list_clinic_appointments(None, None, None, 50, 0, db_b, admin_b)
            self.assertEqual([row.reference_code for row in page_a.items], ["CF-TEST-0000"])
            self.assertEqual([row.reference_code for row in page_b.items], ["CF-TEST-0001"])
            events_a = list_audit_events(50, None, None, db_a, admin_a)
            events_b = list_audit_events(50, None, None, db_b, admin_b)
        ids_a = {row.resource_id for row in events_a}
        ids_b = {row.resource_id for row in events_b}
        self.assertTrue(ids_a)
        self.assertTrue(ids_a.isdisjoint(ids_b))

    def test_cross_clinic_doctor_update_is_hidden(self) -> None:
        target_id = self.test_data[1]["doctor_profile_id"]
        with self.SessionLocal() as db:
            current_user = self._current_user(db, 0)
            with self.assertRaises(HTTPException) as raised:
                update_doctor_status(
                    target_id,
                    DoctorStatusRequest(is_active=False),
                    db,
                    current_user,
                )
            self.assertEqual(raised.exception.status_code, 404)
        with self.SessionLocal() as db:
            target = db.get(DoctorProfile, target_id)
            self.assertTrue(target.is_active)

    def test_non_admin_cannot_access_admin_directory(self) -> None:
        with self.SessionLocal() as db:
            current_user = self._current_user(db, 0, UserRole.PATIENT)
            with self.assertRaises(HTTPException) as raised:
                list_receptionists(None, None, 50, 0, db, current_user)
            self.assertEqual(raised.exception.status_code, 403)

    def test_cross_clinic_orm_writes_and_bulk_writes_are_blocked(self) -> None:
        target_id = self.test_data[1]["doctor_profile_id"]
        with self.SessionLocal() as db:
            target = db.get(DoctorProfile, target_id)
            db.info["clinic_id"] = self.test_data[0]["clinic_id"]
            target.specialization = "Changed from another clinic"
            with self.assertRaises(TenantMismatchError):
                db.commit()

        with self.SessionLocal() as db:
            db.info["clinic_id"] = self.test_data[0]["clinic_id"]
            with self.assertRaises(TenantMismatchError):
                db.execute(update(DoctorProfile).values(specialization="bulk"))

    def test_composite_foreign_keys_reject_cross_clinic_appointment_links(self) -> None:
        clinic_a = self.test_data[0]
        clinic_b = self.test_data[1]
        with self.SessionLocal() as db:
            row = Appointment(
                id=uuid4(), clinic_id=clinic_a["clinic_id"],
                reference_code="CF-CROSS-CLINIC-REF",
                patient_id=clinic_b["patient_id"],
                doctor_profile_id=clinic_a["doctor_profile_id"],
                specialization="General Medicine",
                appointment_at_utc=datetime.now(timezone.utc) + timedelta(days=2),
                duration_minutes=30, consultation_fee=50,
            )
            db.add(row)
            with self.assertRaises(IntegrityError):
                db.commit()

    def test_audit_events_are_append_only(self) -> None:
        with self.SessionLocal() as db:
            db.info["clinic_id"] = self.test_data[0]["clinic_id"]
            audit = db.scalar(select(AuditEvent).limit(1))
            self.assertIsNotNone(audit)
            audit.action = "tampered"
            with self.assertRaises(TenantMismatchError):
                db.commit()

    def test_platform_audit_events_are_append_only(self) -> None:
        with self.SessionLocal() as db:
            event_row = PlatformAuditEvent(
                actor_admin_id=self.platform_admin.id, action="clinic.created",
                resource_type="clinic", resource_id="test-clinic",
                outcome="success", request_id=str(uuid4()),
            )
            db.add(event_row)
            db.commit()
            event_row.action = "tampered"
            with self.assertRaises(TenantMismatchError):
                db.commit()


if __name__ == "__main__":
    unittest.main()
