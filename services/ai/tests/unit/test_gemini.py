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


def test_client_retries_transient_server_errors_only(monkeypatch):
    captured = {}
    monkeypatch.setattr(gemini.genai, "Client", lambda **kwargs: captured.update(kwargs))
    monkeypatch.setattr(gemini, "_client", None)

    gemini.get_client()

    retry = captured["http_options"].retry_options
    assert 500 in retry.http_status_codes
    # Overload, deadline and quota errors fail over to the next model instead.
    assert not {429, 503, 504} & set(retry.http_status_codes)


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


def use_models(monkeypatch, primary: str, fallbacks: str) -> None:
    monkeypatch.setattr(gemini.settings, "gemini_model", primary)
    monkeypatch.setattr(gemini.settings, "gemini_fallback_models", fallbacks)


async def test_daily_quota_exhaustion_fails_fast_when_no_fallback(monkeypatch):
    use_models(monkeypatch, "primary", "")
    generate = AsyncMock(side_effect=quota_error("84831s"))
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    with pytest.raises(gemini.errors.ClientError):
        await gemini.generate_json(["prompt"], max_output_tokens=10)
    assert generate.await_count == 1


def server_error(code: int) -> gemini.errors.ServerError:
    return gemini.errors.ServerError(code, {"error": {"code": code, "message": "busy"}})


@pytest.mark.parametrize("error", [server_error(503), server_error(504), quota_error("84831s")])
async def test_overloaded_or_exhausted_model_falls_back_to_next(monkeypatch, error):
    use_models(monkeypatch, "primary", "backup-1, backup-2")
    generate = AsyncMock(side_effect=[error, error, SimpleNamespace(text="{}")])
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    assert await gemini.generate_json(["prompt"], max_output_tokens=10) == "{}"
    tried = [call.kwargs["model"] for call in generate.await_args_list]
    assert tried == ["primary", "backup-1", "backup-2"]


async def test_last_error_is_raised_when_every_model_fails(monkeypatch):
    use_models(monkeypatch, "primary", "backup")
    generate = AsyncMock(side_effect=[server_error(503), server_error(504)])
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    with pytest.raises(gemini.errors.ServerError, match="504"):
        await gemini.generate_json(["prompt"], max_output_tokens=10)


async def test_other_errors_do_not_fall_back(monkeypatch):
    use_models(monkeypatch, "primary", "backup")
    bad_request = gemini.errors.ClientError(400, {"error": {"code": 400, "message": "bad"}})
    generate = AsyncMock(side_effect=bad_request)
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(gemini, "get_client", lambda: client)

    with pytest.raises(gemini.errors.ClientError):
        await gemini.generate_json(["prompt"], max_output_tokens=10)
    assert generate.await_count == 1
