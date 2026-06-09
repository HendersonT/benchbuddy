from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import bcrypt
import pytest
from fastapi import Depends, HTTPException

from src.api.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_and_verify_password(self) -> None:
        password = "correct-horse-battery-staple"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed) is True

    def test_verify_password_wrong_password(self) -> None:
        hashed = hash_password("real-password")
        assert verify_password("wrong-password", hashed) is False


class TestAccessToken:
    def test_create_and_decode_access_token(self) -> None:
        user_id = str(uuid4())
        data = {
            "sub": user_id,
            "email": "ada@example.com",
            "name": "Ada Lovelace",
            "role": "admin",
        }
        token = create_access_token(data)
        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["email"] == "ada@example.com"
        assert payload["name"] == "Ada Lovelace"
        assert payload["role"] == "admin"

    def test_access_token_contains_correct_type(self) -> None:
        data = {"sub": str(uuid4())}
        token = create_access_token(data)
        payload = decode_token(token)
        assert payload["type"] == "access"


class TestRefreshToken:
    def test_create_and_decode_refresh_token(self) -> None:
        user_id = str(uuid4())
        data = {"sub": user_id, "email": "grace@example.com"}
        token = create_refresh_token(data, jti=uuid4(), fam=uuid4())
        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["email"] == "grace@example.com"
        assert payload["type"] == "refresh"


class TestDecodeToken:
    def test_decode_invalid_token_raises(self) -> None:
        with pytest.raises(HTTPException) as exc_info:
            decode_token("this-is-not-a-valid-token")
        assert exc_info.value.status_code == 401
        assert "Invalid or expired token" in exc_info.value.detail


def test_verify_agent_api_key_accepts_correct_against_hash():
    """F-02-03: settings.agent_api_key_hash holds a bcrypt hash; the plaintext
    key in the request header is verified against it."""
    from src.api.auth import _verify_agent_api_key

    plaintext = "the-real-key"
    hashed = bcrypt.hashpw(plaintext.encode(), bcrypt.gensalt()).decode()
    assert _verify_agent_api_key(plaintext, hashed) is True


def test_verify_agent_api_key_rejects_wrong_key():
    from src.api.auth import _verify_agent_api_key

    plaintext = "the-real-key"
    hashed = bcrypt.hashpw(plaintext.encode(), bcrypt.gensalt()).decode()
    assert _verify_agent_api_key("wrong-key", hashed) is False


def test_verify_agent_api_key_rejects_empty_inputs():
    from src.api.auth import _verify_agent_api_key

    plaintext = "the-real-key"
    hashed = bcrypt.hashpw(plaintext.encode(), bcrypt.gensalt()).decode()
    assert _verify_agent_api_key("", hashed) is False
    assert _verify_agent_api_key(plaintext, "") is False
    assert _verify_agent_api_key("", "") is False


def test_verify_agent_api_key_rejects_malformed_hash():
    """A malformed hash (not bcrypt) shouldn't crash — it should return False."""
    from src.api.auth import _verify_agent_api_key

    assert _verify_agent_api_key("the-real-key", "not-a-bcrypt-hash") is False


