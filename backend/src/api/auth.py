from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import hmac

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncEngine

from src.api.cookies import BB_ACCESS
from src.api.rate_limit import api_key_limiter
from src.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@dataclass
class AuthUser:
    id: UUID
    email: str
    name: str
    role: str  # admin, lab_member, agent, read_only


def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def _verify_agent_api_key(plaintext: str, hashed: str) -> bool:
    """Constant-time verify a bcrypt-hashed agent API key.

    F-02-03: the env config holds a bcrypt hash, not the plaintext key.
    Returns False on any empty input or hash that can't be parsed.
    """
    if not plaintext or not hashed:
        return False
    try:
        return bcrypt.checkpw(plaintext.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


_JWT_ISSUER = "benchbuddy"
_JWT_AUDIENCE = "benchbuddy-api"


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode["exp"] = expire
    to_encode["type"] = "access"
    to_encode["iss"] = _JWT_ISSUER
    to_encode["aud"] = _JWT_AUDIENCE
    return jwt.encode(to_encode, settings.secret_key, algorithm="HS256")


def create_refresh_token(data: dict, *, jti: UUID, fam: UUID) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    to_encode["exp"] = expire
    to_encode["type"] = "refresh"
    to_encode["iss"] = _JWT_ISSUER
    to_encode["aud"] = _JWT_AUDIENCE
    to_encode["jti"] = str(jti)
    to_encode["fam"] = str(fam)
    return jwt.encode(to_encode, settings.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            audience=_JWT_AUDIENCE,
            issuer=_JWT_ISSUER,
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    # python-jose does not reject tokens that lack the aud claim entirely —
    # only those with the wrong aud value. Enforce presence explicitly.
    if payload.get("aud") != _JWT_AUDIENCE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    return payload


async def _auth_db_engine() -> AsyncEngine:
    """Resolve the DB engine for auth without importing src.dependencies at
    module load time.

    dependencies.py lazily imports from api.auth, so the top-level import
    direction must stay one-way. This wrapper does the import inside the
    function body, keeping api.auth free of a module-level dependency on
    src.dependencies.
    """
    from src.dependencies import get_db_engine

    return await get_db_engine()


async def get_current_user(
    request: Request,
    api_key: str | None = Depends(api_key_header),
    engine: AsyncEngine = Depends(_auth_db_engine),
) -> AuthUser:
    # Agent path.
    if api_key:
        # 1. Per-agent credentials (F-02-03b) — preferred.
        from src.dependencies import get_agent_credential_service

        cred_service = await get_agent_credential_service(engine=engine)
        credential = await cred_service.verify(api_key)
        if credential is not None:
            return AuthUser(
                id=credential.id,
                email=f"agent+{credential.id}@example.com",
                name=credential.name,
                role="agent",
            )

        # 2. Legacy shared key — only while enabled.
        accepted = False
        if settings.agent_shared_key_enabled:
            if settings.agent_api_key_hash:
                accepted = _verify_agent_api_key(api_key, settings.agent_api_key_hash)
            elif settings.agent_api_key:
                # Deprecated plaintext path — kept for back-compat until all envs migrate.
                accepted = hmac.compare_digest(api_key, settings.agent_api_key)
        if accepted:
            return AuthUser(
                id=UUID("00000000-0000-0000-0000-000000000000"),
                email="agent@example.com",
                name="Lab Agent",
                role="agent",
            )
        # Wrong API key: charge the limiter. May raise 429.
        api_key_limiter.check(request)
        # If the bucket still has room, fall through to cookie check below.

    # Human user path — cookie only. Authorization: Bearer is no longer accepted.
    cookie_token = request.cookies.get(BB_ACCESS)
    if cookie_token:
        payload = decode_token(cookie_token)
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        return AuthUser(
            id=UUID(payload["sub"]),
            email=payload.get("email", ""),
            name=payload.get("name", ""),
            role=payload.get("role", "lab_member"),
        )

    raise HTTPException(status_code=401, detail="Not authenticated")


def require_role(*roles: str):
    async def checker(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return checker


# Convenience dependency: any authenticated user who can mutate data.
# read_only users are excluded — they may only invoke GET endpoints.
require_writer = require_role("admin", "lab_member", "agent")
