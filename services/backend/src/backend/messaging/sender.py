# services/backend/src/backend/messaging/sender.py
import logging
from typing import Protocol

import httpx

from backend.config import settings

logger = logging.getLogger(__name__)
WHATSAPP_API_URL = "https://graph.facebook.com/v19.0"


class Sender(Protocol):
    async def send_text(self, to: str, text: str) -> None: ...

    async def send_buttons(self, to: str, body: str, buttons: list[str]) -> None: ...


class RecordingSender:
    def __init__(self) -> None:
        self.replies: list[dict] = []

    async def send_text(self, to: str, text: str) -> None:
        self.replies.append({"type": "text", "text": text})

    async def send_buttons(self, to: str, body: str, buttons: list[str]) -> None:
        self.replies.append({"type": "buttons", "text": body, "buttons": buttons})


class WhatsAppSender:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
            timeout=10.0,
        )

    async def send_text(self, to: str, text: str) -> None:
        await self._client.post(
            f"{WHATSAPP_API_URL}/{settings.whatsapp_phone_number_id}/messages",
            json={"messaging_product": "whatsapp", "to": to,
                  "type": "text", "text": {"body": text}},
        )

    async def send_buttons(self, to: str, body: str, buttons: list[str]) -> None:
        rows = [{"type": "reply", "reply": {"id": b.lower(), "title": b}} for b in buttons[:3]]
        await self._client.post(
            f"{WHATSAPP_API_URL}/{settings.whatsapp_phone_number_id}/messages",
            json={
                "messaging_product": "whatsapp", "to": to,
                "type": "interactive",
                "interactive": {
                    "type": "button", "body": {"text": body},
                    "action": {"buttons": rows},
                },
            },
        )

    async def send_list_menu(self, to: str, header: str, items: list[dict]) -> None:
        rows = [{"id": str(i["id"]), "title": i["title"]} for i in items]
        await self._client.post(
            f"{WHATSAPP_API_URL}/{settings.whatsapp_phone_number_id}/messages",
            json={
                "messaging_product": "whatsapp", "to": to,
                "type": "interactive",
                "interactive": {
                    "type": "list", "header": {"type": "text", "text": header},
                    "body": {"text": "Choose an option:"},
                    "action": {"button": "View options", "sections": [{"rows": rows}]},
                },
            },
        )
