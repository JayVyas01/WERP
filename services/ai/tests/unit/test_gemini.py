from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from ai_service import gemini


async def test_generate_json_requests_json_without_thinking(monkeypatch):
    generate = AsyncMock(return_value=SimpleNamespace(text='{"ok": true}'))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    assert await gemini.generate_json(["prompt"], max_output_tokens=100) == '{"ok": true}'

    kwargs = generate.await_args.kwargs
    assert kwargs["model"] == gemini.settings.gemini_model
    assert kwargs["contents"] == ["prompt"]
    assert kwargs["config"].max_output_tokens == 100
    assert kwargs["config"].response_mime_type == "application/json"
    assert kwargs["config"].thinking_config.thinking_budget == 0


async def test_generate_json_returns_empty_string_when_model_returns_nothing(monkeypatch):
    generate = AsyncMock(return_value=SimpleNamespace(text=None))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    assert await gemini.generate_json(["prompt"], max_output_tokens=10) == ""


async def test_generate_json_enforces_response_schema_when_given(monkeypatch):
    generate = AsyncMock(return_value=SimpleNamespace(text="{}"))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}

    await gemini.generate_json(["prompt"], max_output_tokens=10, schema=schema)

    assert generate.await_args.kwargs["config"].response_json_schema == schema


def test_client_retries_transient_server_errors_but_not_quota_errors(monkeypatch):
    captured = {}
    monkeypatch.setattr(gemini.genai, "Client", lambda **kwargs: captured.update(kwargs))
    monkeypatch.setattr(gemini, "_client", None)

    gemini.get_client()

    retry = captured["http_options"].retry_options
    assert retry.attempts == 3
    assert 503 in retry.http_status_codes
    assert 429 not in retry.http_status_codes


def quota_error(delay: str) -> gemini.errors.ClientError:
    return gemini.errors.ClientError(429, {"error": {
        "code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED",
        "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay}],
    }})


async def test_short_per_minute_quota_wait_is_retried(monkeypatch):
    generate = AsyncMock(side_effect=[quota_error("3s"), SimpleNamespace(text="{}")])
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)
    sleep = AsyncMock()
    monkeypatch.setattr(gemini.asyncio, "sleep", sleep)

    assert await gemini.generate_json(["prompt"], max_output_tokens=10) == "{}"
    sleep.assert_awaited_once_with(3.0)


async def test_daily_quota_exhaustion_fails_fast(monkeypatch):
    generate = AsyncMock(side_effect=quota_error("84831s"))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    with pytest.raises(gemini.errors.ClientError):
        await gemini.generate_json(["prompt"], max_output_tokens=10)
    assert generate.await_count == 1
