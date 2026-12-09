from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.clinic import Clinic


def get_clinic_timezone(db: Session, clinic_id: UUID) -> ZoneInfo:
    clinic = db.get(Clinic, clinic_id)
    if clinic is None or not clinic.is_active:
        raise HTTPException(status_code=401, detail="Clinic access is unavailable.")
    try:
        return ZoneInfo(clinic.timezone)
    except ZoneInfoNotFoundError as exc:
        raise HTTPException(status_code=500, detail="Clinic timezone is invalid.") from exc
