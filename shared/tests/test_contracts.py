import pytest
from werp_shared.contracts import ClassifyResult, ExtractionError, QueryResult


def test_extraction_error_requires_valid_code():
    with pytest.raises(Exception):
        ExtractionError(code="INVALID_CODE", message="test")


def test_classify_result_defaults():
    r = ClassifyResult(intent="UPLOAD", confidence=0.99, method="rules")
    assert r.command is None
    assert r.query_type is None


def test_query_result_is_safe_required():
    r = QueryResult(
        sql_template="SELECT 1",
        params=[],
        query_type="test",
        method="menu",
        response_prefix="Here:",
        is_safe=True,
    )
    assert r.is_safe is True


def test_extraction_request_carries_file_and_mime_type():
    from werp_shared.contracts import ExtractionRequest

    r = ExtractionRequest(
        message_id="m1", business_id="b1", file_b64="JVBERi0=", mime_type="application/pdf"
    )
    assert r.ocr_text == ""
    assert r.mime_type == "application/pdf"


def test_upload_extensions_cover_pdf_and_images():
    from werp_shared.contracts import UPLOAD_EXTENSIONS

    assert UPLOAD_EXTENSIONS["application/pdf"] == "pdf"
    assert UPLOAD_EXTENSIONS["image/jpeg"] == "jpg"
    assert UPLOAD_EXTENSIONS["image/png"] == "png"
