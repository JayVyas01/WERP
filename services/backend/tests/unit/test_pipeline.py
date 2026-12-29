# services/backend/tests/unit/test_pipeline.py
import hashlib
import hmac

import pytest
from backend.config import settings
from backend.main import app
from httpx import ASGITransport, AsyncClient


def _sign(payload: bytes) -> str:
    digest = hmac.new(
        settings.whatsapp_webhook_secret.encode(), payload, hashlib.sha256
    ).hexdigest()
    return f"sha256={digest}"


@pytest.mark.asyncio
async def test_webhook_rejects_invalid_signature():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/webhook/whatsapp",
            content=b'{"object":"whatsapp_business_account","entry":[]}',
            headers={"x-hub-signature-256": "sha256=invalidsig"},
        )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_webhook_verification_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/webhook/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": settings.whatsapp_verify_token,
                "hub.challenge": "12345",
            },
        )
    assert resp.status_code == 200
    assert resp.text == "12345"
