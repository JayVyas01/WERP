from typing import Literal

from pydantic import BaseModel

from werp_shared.schemas.invoice import Invoice

UPLOAD_EXTENSIONS: dict[str, str] = {
    "application/pdf": "pdf",
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


class ExtractionRequest(BaseModel):
    message_id: str
    business_id: str
    ocr_text: str = ""
    file_b64: str | None = None
    mime_type: str = "image/jpeg"
    software_hint: str | None = None


class ExtractionResult(BaseModel):
    invoice: Invoice
    confidence: float
    method: Literal["ai", "template", "template+ai"]
    template_name: str | None = None
    flagged_fields: list[str] = []


class ExtractionError(BaseModel):
    code: Literal[
        "NOT_AN_INVOICE",
        "LOW_CONFIDENCE",
        "OCR_EMPTY",
        "AI_UNAVAILABLE",
        "VALIDATION_FAILED",
    ]
    message: str
    partial_data: dict | None = None


class ClassifyRequest(BaseModel):
    message_id: str
    message_text: str
    has_image: bool = False
    has_document: bool = False


class ClassifyResult(BaseModel):
    intent: Literal["UPLOAD", "QUERY", "COMMAND", "UNKNOWN"]
    command: str | None = None
    query_type: str | None = None
    confidence: float
    method: Literal["rules", "ai"]
    language: str | None = None


class QueryRequest(BaseModel):
    message_id: str
    business_id: str
    message_text: str
    language: str = "en"


class QueryResult(BaseModel):
    sql_template: str
    params: list
    query_type: str
    method: Literal["menu", "ai_sql"]
    response_prefix: str
    is_safe: bool