class TestJwtClaimsIssuedAudience:
    """F-02-05 — tokens must carry iss/aud claims; forged tokens without them are rejected."""

    def test_access_token_contains_iss_and_aud(self) -> None:
        from jose import jwt as jose_jwt
        from src.config import settings
        data = {"sub": str(uuid4())}
        token = create_access_token(data)
        # Decode without checking audience/issuer to inspect raw payload.
        raw = jose_jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        assert raw["iss"] == "benchbuddy"
        assert raw["aud"] == "benchbuddy-api"

    def test_refresh_token_contains_iss_and_aud(self) -> None:
        from jose import jwt as jose_jwt
        from src.config import settings
        data = {"sub": str(uuid4())}
        token = create_refresh_token(data, jti=uuid4(), fam=uuid4())
        raw = jose_jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        assert raw["iss"] == "benchbuddy"
        assert raw["aud"] == "benchbuddy-api"
        assert "jti" in raw
        assert "fam" in raw

    def test_token_without_aud_is_rejected(self) -> None:
        """A forged token that lacks the aud claim must be rejected with 401."""
        from datetime import timezone
        from jose import jwt as jose_jwt
        from fastapi import HTTPException
        from src.config import settings

        payload_no_aud = {
            "sub": str(uuid4()),
            "type": "access",
            "iss": "benchbuddy",
            "exp": datetime.now(timezone.utc).timestamp() + 3600,
        }
        forged = jose_jwt.encode(payload_no_aud, settings.secret_key, algorithm="HS256")
        with pytest.raises(HTTPException) as exc_info:
            decode_token(forged)
        assert exc_info.value.status_code == 401

    def test_token_without_iss_is_rejected(self) -> None:
        """A forged token that lacks the iss claim must be rejected with 401."""
        from datetime import timezone
        from jose import jwt as jose_jwt
        from fastapi import HTTPException
        from src.config import settings

        payload_no_iss = {
            "sub": str(uuid4()),
            "type": "access",
            "aud": "benchbuddy-api",
            "exp": datetime.now(timezone.utc).timestamp() + 3600,
        }
        forged = jose_jwt.encode(payload_no_iss, settings.secret_key, algorithm="HS256")
        with pytest.raises(HTTPException) as exc_info:
            decode_token(forged)
        assert exc_info.value.status_code == 401

    def test_valid_token_round_trips_correctly(self) -> None:
        user_id = str(uuid4())
        data = {"sub": user_id, "email": "test@example.com", "role": "admin"}
        token = create_access_token(data)
        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["iss"] == "benchbuddy"
        assert payload["aud"] == "benchbuddy-api"


class TestPasswordComplexityValidator:
    """F-02-04 — password complexity rules enforced on create/change/reset routes."""

    def _validator(self, v: str) -> str:
        from src.api.v1.auth_routes import _validate_password_complexity
        return _validate_password_complexity(v)

    def test_single_char_rejected(self) -> None:
        import pytest
        with pytest.raises(ValueError):
            self._validator("1")

    def test_eleven_chars_with_letter_digit_rejected(self) -> None:
        import pytest
        with pytest.raises(ValueError):
            self._validator("aaaaaaaaaa1")  # 11 chars

    def test_twelve_only_letters_rejected(self) -> None:
        import pytest
        with pytest.raises(ValueError):
            self._validator("aaaaaaaaaaaa")  # 12 chars, no digit

    def test_twelve_only_digits_rejected(self) -> None:
        import pytest
        with pytest.raises(ValueError):
            self._validator("123456789012")  # 12 chars, no letter

    def test_twelve_chars_letter_and_digit_accepted(self) -> None:
        result = self._validator("aaaaaaaaaaa1")  # 12 chars, 1 letter, 1 digit
        assert result == "aaaaaaaaaaa1"

    def test_twelve_chars_uppercase_letter_accepted(self) -> None:
        result = self._validator("AAAAAAAAAAA1")  # 12 chars, uppercase letter
        assert result == "AAAAAAAAAAA1"

    def test_twelve_chars_digit_and_letter_accepted(self) -> None:
        result = self._validator("12345678901a")  # 12 chars, digit + letter
        assert result == "12345678901a"

    def test_long_strong_password_accepted(self) -> None:
        result = self._validator("correct-horse-battery-staple-42")
        assert result == "correct-horse-battery-staple-42"

    def test_user_create_schema_rejects_weak_password(self) -> None:
        import pytest
        from pydantic import ValidationError
        from src.api.v1.auth_routes import UserCreate
        with pytest.raises(ValidationError):
            UserCreate(email="x@x.com", name="X", password="1")

    def test_user_create_schema_accepts_strong_password(self) -> None:
        from src.api.v1.auth_routes import UserCreate
        u = UserCreate(email="x@x.com", name="X", password="StrongPass99!")
        assert u.password == "StrongPass99!"

    def test_admin_reset_schema_rejects_weak_password(self) -> None:
        import pytest
        from pydantic import ValidationError
        from src.api.v1.auth_routes import AdminResetPasswordRequest
        with pytest.raises(ValidationError):
            AdminResetPasswordRequest(new_password="short1")

    def test_change_password_schema_rejects_weak_password(self) -> None:
        import pytest
        from pydantic import ValidationError
        from src.api.v1.auth_routes import ChangePasswordRequest
        with pytest.raises(ValidationError):
            ChangePasswordRequest(current_password="anything", new_password="weak")

    def test_login_schema_accepts_weak_password(self) -> None:
        """Login must NOT enforce complexity — don't lock out existing accounts."""
        from src.api.v1.auth_routes import LoginRequest
        req = LoginRequest(email="user@x.com", password="1")
        assert req.password == "1"


