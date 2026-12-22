from collections.abc import Generator
from uuid import uuid4

from sqlalchemy import create_engine, event, text
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session, sessionmaker, with_loader_criteria

from app.core.config import settings
from app.db.tenant import TenantScoped
from app.models.audit_event import AuditEvent
from app.models.platform_audit_event import PlatformAuditEvent


is_sqlite = settings.database_url.startswith("sqlite")

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if is_sqlite else {},
    pool_pre_ping=True,
    hide_parameters=True,
)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


class TenantMismatchError(RuntimeError):
    """Raised when a request attempts to write a row for another clinic."""


def set_tenant_scope(
    session: Session,
    clinic_id,
    *,
    actor_user_id=None,
    request_id: str | None = None,
) -> None:
    session.info["clinic_id"] = clinic_id
    if actor_user_id is not None:
        session.info["actor_user_id"] = actor_user_id
    if request_id is not None:
        session.info["request_id"] = request_id
    if session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.clinic_id', :clinic_id, true)"),
            {"clinic_id": str(clinic_id)},
        )


def set_auth_lookup(session: Session, enabled: bool) -> None:
    session.info["auth_lookup"] = enabled
    if session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.auth_lookup', :enabled, true)"),
            {"enabled": "on" if enabled else "off"},
        )


def set_platform_scope(session: Session, enabled: bool) -> None:
    session.info["platform_admin"] = enabled
    if session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.platform_admin', :enabled, true)"),
            {"enabled": "on" if enabled else "off"},
        )


@event.listens_for(Session, "after_begin")
def _set_postgres_tenant_context(session: Session, _transaction, connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    clinic_id = session.info.get("clinic_id")
    if clinic_id is not None:
        connection.execute(
            text("SELECT set_config('app.clinic_id', :clinic_id, true)"),
            {"clinic_id": str(clinic_id)},
        )
    connection.execute(
        text("SELECT set_config('app.auth_lookup', :enabled, true)"),
        {"enabled": "on" if session.info.get("auth_lookup") else "off"},
    )
    connection.execute(
        text("SELECT set_config('app.platform_admin', :enabled, true)"),
        {"enabled": "on" if session.info.get("platform_admin") else "off"},
    )


@event.listens_for(Session, "do_orm_execute")
def _apply_clinic_scope(execute_state) -> None:
    clinic_id = execute_state.session.info.get("clinic_id")
    if execute_state.is_update or execute_state.is_delete:
        mapper = execute_state.bind_mapper
        if mapper is not None and issubclass(mapper.class_, TenantScoped):
            raise TenantMismatchError(
                "Bulk writes to clinic-owned rows are blocked; load scoped rows, "
                "then mutate them so ownership checks and audit events run."
            )

    if clinic_id is None:
        return

    if not execute_state.is_select:
        return

    execute_state.statement = execute_state.statement.options(
        with_loader_criteria(
            TenantScoped,
            lambda row: row.clinic_id == clinic_id,
            include_aliases=True,
        )
    )


@event.listens_for(Session, "before_flush")
def _validate_tenant_writes(session: Session, _flush_context, _instances) -> None:
    clinic_id = session.info.get("clinic_id")
    changed = set(session.new).union(session.dirty, session.deleted)

    for instance in changed:
        if isinstance(instance, (AuditEvent, PlatformAuditEvent)):
            if instance in session.dirty or instance in session.deleted:
                raise TenantMismatchError("Audit events are append-only.")
            continue
        if not isinstance(instance, TenantScoped):
            continue

        row_clinic_id = getattr(instance, "clinic_id", None)
        if row_clinic_id is None and clinic_id is not None:
            instance.clinic_id = clinic_id
            row_clinic_id = clinic_id
        if row_clinic_id is None:
            raise TenantMismatchError("Clinic ownership is required for this record.")
        if clinic_id is not None and row_clinic_id != clinic_id:
            raise TenantMismatchError("A request cannot write records owned by another clinic.")

    pending = []
    for instance in session.new:
        if isinstance(instance, TenantScoped) and not isinstance(instance, AuditEvent):
            pending.append((instance, "created"))
    for instance in session.dirty:
        if (
            isinstance(instance, TenantScoped)
            and not isinstance(instance, AuditEvent)
            and session.is_modified(instance, include_collections=False)
        ):
            pending.append((instance, "updated"))
    for instance in session.deleted:
        if isinstance(instance, TenantScoped) and not isinstance(instance, AuditEvent):
            pending.append((instance, "deleted"))

    if pending:
        session.info.setdefault("_pending_audit_changes", []).extend(pending)


@event.listens_for(Session, "after_flush_postexec")
def _append_audit_events(session: Session, _flush_context) -> None:
    pending = session.info.pop("_pending_audit_changes", [])
    for instance, action in pending:
        identity = sa_inspect(instance).identity
        if not identity:
            continue
        session.add(
            AuditEvent(
                clinic_id=instance.clinic_id,
                actor_user_id=session.info.get("actor_user_id"),
                action=action,
                resource_type=instance.__tablename__,
                resource_id=str(identity[0]),
                request_id=session.info.get("request_id") or str(uuid4()),
                outcome="success",
            )
        )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
