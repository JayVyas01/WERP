# services/backend/src/backend/pipeline/invoice.py
import base64
import hashlib
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from werp_shared.contracts import UPLOAD_EXTENSIONS, ExtractionError, ExtractionRequest
from werp_shared.schemas.invoice import Invoice

from backend.db.repositories.business import BusinessRepository
from backend.db.repositories.invoice import InvoiceRepository
from backend.messaging.sender import Sender
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient

logger = logging.getLogger(__name__)

QUERY_MENU = (
    "📊 What would you like to see?\n"
    "1. Monthly spend\n2. Top suppliers\n3. GST liability\n"
    "4. Inventory status\n5. Invoice history\n\n"
    "Reply with a number or ask freely."
)


def _format_confirmation(invoice: Invoice) -> str:
    items = invoice.line_items[:5]
    lines = "\n".join(
        f"  • {li.description[:25]} — {li.quantity} {li.unit} @ ₹{li.rate}"
        for li in items
    )
    return (
        f"✅ *Invoice extracted*\n\n"
        f"*From:* {invoice.seller.name} ({invoice.seller.gstin})\n"
        f"*Invoice:* #{invoice.invoice_number}\n"
        f"*Total:* ₹{invoice.total_amount}\n\n"
        f"{lines}\n\n"
        f"Confirm to save and update inventory."
    )


async def handle_invoice_upload(
    from_phone: str,
    message_id: str,
    media_bytes: bytes,
    mime_type: str,
    session: AsyncSession,
    ai: AIServiceClient,
    storage: StorageClient,
    sender: Sender,
) -> None:
    await sender.send_text(from_phone, "✓ Invoice received. Processing...")

    phone_hash = hashlib.sha256(from_phone.encode()).hexdigest()
    biz_repo = BusinessRepository(session)
    business = await biz_repo.get_or_create_by_phone(phone_hash)

    file_key = f"invoices/{business.id}/{message_id}.{UPLOAD_EXTENSIONS[mime_type]}"
    storage.upload(file_key, media_bytes, content_type=mime_type)

    req = ExtractionRequest(
        message_id=message_id,
        business_id=str(business.id),
        file_b64=base64.b64encode(media_bytes).decode(),
        mime_type=mime_type,
    )
    result = await ai.extract(req)

    if isinstance(result, ExtractionError):
        messages = {
            "NOT_AN_INVOICE": (
                "❌ This doesn't look like a GST invoice. "
                "Please send a clear invoice photo or PDF."
            ),
            "LOW_CONFIDENCE": (
                "⚠️ Couldn't read this invoice clearly. "
                "Try a brighter, flatter photo."
            ),
            "OCR_EMPTY": "⚠️ Image appears blank or too dark. Please resend.",
            "AI_UNAVAILABLE": (
                "⚠️ Processing slow right now. "
                "Please try again in a moment."
            ),
            "VALIDATION_FAILED": (
                "⚠️ Some fields look unusual. Please check and resend."
            ),
        }
        error_msg = "❌ Could not process invoice."
        await sender.send_text(from_phone, messages.get(result.code, error_msg))
        return

    inv_repo = InvoiceRepository(session)
    inv = result.invoice

    duplicate = await inv_repo.find_duplicate(
        business.id, inv.invoice_number, inv.seller.gstin
    )
    if duplicate:
        dup_msg = (
            f"⚠️ This looks like a duplicate of #{inv.invoice_number} "
            "already saved.\nSkip or keep both?"
        )
        await sender.send_buttons(
            from_phone,
            dup_msg,
            ["SKIP", "KEEP BOTH"],
        )
        return

    await inv_repo.create({
        "business_id": business.id,
        "invoice_number": inv.invoice_number,
        "invoice_date": inv.invoice_date,
        "seller_gstin": inv.seller.gstin,
        "buyer_gstin": inv.buyer.gstin,
        "subtotal": inv.subtotal,
        "cgst_total": inv.cgst_total,
        "sgst_total": inv.sgst_total,
        "igst_total": inv.igst_total,
        "cess_total": inv.cess_total,
        "round_off": inv.round_off,
        "total_amount": inv.total_amount,
        "raw_image_key": file_key,
        "extraction_confidence": result.confidence,
        "supply_type": inv.supply_type.value,
        "reverse_charge": inv.reverse_charge,
        "line_items": inv.line_items,
    })

    await sender.send_buttons(
        from_phone,
        _format_confirmation(inv),
        ["CONFIRM", "EDIT", "SKIP"],
    )
