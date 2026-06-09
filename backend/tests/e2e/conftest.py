from __future__ import annotations

import tempfile
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.postgres import connection as conn_module
from src.adapters.postgres.tables import metadata, projects, users
from src.api.auth import hash_password
from src.config import settings
from src.main import create_app

AGENT_USER_ID = UUID("00000000-0000-0000-0000-000000000000")


@dataclass
class _FakeProject:
    id: UUID
    name: str


@dataclass
class _FakeUser:
    id: UUID
    username: str  # first name used by the agent resolver


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    """Reset rate-limiter singletons between tests to prevent order-dependent flakes.

    Both ``login_limiter`` and ``api_key_limiter`` are process-wide singletons in
    ``src.api.rate_limit``. Without this, a test that exhausts attempts can leak
    429s into the next test under the same client IP.
    """
    from src.api.rate_limit import api_key_limiter, login_limiter

    login_limiter._buckets.clear()  # noqa: SLF001 — test isolation
    api_key_limiter._buckets.clear()  # noqa: SLF001 — test isolation
    yield
    login_limiter._buckets.clear()  # noqa: SLF001 — test isolation
    api_key_limiter._buckets.clear()  # noqa: SLF001 — test isolation


@pytest.fixture
async def db_setup(tmp_path):
    """Create/drop tables for each test.

    Also resets the global engine singleton in *connection.py* so the app
    running inside the ASGI transport picks up the freshly-created schema.
    Sets upload_dir to a temp directory for file upload tests.
    """
    engine = create_async_engine(settings.database_url, echo=False)

    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)

    # Seed the agent user so FK constraints on user-referencing tables work.
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=AGENT_USER_ID,
                email="agent@example.com",
                name="Lab Agent",
                hashed_password="$2b$12$notarealpassword",
                role="agent",
            )
        )

    # Reset the connection module's cached engine so the app creates a new
    # one that sees the tables we just created.
    conn_module._engine = None

    # Use a temporary upload directory for file tests
    original_upload_dir = settings.upload_dir
    settings.upload_dir = str(tmp_path / "uploads")

    yield

    # Tear down
    settings.upload_dir = original_upload_dir
    conn_module._engine = None
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def app(db_setup):
    """The FastAPI application instance for this test (after schema setup)."""
    return create_app()


@pytest.fixture
async def client(app):
    """Async HTTP client wired to the real FastAPI app via ASGI transport.

    Uses ``https://test`` so that httpx honours Secure=True on the auth
    cookies set by /auth/login.  With ``http://test`` httpx stores the Secure
    cookies in its jar but silently drops them from subsequent request headers
    (correct RFC 6265 behaviour but unhelpful for tests).  No real TLS is
    involved — ASGITransport never makes a real network connection.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://test",
        headers={"X-API-Key": settings.agent_api_key},
    ) as ac:
        yield ac


@pytest.fixture
async def auth_headers_ada(client, db_setup):
    """Create Ada (admin), log in via /auth/login.

    After F-02-06, auth cookies live in the httpx ``AsyncClient`` cookie jar
    (automatic), so this fixture only returns:
      - X-CSRF-Token header (required for mutating requests)
      - X-API-Key cleared (empty string) so the cookie path takes effect

    Tests do NOT need to manually attach cookies — the client persists them.
    """
    ada_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=ada_id,
                email="ada@example.com",
                name="Ada Lovelace",
                hashed_password=hash_password("password123"),
                role="admin",
                is_active=True,
            )
        )
    await engine.dispose()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": "password123"},
    )
    assert resp.status_code == 200, resp.text

    # bb_csrf is now in the client's cookie jar (httpx persists Set-Cookie).
    csrf = client.cookies.get("bb_csrf")
    assert csrf is not None, "Login did not set bb_csrf cookie"

    return {"X-CSRF-Token": csrf, "X-API-Key": ""}


@pytest.fixture
async def sample_project(db_setup):
    """Insert a minimal project row directly and return a fake project object."""
    project_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(projects).values(
                id=project_id,
                name="Test Project",
                status="active",
                pi="Ada Lovelace",
            )
        )
    await engine.dispose()
    return _FakeProject(id=project_id, name="Test Project")


@pytest.fixture
async def sample_user_grace(db_setup):
    """Insert Grace as a lab_member user.

    Returns a ``_FakeUser`` with ``.id`` (UUID) and ``.username`` (first name,
    lowercase — matches the mention resolver's lookup key).
    """
    grace_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=grace_id,
                email="grace@example.com",
                name="Grace Hopper",
                hashed_password=hash_password("password123"),
                role="lab_member",
                is_active=True,
            )
        )
    await engine.dispose()
    return _FakeUser(id=grace_id, username="grace")


@pytest.fixture
async def notification_inbox(db_setup):
    """Return an async callable that fetches notifications for a given user.

    Usage::

        notifs = await notification_inbox(user_id)
        assert any(n.type == "task_assigned" for n in notifs)
    """
    from dataclasses import dataclass as _dc

    @_dc
    class _FakeNotif:
        type: str

    engine = create_async_engine(settings.database_url, echo=False)

    async def fetch(user_id: UUID) -> list[_FakeNotif]:
        from src.adapters.postgres.tables import notifications
        async with engine.connect() as conn:
            rows = await conn.execute(
                sa.select(notifications).where(notifications.c.user_id == user_id)
            )
            return [_FakeNotif(type=row._mapping["type"]) for row in rows]

    yield fetch

    await engine.dispose()


async def login_as(app, email: str, password: str) -> tuple[AsyncClient, dict]:
    """Create a fresh httpx AsyncClient, log in as the given user, and return
    ``(ac, headers)`` where ``headers`` contains ``X-CSRF-Token`` and
    ``X-API-Key: ""``.

    Use this helper inside tests that need MULTIPLE simultaneous authenticated
    sessions — each call gets its own cookie jar so sessions don't clobber
    each other.  The caller is responsible for closing the client (``await
    ac.aclose()``) when done.

    Uses ``https://test`` so httpx will honour the ``Secure`` flag on
    auth cookies (same reason as the main ``client`` fixture).
    """
    transport = ASGITransport(app=app)
    ac = AsyncClient(transport=transport, base_url="https://test")
    resp = await ac.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    csrf = ac.cookies.get("bb_csrf")
    assert csrf is not None, f"Login as {email!r} did not set bb_csrf cookie"
    headers = {"X-CSRF-Token": csrf, "X-API-Key": ""}
    return ac, headers


@pytest.fixture
def auth_headers_agent():
    """Return headers that authenticate as the agent via API key."""
    return {"X-API-Key": settings.agent_api_key}


@pytest.fixture
async def sample_user_ada(db_setup):
    """Insert Ada Lovelace as an admin user and return a fake user object.

    The ``username`` attribute is the first name "Ada" — the token the agent
    endpoint uses when resolving assignees by first name.
    """
    ada_id = uuid4()
    engine = create_async_engine(settings.database_url, echo=False)
    async with engine.begin() as conn:
        await conn.execute(
            sa.insert(users).values(
                id=ada_id,
                email="ada-agent@example.com",
                name="Ada Lovelace",
                hashed_password=hash_password("password123"),
                role="admin",
                is_active=True,
            )
        )
    await engine.dispose()
    return _FakeUser(id=ada_id, username="Ada")
