from collections.abc import AsyncIterator, Awaitable, Callable
from itertools import count

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.core.models_registry  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import settings
from app.core.database import Base, session_scope
from app.main import app

# The DB user can't create databases, so tests live in their own schema.
# search_path makes every unqualified table name resolve there, never to public.
TEST_SCHEMA = "test"

engine = create_async_engine(
    settings.database_url,
    connect_args={"server_settings": {"search_path": TEST_SCHEMA}},
)
test_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def _test_session_scope() -> AsyncIterator[AsyncSession]:
    async with test_session_maker() as session:
        yield session


@pytest.fixture(scope="session", autouse=True)
async def _schema() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
        await conn.execute(text(f"CREATE SCHEMA {TEST_SCHEMA}"))
        await conn.run_sync(Base.metadata.create_all)
    app.dependency_overrides[session_scope] = _test_session_scope
    yield
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
    await engine.dispose()


@pytest.fixture(autouse=True)
async def _clean_tables() -> None:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


_user_counter = count(1)

MakeUser = Callable[..., Awaitable[dict[str, str]]]


@pytest.fixture
def make_user(client: AsyncClient) -> MakeUser:
    """Register + log in a user; returns auth headers. Optionally deposits money."""

    async def _make(role: str, balance: int = 0) -> dict[str, str]:
        n = next(_user_counter)
        email = f"{role}{n}@example.com"
        password = "password123"
        r = await client.post(
            "/auth/register",
            json={
                "email": email,
                "username": f"{role}_user_{n}",
                "password": password,
                "role": role,
            },
        )
        assert r.status_code == 201, r.text
        r = await client.post("/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        if balance:
            r = await client.post(
                "/wallets/deposit", json={"amount": balance}, headers=headers
            )
            assert r.status_code == 200, r.text
        return headers

    return _make


@pytest.fixture
def make_task(client: AsyncClient) -> Callable[..., Awaitable[int]]:
    async def _make(headers: dict[str, str], budget: int = 1000) -> int:
        r = await client.post(
            "/tasks",
            json={
                "title": "Build a landing page for a bakery",
                "description": "One page, responsive, contact form.",
                "budget": budget,
            },
            headers=headers,
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    return _make


@pytest.fixture
def apply_to(client: AsyncClient) -> Callable[..., Awaitable[int]]:
    async def _apply(task_id: int, headers: dict[str, str]) -> int:
        r = await client.post(
            f"/tasks/{task_id}/applications",
            json={"message": "I have done ten of these before."},
            headers=headers,
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    return _apply


async def wallet(client: AsyncClient, headers: dict[str, str]) -> dict[str, int]:
    r = await client.get("/wallets/me", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


async def set_status(
    client: AsyncClient, task_id: int, status: str, headers: dict[str, str]
):
    return await client.patch(
        f"/tasks/{task_id}/status", json={"status": status}, headers=headers
    )


async def submit_work(client: AsyncClient, task_id: int, headers: dict[str, str]) -> int:
    r = await client.post(
        f"/tasks/{task_id}/submissions",
        json={"content": "Done, see the repo.", "link": "https://example.com/repo"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def accept_work(client: AsyncClient, submission_id: int, headers: dict[str, str]):
    return await client.post(
        f"/submissions/{submission_id}/accept", json={}, headers=headers
    )
