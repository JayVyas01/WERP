# services/backend/src/backend/pipeline/confirm.py
import hashlib
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.repositories.business import BusinessRepository
from backend.db.repositories.inventory import InventoryRepository
from backend.db.repositories.invoice import InvoiceRepository
from backend.db.repositories.party import PartyRepository
from backend.messaging.sender import Sender

logger = logging.getLogger(__name__)

QUERY_MENU = (
    "📊 What would you like to see?\n"
    "1. Monthly spend\n2. Top suppliers\n3. GST liability\n"
    "4. Inventory status\n5. Invoice history"
)


async def handle_confirm(
    from_phone: str,
    command: str,
    session: AsyncSession,
    sender: Sender,
) -> None:
    phone_hash = hashlib.sha256(from_phone.encode()).hexdigest()
    biz_repo = BusinessRepository(session)
    business = await biz_repo.get_or_create_by_phone(phone_hash)

    inv_repo = InvoiceRepository(session)
    pending = await inv_repo.get_pending(business.id)

    if pending is None:
        await sender.send_text(
            from_phone,
            "No pending invoice to confirm. Send an invoice photo or PDF to get started.",
        )
        return

    if command == "SKIP":
        pending.status = "rejected"
        await session.commit()
        await sender.send_text(
            from_phone, "Invoice discarded. Send a new invoice photo or PDF anytime."
        )
        return

    if command in ("CONFIRM", "YES"):
        confirmed = await inv_repo.confirm(pending.id)

        inv_repo2 = InventoryRepository(session)
        await inv_repo2.upsert_from_line_items(business.id, confirmed.line_items)

        party_repo = PartyRepository(session)
        await party_repo.upsert(
            business.id,
            confirmed.seller_gstin,
            confirmed.seller_gstin,
            confirmed.total_amount,
        )

        items_updated = len(confirmed.line_items)
        await sender.send_text(
            from_phone,
            f"✅ Invoice #{confirmed.invoice_number} saved.\n"
            f"Inventory updated: {items_updated} item(s).\n\n"
            + QUERY_MENU
        )
        return

    if command == "EDIT":
        edit_msg = (
            "What would you like to correct? Reply with the field name "
            "and correct value (e.g. 'total 84668.00')."
        )
        await sender.send_text(from_phone, edit_msg)
