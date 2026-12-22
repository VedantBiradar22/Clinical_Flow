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

    turnstile_enabled: bool = False
    turnstile_site_key: str | None = None
    turnstile_secret_key: SecretStr | None = None

    # Clinical note summaries are opt-in; select exactly one explicit provider.
    clinical_ai_enabled: bool = False
    clinical_ai_daily_clinic_limit: int = 500
    clinical_ai_daily_global_limit: int = 2000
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

    # Email delivery can be disabled for isolated staging. Missing providers fail closed.
    email_delivery_enabled: bool = True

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
        hide_input_in_errors=True,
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
        if self.clinical_ai_daily_clinic_limit < 1 or self.clinical_ai_daily_global_limit < 1:
            raise ValueError("Clinical AI daily request limits must be positive.")
        if self.turnstile_enabled and not (
            (self.turnstile_site_key or "").strip()
            and self.turnstile_secret_key
            and self.turnstile_secret_key.get_secret_value().strip()
        ):
            raise ValueError("Enabled Turnstile requires a site key and secret key.")
        if self.app_env != "production":
            return self

        from urllib.parse import parse_qs, urlsplit

        database = urlsplit(self.database_url)
        if database.scheme not in ("postgresql", "postgresql+psycopg"):
            raise ValueError("Production requires a PostgreSQL database.")
        if parse_qs(database.query).get("sslmode", [None])[0] not in ("require", "verify-ca", "verify-full"):
            raise ValueError("Production PostgreSQL requires an explicit TLS sslmode.")

        origins = self.allowed_origins
        if not origins or any(
            origin == "*" or not origin.lower().startswith("https://")
            for origin in origins
        ):
            raise ValueError("Production CORS_ORIGINS must contain exact HTTPS origins only.")

        for origin in [*origins, self.frontend_base_url]:
            parsed = urlsplit(origin)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                    or parsed.password or parsed.path or parsed.query or parsed.fragment
                    or "*" in origin):
                raise ValueError("Production URLs must be exact HTTPS origins without paths.")
        if self.cors_origin_regex:
            raise ValueError("Remove CORS_ORIGIN_REGEX in production and use exact CORS_ORIGINS.")
        if self.frontend_base_url not in origins:
            raise ValueError("FRONTEND_BASE_URL must be included in CORS_ORIGINS.")
        if len(self.jwt_secret.get_secret_value()) < 32 or self.jwt_algorithm != "HS256":
            raise ValueError("Production requires a 32-character JWT secret and HS256.")

        if self.email_delivery_enabled and (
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
