from __future__ import annotations

import unittest
from collections import Counter

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import set_tenant_scope
from app.models import (
    Appointment,
    AuditEvent,
    Clinic,
    ClinicalNote,
    DoctorAvailability,
    DoctorProfile,
    User,
    UserRole,
)
from app.api.v1.endpoints.admin_appointments import list_clinic_appointments
from app.api.v1.endpoints.admin_doctors import list_admin_doctors
from app.api.v1.endpoints.admin_receptionists import list_receptionists
from app.api.v1.endpoints.clinic_admin import clinic_dashboard
from app.services.demo_data import (
    DemoSeedOptions,
    LEGACY_BOOTSTRAP_CLINIC_ID,
    seed_demo_data,
)


class DemoDatasetTests(unittest.TestCase):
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

    @classmethod
    def tearDownClass(cls) -> None:
        Base.metadata.drop_all(cls.engine)
        cls.engine.dispose()

    def setUp(self) -> None:
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)

    def test_seed_creates_realistic_multi_tenant_dataset_and_scoped_queries(self) -> None:
        with self.SessionLocal() as db:
            totals = seed_demo_data(db, DemoSeedOptions())

        self.assertEqual(totals["clinics"], 12)
        self.assertEqual(totals["patients"], 12 * 15)
        self.assertEqual(totals["doctors"], 12 * 6)
        self.assertEqual(totals["receptionists"], 12 * 2)
        self.assertEqual(totals["clinic_admins"], 12)
        self.assertEqual(totals["appointments"], 12 * 24)
        self.assertGreater(totals["clinical_notes"], 0)

        with self.SessionLocal() as db:
            clinic_ids = list(
                db.scalars(
                    select(Clinic.id).where(Clinic.slug.in_(
                        ["clinicflow-demo-01", "clinicflow-demo-02"]
                    )).order_by(Clinic.slug)
                ).all()
            )

        self.assertEqual(len(clinic_ids), 2)
        clinic_a, _clinic_b = clinic_ids
        with self.SessionLocal() as db:
            set_tenant_scope(db, clinic_a)
            admin = db.scalar(
                select(User).where(User.email == "admin.demo01.01@clinicflow.test")
            )
            self.assertIsNotNone(admin)
            role_counts = Counter(db.scalars(select(User.role)).all())
            self.assertEqual(role_counts[UserRole.ADMIN], 1)
            self.assertEqual(role_counts[UserRole.DOCTOR], 6)
            self.assertEqual(role_counts[UserRole.RECEPTIONIST], 2)
            self.assertEqual(role_counts[UserRole.PATIENT], 15)
            self.assertEqual(db.scalar(select(func.count()).select_from(DoctorProfile)), 6)
            self.assertEqual(db.scalar(select(func.count()).select_from(DoctorAvailability)), 30)
            self.assertEqual(db.scalar(select(func.count()).select_from(Appointment)), 24)
            self.assertGreater(db.scalar(select(func.count()).select_from(ClinicalNote)), 0)
            self.assertGreater(db.scalar(select(func.count()).select_from(AuditEvent)), 0)

            dashboard = clinic_dashboard(db, admin)
            self.assertEqual(dashboard.counts["patients"], 15)
            self.assertEqual(dashboard.counts["doctors"], 6)
            doctor_rows = list_admin_doctors(None, None, 100, 0, db, admin)
            receptionist_rows = list_receptionists(None, None, 50, 0, db, admin)
            appointment_page = list_clinic_appointments(
                None, None, None, 50, 0, db, admin
            )
            self.assertEqual(len(doctor_rows), 6)
            self.assertEqual(len(receptionist_rows), 2)
            self.assertEqual(len(appointment_page.items), 24)

        with self.SessionLocal() as unscoped_db:
            clinic_b_patient_id = unscoped_db.scalar(
                select(User.id).where(User.email == "patient.demo02.01@clinicflow.test")
            )
            self.assertIsNotNone(clinic_b_patient_id)

        with self.SessionLocal() as db:
            set_tenant_scope(db, clinic_a)
            hidden_patient = db.scalar(
                select(User).where(User.id == clinic_b_patient_id)
            )
            self.assertIsNone(hidden_patient)

    def test_seed_refuses_overwriting_existing_data(self) -> None:
        with self.SessionLocal() as db:
            seed_demo_data(db, DemoSeedOptions())
        with self.SessionLocal() as db:
            with self.assertRaisesRegex(ValueError, "non-empty database"):
                seed_demo_data(db, DemoSeedOptions())

    def test_seed_reuses_only_the_known_empty_migration_placeholder(self) -> None:
        with self.SessionLocal() as db:
            db.add(Clinic(
                id=LEGACY_BOOTSTRAP_CLINIC_ID,
                name="Harborview Family Clinic",
                slug="harborview",
                timezone="UTC",
                is_active=True,
            ))
            db.commit()
        with self.SessionLocal() as db:
            totals = seed_demo_data(db, DemoSeedOptions())
            self.assertEqual(totals["clinics"], 12)
            self.assertEqual(
                db.scalar(select(func.count()).select_from(Clinic)), 12
            )

    def test_options_enforce_requested_sample_size(self) -> None:
        DemoSeedOptions(
            clinics=4,
            patients_per_clinic=20,
            appointments_per_clinic=44,
        ).validate()
        DemoSeedOptions(clinics=50).validate()
        with self.assertRaisesRegex(ValueError, "between 4 and 50"):
            DemoSeedOptions(clinics=51).validate()
        with self.assertRaisesRegex(ValueError, "between 4 and 50"):
            DemoSeedOptions(clinics=2).validate()
        with self.assertRaisesRegex(ValueError, "between 5 and 7"):
            DemoSeedOptions(doctors_per_clinic=3).validate()


if __name__ == "__main__":
    unittest.main()
