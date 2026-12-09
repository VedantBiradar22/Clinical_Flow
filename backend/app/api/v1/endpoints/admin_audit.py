from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import get_current_user
from app.db.session import get_db
from app.models.audit_event import AuditEvent
from app.models.user import User, UserRole

router = APIRouter(prefix="/admin/audit-events", tags=["Administration"])


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str
    outcome: str
    request_id: str
    created_at: datetime


@router.get("", response_model=list[AuditEventResponse])
def list_audit_events(
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = Query(default=None),
    action: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AuditEventResponse]:
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Administrator access is required.")

    statement = select(AuditEvent)
    if before is not None:
        statement = statement.where(AuditEvent.created_at < before)
    if action:
        statement = statement.where(AuditEvent.action == action)
    rows = db.scalars(
        statement.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit)
    ).all()
    return [AuditEventResponse.model_validate(row) for row in rows]
