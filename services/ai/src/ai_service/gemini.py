import asyncio
import logging

from google import genai
from google.genai import errors, types

from ai_service.config import settings

REQUEST_TIMEOUT_MS = 45_000
RETRY = types.HttpRetryOptions(
    attempts=3, initial_delay=1, max_delay=8, http_status_codes=[408, 500, 502]
)
# Overloaded (503), too slow (504) or out of quota (429): another model may still work.
FAILOVER_CODES = {429, 503, 504}
QUOTA_RETRIES = 2
MAX_QUOTA_WAIT_S = 20.0

logger = logging.getLogger(__name__)

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(
                api_version="v1beta", timeout=REQUEST_TIMEOUT_MS, retry_options=RETRY
            ),
        )
    return _client


def _quota_wait_seconds(error: errors.APIError) -> float | None:
    """Seconds Google asks us to wait on a 429, or None if it gave no delay."""
    if error.code != 429:
        return None
    for detail in (error.details or {}).get("error", {}).get("details", []):
        if "retryDelay" in detail:
            return float(detail["retryDelay"].rstrip("s"))
    return None


def _models() -> list[str]:
    fallbacks = [name.strip() for name in settings.gemini_fallback_models.split(",")]
    return [settings.gemini_model, *filter(None, fallbacks)]


async def _generate(model: str, contents: list, config: types.GenerateContentConfig) -> str:
    """One model, waiting out short per-minute quota limits."""
    retries = 0
    while True:
        try:
            response = await get_client().aio.models.generate_content(
                model=model, contents=contents, config=config
            )
            return response.text or ""
        except errors.APIError as error:
            wait = _quota_wait_seconds(error)
            if wait is None or wait > MAX_QUOTA_WAIT_S or retries == QUOTA_RETRIES:
                raise
            retries += 1
            await asyncio.sleep(wait)


async def generate_json(
    contents: list, max_output_tokens: int, schema: dict | None = None
) -> str:
    config = types.GenerateContentConfig(
        max_output_tokens=max_output_tokens,
        response_mime_type="application/json",
        response_json_schema=schema,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    )
    *earlier, last = _models()
    for model in earlier:
        try:
            return await _generate(model, contents, config)
        except errors.APIError as error:
            if error.code not in FAILOVER_CODES:
                raise
            logger.warning("Gemini %s failed (%s); trying next model", model, error.code)
    return await _generate(last, contents, config)
