# services/backend/tests/unit/test_ai_client.py
import httpx
import pytest
import respx
from backend.services.ai_client import AIServiceClient
from werp_shared.contracts import ExtractionRequest


@pytest.mark.asyncio
@respx.mock
async def test_extract_returns_error_on_timeout():
    respx.post("http://localhost:8001/extract").mock(side_effect=httpx.TimeoutException("timeout"))
    client = AIServiceClient()
    result = await client.extract(ExtractionRequest(
        message_id="m1", business_id="b1", ocr_text="test"
    ))
    assert result.code == "AI_UNAVAILABLE"
    await client.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_extract_returns_error_response_as_extraction_error():
    respx.post("http://localhost:8001/extract").mock(
        return_value=httpx.Response(200, json={"code": "NOT_AN_INVOICE", "message": "not invoice"})
    )
    client = AIServiceClient()
    result = await client.extract(ExtractionRequest(
        message_id="m2", business_id="b1", ocr_text="test"
    ))
    assert result.code == "NOT_AN_INVOICE"
    await client.aclose()
