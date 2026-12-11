import uuid
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tenant import TenantScoped


class DoctorProfile(TenantScoped, Base):
    __tablename__ = "doctor_profiles"

    __table_args__ = (
        CheckConstraint(
            "experience_years >= 0",
            name="ck_doctor_profiles_experience_nonnegative",
        ),
        CheckConstraint(
            "consultation_fee >= 0",
            name="ck_doctor_profiles_fee_nonnegative",
        ),
        UniqueConstraint("clinic_id", "id", name="uq_doctor_profiles_clinic_id"),
        ForeignKeyConstraint(
            ["clinic_id", "user_id"],
            ["users.clinic_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_doctor_profiles_clinic_user",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    specialization: Mapped[str] = mapped_column(String(100), nullable=False)
    experience_years: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    consultation_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0.00"),
    )
    bio: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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


class DoctorAvailability(TenantScoped, Base):
    __tablename__ = "doctor_availability"

    __table_args__ = (
        UniqueConstraint(
            "doctor_profile_id",
            "weekday",
            "start_time",
            "end_time",
            name="uq_doctor_availability_period",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "doctor_profile_id"],
            ["doctor_profiles.clinic_id", "doctor_profiles.id"],
            ondelete="CASCADE",
            name="fk_doctor_availability_clinic_profile",
        ),
        CheckConstraint(
            "weekday >= 0 AND weekday <= 6",
            name="ck_doctor_availability_weekday",
        ),
        CheckConstraint(
            "end_time > start_time",
            name="ck_doctor_availability_time_order",
        ),
        CheckConstraint(
            "slot_minutes >= 5 AND slot_minutes <= 240",
            name="ck_doctor_availability_slot_minutes",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    doctor_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("doctor_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    # Monday is 0; Sunday is 6.
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=30)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
