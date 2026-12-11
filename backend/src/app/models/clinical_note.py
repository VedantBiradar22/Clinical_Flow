import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tenant import TenantScoped


class ClinicalNoteStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"


class ClinicalNote(TenantScoped, Base):
    __tablename__ = "clinical_notes"

    __table_args__ = (
        Index(
            "ix_clinical_notes_patient_created",
            "patient_id",
            "created_at",
        ),
        Index(
            "ix_clinical_notes_doctor_created",
            "doctor_profile_id",
            "created_at",
        ),
        Index(
            "ix_clinical_notes_clinic_patient_created",
            "clinic_id",
            "patient_id",
            "created_at",
        ),
        Index(
            "ix_clinical_notes_clinic_doctor_created",
            "clinic_id",
            "doctor_profile_id",
            "created_at",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "appointment_id"],
            ["appointments.clinic_id", "appointments.id"],
            ondelete="RESTRICT",
            name="fk_clinical_notes_clinic_appointment",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "patient_id"],
            ["users.clinic_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_clinical_notes_clinic_patient",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "doctor_profile_id"],
            ["doctor_profiles.clinic_id", "doctor_profiles.id"],
            ondelete="RESTRICT",
            name="fk_clinical_notes_clinic_doctor",
        ),
        CheckConstraint(
            "(status != 'approved') OR "
            "(ai_summary IS NOT NULL AND "
            "approved_by_user_id IS NOT NULL AND "
            "approved_at IS NOT NULL)",
            name="ck_clinical_note_approval_details",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("appointments.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    doctor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("doctor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )

    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    patient_symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    examination_findings: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessment: Mapped[str | None] = mapped_column(Text, nullable=True)
    treatment_plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_recommendations: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ClinicalNoteStatus] = mapped_column(
        SqlEnum(
            ClinicalNoteStatus,
            name="clinical_note_status",
            native_enum=False,
            values_callable=lambda statuses: [
                status.value for status in statuses
            ],
        ),
        nullable=False,
        default=ClinicalNoteStatus.DRAFT,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
