from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.core.http_security import HttpSecurityMiddleware, MAX_BODY_BYTES
from app.core.request_limits import consume_request, limit_for_request
from app.core.config import Settings, settings
from app.models.request_limit import RequestLimit


@pytest.fixture
def limits_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    RequestLimit.__table__.create(engine)
    with patch("app.core.request_limits.engine", engine):
        yield engine
    engine.dispose()


def test_shared_counter_resets_and_separates_buckets(limits_db):
    assert consume_request("client", "login", 2, now=120) == 0
    assert consume_request("client", "login", 2, now=121) == 0
    assert consume_request("client", "login", 2, now=122) == 58
    assert consume_request("other", "login", 2, now=122) == 0
    assert consume_request("client", "auth", 2, now=122) == 0
    assert consume_request("client", "login", 2, now=180) == 0


def test_only_sensitive_routes_are_limited():
    assert limit_for_request("POST", "/api/v1/auth/login") == ("login", 300)
    assert limit_for_request("POST", "/api/v1/appointments/id/clinical-note/generate-summary") == ("clinical-ai", 120)
    assert limit_for_request("GET", "/api/v1/health") is None
    assert limit_for_request("POST", "/api/v1/appointments/12345678-1234-1234-1234-123456789abc/cancel") == ("appointment-change", 120)
    assert limit_for_request("PATCH", "/api/v1/appointments/12345678-1234-1234-1234-123456789abc/reschedule") == ("appointment-change", 120)


def test_http_limits_headers_and_fail_closed(limits_db):
    app = FastAPI()
    app.add_middleware(HttpSecurityMiddleware)

    @app.post("/api/v1/auth/login")
    def login():
        return {"ok": True}

    with TestClient(app) as client:
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 200
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cache-control"] == "no-store"
        response = client.post("/api/v1/auth/login", content=b"x" * (MAX_BODY_BYTES + 1))
        assert response.status_code == 413
        with patch("app.core.http_security.consume_request", return_value=42):
            response = client.post("/api/v1/auth/login")
            assert response.status_code == 429
            assert response.headers["retry-after"] == "42"
        with patch("app.core.http_security.consume_request", side_effect=RuntimeError):
            assert client.post("/api/v1/auth/login").status_code == 503


def test_turnstile_enforced_before_handler(limits_db):
    app = FastAPI()
    app.add_middleware(HttpSecurityMiddleware)

    @app.post("/api/v1/auth/register")
    def register():
        return {"ok": True}

    with patch.object(settings, "turnstile_enabled", True), patch(
        "app.core.http_security.verify_human_token", new_callable=AsyncMock
    ) as verify:
        verify.return_value = False
        with TestClient(app) as client:
            assert client.post("/api/v1/auth/register").status_code == 403
            verify.return_value = True
            assert client.post("/api/v1/auth/register", headers={"X-Turnstile-Token": "token"}).status_code == 200
            verify.side_effect = RuntimeError
            assert client.post("/api/v1/auth/register").status_code == 503


def test_production_rejects_wildcard_or_regex_origins():
    values = dict(
        app_env="production", database_url="postgresql+psycopg://example:example@localhost/test?sslmode=require",
        jwt_secret="j" * 40, otp_pepper="p" * 40,
        brevo_api_key="test", brevo_sender_email="test@example.com",
        frontend_base_url="https://example.com", cors_origins="https://example.com",
        _env_file=None,
    )
    assert Settings(**values).allowed_origins == ["https://example.com"]
    for override in ({"cors_origins": "*"}, {"cors_origin_regex": ".*"},
                     {"cors_origins": "https://example.com/path"},
                     {"database_url": "postgresql+psycopg://example:example@localhost/test"}):
        with pytest.raises(ValueError):
            Settings(**{**values, **override})


def test_account_limit_normalizes_identifier(limits_db):
    app = FastAPI()
    app.add_middleware(HttpSecurityMiddleware)

    @app.post("/api/v1/auth/login")
    def login():
        return {"ok": True}

    calls = []
    def consume(subject, bucket, limit):
        calls.append((subject, bucket, limit))
        return 30 if bucket == "login-account" else 0

    with patch("app.core.http_security.consume_request", side_effect=consume):
        with TestClient(app) as client:
            response = client.post("/api/v1/auth/login", json={"identifier": "  USER@EXAMPLE.COM  "})
    assert response.status_code == 429
    assert calls[-1] == ("user@example.com", "login-account", 15)


def test_validation_does_not_echo_secrets():
    from fastapi.exceptions import RequestValidationError
    from pydantic import BaseModel
    from app.core.validation import validation_error_handler

    class Payload(BaseModel):
        password: int

    app = FastAPI()
    app.add_exception_handler(RequestValidationError, validation_error_handler)

    @app.post("/test")
    def submit(payload: Payload):
        return {"ok": True}

    with TestClient(app) as client:
        response = client.post("/test", json={"password": "sensitive-value"})
    assert response.status_code == 422
    assert "sensitive-value" not in response.text


def test_turnstile_checks_hostname_and_action():
    import asyncio
    import httpx
    from pydantic import SecretStr
    from app.core.turnstile import verify_human_token

    response_data = {"success": True, "action": "auth", "hostname": "example.com"}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=response_data))
    client_class = httpx.AsyncClient
    with (
        patch.object(settings, "turnstile_secret_key", SecretStr("test-secret")),
        patch.object(settings, "frontend_base_url", "https://example.com"),
        patch("app.core.turnstile.httpx.AsyncClient", side_effect=lambda **kw: client_class(transport=transport, **kw)),
    ):
        assert asyncio.run(verify_human_token("valid-token"))
        response_data["hostname"] = "other.example"
        assert not asyncio.run(verify_human_token("valid-token"))
        response_data["hostname"] = "example.com"
        response_data["action"] = "other"
        assert not asyncio.run(verify_human_token("valid-token"))
        assert not asyncio.run(verify_human_token(""))


def test_cors_allows_clinical_put_only_from_configured_origin():
    from app.main import app

    with TestClient(app) as client:
        headers = {
            "Origin": settings.allowed_origins[0],
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
        response = client.options("/api/v1/appointments/test/clinical-note", headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == settings.allowed_origins[0]
        headers["Origin"] = "https://untrusted.example"
        response = client.options("/api/v1/appointments/test/clinical-note", headers=headers)
        assert response.status_code == 400
        assert "access-control-allow-origin" not in response.headers


def test_daily_counter_uses_its_own_window(limits_db):
    assert consume_request("clinic", "daily", 1, now=86401, window_seconds=86400) == 0
    assert consume_request("clinic", "daily", 1, now=86402, window_seconds=86400) == 86398
    assert consume_request("clinic", "daily", 1, now=172800, window_seconds=86400) == 0

def test_production_headers_on_success_and_rejection():
    app = FastAPI()
    app.add_middleware(HttpSecurityMiddleware)

    @app.get("/test")
    def read():
        return {"ok": True}

    with patch.object(settings, "app_env", "production"), TestClient(app) as client:
        responses = [client.get("/test"), client.post("/test", content=b"x" * (MAX_BODY_BYTES + 1))]
    for response in responses:
        assert response.headers["strict-transport-security"] == "max-age=31536000"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-request-id"]
