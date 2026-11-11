import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from backend.db.connection import get_db_session
from backend.dependencies import get_ai_client, get_storage
from backend.main import app as production_app
from backend.webhook import simulate
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from werp_shared.contracts import ClassifyResult


@pytest.fixture
def dev_app() -> FastAPI:
    app = FastAPI()
    app.include_router(simulate.router)
    ai = SimpleNamespace(classify=AsyncMock(
        return_value=ClassifyResult(intent="UNKNOWN", confidence=0.0, method="rules")
    ))
    app.dependency_overrides[get_db_session] = lambda: None
    app.dependency_overrides[get_ai_client] = lambda: ai
    app.dependency_overrides[get_storage] = lambda: None
    return app


async def post(app: FastAPI, path: str, payload: dict):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, json=payload)


async def test_simulated_text_returns_bot_replies(dev_app):
    resp = await post(dev_app, "/dev/simulate", {"phone": "919999999999", "text": "hello"})
    assert resp.status_code == 200
    assert "invoice photo or PDF" in resp.json()["replies"][0]["text"]


async def test_simulated_pdf_upload_reaches_invoice_pipeline(dev_app, monkeypatch):
    async def fake_upload(from_phone, message_id, media_bytes, mime_type, *rest):
        await rest[-1].send_text(from_phone, f"got {mime_type} {media_bytes!r}")

    monkeypatch.setattr("backend.pipeline.dispatch.handle_invoice_upload", fake_upload)
    resp = await post(dev_app, "/dev/simulate", {
        "phone": "919999999999",
        "file_b64": base64.b64encode(b"%PDF").decode(),
        "mime_type": "application/pdf",
    })
    assert resp.json()["replies"] == [{"type": "text", "text": "got application/pdf b'%PDF'"}]


async def test_simulate_requires_text_or_file(dev_app):
    resp = await post(dev_app, "/dev/simulate", {"phone": "919999999999"})
    assert resp.status_code == 422


async def test_dev_endpoints_are_off_by_default():
    resp = await post(production_app, "/dev/simulate", {"phone": "1", "text": "hi"})
    assert resp.status_code == 404
