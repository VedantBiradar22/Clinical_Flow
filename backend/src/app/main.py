from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.http_security import HttpSecurityMiddleware
from app.core.validation import validation_error_handler
from fastapi.exceptions import RequestValidationError

is_development = settings.app_env == "development"

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs" if is_development else None,
    redoc_url=None,
    openapi_url="/openapi.json" if is_development else None,
)

app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_middleware(HttpSecurityMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_origin_regex=settings.cors_origin_regex if is_development else None,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Turnstile-Token"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"message": "ClinicFlow API is running"}
