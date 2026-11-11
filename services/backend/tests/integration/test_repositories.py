from datetime import date
from decimal import Decimal

import pytest
from backend.db.repositories.business import BusinessRepository
from backend.db.repositories.invoice import InvoiceRepository
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.mark.asyncio
async def test_get_or_create_business(db_session: AsyncSession):
    repo = BusinessRepository(db_session)
    phone_hash = "abc123hash"
    biz = await repo.get_or_create_by_phone(phone_hash)
    assert biz.id is not None
    assert biz.phone_hash == phone_hash

    biz2 = await repo.get_or_create_by_phone(phone_hash)
    assert biz2.id == biz.id


@pytest.mark.asyncio
async def test_create_and_confirm_invoice(db_session: AsyncSession):
    biz_repo = BusinessRepository(db_session)
    biz = await biz_repo.get_or_create_by_phone("phone-for-invoice-test")

    inv_repo = InvoiceRepository(db_session)
    invoice = await inv_repo.create({
        "business_id": biz.id,
        "invoice_number": "SI0039",
        "invoice_date": date(2026, 4, 14),
        "seller_gstin": "24AGCPD5109M1ZN",
        "buyer_gstin": "24AALFJ3424A1ZW",
        "subtotal": Decimal("71752.50"),
        "cgst_total": Decimal("6457.73"),
        "sgst_total": Decimal("6457.73"),
        "round_off": Decimal("0.04"),
        "total_amount": Decimal("84668.00"),
        "raw_image_key": "invoices/test.jpg",
        "supply_type": "intra_state",
    })
    assert invoice.status == "pending"

    confirmed = await inv_repo.confirm(invoice.id)
    assert confirmed.status == "confirmed"
    assert confirmed.confirmed_at is not None


@pytest.mark.asyncio
async def test_find_duplicate(db_session: AsyncSession):
    biz_repo = BusinessRepository(db_session)
    biz = await biz_repo.get_or_create_by_phone("phone-for-dup-test")

    inv_repo = InvoiceRepository(db_session)
    await inv_repo.create({
        "business_id": biz.id,
        "invoice_number": "DUP001",
        "invoice_date": date(2026, 4, 14),
        "seller_gstin": "24AGCPD5109M1ZN",
        "buyer_gstin": "24AALFJ3424A1ZW",
        "subtotal": Decimal("1000.00"),
        "cgst_total": Decimal("90.00"),
        "sgst_total": Decimal("90.00"),
        "total_amount": Decimal("1180.00"),
        "raw_image_key": "invoices/dup.jpg",
        "supply_type": "intra_state",
    })

    dup = await inv_repo.find_duplicate(biz.id, "DUP001", "24AGCPD5109M1ZN")
    assert dup is not None

    no_dup = await inv_repo.find_duplicate(biz.id, "NOTEXIST", "24AGCPD5109M1ZN")
    assert no_dup is None
