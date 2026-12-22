"""Coordinate OTP delivery across API instances using PostgreSQL transactions."""
import hashlib

from sqlalchemy import text
from sqlalchemy.orm import Session


def try_lock_otp_delivery(db: Session, purpose: str, recipient_hash: str) -> bool:
    """Hold a nonblocking lock until commit or rollback.

    SQLite is used for local development and tests. PostgreSQL coordinates
    delivery across connections and API instances.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        return True
    if dialect != "postgresql":
        raise RuntimeError("Unsupported OTP coordination database.")
    digest = hashlib.sha256(f"clinicflow:otp-delivery:{purpose}:{recipient_hash}".encode()).digest()
    key = int.from_bytes(digest[:8], "big", signed=True)
    return bool(db.scalar(text("SELECT pg_try_advisory_xact_lock(CAST(:key AS bigint))"), {"key": key}))
