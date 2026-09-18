import pytest
from ai_service.classify import classify_by_rules


def test_image_attachment_is_upload():
    result = classify_by_rules("", has_image=True)
    assert result.intent == "UPLOAD"
    assert result.method == "rules"
    assert result.confidence >= 0.99


def test_confirm_keyword_is_command():
    result = classify_by_rules("CONFIRM", has_image=False)
    assert result.intent == "COMMAND"
    assert result.command == "CONFIRM"


def test_yes_keyword_is_command():
    result = classify_by_rules("yes", has_image=False)
    assert result.intent == "COMMAND"
    assert result.command == "YES"


def test_menu_number_1_is_query():
    result = classify_by_rules("1", has_image=False)
    assert result.intent == "QUERY"
    assert result.query_type == "monthly_spend"


def test_menu_number_2_is_query():
    result = classify_by_rules("2", has_image=False)
    assert result.intent == "QUERY"
    assert result.query_type == "top_suppliers"


def test_query_keyword_is_query():
    result = classify_by_rules("how much did I spend", has_image=False)
    assert result.intent == "QUERY"


def test_unknown_text_has_low_confidence():
    result = classify_by_rules("asdfghjkl random", has_image=False)
    assert result.confidence < 0.85
