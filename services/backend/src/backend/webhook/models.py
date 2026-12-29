# services/backend/src/backend/webhook/models.py
from pydantic import BaseModel


class WhatsAppMessage(BaseModel):
    id: str
    from_: str
    timestamp: str
    type: str
    text: dict | None = None
    image: dict | None = None
    document: dict | None = None
    interactive: dict | None = None

    @property
    def text_body(self) -> str | None:
        if self.text:
            return self.text.get("body")
        if self.interactive:
            reply = self.interactive.get("button_reply") or self.interactive.get("list_reply")
            if reply:
                return reply.get("title")
        return None

    @property
    def has_image(self) -> bool:
        return self.type == "image"

    @property
    def media_id(self) -> str | None:
        media = self.image or self.document
        return media.get("id") if media else None

    @property
    def mime_type(self) -> str | None:
        media = self.image or self.document
        if not media or not media.get("mime_type"):
            return None
        return media["mime_type"].split(";")[0].strip().lower()


class WhatsAppWebhookPayload(BaseModel):
    object: str
    entry: list[dict]

    def extract_messages(self) -> list[tuple[str, WhatsAppMessage]]:
        results = []
        for entry in self.entry:
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for msg_data in value.get("messages", []):
                    msg = WhatsAppMessage(
                        id=msg_data["id"],
                        from_=msg_data["from"],
                        timestamp=msg_data["timestamp"],
                        type=msg_data["type"],
                        text=msg_data.get("text"),
                        image=msg_data.get("image"),
                        document=msg_data.get("document"),
                        interactive=msg_data.get("interactive"),
                    )
                    results.append((msg_data["from"], msg))
        return results
