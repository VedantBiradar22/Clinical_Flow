"""add clinic ownership and append-only audit events

Revision ID: a51d2c7f901b
Revises: 8969cea6a806
Create Date: 2026-12-08

"""
from typing import Sequence, Union
from uuid import UUID

from alembic import op
import sqlalchemy as sa


revision: str = "a51d2c7f901b"
down_revision: Union[str, Sequence[str], None] = "8969cea6a806"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_CLINIC_ID = UUID("8b973ae1-6250-4c70-8f4e-510c83f00001")


def _add_tenant_column(table_name: str, *, unique_id: bool = False) -> None:
    op.add_column(table_name, sa.Column("clinic_id", sa.Uuid(), nullable=True))
    op.execute(
        sa.update(sa.table(table_name, sa.column("clinic_id", sa.Uuid()))).values(
            clinic_id=DEFAULT_CLINIC_ID
        )
    )
    with op.batch_alter_table(table_name) as batch:
        batch.alter_column("clinic_id", existing_type=sa.Uuid(), nullable=False)
        batch.create_foreign_key(
            f"fk_{table_name}_clinic_id",
            "clinics",
            ["clinic_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_index(f"ix_{table_name}_clinic_id", ["clinic_id"])
        if unique_id:
            batch.create_unique_constraint(
                f"uq_{table_name}_clinic_id", ["clinic_id", "id"]
            )


def upgrade() -> None:
    op.create_table(
        "clinics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    clinic_table = sa.table(
        "clinics",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("slug", sa.String()),
        sa.column("timezone", sa.String()),
        sa.column("is_active", sa.Boolean()),
    )
    op.bulk_insert(
        clinic_table,
        [
            {
                "id": DEFAULT_CLINIC_ID,
                "name": "Harborview Family Clinic",
                "slug": "harborview",
                "timezone": "UTC",
                "is_active": True,
            }
        ],
    )
    op.create_index("ix_clinics_slug", "clinics", ["slug"], unique=True)

    _add_tenant_column("users", unique_id=True)
    _add_tenant_column("doctor_profiles", unique_id=True)
    with op.batch_alter_table("doctor_profiles") as batch:
        batch.create_foreign_key(
            "fk_doctor_profiles_clinic_user",
            "users",
            ["clinic_id", "user_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )

    _add_tenant_column("doctor_availability")
    with op.batch_alter_table("doctor_availability") as batch:
        batch.create_foreign_key(
            "fk_doctor_availability_clinic_profile",
            "doctor_profiles",
            ["clinic_id", "doctor_profile_id"],
            ["clinic_id", "id"],
            ondelete="CASCADE",
        )

    _add_tenant_column("appointments", unique_id=True)
    with op.batch_alter_table("appointments") as batch:
        batch.create_foreign_key(
            "fk_appointments_clinic_patient",
            "users",
            ["clinic_id", "patient_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_appointments_clinic_doctor",
            "doctor_profiles",
            ["clinic_id", "doctor_profile_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_index(
            "ix_appointments_clinic_patient_date",
            ["clinic_id", "patient_id", "appointment_at_utc"],
        )
        batch.create_index(
            "ix_appointments_clinic_doctor_date",
            ["clinic_id", "doctor_profile_id", "appointment_at_utc"],
        )
        batch.create_index(
            "ix_appointments_clinic_status_date",
            ["clinic_id", "status", "appointment_at_utc"],
        )

    _add_tenant_column("clinical_notes")
    with op.batch_alter_table("clinical_notes") as batch:
        batch.create_foreign_key(
            "fk_clinical_notes_clinic_appointment",
            "appointments",
            ["clinic_id", "appointment_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_clinical_notes_clinic_patient",
            "users",
            ["clinic_id", "patient_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_clinical_notes_clinic_doctor",
            "doctor_profiles",
            ["clinic_id", "doctor_profile_id"],
            ["clinic_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_index(
            "ix_clinical_notes_clinic_patient_created",
            ["clinic_id", "patient_id", "created_at"],
        )
        batch.create_index(
            "ix_clinical_notes_clinic_doctor_created",
            ["clinic_id", "doctor_profile_id", "created_at"],
        )

    _add_tenant_column("pending_registrations")
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("clinic_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_clinic_created", "audit_events", ["clinic_id", "created_at"])
    op.create_index(
        "ix_audit_events_clinic_action_created",
        "audit_events",
        ["clinic_id", "action", "created_at"],
    )
    op.create_index("ix_audit_events_clinic_id", "audit_events", ["clinic_id"])

    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute(
            "CREATE TRIGGER audit_events_no_update BEFORE UPDATE ON audit_events "
            "BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END"
        )
        op.execute(
            "CREATE TRIGGER audit_events_no_delete BEFORE DELETE ON audit_events "
            "BEGIN SELECT RAISE(ABORT, 'audit events are append-only'); END"
        )
    elif bind.dialect.name == "postgresql":
        op.execute(
            "CREATE FUNCTION reject_audit_event_mutation() RETURNS trigger AS $$ "
            "BEGIN RAISE EXCEPTION 'audit events are append-only'; END; $$ LANGUAGE plpgsql"
        )
        op.execute(
            "CREATE TRIGGER audit_events_no_mutation BEFORE UPDATE OR DELETE ON audit_events "
            "FOR EACH ROW EXECUTE FUNCTION reject_audit_event_mutation()"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS audit_events_no_update")
        op.execute("DROP TRIGGER IF EXISTS audit_events_no_delete")
    elif bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS audit_events_no_mutation ON audit_events")
        op.execute("DROP FUNCTION IF EXISTS reject_audit_event_mutation()")

    op.drop_index("ix_audit_events_clinic_id", table_name="audit_events")
    op.drop_index("ix_audit_events_clinic_action_created", table_name="audit_events")
    op.drop_index("ix_audit_events_clinic_created", table_name="audit_events")
    op.drop_table("audit_events")

    with op.batch_alter_table("pending_registrations") as batch:
        batch.drop_index("ix_pending_registrations_clinic_id")
        batch.drop_constraint("fk_pending_registrations_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    with op.batch_alter_table("clinical_notes") as batch:
        batch.drop_index("ix_clinical_notes_clinic_doctor_created")
        batch.drop_index("ix_clinical_notes_clinic_patient_created")
        batch.drop_constraint("fk_clinical_notes_clinic_doctor", type_="foreignkey")
        batch.drop_constraint("fk_clinical_notes_clinic_patient", type_="foreignkey")
        batch.drop_constraint("fk_clinical_notes_clinic_appointment", type_="foreignkey")
        batch.drop_index("ix_clinical_notes_clinic_id")
        batch.drop_constraint("fk_clinical_notes_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    with op.batch_alter_table("appointments") as batch:
        batch.drop_index("ix_appointments_clinic_status_date")
        batch.drop_index("ix_appointments_clinic_doctor_date")
        batch.drop_index("ix_appointments_clinic_patient_date")
        batch.drop_constraint("fk_appointments_clinic_doctor", type_="foreignkey")
        batch.drop_constraint("fk_appointments_clinic_patient", type_="foreignkey")
        batch.drop_constraint("uq_appointments_clinic_id", type_="unique")
        batch.drop_index("ix_appointments_clinic_id")
        batch.drop_constraint("fk_appointments_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    with op.batch_alter_table("doctor_availability") as batch:
        batch.drop_constraint("fk_doctor_availability_clinic_profile", type_="foreignkey")
        batch.drop_index("ix_doctor_availability_clinic_id")
        batch.drop_constraint("fk_doctor_availability_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    with op.batch_alter_table("doctor_profiles") as batch:
        batch.drop_constraint("fk_doctor_profiles_clinic_user", type_="foreignkey")
        batch.drop_constraint("uq_doctor_profiles_clinic_id", type_="unique")
        batch.drop_index("ix_doctor_profiles_clinic_id")
        batch.drop_constraint("fk_doctor_profiles_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("uq_users_clinic_id", type_="unique")
        batch.drop_index("ix_users_clinic_id")
        batch.drop_constraint("fk_users_clinic_id", type_="foreignkey")
        batch.drop_column("clinic_id")

    op.drop_index("ix_clinics_slug", table_name="clinics")
    op.drop_table("clinics")
