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
