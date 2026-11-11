# services/backend/src/backend/webhook/router.py
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.db.connection import get_db_session
from backend.dependencies import get_ai_client, get_redis, get_sender, get_storage
from backend.messaging.sender import WhatsAppSender
from backend.pipeline.dispatch import handle_message
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient
from backend.webhook.models import WhatsAppWebhookPayload
from backend.webhook.verifier import verify_whatsapp_signature

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook")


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
    ai: AIServiceClient = Depends(get_ai_client),
    storage: StorageClient = Depends(get_storage),
    sender: WhatsAppSender = Depends(get_sender),
) -> dict:
    body = await request.body()
    signature = request.headers.get("x-hub-signature-256", "")

    if not verify_whatsapp_signature(body, signature, settings.whatsapp_webhook_secret):
        raise HTTPException(status_code=403, detail="Invalid signature")

    payload = WhatsAppWebhookPayload.model_validate_json(body)

    for from_phone, message in payload.extract_messages():
        already = await redis.set(f"processed:{message.id}", "1", nx=True, ex=86400)
        if already is None:
            continue
        await handle_message(
            from_phone, message, session, ai, storage, sender, _download_media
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
