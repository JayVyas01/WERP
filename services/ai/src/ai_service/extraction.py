import asyncio
import base64
import json
import logging

import google.generativeai as genai
from fastapi import APIRouter
from werp_shared.contracts import ExtractionError, ExtractionRequest, ExtractionResult
from werp_shared.schemas.invoice import Invoice
from werp_shared.validators.invoice_math import verify_total_math

from ai_service.config import settings
from ai_service.ocr import detect_software_hint, extract_text

logger = logging.getLogger(__name__)
router = APIRouter()
_model: genai.GenerativeModel | None = None


def get_gemini() -> genai.GenerativeModel:
    global _model
    if _model is None:
        genai.configure(api_key=settings.gemini_api_key)
        _model = genai.GenerativeModel(settings.gemini_model)
    return _model


SYSTEM_PROMPT = """You are a GST invoice data extraction engine for Indian businesses.
You receive an invoice (photo or PDF) and its OCR text.
Extract every field into the exact JSON schema provided.
RULES:
- Amounts as strings with exactly 2 decimal places: "71752.50"
- GSTIN: 2-digit state + 10-char PAN + entity + Z + check (15 chars total)
- HSN/SAC codes: 4-8 digit numbers only
- Dates in ISO format: "YYYY-MM-DD"
- Null for missing fields
- supply_type: same seller/buyer state codes → "intra_state"; different → "inter_state"
- Include "confidence" float 0-1 as your overall confidence
RESPOND WITH ONLY valid JSON. No markdown, no explanation."""


@router.post("/extract")
async def extract_invoice(req: ExtractionRequest) -> ExtractionResult | ExtractionError:
    file_bytes = base64.b64decode(req.file_b64) if req.file_b64 else None
    ocr_text = req.ocr_text
    if not ocr_text.strip() and file_bytes:
        ocr_text = await asyncio.to_thread(extract_text, file_bytes, req.mime_type)
    if not ocr_text.strip():
        return ExtractionError(code="OCR_EMPTY", message="OCR text is empty")

    software_hint = req.software_hint or detect_software_hint(ocr_text)

    parts: list = [SYSTEM_PROMPT]
    if file_bytes:
        parts.append({"mime_type": req.mime_type, "data": file_bytes})
    parts.append(
        f"Extract all fields from this GST invoice.\n\nOCR text:\n---\n{ocr_text}\n---"
    )

    try:
        response = await get_gemini().generate_content_async(
            parts,
            generation_config={"max_output_tokens": settings.gemini_max_tokens},
        )
    except Exception as e:
        logger.error("Gemini API error: %s", e)
        return ExtractionError(code="AI_UNAVAILABLE", message=str(e))

    raw_text = response.text.strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.split("```")[1].lstrip("json").strip()

    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError:
        return ExtractionError(code="VALIDATION_FAILED", message="AI returned non-JSON")

    confidence = float(raw.pop("confidence", 0.5))

    if confidence < 0.4:
        return ExtractionError(
            code="LOW_CONFIDENCE",
            message=f"Confidence too low: {confidence:.2f}",
            partial_data=raw,
        )

    try:
        invoice = Invoice(**raw)
    except Exception as e:
        return ExtractionError(
            code="VALIDATION_FAILED",
            message=str(e),
            partial_data=raw,
        )

    flagged: list[str] = []
    if not verify_total_math(
        float(invoice.subtotal), float(invoice.cgst_total), float(invoice.sgst_total),
        float(invoice.igst_total), float(invoice.cess_total),
        float(invoice.round_off), float(invoice.total_amount),
    ):
        flagged.append("total_amount")

    return ExtractionResult(
        invoice=invoice,
        confidence=confidence,
        method="ai",
        template_name=software_hint,
        flagged_fields=flagged,
    )
