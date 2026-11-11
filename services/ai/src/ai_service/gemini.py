from google import genai
from google.genai import types

from ai_service.config import settings

REQUEST_TIMEOUT_MS = 45_000
RETRY = types.HttpRetryOptions(
    attempts=3, initial_delay=1, max_delay=8, http_status_codes=[408, 500, 502, 503, 504]
)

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


async def generate_json(
    contents: list, max_output_tokens: int, schema: dict | None = None
) -> str:
    response = await get_client().aio.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config=types.GenerateContentConfig(
            max_output_tokens=max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=schema,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    return response.text or ""
