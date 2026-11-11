from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession
from werp_shared.contracts import UPLOAD_EXTENSIONS, ClassifyRequest

from backend.messaging.sender import Sender
from backend.pipeline.confirm import handle_confirm
from backend.pipeline.invoice import handle_invoice_upload
from backend.pipeline.query import handle_query
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient
from backend.webhook.models import WhatsAppMessage

MediaLoader = Callable[[str], Awaitable[bytes | None]]

UNSUPPORTED_UPLOAD = "⚠️ Please send the invoice as a PDF or a photo (JPG/PNG)."
DOWNLOAD_FAILED = "⚠️ Couldn't download that file. Please send it again."
WELCOME = (
    "Send me an invoice photo or PDF to get started, or type a number to query your data:\n"
    "1. Monthly spend  2. Top suppliers  3. GST liability  4. Inventory  5. Invoices"
)


async def handle_message(
    from_phone: str,
    message: WhatsAppMessage,
    session: AsyncSession,
    ai: AIServiceClient,
    storage: StorageClient,
    sender: Sender,
    load_media: MediaLoader,
) -> None:
    if message.media_id:
        if message.mime_type not in UPLOAD_EXTENSIONS:
            await sender.send_text(from_phone, UNSUPPORTED_UPLOAD)
            return
        media_bytes = await load_media(message.media_id)
        if media_bytes is None:
            await sender.send_text(from_phone, DOWNLOAD_FAILED)
            return
        await handle_invoice_upload(
            from_phone, message.id, media_bytes, message.mime_type,
            session, ai, storage, sender,
        )
        return

    msg_text = message.text_body or ""
    classify_result = await ai.classify(ClassifyRequest(
        message_id=message.id,
        message_text=msg_text,
        has_image=message.has_image,
    ))

    if classify_result.intent == "COMMAND" and classify_result.command:
        await handle_confirm(from_phone, classify_result.command, session, sender)
    elif classify_result.intent == "QUERY":
        await handle_query(from_phone, msg_text, session, ai, sender)
    else:
        await sender.send_text(from_phone, WELCOME)
