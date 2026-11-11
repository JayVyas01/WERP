from functools import cache

from redis.asyncio import Redis

from backend.config import settings
from backend.messaging.sender import WhatsAppSender
from backend.services.ai_client import AIServiceClient
from backend.services.storage import StorageClient

_redis: Redis | None = None


async def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


@cache
def get_ai_client() -> AIServiceClient:
    return AIServiceClient()


@cache
def get_storage() -> StorageClient:
    return StorageClient()


@cache
def get_sender() -> WhatsAppSender:
    return WhatsAppSender()
