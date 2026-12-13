from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ClinicFlow API"
    app_env: Literal["development", "test", "production"] = "development"

    cors_origins: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173"
    )
    cors_origin_regex: str | None = None
    frontend_base_url: str = "http://127.0.0.1:5173"

    # Local development defaults to SQLite.
    database_url: str = "sqlite:///./clinicflow.db"

    # Trusted migration-only URL; never use this for the running API.
    migration_database_url: SecretStr | None = None

    # Use the clinic's IANA timezone for appointment availability.
    # Set CLINIC_TIMEZONE in .env before using booking.
    clinic_timezone: str = "UTC"

    # Clinical note summaries are opt-in; select exactly one explicit provider.
    clinical_ai_enabled: bool = False
    clinical_ai_provider: Literal["gemini", "groq"] = "gemini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"

    # Set these secrets in your local .env file.
    jwt_secret: SecretStr
    otp_pepper: SecretStr

    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Brevo email settings. Keep credentials in .env.
    brevo_api_key: SecretStr | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "ClinicFlow"

    # Twilio Verify SMS settings. Keep credentials in .env.
    sms_otp_enabled: bool = False
    twilio_account_sid: str | None = None
    twilio_auth_token: SecretStr | None = None
    twilio_api_key_sid: str | None = None
    twilio_api_key_secret: SecretStr | None = None
    twilio_verify_service_sid: str | None = None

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

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        if self.app_env != "production":
            return self

        if self.database_url.lower().startswith("sqlite:"):
            raise ValueError("Production requires a persistent PostgreSQL database, not SQLite.")

        origins = self.allowed_origins
        if not origins or any(
            origin == "*" or not origin.lower().startswith("https://")
            for origin in origins
        ):
            raise ValueError("Production CORS_ORIGINS must contain exact HTTPS origins only.")

        if self.cors_origin_regex:
            import re
            try:
                re.compile(self.cors_origin_regex)
            except re.error as error:
                raise ValueError("CORS_ORIGIN_REGEX must be a valid regular expression.") from error

        if not self.frontend_base_url.lower().startswith("https://"):
            raise ValueError("Production FRONTEND_BASE_URL must use HTTPS.")

        if (
            self.brevo_api_key is None
            or not self.brevo_api_key.get_secret_value().strip()
            or not (self.brevo_sender_email or "").strip()
        ):
            raise ValueError("Production email OTP requires a Brevo API key and verified sender email.")

        if self.sms_otp_enabled:
            has_twilio_api_key = bool(
                (self.twilio_api_key_sid or "").strip()
                and self.twilio_api_key_secret is not None
                and self.twilio_api_key_secret.get_secret_value().strip()
            )
            has_twilio_auth_token = bool(
                self.twilio_auth_token is not None
                and self.twilio_auth_token.get_secret_value().strip()
                and self.twilio_auth_token.get_secret_value().strip()
                != (self.twilio_verify_service_sid or "").strip()
            )
            if not (
                self.twilio_account_sid
                and self.twilio_verify_service_sid
                and (has_twilio_api_key or has_twilio_auth_token)
            ):
                raise ValueError(
                    "Enabled production SMS OTP requires Twilio account, Verify service, "
                    "and valid API-key or auth-token credentials."
                )

        if self.clinical_ai_enabled:
            selected_key = (
                self.gemini_api_key if self.clinical_ai_provider == "gemini"
                else self.groq_api_key
            )
            if selected_key is None or not selected_key.get_secret_value().strip():
                raise ValueError("Enabled production clinical AI requires a key for its selected provider.")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
