from unittest.mock import AsyncMock

import pytest
from backend.db.connection import get_db_session
from backend.main import app
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
async def test_health_returns_ok_with_healthy_db():
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock()

    app.dependency_overrides[get_db_session] = lambda: mock_session
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 200
    data = resp.json()
    assert data["service"] == "backend"
    assert data["status"] == "ok"
    assert data["checks"]["database"] == "ok"
