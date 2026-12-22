"""HTTP safeguards shared by API routes."""
import json
import logging
import time
from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from app.core.config import settings
from app.core.contacts import normalize_phone_number
from app.core.security import decode_access_token
import jwt
from app.core.request_limits import consume_request, limit_for_request
from app.core.turnstile import PROTECTED_PATHS, verify_human_token

logger = logging.getLogger("uvicorn.error")
MAX_BODY_BYTES = 512 * 1024


class HttpSecurityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        request_id = str(uuid4())
        started = time.monotonic()
        status = 500
        response_started = False

        async def secure_send(message):
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                headers = list(message.get("headers", []))
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"cache-control", b"no-store"),
                    (b"x-request-id", request_id.encode()),
                ])
                if settings.app_env == "production":
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message = {**message, "headers": headers}
            await send(message)

        async def reject(code, detail, headers=None):
            response = JSONResponse({"detail": detail}, status_code=code, headers=headers)
            await response(scope, receive, secure_send)

        try:
            method = scope["method"]
            if method in ("POST", "PUT", "PATCH", "DELETE"):
                headers = dict(scope.get("headers", []))
                length = headers.get(b"content-length")
                if length is not None:
                    try:
                        size = int(length)
                    except ValueError:
                        return await reject(400, "Invalid content length.")
                    if size < 0:
                        return await reject(400, "Invalid content length.")
                    if size > MAX_BODY_BYTES:
                        return await reject(413, "Request body is too large.")

                chunks = []
                size = 0
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    size += len(chunk)
                    if size > MAX_BODY_BYTES:
                        return await reject(413, "Request body is too large.")
                    chunks.append(chunk)
                    if not message.get("more_body", False):
                        break
                body = b"".join(chunks)
                original_receive = receive
                delivered = False

                async def replay_receive():
                    nonlocal delivered
                    if not delivered:
                        delivered = True
                        return {"type": "http.request", "body": body, "more_body": False}
                    return await original_receive()

                receive = replay_receive

            limit = limit_for_request(method, scope["path"])
            if limit:
                client = (scope.get("client") or ("unknown",))[0]
                try:
                    retry = await run_in_threadpool(consume_request, client, *limit)
                except Exception:
                    logger.error("request_limit_storage_unavailable")
                    return await reject(503, "Service temporarily unavailable.")
                if retry:
                    return await reject(429, "Too many requests. Please try again later.",
                                        {"Retry-After": str(retry)})
            # Additional limits use normalized account identifiers or verified token subjects.
            subject_limit = None
            if method == "POST" and scope["path"] in ("/api/v1/auth/login", "/api/v1/platform/auth/login"):
                try:
                    data = json.loads(body)
                    identifier = data.get("identifier") or data.get("email")
                    if isinstance(identifier, str) and 0 < len(identifier.strip()) <= 254:
                        identifier = identifier.strip().lower()
                        if "@" not in identifier:
                            try:
                                identifier = normalize_phone_number(identifier)
                            except ValueError:
                                pass
                        subject_limit = (identifier, "login-account", 15)
                except (ValueError, AttributeError, UnicodeError):
                    pass
            elif limit and limit[0] in ("clinical-ai", "appointment-change"):
                auth = dict(scope.get("headers", [])).get(b"authorization", b"").decode("latin-1")
                if auth.lower().startswith("bearer "):
                    try:
                        claims = decode_access_token(auth[7:])
                        subject_limit = (str(claims["sub"]), limit[0] + "-user", 30 if limit[0] == "clinical-ai" else 20)
                    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
                        pass
            if subject_limit:
                try:
                    retry = await run_in_threadpool(consume_request, *subject_limit)
                except Exception:
                    logger.error("request_limit_storage_unavailable")
                    return await reject(503, "Service temporarily unavailable.")
                if retry:
                    return await reject(429, "Too many requests. Please try again later.",
                                        {"Retry-After": str(retry)})
            if settings.turnstile_enabled and method == "POST" and scope["path"] in PROTECTED_PATHS:
                token = dict(scope.get("headers", [])).get(b"x-turnstile-token", b"").decode("latin-1")
                try:
                    verified = await verify_human_token(token)
                except Exception:
                    logger.error("human_verification_service_unavailable")
                    return await reject(503, "Verification is temporarily unavailable.")
                if not verified:
                    return await reject(403, "Complete human verification and try again.")
            try:
                await self.app(scope, receive, secure_send)
            except Exception as exc:
                if response_started:
                    raise
                logger.error("http_request_failed error_type=%s request_id=%s",
                             type(exc).__name__, request_id)
                await reject(500, "An internal error occurred.")
        finally:
            # Route templates avoid logging IDs, tokens, query strings or note text.
            route = scope.get("route")
            logger.info("http_request method=%s route=%s status=%s duration_ms=%s request_id=%s",
                        scope.get("method"), getattr(route, "path", "unmatched"), status,
                        round((time.monotonic() - started) * 1000), request_id)
