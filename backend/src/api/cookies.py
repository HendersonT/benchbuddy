"""Cookie helpers for httpOnly auth cookies.

Three cookies; attributes mirror the JWT httpOnly cookie auth design.
"""

from __future__ import annotations

import secrets

from fastapi import Response

BB_ACCESS = "bb_access"
BB_REFRESH = "bb_refresh"
BB_CSRF = "bb_csrf"

REFRESH_PATH = "/api/v1/auth"


def generate_csrf_token() -> str:
    """Opaque CSRF token; verified by `hmac.compare_digest` later."""
    return secrets.token_urlsafe(32)


def set_auth_cookies(
    response: Response,
    *,
    access: str,
    refresh: str,
    csrf: str,
    secure: bool,
    max_age_access: int,
    max_age_refresh: int,
) -> None:
    response.set_cookie(
        BB_ACCESS,
        access,
        max_age=max_age_access,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        BB_REFRESH,
        refresh,
        max_age=max_age_refresh,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=REFRESH_PATH,
    )
    response.set_cookie(
        BB_CSRF,
        csrf,
        max_age=max_age_refresh,  # match refresh — outlives access TTL deliberately
        httponly=False,
        secure=secure,
        samesite="strict",
        path="/",
    )


def clear_auth_cookies(response: Response, *, secure: bool) -> None:
    """Emit Set-Cookie with Max-Age=0 for all three cookies.

    Paths must match the original cookies or some browsers will not clear them.
    """
    response.set_cookie(
        BB_ACCESS, "", max_age=0, httponly=True, secure=secure, samesite="strict", path="/"
    )
    response.set_cookie(
        BB_REFRESH, "", max_age=0, httponly=True, secure=secure, samesite="strict", path=REFRESH_PATH
    )
    response.set_cookie(
        BB_CSRF, "", max_age=0, httponly=False, secure=secure, samesite="strict", path="/"
    )
