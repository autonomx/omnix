"""OpenRouter for a shared server: capabilities by model, data collection, limits (cloud plan 5.2)."""
from __future__ import annotations

import httpx
import pytest

from app.providers import ChatMessage, OpenRouterProvider, ProviderConfig
from app.providers import openrouter_api
from app.providers.structured.contracts import StructuredMode
from tests.support.http import install_provider_http, request_json

MESSAGES = [ChatMessage(role="user", content="Hi")]
MODELS = {
    "data": [
        {"id": "nvidia/nemotron-3-ultra-550b-a55b:free", "supported_parameters": ["tools", "response_format", "structured_outputs", "reasoning"]},
        {"id": "tools/only", "supported_parameters": ["tools", "max_tokens"]},
        {"id": "json/object", "supported_parameters": ["response_format"]},
        {"id": "plain/text", "supported_parameters": ["max_tokens"]},
    ]
}
DATA_POLICY_404 = {"error": {"message": "No endpoints found matching your data policy (Free model training)", "code": 404}}
DAILY_429 = {"error": {"message": "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day", "code": 429}}
MINUTE_429 = {"error": {"message": "Rate limit exceeded: free-models-per-min.", "code": 429}}
REPLY = {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "model": "m"}


@pytest.fixture(autouse=True)
def _fresh_model_list(monkeypatch):
    openrouter_api.clear_model_parameters()
    waits: list[float] = []
    monkeypatch.setattr(openrouter_api.time, "sleep", waits.append)
    yield waits
    openrouter_api.clear_model_parameters()


def _provider(handler, **extra) -> OpenRouterProvider:
    provider = OpenRouterProvider(
        ProviderConfig(provider_type="openrouter", api_key="sk-or-test", model="nvidia/nemotron-3-ultra-550b-a55b:free", extra_params=extra)
    )
    install_provider_http(provider, handler)
    return provider


def test_structured_modes_follow_the_chosen_models_parameters() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json=MODELS)

    provider = _provider(handler)
    nemotron = provider.get_structured_capabilities()
    assert nemotron.preferred_modes[0] is StructuredMode.JSON_SCHEMA and nemotron.supports_strict_schema
    assert provider.get_structured_capabilities("tools/only").preferred_modes[0] is StructuredMode.TOOL_CALL
    assert provider.get_structured_capabilities("json/object").preferred_modes[0] is StructuredMode.JSON_OBJECT
    assert provider.get_structured_capabilities("plain/text").preferred_modes == (StructuredMode.TEXT_JSON,)
    assert provider.get_structured_capabilities("unknown/model").preferred_modes == (StructuredMode.TEXT_JSON,)
    assert calls == ["/api/v1/models"]  # the list is read once and kept


def test_an_unreadable_model_list_asks_for_plain_json() -> None:
    provider = _provider(lambda request: httpx.Response(500, json={"error": "down"}))
    assert provider.get_structured_capabilities().preferred_modes == (StructuredMode.TEXT_JSON,)


def test_every_call_carries_the_workspaces_data_collection_choice() -> None:
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request_json(request))
        return httpx.Response(200, json=REPLY)

    _provider(handler, data_collection="deny").chat_completion(MESSAGES)
    _provider(handler, data_collection="allow").chat_completion(MESSAGES)
    _provider(handler).chat_completion(MESSAGES)  # a local installation that never chose sends nothing
    assert sent[0]["provider"] == {"data_collection": "deny"}
    assert sent[1]["provider"] == {"data_collection": "allow"}
    assert "provider" not in sent[2]


@pytest.mark.parametrize("stream", [False, True])
def test_a_model_the_data_policy_excludes_says_what_to_change(stream) -> None:
    provider = _provider(lambda request: httpx.Response(404, json=DATA_POLICY_404), data_collection="deny")
    with pytest.raises(openrouter_api.DataCollectionRequired, match="Allow data collection"):
        result = provider.chat_completion(MESSAGES, stream=stream)
        list(result) if stream else None


@pytest.mark.parametrize("stream", [False, True])
def test_the_days_free_requests_used_up_is_said_plainly_and_not_retried(stream, _fresh_model_list) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(429, json=DAILY_429)

    with pytest.raises(openrouter_api.DailyLimitReached, match="used up"):
        result = _provider(handler).chat_completion(MESSAGES, stream=stream)
        list(result) if stream else None
    assert len(calls) == 1 and _fresh_model_list == []


@pytest.mark.parametrize("stream", [False, True])
def test_a_minute_limit_is_waited_out(stream, _fresh_model_list) -> None:
    replies = iter([
        httpx.Response(429, json=MINUTE_429, headers={"retry-after": "3"}),
        httpx.Response(429, json=MINUTE_429),
        httpx.Response(200, json=REPLY) if not stream else httpx.Response(
            200, content=b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n'
        ),
    ])
    provider = _provider(lambda request: next(replies))
    result = provider.chat_completion(MESSAGES, stream=stream)
    text = "".join(chunk.content for chunk in result) if stream else result.content
    assert text == "ok"
    assert _fresh_model_list == [3.0, 4.0]


def test_a_minute_limit_that_persists_is_reported(_fresh_model_list) -> None:
    provider = _provider(lambda request: httpx.Response(429, json=MINUTE_429))
    with pytest.raises(openrouter_api.MinuteLimitReached):
        provider.chat_completion(MESSAGES)
    assert len(_fresh_model_list) == openrouter_api.MINUTE_RETRIES


def test_the_key_is_sent_only_as_a_bearer_header() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=REPLY)

    _provider(handler, data_collection="deny").chat_completion(MESSAGES)
    assert seen[0].headers["authorization"] == "Bearer sk-or-test"
    assert b"sk-or-test" not in seen[0].content
