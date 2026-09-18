import logging

from fastapi import APIRouter
from werp_shared.contracts import ClassifyRequest, ClassifyResult

from ai_service.extraction import get_gemini

logger = logging.getLogger(__name__)
router = APIRouter()

COMMAND_KEYWORDS = {"confirm", "edit", "skip", "yes", "no", "cancel", "reject"}
QUERY_TRIGGERS = {"how", "what", "show", "list", "tell", "much", "many", "top", "total"}
MENU_MAP = {
    "1": "monthly_spend",
    "2": "top_suppliers",
    "3": "gst_liability",
    "4": "inventory_status",
    "5": "invoice_history",
}


def classify_by_rules(
    text: str, has_image: bool = False, has_document: bool = False
) -> ClassifyResult:
    if has_image or has_document:
        return ClassifyResult(intent="UPLOAD", confidence=0.99, method="rules")

    t = text.strip().lower()

    if t in COMMAND_KEYWORDS:
        return ClassifyResult(intent="COMMAND", command=t.upper(), confidence=0.99, method="rules")

    if t in MENU_MAP:
        return ClassifyResult(
            intent="QUERY", query_type=MENU_MAP[t], confidence=0.99, method="rules"
        )

    words = set(t.split())
    if words & QUERY_TRIGGERS:
        return ClassifyResult(
            intent="QUERY", query_type="freetext", confidence=0.75, method="rules"
        )

    return ClassifyResult(intent="UNKNOWN", confidence=0.4, method="rules")


CLASSIFY_PROMPT = """Classify this WhatsApp message for a GST invoice management app.
The user may write in English, Hindi, Gujarati, Hinglish, or Gujlish.

Intents:
- UPLOAD: user is sending an invoice or bill
- QUERY: user is asking about their business data
- COMMAND: user is confirming/editing/skipping a prompt (confirm/yes/no/edit/skip)
- UNKNOWN: none of the above

Examples:
"Invoice confirm kar do" → COMMAND, command: CONFIRM
"Mujhe last month ka kharcha batao" → QUERY, query_type: freetext
"Invoice bhej raha hoon" → UPLOAD
"હા સાચું છે" → COMMAND, command: YES
"ક્યા ભાવ છે?" → QUERY, query_type: freetext
"1" → QUERY, query_type: monthly_spend

Message: {message}
Has image: {has_image}

Reply with ONLY JSON: {{"intent": "...", "command": null, \
"query_type": null, "confidence": 0.0, "language": "en"}}"""


@router.post("/classify")
async def classify_intent(req: ClassifyRequest) -> ClassifyResult:
    rule_result = classify_by_rules(req.message_text, req.has_image, req.has_document)

    if rule_result.confidence >= 0.85:
        return rule_result

    import json
    prompt = CLASSIFY_PROMPT.format(message=req.message_text, has_image=req.has_image)
    try:
        response = await get_gemini().generate_content_async(
            prompt,
            generation_config={"max_output_tokens": 100},
        )
        data = json.loads(response.text.strip())
        return ClassifyResult(
            intent=data.get("intent", "UNKNOWN"),
            command=data.get("command"),
            query_type=data.get("query_type"),
            confidence=float(data.get("confidence", 0.7)),
            method="ai",
            language=data.get("language"),
        )
    except Exception as e:
        logger.error("Classify AI error: %s", e)
        return ClassifyResult(intent="UNKNOWN", confidence=0.3, method="ai")
