"""Seed fictional ClinicFlow demo tenants into a fresh Neon database only."""
from __future__ import annotations

import hashlib
import hmac
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import inspect, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.services.demo_data import (  # noqa: E402
    DEMO_PASSWORD,
    DemoSeedOptions,
    LEGACY_BOOTSTRAP_CLINIC_ID,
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
    "clinic_invitations",
    "platform_admins",
}
REQUIRED_FORCED_RLS_TABLES = {
    "users",
    "doctor_profiles",
    "doctor_availability",
    "appointments",
    "clinical_notes",
    "audit_events",
    "clinic_invitations",
    "pending_registrations",
}
GLOBAL_TABLES = {
    "email_otp_challenges",
    "platform_admins",
    "platform_audit_events",
}


def assert_safe_demo_target() -> None:
    if settings.app_env != "test":
        raise SystemExit("Refusing to seed Neon unless APP_ENV=test.")

    url = make_url(settings.database_url)
    if url.get_backend_name() != "postgresql":
        raise SystemExit("Refusing: DATABASE_URL must point to PostgreSQL.")
    if url.username != "clinicflow_app":
        raise SystemExit("Refusing: runtime must connect as clinicflow_app.")
    if not url.host or not url.host.endswith(".aws.neon.tech"):
        raise SystemExit("Refusing: expected a Neon database hostname.")
    if "-pooler" in url.host:
        raise SystemExit("Refusing: use the direct Neon endpoint for this seed operation.")
    if (url.database or "").lower() != "neondb":
        raise SystemExit("Refusing: this seed script only targets the neondb database.")

    # Require explicit confirmation of the direct endpoint for a disposable branch.
    fingerprint = hashlib.sha256(f"{url.host}/{url.database}".encode()).hexdigest()
    if not hmac.compare_digest(os.environ.get("DEMO_SEED_TARGET_SHA256", ""), fingerprint):
        raise SystemExit("Refusing: confirm the disposable endpoint with DEMO_SEED_TARGET_SHA256.")

    existing_tables = set(inspect(engine).get_table_names())
    missing_tables = REQUIRED_TABLES - existing_tables
    if missing_tables:
        raise SystemExit(
            "Refusing: migration schema is incomplete; missing "
            + ", ".join(sorted(missing_tables))
        )

    with engine.connect() as connection:
        role = connection.execute(text("""
            SELECT current_user, rolbypassrls
            FROM pg_roles
            WHERE rolname = current_user
        """)).one()
        if role[0] != "clinicflow_app" or role[1]:
            raise SystemExit(
                "Refusing: database role must be clinicflow_app with BYPASSRLS disabled."
            )

        forced_rls = set(connection.execute(text("""
            SELECT c.relname
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relkind = 'r'
              AND c.relrowsecurity
              AND c.relforcerowsecurity
        """)).scalars().all())
        missing_rls = REQUIRED_FORCED_RLS_TABLES - forced_rls
        if missing_rls:
            raise SystemExit(
                "Refusing: forced RLS is missing from " + ", ".join(sorted(missing_rls))
            )

        connection.commit()
        with connection.begin():
            clinic_rows = connection.execute(text("""
                SELECT id::text AS id, slug, name
                FROM public.clinics
                ORDER BY slug
            """)).all()
            if len(clinic_rows) > 1:
                raise SystemExit("Refusing to seed: database has multiple clinic records.")
            if clinic_rows:
                clinic = clinic_rows[0]
                if (
                    clinic.id != str(LEGACY_BOOTSTRAP_CLINIC_ID)
                    or clinic.slug != "harborview"
                    or clinic.name != "Harborview Family Clinic"
                ):
                    raise SystemExit(
                        "Refusing to seed: the existing clinic is not the expected empty bootstrap clinic."
                    )
                connection.execute(
                    text("SELECT set_config('app.clinic_id', :clinic_id, true)"),
                    {"clinic_id": clinic.id},
                )
                for table in sorted(REQUIRED_FORCED_RLS_TABLES):
                    count = connection.execute(
                        text(f'SELECT count(*) FROM public."{table}"')
                    ).scalar_one()
                    if count:
                        raise SystemExit(
                            f"Refusing to seed: bootstrap tenant already has rows in {table}."
                        )

            for table in sorted(GLOBAL_TABLES):
                count = connection.execute(
                    text(f'SELECT count(*) FROM public."{table}"')
                ).scalar_one()
                if count:
                    raise SystemExit(
                        f"Refusing to seed: database already has rows in {table}."
                    )


def main() -> None:
    options = DemoSeedOptions()
    options.validate()
    assert_safe_demo_target()

    with SessionLocal() as db:
        totals = seed_demo_data(db, options)

    print("Fictional demo data seeded successfully in Neon.")
    for name, count in totals.items():
        print(f"{name.replace('_', ' ').title()}: {count:,}")
    print("Platform account: platform.admin@clinicflow.test")
    print("Clinic 01 admin: admin.demo01.01@clinicflow.test")
    print("Clinic 01 doctor: doctor.demo01.01@clinicflow.test")
    print("Clinic 01 receptionist: reception.demo01.01@clinicflow.test")
    print("Clinic 01 patient: patient.demo01.01@clinicflow.test")
    print("Shared fictional demo password:", DEMO_PASSWORD)
    print("All demo accounts use fictional data and reserved .test emails.")


if __name__ == "__main__":
    main()
