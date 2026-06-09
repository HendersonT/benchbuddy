from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, field_validator

from src.api.cookies import BB_REFRESH, clear_auth_cookies, generate_csrf_token, set_auth_cookies
from src.api.rate_limit import login_limiter
from src.api.ws_tickets import ticket_store
from src.api.auth import (
    AuthUser,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    require_role,
    require_writer,
    verify_password,
)
from src.api.schemas import ApiResponse
from src.config import settings
from src.dependencies import (
    get_agent_credential_service,
    get_refresh_token_repository,
    get_user_repository,
)
from src.domain.people.ports import RefreshTokenRecord, RefreshTokenRepository, UserRepository
from src.domain.people.services import AgentCredentialService

router = APIRouter(prefix="/api/v1", tags=["auth"])


# ---------------------------------------------------------------------------
# Password complexity
# ---------------------------------------------------------------------------

_PASSWORD_MIN_LEN = 12
_RE_LETTER = re.compile(r"[a-zA-Z]")
_RE_DIGIT = re.compile(r"[0-9]")


def _validate_password_complexity(v: str) -> str:
    """Enforce ≥12 chars, ≥1 letter, ≥1 digit.

    Applied only to create/change/reset routes — NOT to login, so that
    accounts created before this rule was introduced can still authenticate.
    """
    if len(v) < _PASSWORD_MIN_LEN:
        raise ValueError(
            "Password must be at least 12 characters with at least one letter and one digit"
        )
    if not _RE_LETTER.search(v):
        raise ValueError(
            "Password must be at least 12 characters with at least one letter and one digit"
        )
    if not _RE_DIGIT.search(v):
        raise ValueError(
            "Password must be at least 12 characters with at least one letter and one digit"
        )
    return v


# ---------------------------------------------------------------------------
# Pydantic schemas (auth-specific, kept here to avoid cluttering schemas.py)
# ---------------------------------------------------------------------------


class LoginRequest(BaseModel):
    email: str
    password: str  # No complexity check — don't lock out pre-existing accounts


class LoginResponseUser(BaseModel):
    id: UUID
    email: str
    name: str
    role: str


class LoginResponse(BaseModel):
    user: LoginResponseUser
    expires_in: int  # seconds


class RefreshResponse(BaseModel):
    expires_in: int


class UserCreate(BaseModel):
    email: str
    name: str
    password: str
    role: str = "lab_member"

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        return _validate_password_complexity(v)


class UserUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    role: str | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    name: str
    role: str
    is_active: bool


class AgentKeyCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty")
        return v.strip()


class AgentKeyResponse(BaseModel):
    id: UUID
    name: str
    prefix: str
    created_by: str | None
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None
    revoked_by: str | None
    is_active: bool


class AgentKeyMintedResponse(AgentKeyResponse):
    key: str  # FULL plaintext key — returned ONCE on mint only


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------


