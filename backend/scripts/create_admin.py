import re
import sys
import os
from getpass import getpass
from pathlib import Path

from sqlalchemy import func, or_, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import hash_password
from app.db.session import SessionLocal, set_auth_lookup, set_tenant_scope
from app.models.user import User, UserRole
from app.models.clinic import Clinic

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


def main() -> None:
    db = SessionLocal()

    try:
        clinic_slug = os.environ.get("ADMIN_CLINIC_SLUG", "harborview").strip().lower()
        clinic = db.scalar(select(Clinic).where(Clinic.slug == clinic_slug, Clinic.is_active.is_(True)))
        if clinic is None:
            print(f"Active clinic '{clinic_slug}' was not found. Run the database migration first.")
            sys.exit(1)
        set_tenant_scope(db, clinic.id)

        existing_admin = db.scalar(
            select(User.id)
            .where(User.role == UserRole.ADMIN)
            .limit(1)
        )

        if existing_admin is not None:
            print("An admin account already exists. No account was created.")
            return

        full_name = input("Admin full name: ").strip()
        email = input("Admin email: ").strip().lower()
        phone_number = input("Admin phone in E.164 format, e.g. +919876543210: ").strip()

        if not 2 <= len(full_name) <= 120:
            print("Name must be between 2 and 120 characters.")
            sys.exit(1)

        if not EMAIL_PATTERN.fullmatch(email):
            print("Enter a valid email address.")
            sys.exit(1)

        if not PHONE_PATTERN.fullmatch(phone_number):
            print("Enter a valid international phone number starting with +.")
            sys.exit(1)

        set_auth_lookup(db, True)
        existing_user = db.scalar(
            select(User.id).where(
                or_(
                    func.lower(User.email) == email,
                    User.phone_number == phone_number,
                )
            )
        )
        set_auth_lookup(db, False)
        set_tenant_scope(db, clinic.id)

        if existing_user is not None:
            print("That email address or phone number is already in use.")
            sys.exit(1)

        password = getpass("Admin password (minimum 12 characters): ")
        confirm_password = getpass("Confirm admin password: ")

        if len(password) < 12:
            print("Admin password must be at least 12 characters.")
            sys.exit(1)

        if password != confirm_password:
            print("Passwords do not match.")
            sys.exit(1)

        admin = User(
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

        print("Initial admin account created successfully.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
