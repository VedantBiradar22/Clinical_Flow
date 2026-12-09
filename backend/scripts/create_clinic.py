"""Create a clinic tenant and its first administrator from the CLI."""

import re
import sys
from getpass import getpass
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import hash_password
from app.db.session import SessionLocal, set_auth_lookup, set_tenant_scope
from app.models.clinic import Clinic
from app.models.user import User, UserRole

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def main() -> None:
    name = input("Clinic name: ").strip()
    slug = input("Clinic slug (lowercase, hyphens): ").strip().lower()
    timezone_name = input("IANA timezone (for example Asia/Kolkata): ").strip()
    full_name = input("First administrator name: ").strip()
    email = input("Administrator email: ").strip().lower()
    phone_number = input("Administrator phone in E.164 format: ").strip()
    password = getpass("Initial password (minimum 12 characters): ")
    confirmed_password = getpass("Confirm password: ")

    if not 2 <= len(name) <= 160 or not SLUG_PATTERN.fullmatch(slug):
        print("Enter a clinic name and a valid lowercase clinic slug.")
        sys.exit(1)
    try:
        ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        print("Use a valid IANA timezone, such as Asia/Kolkata.")
        sys.exit(1)
    if not 2 <= len(full_name) <= 120 or not EMAIL_PATTERN.fullmatch(email):
        print("Enter a valid administrator name and email address.")
        sys.exit(1)
    if not PHONE_PATTERN.fullmatch(phone_number):
        print("Enter a phone number in international E.164 format.")
        sys.exit(1)
    if len(password) < 12 or password != confirmed_password:
        print("Passwords must match and contain at least 12 characters.")
        sys.exit(1)

    db = SessionLocal()
    try:
        if db.scalar(select(Clinic.id).where(Clinic.slug == slug)) is not None:
            print("That clinic slug already exists.")
            sys.exit(1)
        set_auth_lookup(db, True)
        existing_user = db.scalar(
            select(User.id).where(
                or_(func.lower(User.email) == email, User.phone_number == phone_number)
            )
        )
        set_auth_lookup(db, False)
        if existing_user is not None:
            print("That email or phone number is already assigned to an account.")
            sys.exit(1)

        clinic = Clinic(
            id=uuid4(), name=name, slug=slug, timezone=timezone_name, is_active=True
        )
        db.add(clinic)
        db.flush()
        set_tenant_scope(db, clinic.id)
        admin = User(
            id=uuid4(),
            clinic_id=clinic.id,
            full_name=full_name,
            email=email,
            phone_number=phone_number,
            hashed_password=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
            email_verified=True,
            phone_verified=True,
        )
        db.add(admin)
        db.commit()
        print(f"Clinic '{name}' created with its first administrator.")
    except IntegrityError:
        db.rollback()
        print("The clinic or account already exists; no changes were saved.")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
