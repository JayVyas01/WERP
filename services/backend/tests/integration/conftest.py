from pathlib import Path

import pytest
from backend.db.connection import get_db_session
from backend.dependencies import get_redis
from backend.main import app
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from testcontainers.postgres import PostgresContainer

MIGRATIONS = Path(__file__).resolve().parents[4] / "migrations"


@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine") as pg:
        yield pg


@pytest.fixture(scope="session")
async def test_engine(postgres_container):
    url = postgres_container.get_connection_url().replace("+psycopg2", "+asyncpg")
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        raw = await conn.get_raw_connection()
        for migration in sorted(MIGRATIONS.glob("*.sql")):
            await raw.driver_connection.execute(migration.read_text())
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine):
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session


@pytest.fixture
async def fake_redis():
    return FakeRedis()


@pytest.fixture(autouse=True)
def override_dependencies(db_session, fake_redis):
    app.dependency_overrides[get_db_session] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: fake_redis
    yield
    app.dependency_overrides.clear()
