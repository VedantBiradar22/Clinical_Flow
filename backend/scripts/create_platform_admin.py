from getpass import getpass
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sqlalchemy import func, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.platform_admin import PlatformAdmin


def main() -> None:
    full_name = input("Platform admin full name: ").strip()
    email = input("Platform admin email: ").strip().lower()
    password = getpass("Password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")
    if len(full_name) < 2:
        raise SystemExit("Enter a full name with at least 2 characters.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise SystemExit("Enter a valid email address.")
    if len(password) < 12 or password != confirm:
        raise SystemExit("Passwords must match and contain at least 12 characters.")

    with SessionLocal() as db:
        exists = db.scalar(select(PlatformAdmin.id).where(func.lower(PlatformAdmin.email) == email))
        if exists:
            raise SystemExit("A platform admin with this email already exists.")
        db.add(PlatformAdmin(full_name=full_name, email=email, hashed_password=hash_password(password)))
        db.commit()
    print("Platform administrator created.")


if __name__ == "__main__":
    main()
