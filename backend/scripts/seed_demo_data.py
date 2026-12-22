"""Seed the isolated local ClinicFlow demo database; never production."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import func, inspect, select
from sqlalchemy.engine import make_url

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import Clinic, PlatformAdmin, User  # noqa: E402
from app.services.demo_data import (  # noqa: E402
    DEMO_PASSWORD,
    DemoSeedOptions,
    LEGACY_BOOTSTRAP_CLINIC_ID,
    expected_demo_slugs,
    seed_demo_data,
)


REQUIRED_TABLES = {
    "clinics",
    "users",
    "doctor_profiles",
    "doctor_availability",
    "appointments",
    "clinical_notes",
    "audit_events",
    "platform_admins",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create fictional ClinicFlow multi-clinic test data in clinicflow_demo.db."
    )
    parser.add_argument("--clinics", type=int, default=12)
    parser.add_argument("--patients-per-clinic", type=int, default=15)
    parser.add_argument("--doctors-per-clinic", type=int, default=6)
    parser.add_argument("--receptionists-per-clinic", type=int, default=2)
    parser.add_argument("--appointments-per-clinic", type=int, default=24)
    return parser.parse_args()


def assert_safe_demo_target() -> None:
    if settings.app_env == "production":
        raise SystemExit("Refusing to seed while APP_ENV=production.")

    database_url = make_url(settings.database_url)
    if database_url.get_backend_name() != "sqlite":
        raise SystemExit("Demo seeding is restricted to local SQLite; no cloud database is modified.")

    db_path = Path(database_url.database or "").resolve()
    allowed_path = (PROJECT_ROOT / "clinicflow_demo.db").resolve()
    if db_path != allowed_path:
        raise SystemExit(
            "Refusing to seed this database. Set DATABASE_URL=sqlite:///./clinicflow_demo.db "
            "from the backend folder first."
        )

    missing_tables = REQUIRED_TABLES - set(inspect(engine).get_table_names())
    if missing_tables:
        names = ", ".join(sorted(missing_tables))
        raise SystemExit(
            f"Database schema is not ready (missing: {names}). Run Alembic migrations first."
        )


def report_if_already_seeded(options: DemoSeedOptions) -> bool:
    with SessionLocal() as db:
        clinic_count = db.scalar(select(func.count()).select_from(Clinic)) or 0
        user_count = db.scalar(select(func.count()).select_from(User)) or 0
        platform_count = db.scalar(select(func.count()).select_from(PlatformAdmin)) or 0
        if not (clinic_count or user_count or platform_count):
            return False

        slugs = set(db.scalars(select(Clinic.slug)).all())
        expected_slugs = expected_demo_slugs(options.clinics)
        expected_users = options.clinics * (
            1
            + options.doctors_per_clinic
            + options.receptionists_per_clinic
            + options.patients_per_clinic
        )
        if (
            slugs == expected_slugs
            and user_count == expected_users
            and platform_count == 1
        ):
            print("This demo database already contains the requested fictional clinic set.")
            print(f"Clinics: {clinic_count}; clinic users: {user_count}; platform admins: {platform_count}")
            print("No data was changed.")
            return True

        clinic_rows = list(db.scalars(select(Clinic)).all())
        if (
            len(clinic_rows) == 1
            and clinic_rows[0].id == LEGACY_BOOTSTRAP_CLINIC_ID
            and clinic_rows[0].slug == "harborview"
            and clinic_rows[0].name == "Harborview Family Clinic"
            and user_count == 0
            and platform_count == 0
        ):
            return False

        raise SystemExit(
            "Refusing to seed a non-empty database or overwrite existing rows. "
            "Use a fresh isolated clinicflow_demo.db file."
        )


def main() -> None:
    args = parse_args()
    options = DemoSeedOptions(
        clinics=args.clinics,
        patients_per_clinic=args.patients_per_clinic,
        doctors_per_clinic=args.doctors_per_clinic,
        receptionists_per_clinic=args.receptionists_per_clinic,
        appointments_per_clinic=args.appointments_per_clinic,
    )
    options.validate()
    assert_safe_demo_target()
    if report_if_already_seeded(options):
        return

    with SessionLocal() as db:
        totals = seed_demo_data(db, options)

    print("Fictional demo data seeded successfully into clinicflow_demo.db.")
    for name, count in totals.items():
        print(f"{name.replace('_', ' ').title()}: {count:,}")
    print()
    print("Demo login (same password for all demo accounts):")
    print(f"  Platform owner: {DEMO_PASSWORD}")
    print(f"  Platform email: platform.admin@clinicflow.test")
    print(f"  Clinic 01 admin: admin.demo01.01@clinicflow.test")
    print(f"  Clinic 01 doctor: doctor.demo01.01@clinicflow.test")
    print(f"  Clinic 01 receptionist: reception.demo01.01@clinicflow.test")
    print(f"  Clinic 01 patient: patient.demo01.01@clinicflow.test")
    print("All demo emails use the reserved .test domain; contact data is fictional.")


if __name__ == "__main__":
    main()
