import os
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-ci-minimum-32-chars-ok!")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
import asyncio
import uuid
import pytest
import pytest_asyncio
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.database import Base, get_db
import app.models  # noqa: F401 — registers all models with Base.metadata
from app.main import app
from app.auth import hash_password, create_access_token
from app.models.user import User, UserRole

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine):
    AsyncSession_ = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with AsyncSession_() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(engine):
    AsyncSession_ = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_db():
        async with AsyncSession_() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def clerk_user(db_session):
    unique = uuid.uuid4().hex[:8]
    user = User(
        email=f"clerk_{unique}@example.com",
        hashed_password=hash_password("password123"),
        full_name="Test Clerk",
        role=UserRole.CLERK,
        company_id=uuid.uuid4(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def manager_user(db_session):
    unique = uuid.uuid4().hex[:8]
    user = User(
        email=f"manager_{unique}@example.com",
        hashed_password=hash_password("password123"),
        full_name="Warehouse Manager",
        role=UserRole.MANAGER,
        company_id=uuid.uuid4(),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def clerk_token(clerk_user):
    return create_access_token(str(clerk_user.id))


@pytest.fixture
def manager_token(manager_user):
    return create_access_token(str(manager_user.id))


@pytest_asyncio.fixture
async def auth_client(engine):
    """Authenticated AsyncClient — registers + logs in a fresh user per test."""
    AsyncSession_ = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_db():
        async with AsyncSession_() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        # Register a unique test user then login
        unique = uuid.uuid4().hex[:8]
        email = f"test_{unique}@receiveiq.example.com"
        reg = await c.post("/api/v1/auth/register", json={
            "email": email,
            "password": "TestPass1!",
            "full_name": "Test User",
        })
        assert reg.status_code == 201, f"Registration failed: {reg.text}"
        login = await c.post(
            "/api/v1/auth/login",
            data={"username": email, "password": "TestPass1!"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert login.status_code == 200, f"Login failed: {login.text}"
        token = login.json()["access_token"]
        c.headers.update({"Authorization": f"Bearer {token}"})
        yield c
    app.dependency_overrides.clear()
