"""Enable PostgreSQL row-level security for clinic-owned tables.

Revision ID: b15f0e43f8d2
Revises: a51d2c7f901b
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op


revision: str = "b15f0e43f8d2"
down_revision: Union[str, Sequence[str], None] = "a51d2c7f901b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_TABLES = (
    "users",
    "doctor_profiles",
    "doctor_availability",
    "appointments",
    "clinical_notes",
    "pending_registrations",
    "audit_events",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for table in TENANT_TABLES:
        policy = f"{table}_clinic_isolation"
        clinic_check = (
            "clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid"
        )
        visible = clinic_check
        if table == "users":
            visible = (
                f"({clinic_check} OR "
                "current_setting('app.auth_lookup', true) = 'on')"
            )
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {policy} ON {table} "
            f"USING ({visible}) WITH CHECK ({clinic_check})"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for table in reversed(TENANT_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_clinic_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
