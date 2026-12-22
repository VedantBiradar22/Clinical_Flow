import httpx
import pytest

from scripts.verify_staging import staging_origin, verify

API = "https://clinicflow-api-staging.onrender.com"
FRONTEND = "https://clinicflow-staging.pages.dev"


def test_staging_origin_rejects_production_and_ambiguous_urls():
    for value in ("https://clinicflow-api-j3wl.onrender.com",
                  "https://clinicflow-frontend.pages.dev", "http://api-staging.example",
                  "https://user@api-staging.example", "https://api-staging.example/path",
                  "https://api-staging.example?key=value", "https://api.example"):
        with pytest.raises(ValueError):
            staging_origin(value)
    assert staging_origin(API + "/") == API


def test_staging_checks_and_failure_reporting():
    security = {"x-content-type-options": "nosniff", "x-frame-options": "DENY",
                "referrer-policy": "no-referrer", "strict-transport-security": "max-age=31536000"}

    def handler(request):
        if request.url.host == "clinicflow-staging.pages.dev":
            return httpx.Response(200, headers={**security, "content-type": "text/html",
                "content-security-policy": f"default-src 'self'; connect-src 'self' {API}; frame-ancestors 'none'"},
                text="<html></html>")
        if request.method == "OPTIONS":
            if request.headers["origin"] == FRONTEND:
                return httpx.Response(200, headers={"access-control-allow-origin": FRONTEND})
            return httpx.Response(400)
        if request.url.path.endswith("/health"):
            return httpx.Response(200, headers=security, json={"status": "ok"})
        if request.url.path == "/docs":
            return httpx.Response(404)
        return httpx.Response(401)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert all(passed for _, passed in verify(client, API, FRONTEND))
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(503))) as client:
        checks = dict(verify(client, API, FRONTEND))
        assert not checks["API health"]
        assert not checks["Frontend CSP permits staging API"]


def test_invalid_target_never_sends_requests():
    def unexpected(_):
        pytest.fail("Unexpected network request")

    with httpx.Client(transport=httpx.MockTransport(unexpected)) as client:
        with pytest.raises(ValueError):
            verify(client, "https://clinicflow-api-j3wl.onrender.com", FRONTEND)
