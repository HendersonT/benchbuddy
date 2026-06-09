"""Double-submit-cookie CSRF middleware for the JWT httpOnly cookie auth design."""

from __future__ import annotations

import hmac

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.types import ASGIApp

from src.api.cookies import BB_CSRF

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Routes that establish or terminate a session and therefore can't carry a CSRF cookie.
# Logout is exempt because it's idempotent and only clears state on the user's own browser;
# a cross-site logout-CSRF is annoying but not a security incident.
_EXEMPT_PATHS = frozenset({"/api/v1/auth/login", "/api/v1/auth/logout"})

# WebSocket upgrades use the single-use ticket from /api/v1/auth/ws-ticket.
_WS_PREFIX = "/api/v1/ws/"


class CsrfMiddleware(BaseHTTPMiddleware):
    """Double-submit-cookie CSRF guard for mutating HTTP requests.

    Skipped for: safe HTTP methods, X-API-Key requests (agents), WebSocket
    upgrades, login, logout. All other mutating requests must present
    `X-CSRF-Token` equal to the `bb_csrf` cookie.
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next):
        if request.method in _SAFE_METHODS:
            return await call_next(request)

        # WebSocket scope arrives with type != "http"; BaseHTTPMiddleware never
        # invokes dispatch() for WS, so the prefix check is belt-and-suspenders.
        if request.url.path.startswith(_WS_PREFIX):
            return await call_next(request)

        if request.headers.get("X-API-Key"):  # truthy = present and non-empty
            return await call_next(request)

        if request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        header_token = request.headers.get("X-CSRF-Token") or ""
        cookie_token = request.cookies.get(BB_CSRF) or ""
        if not header_token or not cookie_token or not hmac.compare_digest(header_token, cookie_token):
            return JSONResponse(
                {"detail": "Missing or invalid CSRF token"},
                status_code=403,
            )

        return await call_next(request)
