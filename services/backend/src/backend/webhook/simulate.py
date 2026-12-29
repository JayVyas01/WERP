import base64
import time
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.connection import get_db_session
from backend.dependencies import get_ai_client, get_storage
from backend.messaging.sender import RecordingSender
from backend.pipeline.dispatch import handle_message
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient
from backend.webhook.models import WhatsAppMessage

router = APIRouter(prefix="/dev", tags=["dev"])


class SimulateRequest(BaseModel):
    phone: str
    text: str | None = None
    file_b64: str | None = None
    mime_type: str = "image/jpeg"

    @model_validator(mode="after")
    def text_or_file(self) -> "SimulateRequest":
        if not self.text and not self.file_b64:
            raise ValueError("send either text or file_b64")
        return self


class SimulateResponse(BaseModel):
    replies: list[dict]


@router.post("/simulate")
async def simulate_message(
    req: SimulateRequest,
    session: AsyncSession = Depends(get_db_session),
    ai: AIServiceClient = Depends(get_ai_client),
    storage: StorageClient = Depends(get_storage),
) -> SimulateResponse:
    """Run one message through the WhatsApp pipeline and return the bot's replies."""
    message = WhatsAppMessage(
        id=f"sim-{uuid.uuid4().hex}",
        from_=req.phone,
        timestamp=str(int(time.time())),
        type="document" if req.file_b64 else "text",
        text={"body": req.text} if req.text else None,
        document={"id": "simulated", "mime_type": req.mime_type} if req.file_b64 else None,
    )
    file_bytes = base64.b64decode(req.file_b64) if req.file_b64 else None

    async def load_media(media_id: str) -> bytes | None:
        return file_bytes

    sender = RecordingSender()
    await handle_message(req.phone, message, session, ai, storage, sender, load_media)
    return SimulateResponse(replies=sender.replies)
