import hashlib
from datetime import date
from decimal import Decimal

from backend.db.repositories.business import BusinessRepository
from backend.db.repositories.invoice import InvoiceRepository
from backend.messaging.sender import RecordingSender
from backend.pipeline.confirm import handle_confirm
from sqlalchemy import text
from werp_shared.schemas.invoice import LineItem

PHONE = "919900000099"
FERROUS = "FERROUS SULPHATE"


def item(description: str, quantity: str, rate: str) -> LineItem:
    return LineItem(
        sl_no=1, description=description, hsn_sac_code="28332910", unit="kgs",
        quantity=Decimal(quantity), rate=Decimal(rate),
        amount=Decimal(quantity) * Decimal(rate),
    )


async def save_pending_invoice(session, business_id, number: str, items: list[LineItem]):
    subtotal = sum(li.amount for li in items)
    tax = (subtotal * Decimal("0.09")).quantize(Decimal("0.01"))
    await InvoiceRepository(session).create({
        "business_id": business_id,
        "invoice_number": number,
        "invoice_date": date(2026, 11, 2),
        "seller_gstin": "24AGCPD5109M1ZN",
        "buyer_gstin": "24AALFJ3424A1ZW",
        "subtotal": subtotal,
        "cgst_total": tax,
        "sgst_total": tax,
        "total_amount": subtotal + 2 * tax,
        "raw_image_key": f"invoices/test/{number}.pdf",
        "supply_type": "intra_state",
        "line_items": items,
    })


async def test_confirming_two_invoices_accumulates_inventory_and_supplier(db_session):
    phone_hash = hashlib.sha256(PHONE.encode()).hexdigest()
    business = await BusinessRepository(db_session).get_or_create_by_phone(phone_hash)
    sender = RecordingSender()

    await save_pending_invoice(db_session, business.id, "CF-1", [item(FERROUS, "500", "13.50")])
    await handle_confirm(PHONE, "CONFIRM", db_session, sender)
    await save_pending_invoice(db_session, business.id, "CF-2", [item(FERROUS, "300", "14.00")])
    await handle_confirm(PHONE, "CONFIRM", db_session, sender)

    qty = await db_session.scalar(text(
        "SELECT current_qty FROM inventory WHERE business_id = :b AND item_name = :item"
    ), {"b": business.id, "item": FERROUS})
    supplier = (await db_session.execute(text(
        "SELECT invoice_count, total_value FROM parties WHERE business_id = :b"
    ), {"b": business.id})).one()
    statuses = await db_session.scalars(text(
        "SELECT status::text FROM invoices WHERE business_id = :b ORDER BY invoice_number"
    ), {"b": business.id})

    assert qty == Decimal("800")
    assert supplier.invoice_count == 2
    assert list(statuses) == ["confirmed", "confirmed"]
    assert "Inventory updated: 1 item(s)" in sender.replies[-1]["text"]


async def test_skip_rejects_the_pending_invoice(db_session):
    phone = "919900000098"
    phone_hash = hashlib.sha256(phone.encode()).hexdigest()
    business = await BusinessRepository(db_session).get_or_create_by_phone(phone_hash)
    zinc = [item("ZINC SULPHATE", "10", "42.00")]
    await save_pending_invoice(db_session, business.id, "SK-1", zinc)

    await handle_confirm(phone, "SKIP", db_session, RecordingSender())

    status = await db_session.scalar(text(
        "SELECT status::text FROM invoices WHERE business_id = :b"
    ), {"b": business.id})
    assert status == "rejected"
