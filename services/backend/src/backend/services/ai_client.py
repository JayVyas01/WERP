# services/backend/src/backend/services/ai_client.py
import logging

import httpx
from werp_shared.contracts import (
    ClassifyRequest,
    ClassifyResult,
    ExtractionError,
    ExtractionRequest,
    ExtractionResult,
    QueryRequest,
    QueryResult,
)

from backend.config import settings

logger = logging.getLogger(__name__)


class AIServiceClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(base_url=settings.ai_service_url)
        self._timeouts = {
            "extract": httpx.Timeout(
                connect=5.0,
                read=settings.ai_extract_timeout,
                write=None,
                pool=None,
            ),
            "classify": httpx.Timeout(
                connect=5.0,
                read=settings.ai_classify_timeout,
                write=None,
                pool=None,
            ),
            "query": httpx.Timeout(
                connect=5.0,
                read=settings.ai_query_timeout,
                write=None,
                pool=None,
            ),
        }

    async def extract(self, req: ExtractionRequest) -> ExtractionResult | ExtractionError:
        for attempt in range(2):
            try:
                resp = await self._client.post(
                    "/extract", json=req.model_dump(),
                    timeout=self._timeouts["extract"],
                )
                resp.raise_for_status()
                data = resp.json()
                if "code" in data:
                    return ExtractionError(**data)
                return ExtractionResult(**data)
            except httpx.TimeoutException:
                if attempt == 0:
                    continue
                return ExtractionError(code="AI_UNAVAILABLE", message="Extraction timed out")
            except Exception as e:
                logger.warning("AI extract failed: %r", e)
                return ExtractionError(code="AI_UNAVAILABLE", message=str(e))
        return ExtractionError(code="AI_UNAVAILABLE", message="Max retries exceeded")

    async def classify(self, req: ClassifyRequest) -> ClassifyResult:
        try:
            resp = await self._client.post(
                "/classify", json=req.model_dump(),
                timeout=self._timeouts["classify"],
            )
            resp.raise_for_status()
            return ClassifyResult(**resp.json())
        except Exception as e:
            logger.warning("AI classify failed: %r", e)
            return ClassifyResult(intent="UNKNOWN", confidence=0.0, method="rules")

    async def query(self, req: QueryRequest) -> QueryResult:
        resp = await self._client.post(
            "/query", json=req.model_dump(),
            timeout=self._timeouts["query"],
        )
        resp.raise_for_status()
        return QueryResult(**resp.json())

    async def aclose(self) -> None:
        await self._client.aclose()
