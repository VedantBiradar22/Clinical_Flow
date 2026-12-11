from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ClinicFlow API"
    app_env: Literal["development", "test", "production"] = "development"

    cors_origins: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173"
    )

    # Local development defaults to SQLite.
    database_url: str = "sqlite:///./clinicflow.db"

    # Use the clinic's IANA timezone for appointment availability.
    clinic_timezone: str = "UTC"

    # Keep secrets in the backend .env file.
    jwt_secret: SecretStr
    otp_pepper: SecretStr

    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Brevo email settings.
    brevo_api_key: SecretStr | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "ClinicFlow"

    # Twilio Verify SMS settings.
    twilio_account_sid: str | None = None
    twilio_auth_token: SecretStr | None = None
    twilio_verify_service_sid: str | None = None

    # Gemini clinical-note draft generation.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    clinical_ai_enabled: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("otp_pepper")
    @classmethod
    def validate_otp_pepper(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("OTP_PEPPER must contain at least 32 characters.")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()