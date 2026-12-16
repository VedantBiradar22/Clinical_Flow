"""Read-only checks for explicitly named ClinicFlow staging origins."""
import argparse
import re
from urllib.parse import urlsplit

import httpx

PRODUCTION_HOSTS = {"clinicflow-api-j3wl.onrender.com", "clinicflow-frontend.pages.dev"}
STAGING_LABEL = re.compile(r"(?:^|[.-])(?:staging|stage|test|preview)(?:[.-]|$)", re.I)
UNTRUSTED_ORIGIN = "https://untrusted.example"


def staging_origin(value: str) -> str:
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.port or parsed.path not in ("", "/") or parsed.query or parsed.fragment
            or parsed.hostname.lower() in PRODUCTION_HOSTS
            or not STAGING_LABEL.search(parsed.hostname)):
        raise ValueError("Use an HTTPS origin with a staging, stage, test or preview hostname label.")
    return f"https://{parsed.hostname.lower()}"


def verify(client: httpx.Client, api: str, frontend: str) -> list[tuple[str, bool]]:
    api, frontend = staging_origin(api), staging_origin(frontend)
    if api == frontend:
        raise ValueError("API and frontend must have separate staging origins.")
    checks = []

    def request(method, url, **kwargs):
        try:
            return client.request(method, url, follow_redirects=False, **kwargs)
        except httpx.HTTPError:
            return None

    def record(name, condition):
        checks.append((name, bool(condition)))

    health = request("GET", api + "/api/v1/health")
    try:
        healthy = health is not None and health.status_code == 200 and health.json().get("status") == "ok"
    except (ValueError, AttributeError):
        healthy = False
    record("API health", healthy)
    for header, value in (("x-content-type-options", "nosniff"), ("x-frame-options", "deny"),
                          ("referrer-policy", "no-referrer")):
        record("API " + header, health is not None and health.headers.get(header, "").lower() == value)
    record("API HSTS", health is not None and "max-age=" in health.headers.get("strict-transport-security", ""))
    for route in ("/doctor/dashboard", "/platform/clinics"):
        response = request("GET", api + "/api/v1" + route)
        record("Unauthenticated " + route, response is not None and response.status_code in (401, 403))
    docs = request("GET", api + "/docs")
    record("API docs disabled", docs is not None and docs.status_code == 404)
    headers = {"Origin": frontend, "Access-Control-Request-Method": "POST",
               "Access-Control-Request-Headers": "authorization,content-type"}
    allowed = request("OPTIONS", api + "/api/v1/auth/login", headers=headers)
    record("Staging CORS allowed", allowed is not None and allowed.status_code == 200
           and allowed.headers.get("access-control-allow-origin") == frontend)
    denied = request("OPTIONS", api + "/api/v1/auth/login",
                     headers={**headers, "Origin": UNTRUSTED_ORIGIN})
    record("Untrusted CORS denied", denied is not None and denied.status_code == 400
           and "access-control-allow-origin" not in denied.headers)
    page = request("GET", frontend + "/")
    record("Frontend HTML", page is not None and page.status_code == 200
           and "text/html" in page.headers.get("content-type", ""))
    policy = page.headers.get("content-security-policy", "") if page is not None else ""
    directives = {part.strip().split()[0]: part.strip().split()[1:]
                  for part in policy.split(";") if part.strip()}
    record("Frontend CSP permits staging API", api in directives.get("connect-src", []))
    record("Frontend CSP excludes production API",
           bool(policy) and "https://clinicflow-api-j3wl.onrender.com" not in directives.get("connect-src", [])
           and "*" not in directives.get("connect-src", []))
    record("Frontend frame protection", directives.get("frame-ancestors") == ["'none'"])
    for header, value in (("x-content-type-options", "nosniff"), ("x-frame-options", "deny"),
                          ("referrer-policy", "no-referrer")):
        record("Frontend " + header, page is not None and page.headers.get(header, "").lower() == value)
    record("Frontend HSTS", page is not None and "max-age=" in page.headers.get("strict-transport-security", ""))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-origin", required=True)
    parser.add_argument("--frontend-origin", required=True)
    parser.add_argument("--confirm-staging", action="store_true", required=True)
    args = parser.parse_args()
    try:
        with httpx.Client(timeout=15) as client:
            checks = verify(client, args.api_origin, args.frontend_origin)
    except ValueError as exc:
        parser.error(str(exc))
    for name, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    return 0 if all(passed for _, passed in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
