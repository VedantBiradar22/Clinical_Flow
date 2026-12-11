from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "clinicflow-api",
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }