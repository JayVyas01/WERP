import base64
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

MOCK_AI_RESPONSE = {
    "invoice_type": "TAX_SALES",
    "invoice_number": "SI0039",
    "invoice_date": "2026-04-14",
    "seller": {
        "name": "SHIV INDUSTRIES",
        "gstin": "24AGCPD5109M1ZN",
        "pan": "AGCPD5109M",
        "address": {"line1": "Survey No 309", "city": "Ahmedabad",
                    "state_name": "Gujarat", "state_code": 24},
    },
    "buyer": {
        "name": "J S ENTERPRISE",
        "gstin": "24AALFJ3424A1ZW",
        "address": {"line1": "B-20 Maruti", "city": "Ahmedabad",
                    "state_name": "Gujarat", "state_code": 24},
    },
    "line_items": [{
        "sl_no": 1, "description": "FERROUS SULPHATE", "hsn_sac_code": "28332910",
        "quantity": "5315.000", "unit": "kgs", "rate": "13.50", "amount": "71752.50",
        "cgst_rate": "9.00", "cgst_amount": "6457.73",
        "sgst_rate": "9.00", "sgst_amount": "6457.73",
    }],
    "subtotal": "71752.50", "cgst_total": "6457.73", "sgst_total": "6457.73",
    "igst_total": "0.00", "cess_total": "0.00", "round_off": "0.04",
    "total_amount": "84668.00", "supply_type": "intra_state",
    "reverse_charge": False, "confidence": 0.95,
}


@pytest.mark.asyncio
async def test_extract_returns_result_on_success():
    mock_message = MagicMock()
    mock_message.text = json.dumps(MOCK_AI_RESPONSE)

    with patch("ai_service.extraction.get_gemini") as mock_get:
        mock_model = MagicMock()
        mock_model.generate_content_async = AsyncMock(return_value=mock_message)
        mock_get.return_value = mock_model

        from ai_service.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/extract", json={
                "message_id": "msg-001",
                "business_id": "bus-001",
                "ocr_text": "GSTIN: 24AGCPD5109M1ZN\nInvoice No: SI0039",
            })

    assert resp.status_code == 200
    data = resp.json()
    assert data["confidence"] == 0.95
    assert data["method"] == "ai"
    assert data["invoice"]["invoice_number"] == "SI0039"


@pytest.mark.asyncio
async def test_extract_returns_error_on_empty_ocr():
    from ai_service.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/extract", json={
            "message_id": "msg-002",
            "business_id": "bus-001",
            "ocr_text": "   ",
        })
    assert resp.status_code == 200
    assert resp.json()["code"] == "OCR_EMPTY"


@pytest.mark.asyncio
async def test_extract_reads_uploaded_pdf_when_no_ocr_text():
    mock_message = MagicMock()
    mock_message.text = json.dumps(MOCK_AI_RESPONSE)
    pdf_bytes = b"%PDF-1.4 fake"

    with (
        patch("ai_service.extraction.get_gemini") as mock_get,
        patch("ai_service.extraction.extract_text", return_value="GSTIN 24AGCPD5109M1ZN") as ocr,
    ):
        mock_model = MagicMock()
        mock_model.generate_content_async = AsyncMock(return_value=mock_message)
        mock_get.return_value = mock_model

        from ai_service.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/extract", json={
                "message_id": "msg-003",
                "business_id": "bus-001",
                "file_b64": base64.b64encode(pdf_bytes).decode(),
                "mime_type": "application/pdf",
            })

    assert resp.json()["invoice"]["invoice_number"] == "SI0039"
    ocr.assert_called_once_with(pdf_bytes, "application/pdf")
    parts = mock_model.generate_content_async.call_args.args[0]
    assert {"mime_type": "application/pdf", "data": pdf_bytes} in parts
    assert "GSTIN 24AGCPD5109M1ZN" in parts[-1]


@pytest.mark.asyncio
async def test_extract_returns_ocr_empty_when_file_has_no_text():
    with patch("ai_service.extraction.extract_text", return_value="  "):
        from ai_service.main import app
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/extract", json={
                "message_id": "msg-004",
                "business_id": "bus-001",
                "file_b64": base64.b64encode(b"blank").decode(),
                "mime_type": "image/png",
            })
    assert resp.json()["code"] == "OCR_EMPTY"
