import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tenant import TenantScoped


class AppointmentStatus(str, Enum):
    BOOKED = "booked"
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    WAITING = "waiting"
    IN_CONSULTATION = "in_consultation"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class Appointment(TenantScoped, Base):
    __tablename__ = "appointments"

    __table_args__ = (
        Index(
            "uq_appointment_active_doctor_slot", "doctor_profile_id", "appointment_at_utc",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
            sqlite_where=text("status <> 'cancelled'"),
        ),
        UniqueConstraint("clinic_id", "id", name="uq_appointments_clinic_id"),
        ForeignKeyConstraint(
            ["clinic_id", "patient_id"],
            ["users.clinic_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_appointments_clinic_patient",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "doctor_profile_id"],
            ["doctor_profiles.clinic_id", "doctor_profiles.id"],
            ondelete="RESTRICT",
            name="fk_appointments_clinic_doctor",
        ),
        CheckConstraint(
            "duration_minutes > 0",
            name="ck_appointment_duration_positive",
        ),
        CheckConstraint(
            "consultation_fee >= 0",
            name="ck_appointment_fee_nonnegative",
        ),
        Index(
            "ix_appointments_patient_date",
            "patient_id",
            "appointment_at_utc",
        ),
        Index(
            "ix_appointments_doctor_date",
            "doctor_profile_id",
            "appointment_at_utc",
        ),
        Index(
            "ix_appointments_clinic_patient_date",
            "clinic_id",
            "patient_id",
            "appointment_at_utc",
        ),
        Index(
            "ix_appointments_clinic_doctor_date",
            "clinic_id",
            "doctor_profile_id",
            "appointment_at_utc",
        ),
        Index(
            "ix_appointments_clinic_status_date",
            "clinic_id",
            "status",
            "appointment_at_utc",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    reference_code: Mapped[str] = mapped_column(
        String(32),
        unique=True,
        index=True,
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
    specialization: Mapped[str] = mapped_column(String(100), nullable=False)
    # The API will convert clinic-local time to UTC before storing it here.
    appointment_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    consultation_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        SqlEnum(
            AppointmentStatus,
            name="appointment_status",
            native_enum=False,
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
        nullable=False,
        default=AppointmentStatus.BOOKED,
    )
    queue_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checked_in_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    started_at_utc: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at_utc: Mapped[datetime | None] = mapped_column(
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
