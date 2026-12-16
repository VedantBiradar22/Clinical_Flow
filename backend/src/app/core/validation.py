"""Keep submitted values out of validation error responses."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def validation_error_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": [{"msg": "Invalid request value."} for _ in exc.errors()]},
    )
