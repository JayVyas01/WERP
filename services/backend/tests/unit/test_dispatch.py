import base64
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from backend.messaging.sender import RecordingSender
from backend.pipeline import dispatch, invoice
from backend.webhook.models import WhatsAppMessage
from werp_shared.contracts import ClassifyResult, ExtractionError


def document_message(mime_type: str) -> WhatsAppMessage:
    return WhatsAppMessage(
        id="wamid.1", from_="919999999999", timestamp="1", type="document",
        document={"id": "media-1", "mime_type": mime_type, "filename": "bill.pdf"},
    )


def test_message_exposes_media_id_and_mime_type_for_documents_and_images():
    doc = document_message("application/pdf")
    image = WhatsAppMessage(
        id="wamid.2", from_="1", timestamp="1", type="image",
        image={"id": "media-2", "mime_type": "image/jpeg"},
    )
    assert (doc.media_id, doc.mime_type) == ("media-1", "application/pdf")
    assert (image.media_id, image.mime_type) == ("media-2", "image/jpeg")


async def test_pdf_document_is_routed_to_invoice_upload(monkeypatch):
    upload = AsyncMock()
    monkeypatch.setattr(dispatch, "handle_invoice_upload", upload)
    load_media = AsyncMock(return_value=b"%PDF")

    await dispatch.handle_message(
        "919999999999", document_message("application/pdf"),
        session=None, ai=None, storage=None, sender=RecordingSender(), load_media=load_media,
    )

    load_media.assert_awaited_once_with("media-1")
    assert upload.await_args.args[:4] == ("919999999999", "wamid.1", b"%PDF", "application/pdf")


async def test_unsupported_document_type_gets_a_reply_and_is_not_downloaded():
    sender = RecordingSender()
    load_media = AsyncMock()

    await dispatch.handle_message(
        "919999999999", document_message("application/zip"),
        session=None, ai=None, storage=None, sender=sender, load_media=load_media,
    )

    load_media.assert_not_awaited()
    assert "PDF or a photo" in sender.replies[0]["text"]


async def test_failed_download_gets_a_reply():
    sender = RecordingSender()

    await dispatch.handle_message(
        "919999999999", document_message("application/pdf"),
        session=None, ai=None, storage=None, sender=sender,
        load_media=AsyncMock(return_value=None),
    )

    assert "send it again" in sender.replies[0]["text"]


async def test_unknown_text_gets_welcome_menu():
    sender = RecordingSender()
    ai = SimpleNamespace(classify=AsyncMock(
        return_value=ClassifyResult(intent="UNKNOWN", confidence=0.0, method="rules")
    ))
    message = WhatsAppMessage(
        id="wamid.3", from_="1", timestamp="1", type="text", text={"body": "hello"}
    )

    await dispatch.handle_message(
        "919999999999", message, session=None, ai=ai, storage=None, sender=sender,
        load_media=AsyncMock(),
    )

    assert "invoice photo or PDF" in sender.replies[0]["text"]


async def test_invoice_upload_stores_file_with_its_type_and_sends_it_to_ai(monkeypatch):
    business = SimpleNamespace(id=uuid.uuid4())
    repo = MagicMock(get_or_create_by_phone=AsyncMock(return_value=business))
    monkeypatch.setattr(invoice, "BusinessRepository", lambda session: repo)
    storage = MagicMock()
    ai = SimpleNamespace(extract=AsyncMock(
        return_value=ExtractionError(code="NOT_AN_INVOICE", message="no")
    ))
    sender = RecordingSender()

    await invoice.handle_invoice_upload(
        "919999999999", "wamid.4", b"%PDF-bytes", "application/pdf",
        session=None, ai=ai, storage=storage, sender=sender,
    )

    storage.upload.assert_called_once_with(
        f"invoices/{business.id}/wamid.4.pdf", b"%PDF-bytes", content_type="application/pdf"
    )
    request = ai.extract.await_args.args[0]
    assert request.mime_type == "application/pdf"
    assert base64.b64decode(request.file_b64) == b"%PDF-bytes"
    assert "GST invoice" in sender.replies[-1]["text"]


def test_confirmation_message_shows_seller_name_gstin_and_items():
    from werp_shared.schemas.invoice import EXAMPLE_INVOICE

    message = invoice._format_confirmation(EXAMPLE_INVOICE)

    assert EXAMPLE_INVOICE.seller.name in message
    assert EXAMPLE_INVOICE.seller.gstin in message
    assert EXAMPLE_INVOICE.invoice_number in message
    assert EXAMPLE_INVOICE.line_items[0].description[:25] in message


def test_query_rows_are_formatted_for_people_not_python():
    from datetime import date
    from decimal import Decimal

    from backend.pipeline.query import format_row

    row = {"item_name": "FERROUS SULPHATE", "current_qty": Decimal("800.000"),
           "unit": "kgs", "reorder_level": None}
    assert format_row(row) == "item name: FERROUS SULPHATE · current qty: 800 · unit: kgs"
    assert format_row({"total": Decimal("41713.50"), "invoice_date": date(2026, 11, 8)}) == (
        "total: 41713.50 · invoice date: 2026-11-08"
    )


async def test_query_with_only_empty_values_says_no_data(monkeypatch):
    from backend.pipeline import query
    from werp_shared.contracts import QueryResult

    business = SimpleNamespace(id=uuid.uuid4())
    repo = MagicMock(get_or_create_by_phone=AsyncMock(return_value=business))
    monkeypatch.setattr(query, "BusinessRepository", lambda session: repo)
    ai = SimpleNamespace(query=AsyncMock(return_value=QueryResult(
        sql_template="SELECT SUM(total_amount) AS total FROM invoices", params=[],
        query_type="monthly_spend", method="menu", response_prefix="Spend:", is_safe=True,
    )))
    rows = MagicMock(fetchmany=MagicMock(return_value=[SimpleNamespace(_mapping={"total": None})]))
    session = SimpleNamespace(execute=AsyncMock(return_value=rows))
    sender = RecordingSender()

    await query.handle_query("919999999999", "1", session, ai, sender)

    assert sender.replies[0]["text"] == "Spend:\n\nNo data found."
