"""Add platform operators, clinic directory fields and staff invitations.

Revision ID: c31b70a44d61
Revises: b15f0e43f8d2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c31b70a44d61"
down_revision: Union[str, Sequence[str], None] = "b15f0e43f8d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("clinics") as batch:
        batch.add_column(sa.Column("registration_number", sa.String(80), nullable=True))
        batch.add_column(sa.Column("city", sa.String(100), nullable=True))
        batch.add_column(sa.Column("state", sa.String(100), nullable=True))
        batch.add_column(sa.Column("phone_number", sa.String(20), nullable=True))
        batch.add_column(sa.Column("owner_email", sa.String(254), nullable=True))
        batch.add_column(sa.Column("status", sa.String(16), nullable=False, server_default="active"))
        batch.create_unique_constraint("uq_clinics_registration_number", ["registration_number"])

    op.create_table(
        "platform_admins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_platform_admins_email"),
    )
    op.create_index("ix_platform_admins_email", "platform_admins", ["email"], unique=True)

    op.create_table(
        "clinic_invitations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("clinic_id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("phone_number", sa.String(20), nullable=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("specialization", sa.String(100), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_clinic_invitations_token_hash"),
    )
    op.create_index("ix_clinic_invitations_clinic_id", "clinic_invitations", ["clinic_id"])
    op.create_index("ix_clinic_invitations_token_hash", "clinic_invitations", ["token_hash"], unique=True)
    op.create_index("ix_clinic_invitations_clinic_email", "clinic_invitations", ["clinic_id", "email"])

    op.create_table(
        "platform_audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_admin_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["actor_admin_id"], ["platform_admins.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_platform_audit_created", "platform_audit_events", ["created_at", "id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table in ("users", "doctor_profiles", "doctor_availability", "appointments", "clinical_notes", "pending_registrations", "audit_events"):
            policy = f"{table}_clinic_isolation"
            if table == "users":
                visible = "(clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid OR current_setting('app.auth_lookup', true) = 'on' OR current_setting('app.platform_admin', true) = 'on')"
            else:
                visible = f"(clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid OR current_setting('app.platform_admin', true) = 'on')"
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {table}")
            op.execute(f"CREATE POLICY {policy} ON {table} USING ({visible}) WITH CHECK (clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid)")
        op.execute("ALTER TABLE clinic_invitations ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE clinic_invitations FORCE ROW LEVEL SECURITY")
        op.execute("CREATE POLICY clinic_invitations_clinic_isolation ON clinic_invitations USING (clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid OR current_setting('app.auth_lookup', true) = 'on' OR current_setting('app.platform_admin', true) = 'on') WITH CHECK (clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid)")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS clinic_invitations_clinic_isolation ON clinic_invitations")
        op.execute("ALTER TABLE clinic_invitations NO FORCE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE clinic_invitations DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_clinic_invitations_clinic_email", table_name="clinic_invitations")
    op.drop_index("ix_clinic_invitations_token_hash", table_name="clinic_invitations")
    op.drop_index("ix_clinic_invitations_clinic_id", table_name="clinic_invitations")
    op.drop_table("clinic_invitations")
    op.drop_index("ix_platform_audit_created", table_name="platform_audit_events")
    op.drop_table("platform_audit_events")
    op.drop_index("ix_platform_admins_email", table_name="platform_admins")
    op.drop_table("platform_admins")
    with op.batch_alter_table("clinics") as batch:
        batch.drop_constraint("uq_clinics_registration_number", type_="unique")
        batch.drop_column("owner_email")
        batch.drop_column("status")
        batch.drop_column("phone_number")
        batch.drop_column("state")
        batch.drop_column("city")
        batch.drop_column("registration_number")