@router.post("/auth/login")
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    user_repo: UserRepository = Depends(get_user_repository),
    refresh_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> ApiResponse[LoginResponse]:
    login_limiter.check(request)

    record = await user_repo.get_by_email(body.email)

    if record is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not record.is_active:
        raise HTTPException(status_code=401, detail="Account is deactivated")
    if not verify_password(body.password, record.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    login_limiter.clear(request)

    token_data = {
        "sub": str(record.id),
        "email": record.email,
        "name": record.name,
        "role": record.role,
    }
    jti = uuid4()
    family_id = uuid4()
    now = datetime.now(timezone.utc)
    refresh_ttl = timedelta(days=settings.refresh_token_expire_days)

    access = create_access_token(token_data)
    refresh = create_refresh_token(token_data, jti=jti, fam=family_id)
    csrf = generate_csrf_token()

    await refresh_repo.insert(
        RefreshTokenRecord(
            jti=jti,
            family_id=family_id,
            user_id=record.id,
            parent_jti=None,
            issued_at=now,
            expires_at=now + refresh_ttl,
            rotated_at=None,
            revoked_at=None,
            revoked_reason=None,
        )
    )

    set_auth_cookies(
        response,
        access=access,
        refresh=refresh,
        csrf=csrf,
        secure=settings.cookie_secure,
        max_age_access=settings.access_token_expire_minutes * 60,
        max_age_refresh=settings.refresh_token_expire_days * 24 * 60 * 60,
    )

    return ApiResponse(
        data=LoginResponse(
            user=LoginResponseUser(
                id=record.id, email=record.email, name=record.name, role=record.role
            ),
            expires_in=settings.access_token_expire_minutes * 60,
        ),
    )


@router.post("/auth/refresh")
async def refresh_token(
    request: Request,
    response: Response,
    user_repo: UserRepository = Depends(get_user_repository),
    refresh_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> ApiResponse[RefreshResponse]:
    cookie_token = request.cookies.get(BB_REFRESH)
    if not cookie_token:
        raise HTTPException(status_code=401, detail="Missing refresh cookie")

    payload = decode_token(cookie_token)
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=401, detail="Invalid token type — expected refresh token"
        )

    raw_jti = payload.get("jti")
    raw_fam = payload.get("fam")
    user_id_str = payload.get("sub")
    if not raw_jti or not raw_fam or not user_id_str:
        raise HTTPException(status_code=401, detail="Refresh token missing required claims")

    try:
        jti = UUID(raw_jti)
        family_id = UUID(raw_fam)
        user_id = UUID(user_id_str)
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Refresh token malformed")

    stored = await refresh_repo.get_by_jti(jti)

    # Unknown jti — could be forged or a pre-cutover stale cookie. No family
    # action: a family we don't know about can't be compromised by us.
    if stored is None:
        raise HTTPException(status_code=401, detail="Refresh token not recognized")

    # Already revoked — reject silently.
    if stored.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh token revoked")

    # Already rotated — REUSE DETECTED. Kill the family.
    if stored.rotated_at is not None:
        await refresh_repo.revoke_family(stored.family_id, "reuse_detected")
        raise HTTPException(status_code=401, detail="Refresh token reuse detected")

    # Atomic transition live -> rotated. If lost to a race, treat as reuse.
    rotated = await refresh_repo.mark_rotated(jti)
    if not rotated:
        await refresh_repo.revoke_family(stored.family_id, "reuse_detected")
        raise HTTPException(status_code=401, detail="Refresh token reuse detected")

    record = await user_repo.get_by_id(user_id)
    if record is None or not record.is_active:
        # Don't issue new credentials to a deactivated user; family is already
        # rotated, which is fine (the token is unusable anyway).
        raise HTTPException(status_code=401, detail="User not found or deactivated")

    token_data = {
        "sub": str(record.id),
        "email": record.email,
        "name": record.name,
        "role": record.role,
    }
    new_jti = uuid4()
    now = datetime.now(timezone.utc)
    refresh_ttl = timedelta(days=settings.refresh_token_expire_days)

    new_access = create_access_token(token_data)
    new_refresh = create_refresh_token(token_data, jti=new_jti, fam=family_id)
    new_csrf = generate_csrf_token()

    await refresh_repo.insert(
        RefreshTokenRecord(
            jti=new_jti,
            family_id=family_id,
            user_id=record.id,
            parent_jti=jti,
            issued_at=now,
            expires_at=now + refresh_ttl,
            rotated_at=None,
            revoked_at=None,
            revoked_reason=None,
        )
    )

    # Lazy cleanup of expired rows for this user — bounded, microseconds.
    await refresh_repo.delete_expired_for_user(record.id, timedelta(days=30))

    set_auth_cookies(
        response,
        access=new_access,
        refresh=new_refresh,
        csrf=new_csrf,
        secure=settings.cookie_secure,
        max_age_access=settings.access_token_expire_minutes * 60,
        max_age_refresh=settings.refresh_token_expire_days * 24 * 60 * 60,
    )

    return ApiResponse(
        data=RefreshResponse(expires_in=settings.access_token_expire_minutes * 60)
    )


@router.post("/auth/logout", status_code=204)
async def logout(
    request: Request,
    refresh_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> Response:
    """Clear all three auth cookies and best-effort revoke the row.

    Idempotent — safe to call without a session, with a malformed cookie,
    or with a cookie whose jti is unknown.
    """
    cookie_token = request.cookies.get(BB_REFRESH)
    if cookie_token:
        try:
            payload = decode_token(cookie_token)
            raw_jti = payload.get("jti")
            if raw_jti and payload.get("type") == "refresh":
                try:
                    await refresh_repo.revoke_one(UUID(raw_jti), "logout")
                except (ValueError, TypeError):
                    pass
        except HTTPException:
            # decode_token raises 401 on bad tokens; logout shouldn't surface that.
            pass

    resp = Response(status_code=204)
    clear_auth_cookies(resp, secure=settings.cookie_secure)
    return resp


@router.post("/auth/logout-all", status_code=204)
async def logout_all(
    user: AuthUser = Depends(require_writer),
    refresh_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> Response:
    """Revoke every live refresh token for the calling user across all families.

    Requires authentication (cookie) and CSRF (mutating). Clears the
    calling browser's auth cookies on the way out.
    """
    await refresh_repo.revoke_all_for_user(user.id, "logout_all")
    resp = Response(status_code=204)
    clear_auth_cookies(resp, secure=settings.cookie_secure)
    return resp


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return _validate_password_complexity(v)


@router.post("/auth/change-password")
async def change_password(
    body: ChangePasswordRequest,
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    record = await user_repo.get_by_id(user.id)
    if record is None:
        raise HTTPException(status_code=404, detail="User not found")

    if not verify_password(body.current_password, record.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    new_hash = hash_password(body.new_password)
    await user_repo.update_user(user.id, hashed_password=new_hash)

    return ApiResponse(data={"message": "Password changed successfully"})


@router.get("/auth/me")
async def get_me(
    user: AuthUser = Depends(get_current_user),
) -> ApiResponse[dict]:
    return ApiResponse(
        data={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role,
        },
    )


@router.post("/auth/ws-ticket")
async def ws_ticket(
    user: AuthUser = Depends(require_writer),
) -> ApiResponse[dict]:
    """Issue a short-lived single-use ticket for WebSocket authentication.

    The caller must present this ticket via the ?ticket= query parameter when
    opening the WS /api/v1/ws/notifications connection.  The ticket is valid for
    60 seconds and is consumed on first use — it cannot be reused.
    """
    ticket = ticket_store.issue(user.id)
    return ApiResponse(data={"ticket": ticket, "expires_in": 60})


# ---------------------------------------------------------------------------
# User management (admin only)
# ---------------------------------------------------------------------------


@router.get("/users")
async def list_users(
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[list[UserResponse]]:
    records = await user_repo.list_users()

    return ApiResponse(
        data=[
            UserResponse(
                id=rec.id,
                email=rec.email,
                name=rec.name,
                role=rec.role,
                is_active=rec.is_active,
            )
            for rec in records
        ],
    )


@router.post("/users", status_code=201)
async def create_user(
    body: UserCreate,
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[UserResponse]:
    # Check for duplicate email
    existing = await user_repo.get_by_email(body.email)

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with email {body.email} already exists",
        )

    hashed = hash_password(body.password)

    record = await user_repo.create_user(
        email=body.email,
        name=body.name,
        hashed_password=hashed,
        role=body.role,
        created_by=str(user.id),
    )

    return ApiResponse(
        data=UserResponse(
            id=record.id,
            email=record.email,
            name=record.name,
            role=record.role,
            is_active=record.is_active,
        ),
    )


@router.patch("/users/{user_id}")
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[UserResponse]:
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields to update",
        )

    record = await user_repo.update_user(user_id, **updates)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return ApiResponse(
        data=UserResponse(
            id=record.id,
            email=record.email,
            name=record.name,
            role=record.role,
            is_active=record.is_active,
        ),
    )


# ---------------------------------------------------------------------------
# Admin: reset another user's password
# ---------------------------------------------------------------------------


class AdminResetPasswordRequest(BaseModel):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, v: str) -> str:
        return _validate_password_complexity(v)


@router.post("/users/{user_id}/reset-password")
async def admin_reset_password(
    user_id: UUID,
    body: AdminResetPasswordRequest,
    user_repo: UserRepository = Depends(get_user_repository),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[dict]:
    record = await user_repo.get_by_id(user_id)
    if record is None:
        raise HTTPException(status_code=404, detail="User not found")

    new_hash = hash_password(body.new_password)
    await user_repo.update_user(user_id, hashed_password=new_hash)

    return ApiResponse(data={"message": "Password reset successfully"})


# ---------------------------------------------------------------------------
# Agent API keys (admin only) — F-02-03b
# ---------------------------------------------------------------------------


def _agent_key_to_response(rec) -> AgentKeyResponse:
    return AgentKeyResponse(
        id=rec.id,
        name=rec.name,
        prefix=rec.prefix,
        created_by=rec.created_by,
        created_at=rec.created_at,
        last_used_at=rec.last_used_at,
        revoked_at=rec.revoked_at,
        revoked_by=rec.revoked_by,
        is_active=rec.revoked_at is None,
    )


@router.get("/agent-keys")
async def list_agent_keys(
    svc: AgentCredentialService = Depends(get_agent_credential_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[list[AgentKeyResponse]]:
    records = await svc.list_credentials(include_revoked=True)
    return ApiResponse(data=[_agent_key_to_response(r) for r in records])


@router.post("/agent-keys", status_code=201)
async def create_agent_key(
    body: AgentKeyCreate,
    svc: AgentCredentialService = Depends(get_agent_credential_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AgentKeyMintedResponse]:
    minted = await svc.mint(body.name, created_by=str(user.id))
    base = _agent_key_to_response(minted.record)
    return ApiResponse(
        data=AgentKeyMintedResponse(**base.model_dump(), key=minted.plaintext_key)
    )


@router.post("/agent-keys/{credential_id}/revoke", status_code=200)
async def revoke_agent_key(
    credential_id: UUID,
    svc: AgentCredentialService = Depends(get_agent_credential_service),
    user: AuthUser = Depends(require_role("admin")),
) -> ApiResponse[AgentKeyResponse]:
    from src.domain.people.errors import CredentialNotFoundError

    try:
        rec = await svc.revoke(credential_id, revoked_by=str(user.id))
    except CredentialNotFoundError:
        raise HTTPException(status_code=404, detail="Agent key not found")
    return ApiResponse(data=_agent_key_to_response(rec))
