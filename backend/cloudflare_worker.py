import os
from urllib.parse import quote

from workers import WorkerEntrypoint, asgi


_APP = None

_SETTING_NAMES = (
    "APP_NAME",
    "APP_ENV",
    "CORS_ORIGINS",
    "FRONTEND_BASE_URL",
    "DATABASE_URL",
    "CLINIC_TIMEZONE",
    "CLINICAL_AI_ENABLED",
    "CLINICAL_AI_PROVIDER",
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "GROQ_API_KEY",
    "GROQ_MODEL",
    "JWT_SECRET",
    "OTP_PEPPER",
    "JWT_ALGORITHM",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "BREVO_API_KEY",
    "BREVO_SENDER_EMAIL",
    "BREVO_SENDER_NAME",
    "SMS_OTP_ENABLED",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
    "TWILIO_API_KEY_SID",
    "TWILIO_API_KEY_SECRET",
    "TWILIO_VERIFY_SERVICE_SID",
)


def _prepare_environment(env) -> None:
    for name in _SETTING_NAMES:
        value = getattr(env, name, None)
        if value is not None and str(value) != "":
            os.environ[name] = str(value)

    os.environ.setdefault("APP_ENV", "production")

    # Prefer the Hyperdrive binding when it is configured.
    hyperdrive = getattr(env, "HYPERDRIVE", None)
    if hyperdrive is not None:
        username = quote(str(hyperdrive.user), safe="")
        password = quote(str(hyperdrive.password), safe="")
        database = quote(str(hyperdrive.database), safe="")
        host = str(hyperdrive.host)
        port = int(hyperdrive.port)

        os.environ["DATABASE_URL"] = (
            f"postgresql+psycopg://{username}:{password}"
            f"@{host}:{port}/{database}?sslmode=disable"
        )
        return

    # If using a direct Neon URL secret instead of Hyperdrive, select psycopg 3.
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url.startswith("postgres://"):
        os.environ["DATABASE_URL"] = database_url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1,
        )
    elif database_url.startswith("postgresql://"):
        os.environ["DATABASE_URL"] = database_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )


def _get_app(env):
    global _APP

    if _APP is None:
        _prepare_environment(env)

        if not os.environ.get("DATABASE_URL"):
            raise RuntimeError(
                "Configure the HYPERDRIVE binding or DATABASE_URL Worker secret."
            )

        from app.main import app

        _APP = app

    return _APP


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        app = _get_app(self.env)
        return await asgi.fetch(app, request.js_object, self.env)
