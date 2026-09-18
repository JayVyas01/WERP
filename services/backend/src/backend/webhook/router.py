# services/backend/src/backend/webhook/router.py
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession
from werp_shared.contracts import ClassifyRequest

from backend.config import settings
from backend.db.connection import get_db_session
from backend.dependencies import get_redis
from backend.messaging.sender import WhatsAppSender
from backend.pipeline.confirm import handle_confirm
from backend.pipeline.invoice import handle_invoice_upload
from backend.pipeline.query import handle_query
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient
from backend.webhook.models import WhatsAppWebhookPayload
from backend.webhook.verifier import verify_whatsapp_signature

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook")

_ai = AIServiceClient()
_storage = StorageClient()
_sender = WhatsAppSender()


@router.get("/whatsapp")
async def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> int:
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/whatsapp")
async def receive_message(
    request: Request,
    redis: Redis = Depends(get_redis),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    body = await request.body()
    signature = request.headers.get("x-hub-signature-256", "")

    if not verify_whatsapp_signature(body, signature, settings.whatsapp_webhook_secret):
        raise HTTPException(status_code=403, detail="Invalid signature")

    payload = WhatsAppWebhookPayload.model_validate_json(body)

    for from_phone, message in payload.extract_messages():
        msg_key = f"processed:{message.id}"
        already = await redis.set(msg_key, "1", nx=True, ex=86400)
        if already is None:
            continue  # already processed

        if message.has_image and message.media_id:
            media_bytes = await _download_media(message.media_id)
            if media_bytes:
                await handle_invoice_upload(
                    from_phone, message.id, media_bytes, session, _ai, _storage, _sender
                )
            continue

        msg_text = message.text_body or ""
        classify_result = await _ai.classify(ClassifyRequest(
            message_id=message.id,
            message_text=msg_text,
            has_image=message.has_image,
        ))

        if classify_result.intent == "COMMAND" and classify_result.command:
            await handle_confirm(from_phone, classify_result.command, session, _sender)
        elif classify_result.intent == "QUERY":
            await handle_query(from_phone, msg_text, session, _ai, _sender)
        else:
            await _sender.send_text(
                from_phone,
                "Send me an invoice photo to get started, or type a number to query your data:\n"
                "1. Monthly spend  2. Top suppliers  3. GST liability  4. Inventory  5. Invoices"
            )

    return {"status": "ok"}


async def _download_media(media_id: str) -> bytes | None:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"https://graph.facebook.com/v19.0/{media_id}",
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
        )
        if resp.status_code != 200:
            return None
        url = resp.json().get("url")
        if not url:
            return None
        media_resp = await client.get(
            url, headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"}
        )
        return media_resp.content if media_resp.status_code == 200 else None
