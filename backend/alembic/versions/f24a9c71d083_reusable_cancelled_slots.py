"""Allow cancelled appointment slots to be booked again.

Revision ID: f24a9c71d083
Revises: e81d7b4c902a
"""
from alembic import op
import sqlalchemy as sa

revision = "f24a9c71d083"
down_revision = "e81d7b4c902a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("appointments") as batch:
        batch.drop_constraint("uq_appointment_doctor_slot", type_="unique")
    op.create_index(
        "uq_appointment_active_doctor_slot", "appointments",
        ["doctor_profile_id", "appointment_at_utc"], unique=True,
        postgresql_where=sa.text("status <> 'cancelled'"),
        sqlite_where=sa.text("status <> 'cancelled'"),
    )


def downgrade() -> None:
    # Restoring the old constraint is unsafe after a cancelled slot is reused.
    duplicates = op.get_bind().execute(sa.text(
        "SELECT 1 FROM appointments GROUP BY doctor_profile_id, appointment_at_utc "
        "HAVING count(*) > 1 LIMIT 1"
    )).first()
    if duplicates:
        raise RuntimeError("Cannot downgrade after a cancelled slot has been reused.")
    op.drop_index("uq_appointment_active_doctor_slot", table_name="appointments")
    with op.batch_alter_table("appointments") as batch:
        batch.create_unique_constraint(
            "uq_appointment_doctor_slot", ["doctor_profile_id", "appointment_at_utc"]
        )
