from ai_service.ocr import detect_software_hint


def test_detects_tally_hint():
    assert detect_software_hint("GSTIN: 24ABC\nPowered by TallyPrime") == "tally"


def test_detects_vyapar_hint():
    assert detect_software_hint("Invoice from vyapar.in") == "vyapar"


def test_returns_none_for_unknown():
    assert detect_software_hint("Some random text without markers") is None


def test_returns_none_for_empty():
    assert detect_software_hint("") is None


def test_extraction_schema_asks_for_invoice_fields_and_confidence_only():
    from ai_service.extraction import RESPONSE_SCHEMA

    props = RESPONSE_SCHEMA["properties"]
    assert {"seller", "buyer", "line_items", "total_amount", "confidence"} <= set(props)
    assert not {"id", "status", "created_at", "raw_image_key"} & set(props)
    assert "confidence" in RESPONSE_SCHEMA["required"]
