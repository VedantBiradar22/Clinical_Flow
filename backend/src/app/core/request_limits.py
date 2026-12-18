"""Atomic, database-backed fixed-window limits for expensive public endpoints."""
import hashlib
import hmac
import re
import secrets
import time

from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.core.config import settings
from app.db.session import engine
from app.models.request_limit import RequestLimit

WINDOW_SECONDS = 60


def limit_for_request(method: str, path: str) -> tuple[str, int] | None:
    if ((method == "POST" and re.fullmatch(r"/api/v1/appointments/[0-9a-fA-F-]{36}/cancel", path))
            or (method == "PATCH" and re.fullmatch(r"/api/v1/appointments/[0-9a-fA-F-]{36}/reschedule", path))):
        return "appointment-change", 120
    if method != "POST":
        return None
    if path in ("/api/v1/auth/login", "/api/v1/platform/auth/login"):
        return "login", 300
    if path.startswith("/api/v1/auth/"):
        return "auth", 120
    if path.startswith("/api/v1/") and path.endswith("/clinical-note/generate-summary"):
        return "clinical-ai", 120
    return None


def consume_request(
    client: str, bucket: str, limit: int, *, now: int | None = None,
    window_seconds: int = WINDOW_SECONDS, bind=None,
) -> int:
    """Return seconds until the next window when blocked, or zero when allowed."""
    now = int(time.time()) if now is None else now
    start = now - now % window_seconds
    secret = settings.otp_pepper.get_secret_value().encode()
    key = hmac.new(secret, f"request-limit:{bucket}:{client}".encode(), hashlib.sha256).hexdigest()
    table = RequestLimit.__table__
    with (bind if bind is not None else engine).begin() as connection:
        dialect = connection.dialect.name
        if dialect not in ("postgresql", "sqlite"):
            raise RuntimeError("Unsupported rate limit database.")
        insert = postgres_insert if dialect == "postgresql" else sqlite_insert
        statement = insert(table).values(key=key, window_start=start, count=1)
        statement = statement.on_conflict_do_update(
            index_elements=[table.c.key],
            set_={
                "window_start": start,
                "count": case(
                    (table.c.window_start != start, 1),
                    (table.c.count < limit + 1, table.c.count + 1),
                    else_=table.c.count,
                ),
            },
        ).returning(table.c.count)
        count = connection.execute(statement).scalar_one()
        # Periodically remove old pseudonymous counters.
        if secrets.randbelow(1000) == 0:
            connection.execute(delete(table).where(table.c.window_start < now - 86400))
    return start + window_seconds - now if count > limit else 0
