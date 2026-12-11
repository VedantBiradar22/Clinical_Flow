"""Generate clearly fictional, repeatable data for local/staging verification."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import set_tenant_scope
from app.models import (
    Appointment,
    AuditEvent,
    Clinic,
    ClinicalNote,
    DoctorAvailability,
    DoctorProfile,
    EmailOtpChallenge,
    ClinicInvitation,
    PendingRegistration,
    PlatformAdmin,
    User,
    UserRole,
)
from app.models.appointment import AppointmentStatus
from app.models.clinical_note import ClinicalNoteStatus


DEMO_PASSWORD = "ClinicFlowDemo!2026"
DEMO_PLATFORM_EMAIL = "platform.admin@clinicflow.test"
DEMO_TIMEZONE = "Asia/Kolkata"
LEGACY_BOOTSTRAP_CLINIC_ID = UUID("8b973ae1-6250-4c70-8f4e-510c83f00001")

SPECIALIZATIONS = (
    "General Medicine",
    "Cardiology",
    "Dermatology",
    "Orthopedics",
    "Pediatrics",
    "Dentistry",
    "General Medicine",
)
DOCTOR_NAMES = (
    "Aditi Kulkarni",
    "Vikram Deshmukh",
    "Meera Joshi",
    "Rohan Patwardhan",
    "Ananya Rao",
    "Maya Patel",
    "Sarah Chen",
)
RECEPTIONIST_NAMES = ("Sneha Gokhale", "Kiran Bhosale", "Priya Nair")
PATIENT_NAMES = (
    "Aarav Joshi", "Neha Patwardhan", "Rohan Chitale", "Kavita Bhosale",
    "Meera Sawant", "Vikram Kale", "Aarav Patel", "Nikhil Kulkarni",
    "Suresh Nair", "Priya Menon", "Elena Rostova", "Marcus Vance",
    "Liam O'Connor", "Daniela Morales", "Rahul Sharma", "Anita Rao",
    "Jordan Alvarez", "Maya Iyer", "Arjun Desai", "Isha Mehta",
)
CLINIC_CITIES = (
    ("Pune", "Maharashtra"),
    ("Mumbai", "Maharashtra"),
    ("Bengaluru", "Karnataka"),
    ("Hyderabad", "Telangana"),
    ("Chennai", "Tamil Nadu"),
    ("Kochi", "Kerala"),
    ("Ahmedabad", "Gujarat"),
    ("Jaipur", "Rajasthan"),
    ("Delhi", "Delhi"),
    ("Indore", "Madhya Pradesh"),
    ("Nagpur", "Maharashtra"),
    ("Lucknow", "Uttar Pradesh"),
    ("Surat", "Gujarat"),
    ("Coimbatore", "Tamil Nadu"),
    ("Mysuru", "Karnataka"),
    ("Bhopal", "Madhya Pradesh"),
    ("Visakhapatnam", "Andhra Pradesh"),
    ("Nashik", "Maharashtra"),
    ("Vadodara", "Gujarat"),
    ("Thiruvananthapuram", "Kerala"),
)


@dataclass(frozen=True)
class DemoSeedOptions:
    clinics: int = 12
    patients_per_clinic: int = 15
    doctors_per_clinic: int = 6
    receptionists_per_clinic: int = 2
    appointments_per_clinic: int = 24

    def validate(self) -> None:
        if not 10 <= self.clinics <= 50:
            raise ValueError("clinics must be between 10 and 50")
        if not 10 <= self.patients_per_clinic <= 20:
            raise ValueError("patients_per_clinic must be between 10 and 20")
        if not 5 <= self.doctors_per_clinic <= 7:
            raise ValueError("doctors_per_clinic must be between 5 and 7")
        if not 1 <= self.receptionists_per_clinic <= 5:
            raise ValueError("receptionists_per_clinic must be between 1 and 5")
        if not self.patients_per_clinic <= self.appointments_per_clinic <= 100:
            raise ValueError("appointments_per_clinic must cover all patients and be at most 100")


def expected_demo_slugs(clinic_count: int) -> set[str]:
    return {f"clinicflow-demo-{index:02d}" for index in range(1, clinic_count + 1)}


def seed_demo_data(db: Session, options: DemoSeedOptions = DemoSeedOptions()) -> dict[str, int]:
    """Insert one complete demo tenant set into an empty database transactionally.

    The caller must point this at an isolated, non-production database. Existing
    clinic/user/platform-admin records cause an immediate refusal; this function
    never deletes or overwrites data.
    """

    options.validate()
    existing_clinics = list(db.scalars(select(Clinic)).all())
    other_tables = (
        User,
        PlatformAdmin,
        DoctorProfile,
        DoctorAvailability,
        Appointment,
        ClinicalNote,
        AuditEvent,
        EmailOtpChallenge,
        PendingRegistration,
        ClinicInvitation,
    )
    has_existing_related_rows = any(
        (db.scalar(select(func.count()).select_from(model)) or 0) > 0
        for model in other_tables
    )
    bootstrap_clinic = None
    if len(existing_clinics) == 1:
        candidate = existing_clinics[0]
        if (
            candidate.id == LEGACY_BOOTSTRAP_CLINIC_ID
            and candidate.slug == "harborview"
            and candidate.name == "Harborview Family Clinic"
        ):
            bootstrap_clinic = candidate

    if has_existing_related_rows or (existing_clinics and bootstrap_clinic is None):
        raise ValueError("Refusing to seed a non-empty database. Use a fresh demo database.")

    timezone_info = ZoneInfo(DEMO_TIMEZONE)
    now_local = datetime.now(timezone_info).replace(second=0, microsecond=0)
    password_hash = hash_password(DEMO_PASSWORD)
    platform_admin = PlatformAdmin(
        full_name="ClinicFlow Demo Platform Owner",
        email=DEMO_PLATFORM_EMAIL,
        hashed_password=password_hash,
        is_active=True,
    )
    db.add(platform_admin)
    db.flush()

    totals = {
        "clinics": 0,
        "patients": 0,
        "doctors": 0,
        "receptionists": 0,
        "clinic_admins": 0,
        "appointments": 0,
        "clinical_notes": 0,
        "doctor_availability_slots": 0,
    }

    for clinic_number in range(1, options.clinics + 1):
        city, state = CLINIC_CITIES[(clinic_number - 1) % len(CLINIC_CITIES)]
        if clinic_number == 1 and bootstrap_clinic is not None:
            clinic = bootstrap_clinic
            clinic.name = f"ClinicFlow Demo Family Clinic {clinic_number:02d}"
            clinic.slug = f"clinicflow-demo-{clinic_number:02d}"
            clinic.registration_number = f"CF-DEMO-REG-{clinic_number:04d}"
            clinic.city = city
            clinic.state = state
            clinic.phone_number = f"+1555000{clinic_number:04d}"
            clinic.owner_email = f"admin.demo{clinic_number:02d}.01@clinicflow.test"
            clinic.status = "active"
            clinic.timezone = DEMO_TIMEZONE
            clinic.is_active = True
            db.flush()
        else:
            clinic = Clinic(
                name=f"ClinicFlow Demo Family Clinic {clinic_number:02d}",
                slug=f"clinicflow-demo-{clinic_number:02d}",
                registration_number=f"CF-DEMO-REG-{clinic_number:04d}",
                city=city,
                state=state,
                phone_number=f"+1555000{clinic_number:04d}",
                owner_email=f"admin.demo{clinic_number:02d}.01@clinicflow.test",
                status="active",
                timezone=DEMO_TIMEZONE,
                is_active=True,
            )
            db.add(clinic)
            db.flush()

        def build_user(name: str, role: UserRole, role_code: int, user_number: int) -> User:
            return User(
                clinic_id=clinic.id,
                full_name=name,
                email=_demo_email(role, clinic_number, user_number),
                phone_number=f"+1555{clinic_number:02d}{role_code}{user_number:04d}",
                hashed_password=password_hash,
                role=role,
                is_active=True,
                email_verified=True,
                phone_verified=True,
            )

        admin = build_user(
            f"Clinic Admin {clinic_number:02d}", UserRole.ADMIN, 1, 1
        )
        doctors = [
            build_user(
                f"Dr. {DOCTOR_NAMES[index % len(DOCTOR_NAMES)]}",
                UserRole.DOCTOR,
                2,
                index + 1,
            )
            for index in range(options.doctors_per_clinic)
        ]
        receptionists = [
            build_user(
                RECEPTIONIST_NAMES[index % len(RECEPTIONIST_NAMES)],
                UserRole.RECEPTIONIST,
                3,
                index + 1,
            )
            for index in range(options.receptionists_per_clinic)
        ]
        patients = [
            build_user(
                PATIENT_NAMES[index % len(PATIENT_NAMES)],
                UserRole.PATIENT,
                4,
                index + 1,
            )
            for index in range(options.patients_per_clinic)
        ]
        set_tenant_scope(db, clinic.id, actor_user_id=admin.id)
        db.add_all([admin, *doctors, *receptionists, *patients])
        db.flush()

        doctor_profiles: list[DoctorProfile] = []
        for index, doctor in enumerate(doctors):
            profile = DoctorProfile(
                clinic_id=clinic.id,
                user_id=doctor.id,
                specialization=SPECIALIZATIONS[index % len(SPECIALIZATIONS)],
                experience_years=3 + ((clinic_number + index) % 18),
                consultation_fee=50 + (index * 10),
                bio="Fictional ClinicFlow demo profile.",
                is_active=True,
            )
            doctor_profiles.append(profile)
            db.add(profile)
        db.flush()

        availability_rows = [
            DoctorAvailability(
                clinic_id=clinic.id,
                doctor_profile_id=profile.id,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(17, 0),
                slot_minutes=30,
                is_active=True,
            )
            for profile in doctor_profiles
            for weekday in range(5)
        ]
        db.add_all(availability_rows)
        db.flush()

        appointment_rows: list[Appointment] = []
        clinical_note_rows: list[ClinicalNote] = []
        for index in range(options.appointments_per_clinic):
            cycle = index // options.doctors_per_clinic
            doctor_index = index % options.doctors_per_clinic
            profile = doctor_profiles[doctor_index]
            patient = patients[index % len(patients)]
            status, day_offset, minute_offset = _appointment_schedule(
                cycle=cycle,
                doctor_index=doctor_index,
                now_local=now_local,
            )
            appointment_local = _appointment_local_time(
                now_local=now_local,
                day_offset=day_offset,
                doctor_index=doctor_index,
                minute_offset=minute_offset,
            )
            appointment_utc = appointment_local.astimezone(timezone.utc)
            checked_in = status in {
                AppointmentStatus.CHECKED_IN,
                AppointmentStatus.WAITING,
                AppointmentStatus.IN_CONSULTATION,
                AppointmentStatus.COMPLETED,
            }
            appointment = Appointment(
                clinic_id=clinic.id,
                reference_code=f"CF-DEMO-{clinic_number:02d}-{index + 1:04d}",
                patient_id=patient.id,
                doctor_profile_id=profile.id,
                specialization=profile.specialization,
                appointment_at_utc=appointment_utc,
                duration_minutes=30,
                reason=_visit_reason(index),
                consultation_fee=profile.consultation_fee,
                status=status,
                queue_number=100 + index + (clinic_number * 100),
                checked_in_at_utc=(
                    appointment_utc - timedelta(minutes=12) if checked_in else None
                ),
                started_at_utc=(
                    appointment_utc + timedelta(minutes=3)
                    if status == AppointmentStatus.IN_CONSULTATION
                    else None
                ),
                completed_at_utc=(
                    appointment_utc + timedelta(minutes=30)
                    if status == AppointmentStatus.COMPLETED
                    else None
                ),
            )
            appointment_rows.append(appointment)

        db.add_all(appointment_rows)
        db.flush()

        for index, appointment in enumerate(appointment_rows):
            if appointment.status != AppointmentStatus.COMPLETED:
                continue
            clinical_note_rows.append(
                ClinicalNote(
                    clinic_id=clinic.id,
                    appointment_id=appointment.id,
                    patient_id=appointment.patient_id,
                    doctor_profile_id=appointment.doctor_profile_id,
                    chief_complaint="Fictional demo visit for workflow testing.",
                    patient_symptoms="Sample symptoms; not a real patient record.",
                    examination_findings="Demo findings entered for UI and API testing.",
                    assessment="Demo assessment; not clinical guidance.",
                    treatment_plan="No real treatment plan. Replace with clinician-authored data.",
                    follow_up_recommendations="Demo follow-up text only.",
                    ai_summary=None,
                    status=ClinicalNoteStatus.DRAFT,
                )
            )
        db.add_all(clinical_note_rows)
        db.commit()

        totals["clinics"] += 1
        totals["patients"] += len(patients)
        totals["doctors"] += len(doctors)
        totals["receptionists"] += len(receptionists)
        totals["clinic_admins"] += 1
        totals["appointments"] += len(appointment_rows)
        totals["clinical_notes"] += len(clinical_note_rows)
        totals["doctor_availability_slots"] += len(availability_rows)
        db.info.pop("clinic_id", None)
        db.info.pop("actor_user_id", None)
        db.info.pop("request_id", None)

    return totals


def _demo_email(role: UserRole, clinic_number: int, user_number: int) -> str:
    labels = {
        UserRole.ADMIN: "admin",
        UserRole.DOCTOR: "doctor",
        UserRole.RECEPTIONIST: "reception",
        UserRole.PATIENT: "patient",
    }
    return f"{labels[role]}.demo{clinic_number:02d}.{user_number:02d}@clinicflow.test"


def _appointment_schedule(
    *, cycle: int, doctor_index: int, now_local: datetime
) -> tuple[AppointmentStatus, int, int]:
    if cycle == 0:
        status = [
            AppointmentStatus.BOOKED,
            AppointmentStatus.CONFIRMED,
            AppointmentStatus.CHECKED_IN,
            AppointmentStatus.WAITING,
            AppointmentStatus.IN_CONSULTATION,
            AppointmentStatus.COMPLETED,
        ][doctor_index % 6]
        minute_offset = [180, 240, -25, -18, -10, -90][doctor_index % 6]
        return status, 0, minute_offset
    if cycle == 1:
        status = (
            AppointmentStatus.BOOKED
            if doctor_index % 2 == 0
            else AppointmentStatus.CONFIRMED
        )
        return status, 1, 0
    if cycle == 2:
        status = [
            AppointmentStatus.COMPLETED,
            AppointmentStatus.COMPLETED,
            AppointmentStatus.COMPLETED,
            AppointmentStatus.NO_SHOW,
            AppointmentStatus.CANCELLED,
            AppointmentStatus.COMPLETED,
        ][doctor_index % 6]
        return status, -1, 0
    if cycle == 3:
        status = [
            AppointmentStatus.COMPLETED,
            AppointmentStatus.COMPLETED,
            AppointmentStatus.NO_SHOW,
            AppointmentStatus.CANCELLED,
            AppointmentStatus.COMPLETED,
            AppointmentStatus.COMPLETED,
        ][doctor_index % 6]
        return status, -7, 0

    day_offset = -(cycle * 7)
    status = AppointmentStatus.COMPLETED
    return status, day_offset, 0


def _appointment_local_time(
    *, now_local: datetime, day_offset: int, doctor_index: int, minute_offset: int
) -> datetime:
    if day_offset == 0 and minute_offset:
        return now_local + timedelta(minutes=minute_offset)
    target_day = now_local.date() + timedelta(days=day_offset)
    return datetime.combine(
        target_day,
        time(9 + doctor_index, 30),
        tzinfo=now_local.tzinfo,
    )


def _visit_reason(index: int) -> str:
    reasons = (
        "Routine health check",
        "Blood pressure follow-up",
        "Seasonal allergy review",
        "Skin irritation consultation",
        "Knee pain assessment",
        "Pediatric wellness visit",
        "Medication review",
        "Dental check-up",
    )
    return reasons[index % len(reasons)]