class TestProductionStartupValidation:
    """F-02-03 fail-fast: prod must refuse to boot without agent auth configured.

    Tests the pure validator function instead of reloading the FastAPI factory —
    same behaviour, no module-import gymnastics.
    """

    def test_production_requires_agent_auth_configured(self) -> None:
        """Prod + neither key set → RuntimeError at startup."""
        from src.config import Settings, validate_settings_for_environment

        s = Settings(
            database_url="postgresql+asyncpg://test/test",
            secret_key="x",
            app_env="production",
            agent_api_key="",
            agent_api_key_hash="",
        )
        with pytest.raises(RuntimeError, match="AGENT_API_KEY"):
            validate_settings_for_environment(s)

    def test_production_accepts_hash_only(self) -> None:
        """Prod + AGENT_API_KEY_HASH set (preferred) → boot OK."""
        from src.config import Settings, validate_settings_for_environment

        s = Settings(
            database_url="postgresql+asyncpg://test/test",
            secret_key="x",
            app_env="production",
            agent_api_key="",
            agent_api_key_hash="$2b$12$abcdefghijklmnopqrstuv",
        )
        validate_settings_for_environment(s)  # should not raise

    def test_production_accepts_plaintext_only(self) -> None:
        """Prod + legacy AGENT_API_KEY set → boot OK (back-compat)."""
        from src.config import Settings, validate_settings_for_environment

        s = Settings(
            database_url="postgresql+asyncpg://test/test",
            secret_key="x",
            app_env="production",
            agent_api_key="legacy-plaintext-key",
            agent_api_key_hash="",
        )
        validate_settings_for_environment(s)  # should not raise

    def test_development_allows_no_agent_auth(self) -> None:
        """Dev env should boot with neither set — for tests, local hacking, etc."""
        from src.config import Settings, validate_settings_for_environment

        s = Settings(
            database_url="postgresql+asyncpg://test/test",
            secret_key="x",
            app_env="development",
            agent_api_key="",
            agent_api_key_hash="",
        )
        validate_settings_for_environment(s)  # should not raise


# ---------------------------------------------------------------------------
# F-02-06 — cookie-based authentication tests
# ---------------------------------------------------------------------------


async def test_get_current_user_reads_bb_access_cookie():
    """A request with a valid bb_access cookie and no Authorization header authenticates."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from src.api.cookies import BB_ACCESS

    app = FastAPI()

    @app.get("/whoami")
    async def whoami(user=Depends(get_current_user)):
        return {"role": user.role, "name": user.name}

    token = create_access_token(
        {"sub": str(uuid4()), "email": "x@y", "name": "Test", "role": "lab_member"}
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://t", cookies={BB_ACCESS: token}
    ) as c:
        r = await c.get("/whoami")
        assert r.status_code == 200
        assert r.json()["role"] == "lab_member"


async def test_get_current_user_rejects_bearer_header():
    """After F-02-06: Authorization: Bearer is no longer accepted for human users."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    app = FastAPI()

    @app.get("/whoami")
    async def whoami(user=Depends(get_current_user)):
        return {"role": user.role}

    token = create_access_token(
        {"sub": str(uuid4()), "email": "x@y", "name": "Test", "role": "lab_member"}
    )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/whoami", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


async def test_get_current_user_still_accepts_x_api_key():
    """Agent path is untouched by F-02-06."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from src.config import settings

    app = FastAPI()

    @app.get("/whoami")
    async def whoami(user=Depends(get_current_user)):
        return {"role": user.role}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/whoami", headers={"X-API-Key": settings.agent_api_key})
        assert r.status_code == 200
        assert r.json()["role"] == "agent"
