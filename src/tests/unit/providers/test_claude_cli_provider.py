"""The Claude Code CLI provider runs ``claude -p`` as a plain LLM and parses its stream-json events."""
from __future__ import annotations

import io
import json
import threading
import time
from pathlib import Path

import pytest

from app.providers import claude_cli_provider as module
from app.providers.base import ChatMessage, ProviderConfig, ProviderError
from app.providers.catalog import specs
from tests.support.waiting import wait_until


def _events(*texts: str, result: dict | None = None) -> str:
    rows = [{"type": "system", "subtype": "init", "model": "claude-sonnet-5-5"}]
    rows += [
        {"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": text}}}
        for text in texts
    ]
    rows.append(result or {"type": "result", "is_error": False, "result": "".join(texts), "stop_reason": "end_turn",
                           "usage": {"input_tokens": 12, "output_tokens": 3}})
    return "\n".join(json.dumps(row) for row in rows) + "\n"


class _FakePopen:
    calls: list[dict] = []
    stdout_text = ""

    def __init__(self, command, **kwargs):
        system_file = Path(command[command.index("--system-prompt-file") + 1])
        self.record = {"command": command, "cwd": kwargs["cwd"], "env": kwargs["env"],
                       "system": system_file.read_text(encoding="utf-8")}
        _FakePopen.calls.append(self.record)
        self.stdin = _Stdin(self.record)
        self.stdout = io.StringIO(_FakePopen.stdout_text)
        self.stderr = io.StringIO("")
        self.returncode = 0

    def wait(self):
        return 0

    def poll(self):
        return 0

    def kill(self):
        pass


class _Stdin(io.StringIO):
    def __init__(self, record):
        super().__init__()
        self.record = record

    def close(self):
        # The prompt goes in as one stream-json user message.
        message = json.loads(self.getvalue())
        assert message["type"] == "user" and message["message"]["role"] == "user"
        self.record["prompt"] = message["message"]["content"]
        super().close()


@pytest.fixture
def provider(monkeypatch):
    _FakePopen.calls = []
    monkeypatch.setattr(module, "resolve_claude_executable", lambda _path: "claude")
    monkeypatch.setattr(module.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(module, "_WARM_POOL", module._WarmPool())
    return module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli", extra_params={"effort": "high"}))


def test_a_call_runs_the_cli_as_a_plain_llm_with_the_omnix_system_prompt(provider) -> None:
    _FakePopen.stdout_text = _events("pong")
    response = provider.chat_completion([ChatMessage("system", "Be terse."), ChatMessage("user", "ping")])

    assert response.content == "pong"
    assert response.model == "claude-sonnet-5-5"
    assert response.usage == {"prompt_tokens": 12, "completion_tokens": 3}
    call = _FakePopen.calls[0]
    command = call["command"]
    assert command[:2] == ["claude", "-p"]
    assert command[command.index("--model") + 1] == "sonnet"
    assert command[command.index("--tools") + 1] == ""
    assert command[command.index("--setting-sources") + 1] == ""
    assert {"--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"} <= set(command)
    assert command[command.index("--input-format") + 1] == "stream-json"
    assert command[command.index("--effort") + 1] == "high"
    assert call["system"] == "Be terse." and call["prompt"] == "ping"
    assert not Path(call["cwd"]).exists()  # the empty working directory is removed


def test_streaming_yields_text_deltas_then_a_final_chunk(provider) -> None:
    _FakePopen.stdout_text = _events("one ", "two")
    chunks = list(provider.chat_completion([ChatMessage("user", "count")], stream=True))

    assert [chunk.content for chunk in chunks] == ["one ", "two", ""]
    # The CLI's Anthropic stop reason in the OpenAI form Pi reads ("end_turn" failed every agent run).
    assert chunks[-1].finish_reason == "stop"


def test_a_conversation_and_a_json_contract_reach_the_cli(provider) -> None:
    _FakePopen.stdout_text = _events("{}")
    provider.chat_completion(
        [ChatMessage("system", "Rules."), ChatMessage("user", "hi"), ChatMessage("assistant", "hello"),
         ChatMessage("user", "again")],
        response_format={"type": "json_object"},
    )

    call = _FakePopen.calls[0]
    assert call["prompt"] == "USER: hi\n\nASSISTANT: hello\n\nUSER: again"
    assert call["system"].startswith("Rules.") and "valid JSON object" in call["system"]


def test_the_latest_user_messages_pictures_go_to_the_cli_ahead_of_the_prompt(provider) -> None:
    _FakePopen.stdout_text = _events("A person at a desk.")
    old = ChatMessage("user", "earlier", vision_images=[{"data": "data:image/png;base64,T0xE"}])
    latest = ChatMessage("user", "can you see me?", vision_images=[
        {"data": "data:image/jpeg;base64,TkVX\nRlJBTUU="},
        {"data": "https://example.com/not-a-data-url.png"},
    ])
    provider.chat_completion([ChatMessage("system", "Look."), old, ChatMessage("assistant", "ok"), latest])

    content = _FakePopen.calls[0]["prompt"]
    assert content == [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "TkVXRlJBTUU="}},
        {"type": "text", "text": "USER: earlier\n\nASSISTANT: ok\n\nUSER: can you see me?"},
    ]


def test_a_cli_error_result_is_a_provider_error(provider) -> None:
    _FakePopen.stdout_text = _events(result={"type": "result", "is_error": True, "result": "Not logged in"})
    with pytest.raises(ProviderError, match="Not logged in"):
        provider.chat_completion([ChatMessage("user", "ping")])


def test_the_provider_is_in_the_llm_catalog_and_needs_no_api_key() -> None:
    assert "claude_cli" in {spec.id for spec in specs("llm")}
    assert next(spec for spec in specs("llm") if spec.id == "claude_cli").load() is module.ClaudeCliProvider
    assert module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli")).requires_api_key() is False
    with pytest.raises(ValueError, match="effort"):
        module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli", extra_params={"effort": "turbo"}))


def test_the_models_are_the_clis_catalog_then_the_aliases() -> None:
    models = module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli")).get_models()
    ids = [model.id for model in models]
    assert ids[:4] == ["claude-opus-5-5", "claude-fable-5-1", "claude-sonnet-5-5", "claude-haiku-5-5"]
    assert ids[-4:] == ["sonnet", "opus", "haiku", "fable"]
    assert len(ids) == len(set(ids)) == len(module.CLAUDE_CLI_MODELS) + 4
    assert models[0].name == "Opus 5.5" and models[-4].name == "Latest Sonnet (sonnet)"
    custom = module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli", model="claude-custom-1")).get_models()
    assert custom[0].id == "claude-custom-1" and len(custom) == len(models) + 1


def test_the_model_catalog_lists_every_claude_cli_model_for_the_chat_model_picker() -> None:
    from types import SimpleNamespace

    from app.providers.facade import ProviderFacade

    settings = {"settings_control_center": {"providerConfigs": {"claudeCli": {"model": "opus"}}}}
    facade = ProviderFacade(settings_loader=lambda: settings, llm_lister=lambda: [], tts_lister=lambda: [])
    models = [model for model in facade.list_configured_models([SimpleNamespace(id="llm:claude_cli")])
              if model.provider_id == "llm:claude_cli"]
    assert [model.id for model in models[:2]] == ["llm:claude_cli:claude-opus-5-5", "llm:claude_cli:claude-fable-5-1"]
    assert models[0].label == "Opus 5.5" and models[0].metadata["model_id"] == "claude-opus-5-5"
    assert [model.metadata["model_id"] for model in models if model.metadata["configured"]] == ["opus"]
    assert len(models) == len(module.CLAUDE_CLI_MODELS) + 4


def test_a_json_schema_goes_to_the_cli_and_its_structured_output_is_the_answer(provider) -> None:
    schema = {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}
    _FakePopen.stdout_text = _events("Here is the JSON:", result={
        "type": "result", "is_error": False, "result": '{"name": "Inn"}', "structured_output": {"name": "Inn"},
        "stop_reason": "end_turn", "usage": {}})
    response_format = {"type": "json_schema", "json_schema": {"name": "x", "schema": schema}}

    response = provider.chat_completion([ChatMessage("user", "name it")], response_format=response_format)
    streamed = list(provider.chat_completion([ChatMessage("user", "name it")], stream=True, response_format=response_format))

    assert response.content == '{"name": "Inn"}'
    assert [chunk.content for chunk in streamed] == ['{"name": "Inn"}']
    command = _FakePopen.calls[0]["command"]
    assert json.loads(command[command.index("--json-schema") + 1]) == schema
    assert "JSON Schema" in _FakePopen.calls[0]["system"]


_GMAIL_TOOL = {"type": "function", "function": {
    "name": "gmail_read_email", "description": "Search the inbox.",
    "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
}}


def test_a_fixed_length_list_reaches_the_cli_without_the_word_it_refuses(provider) -> None:
    pair = {"type": "array", "prefixItems": [{"type": "integer"}, {"type": "integer"}], "minItems": 2, "maxItems": 2}
    mixed = {"type": "array", "prefixItems": [{"type": "string"}, pair]}
    named = {"type": "object", "properties": {"prefixItems": {"type": "string"}}}

    assert module._cli_schema({"type": "object", "properties": {"pair": pair, "mixed": mixed, "named": named}}) == {
        "type": "object",
        "properties": {
            "pair": {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2},
            "mixed": {"type": "array", "items": {"anyOf": [
                {"type": "string"}, {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}]}},
            "named": named,
        },
    }
    assert "prefixItems" in pair  # the caller's own schema is left as it was


def _structured(answer: dict) -> str:
    return _events(result={"type": "result", "is_error": False, "result": json.dumps(answer), "structured_output": answer,
                           "stop_reason": "end_turn", "usage": {"input_tokens": 40, "output_tokens": 9}})


def test_offered_tools_reach_the_cli_and_its_calls_come_back_as_tool_calls(provider) -> None:
    _FakePopen.stdout_text = _structured(
        {"content": "", "tool_calls": [{"name": "gmail_read_email", "arguments": {"query": "newer_than:1d"}}]})

    response = provider.chat_completion([ChatMessage("user", "summarize today's email")], tools=[_GMAIL_TOOL])
    streamed = list(provider.chat_completion([ChatMessage("user", "again")], stream=True, tools=[_GMAIL_TOOL]))

    assert response.finish_reason == "tool_calls"
    [call] = response.tool_calls
    assert call["type"] == "function" and call["id"].startswith("call_") and call["index"] == 0
    assert call["function"] == {"name": "gmail_read_email", "arguments": '{"query":"newer_than:1d"}'}
    assert response.usage == {"prompt_tokens": 40, "completion_tokens": 9}
    assert len(streamed) == 1 and streamed[0].finish_reason == "tool_calls"
    assert streamed[0].tool_calls[0]["id"] != call["id"]
    command, system = _FakePopen.calls[0]["command"], _FakePopen.calls[0]["system"]
    assert command[command.index("--tools") + 1] == ""  # the CLI's own tools stay off
    schema = json.loads(command[command.index("--json-schema") + 1])
    assert schema["properties"]["tool_calls"]["items"]["properties"]["name"]["enum"] == ["gmail_read_email"]
    assert "gmail_read_email" in system and "Search the inbox." in system


def test_a_tool_result_goes_back_with_its_call_and_the_answer_ends_the_turn(provider) -> None:
    _FakePopen.stdout_text = _structured({"content": "Two emails today: an invoice and a meetup.", "tool_calls": []})
    call = {"id": "call_1", "type": "function",
            "function": {"name": "gmail_read_email", "arguments": '{"query":"newer_than:1d"}'}}

    response = provider.chat_completion([
        ChatMessage("system", "Help."), ChatMessage("user", "summarize today's email"),
        ChatMessage("assistant", "", tool_calls=[call]),
        ChatMessage("tool", '[{"subject": "Invoice"}]', name="gmail_read_email", tool_call_id="call_1"),
    ], tools=[_GMAIL_TOOL])

    assert response.content == "Two emails today: an invoice and a meetup."
    assert response.finish_reason == "stop" and response.tool_calls is None
    assert _FakePopen.calls[0]["prompt"] == (
        "USER: summarize today's email\n\n"
        'ASSISTANT:\nASSISTANT TOOL CALLS: [{"id": "call_1", "name": "gmail_read_email", '
        '"arguments": "{\\"query\\":\\"newer_than:1d\\"}"}]\n\n'
        'TOOL RESULT (gmail_read_email, call_1): [{"subject": "Invoice"}]'
    )


def test_a_tool_the_model_calls_itself_is_taken_as_its_tool_call(provider) -> None:
    # The model called omnix_capability as one of its own tools; the CLI, which has none, answered "No such tool
    # available" twice and the run reported it could not reach Gmail.
    usage = {"input_tokens": 6, "cache_read_input_tokens": 9000, "cache_creation_input_tokens": 400, "output_tokens": 30}
    rows = [
        {"type": "system", "subtype": "init", "model": "claude-haiku-5-5"},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Checking your inbox."}]}},
        {"type": "assistant", "message": {"usage": usage, "content": [
            {"type": "tool_use", "id": "toolu_1", "name": "gmail_read_email", "input": {"query": "newer_than:1d"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "is_error": True,
                                                  "content": "No such tool available: gmail_read_email"}]}},
        {"type": "result", "is_error": False, "result": "I couldn't reach your Gmail.", "stop_reason": "end_turn"},
    ]
    _FakePopen.stdout_text = "\n".join(json.dumps(row) for row in rows) + "\n"

    response = provider.chat_completion([ChatMessage("user", "summarize today's email")], tools=[_GMAIL_TOOL])

    assert response.finish_reason == "tool_calls"
    [call] = response.tool_calls
    assert call["function"] == {"name": "gmail_read_email", "arguments": '{"query":"newer_than:1d"}'}
    assert response.usage == {"prompt_tokens": 9406, "completion_tokens": 30}  # cached input counts


_CAPABILITY_TOOL = {"type": "function", "function": {
    "name": "omnix_capability", "description": "Call an Omnix capability.",
    "parameters": {"type": "object", "required": ["capability_id"], "properties": {
        "capability_id": {"type": "string"},
        "input": {"type": "object", "patternProperties": {"^(.*)$": {}}},
        "limit": {"type": "integer"},
        "note": {"type": "string"},
    }},
}}


def test_values_written_as_json_strings_are_decoded_to_the_declared_type(provider) -> None:
    # Run fba5f85f: three omnix_capability calls sent `input` as a JSON string, which Pi's schema check refused.
    _FakePopen.stdout_text = _structured({"content": "", "tool_calls": [
        {"name": "omnix_capability", "arguments": {
            "capability_id": "gmail.read_email", "input": '{"query": "is:unread newer_than:1d"}',
            "limit": "25", "note": "50"}},
        {"name": "omnix_capability", "arguments": {"capability_id": "gmail.read_email", "input": "not json", "limit": "true"}},
    ]})

    response = provider.chat_completion([ChatMessage("user", "summarize")], tools=[_CAPABILITY_TOOL])

    first, second = (json.loads(call["function"]["arguments"]) for call in response.tool_calls)
    assert first == {"capability_id": "gmail.read_email", "input": {"query": "is:unread newer_than:1d"}, "limit": 25, "note": "50"}
    # What does not decode to the declared type is left for the caller's schema check to refuse.
    assert second == {"capability_id": "gmail.read_email", "input": "not json", "limit": "true"}


def test_a_direct_call_with_a_string_input_is_decoded_too(provider) -> None:
    rows = [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_3", "name": "omnix_capability",
                                                       "input": {"capability_id": "gmail.read_email", "input": '{"query": "x"}'}}]}},
        {"type": "result", "is_error": False, "result": "", "stop_reason": "end_turn"},
    ]
    _FakePopen.stdout_text = "\n".join(json.dumps(row) for row in rows) + "\n"

    response = provider.chat_completion([ChatMessage("user", "summarize")], tools=[_CAPABILITY_TOOL])

    assert json.loads(response.tool_calls[0]["function"]["arguments"])["input"] == {"query": "x"}


def test_the_clis_own_structured_output_tool_is_not_an_offered_call(provider) -> None:
    rows = [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "toolu_2", "name": "StructuredOutput", "input": {"content": "x"}}]}},
        {"type": "result", "is_error": False, "result": "", "stop_reason": "end_turn",
         "structured_output": {"content": "No email today.", "tool_calls": []}},
    ]
    _FakePopen.stdout_text = "\n".join(json.dumps(row) for row in rows) + "\n"

    response = provider.chat_completion([ChatMessage("user", "summarize")], tools=[_GMAIL_TOOL])

    assert response.content == "No email today." and response.tool_calls is None


def test_tool_choice_none_or_no_tools_is_a_plain_call(provider) -> None:
    _FakePopen.stdout_text = _events("plain")
    assert provider.chat_completion([ChatMessage("user", "hi")], tools=[_GMAIL_TOOL], tool_choice="none").content == "plain"
    assert provider.chat_completion([ChatMessage("user", "hi")], tools=[]).content == "plain"
    assert all("--json-schema" not in call["command"] for call in _FakePopen.calls)


def test_an_answer_outside_the_schema_is_plain_text(provider) -> None:
    _FakePopen.stdout_text = _events("I could not read it.")
    response = provider.chat_completion([ChatMessage("user", "summarize")], tools=[_GMAIL_TOOL])
    assert response.content == "I could not read it." and response.finish_reason == "stop"
    assert response.tool_calls is None


class _WaitingPopen(_FakePopen):
    """A process that keeps running until its prompt arrives, like a started ``claude -p`` waiting on stdin."""

    killed: list["_WaitingPopen"] = []

    def __init__(self, command, **kwargs):
        super().__init__(command, **kwargs)
        self.alive = True

    def poll(self):
        return None if self.alive and "prompt" not in self.record else 0

    def kill(self):
        self.alive = False
        _WaitingPopen.killed.append(self)

    def wait(self, timeout=None):
        return 0


@pytest.fixture
def pooled(monkeypatch):
    _FakePopen.calls = []
    _WaitingPopen.killed = []
    monkeypatch.setattr(module, "resolve_claude_executable", lambda _path: "claude")
    monkeypatch.setattr(module.subprocess, "Popen", _WaitingPopen)
    pool = module._WarmPool()
    monkeypatch.setattr(module, "_WARM_POOL", pool)
    _FakePopen.stdout_text = _events("ok")
    return module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli")), pool


def test_a_repeated_kind_of_call_takes_a_process_started_ahead_of_it(pooled) -> None:
    provider, pool = pooled
    ask = lambda text, system="Narrate.": provider.chat_completion([ChatMessage("system", system), ChatMessage("user", text)])  # noqa: E731

    ask("first")
    assert len(_FakePopen.calls) == 1  # a first call of its kind leaves nothing waiting
    ask("second")
    assert len(_FakePopen.calls) == 3  # the second starts the next one ahead
    waiting = _FakePopen.calls[2]
    assert "prompt" not in waiting
    ask("third")
    assert waiting["prompt"] == "third"  # the third call answered from the waiting process
    assert len(_FakePopen.calls) == 4
    # Another kind (another system prompt) does not take it.
    ask("other", system="Summarize.")
    assert _FakePopen.calls[4]["prompt"] == "other"
    pool.close()
    assert all(not process.alive for process in _WaitingPopen.killed)


def test_a_group_call_keeps_a_process_waiting_for_each_of_its_characters(pooled) -> None:
    provider, pool = pooled
    characters = ("Mara", "Bea", "Theo", "Ada", "Lev")
    provider.chat_completion([ChatMessage("system", "Summarize."), ChatMessage("user", "x")])
    provider.chat_completion([ChatMessage("system", "Summarize."), ChatMessage("user", "x")])  # not a live kind
    for _ in range(2):
        for name in characters:
            provider.chat_completion([ChatMessage("system", f"You are {name}."), ChatMessage("user", "hi")],
                                     live_turn=True)
    # Every character's next line finds its process: one place per live kind, and one more.
    assert len(pool._warm) == len(characters) + 1
    calls = len(_FakePopen.calls)
    for name in characters:
        provider.chat_completion([ChatMessage("system", f"You are {name}."), ChatMessage("user", "again")],
                                 live_turn=True)
    assert len(_FakePopen.calls) == calls + len(characters)  # each took a waiting process and left the next one
    for index in range(10):  # more live kinds than the cap: the pool stays at its most
        provider.chat_completion([ChatMessage("system", f"Kind {index}."), ChatMessage("user", "hi")], live_turn=True)
    assert len(pool._warm) == pool.MAX_LIVE_WARM
    pool.close()


def test_the_pool_keeps_few_processes_and_retires_idle_ones(pooled) -> None:
    provider, pool = pooled
    pool.IDLE_SECONDS = 2.0  # long enough for the calls below on a busy machine
    for system in ("A", "B", "C", "D"):
        for _ in range(2):
            provider.chat_completion([ChatMessage("system", system), ChatMessage("user", "hi")])
    assert len(pool._warm) == pool.MAX_WARM  # the oldest waiting process made room
    assert len(_WaitingPopen.killed) == 1
    wait_until(lambda: not pool._warm and len(_WaitingPopen.killed) >= 4, bool, timeout=10, interval=0.05)
    assert pool._warm == {}  # idle ones are retired
    assert len(_WaitingPopen.killed) == 4
    assert all(not Path(record["cwd"]).exists() for record in _FakePopen.calls)


def test_a_spoken_turn_answers_without_thinking_and_no_other_call_does(provider) -> None:
    _FakePopen.stdout_text = _events("ok")
    provider.chat_completion([ChatMessage("user", "typed")])
    _FakePopen.stdout_text = _events("ok")
    provider.chat_completion([ChatMessage("user", "spoken")], live_turn=True)

    typed = next(call for call in _FakePopen.calls if call.get("prompt") == "typed")
    spoken = next(call for call in _FakePopen.calls if call.get("prompt") == "spoken")
    assert "MAX_THINKING_TOKENS" not in typed["env"]
    assert spoken["env"]["MAX_THINKING_TOKENS"] == "0"
    # The configured effort stays: thinking off does not depend on it.
    assert spoken["command"][spoken["command"].index("--effort") + 1] == "high"


def test_effort_off_answers_every_call_without_thinking(monkeypatch) -> None:
    _FakePopen.calls = []
    monkeypatch.setattr(module, "resolve_claude_executable", lambda _path: "claude")
    monkeypatch.setattr(module.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(module, "_WARM_POOL", module._WarmPool())
    provider = module.ClaudeCliProvider(
        ProviderConfig(provider_type="claude_cli", model="haiku", extra_params={"effort": " OFF "}),
    )
    assert provider.effort == "off"
    _FakePopen.stdout_text = _events("ok")
    provider.chat_completion([ChatMessage("user", "typed")])

    typed = next(call for call in _FakePopen.calls if call.get("prompt") == "typed")
    assert typed["env"]["MAX_THINKING_TOKENS"] == "0"
    assert "--effort" not in typed["command"]  # off is not a CLI effort level
    with pytest.raises(ValueError, match="effort must be one of"):
        module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli", extra_params={"effort": "none"}))


def test_a_call_that_asks_for_no_thinking_answers_without_it(pooled) -> None:
    provider, pool = pooled
    messages = [ChatMessage("system", "Classify."), ChatMessage("user", "weather?")]

    provider.chat_completion(messages)  # thinks, and leaves a process of its kind waiting
    provider.chat_completion(messages, thinking=False)  # a different kind: never the waiting thinking one

    answered = [call for call in _FakePopen.calls if call.get("prompt") == "weather?"]
    assert len(answered) == 2
    assert "MAX_THINKING_TOKENS" not in answered[0]["env"]
    assert answered[1]["env"]["MAX_THINKING_TOKENS"] == "0"
    assert module._call_kind("c", "m", "", "s", None) != module._call_kind("c", "m", "", "s", None, thinking=False)
    # A spoken turn's kind is unchanged by the option: its waiting process still matches.
    assert module._call_kind("c", "m", "", "s", None, True) == module._call_kind("c", "m", "", "s", None, True, False)
    pool.close()


def test_every_turn_of_a_call_takes_a_waiting_process_though_its_context_changes(pooled) -> None:
    provider, pool = pooled
    def turn(memory: str, text: str) -> list[ChatMessage]:
        return [ChatMessage("system", "You are Aria."), ChatMessage("system", memory, per_turn=True),
                ChatMessage("user", text)]

    provider.warm_live_turn(turn("Memory for the warm-up.", "warm-up"), model="claude-haiku-4-5-20251001")
    assert len(_FakePopen.calls) == 1  # started on the first ask, with no request and no earlier uses
    waiting = _FakePopen.calls[0]
    assert "prompt" not in waiting and waiting["env"]["MAX_THINKING_TOKENS"] == "0"
    assert waiting["system"] == "You are Aria."

    provider.chat_completion(turn("Likes tea.", "hello"), model="claude-haiku-4-5-20251001", live_turn=True)
    assert len(_FakePopen.calls) == 2  # the turn took it, and the next one is already started
    assert waiting["prompt"] == "Context for this turn, not said by anyone:\n\nLikes tea.\n\nUSER: hello"
    next_waiting = _FakePopen.calls[1]

    provider.chat_completion(turn("Likes coffee now.", "again"), model="claude-haiku-4-5-20251001", live_turn=True)
    assert len(_FakePopen.calls) == 3
    assert next_waiting["prompt"].endswith("Likes coffee now.\n\nUSER: again")
    pool.close()


def test_a_live_turn_logs_whether_a_process_was_waiting_and_no_text(pooled, monkeypatch) -> None:
    provider, pool = pooled
    logged: list[tuple[str, dict]] = []
    monkeypatch.setattr(module, "stream_log", lambda _stream, _source, event, **fields: logged.append((event, fields)))
    messages = [ChatMessage("system", "You are Aria.\n\nSpeak briefly."), ChatMessage("user", "hello there")]

    provider.chat_completion(messages, live_turn=True)  # nothing was warmed: this one starts its own
    provider.chat_completion(messages, live_turn=True)
    provider.warm_live_turn([ChatMessage("system", "You are Aria.\n\nSpeak differently."), ChatMessage("user", "x")])
    provider.chat_completion(messages)  # not a live turn: not logged
    pool.close()

    turns = [fields for event, fields in logged if event == "claude_cli_live_turn"]
    assert [fields["waiting_process"] for fields in turns] == [False, True]
    warmed = next(fields for event, fields in logged if event == "claude_cli_process_warmed")
    assert warmed["kind"] != turns[0]["kind"]  # the warm-up's prompt differs: it is a different kind of call
    # A diff of the parts' hashes says which part of the prompt moved; the log holds no text.
    assert warmed["system_parts"][0] == turns[0]["system_parts"][0]
    assert warmed["system_parts"][1] != turns[0]["system_parts"][1]
    assert "Aria" not in json.dumps(logged) and "hello" not in json.dumps(logged)


def test_a_spoken_turn_does_not_take_a_process_started_for_another_kind_of_call(pooled) -> None:
    provider, pool = pooled
    messages = [ChatMessage("system", "Same system."), ChatMessage("user", "hi")]
    provider.warm_live_turn(messages)
    provider.chat_completion(messages)  # thinking stays on for this one, so it starts its own process

    assert len(_FakePopen.calls) == 2
    assert _FakePopen.calls[0].get("prompt") is None
    assert "MAX_THINKING_TOKENS" not in _FakePopen.calls[1]["env"]
    pool.close()


def test_a_live_process_waits_through_a_call_and_is_retired_after_it(pooled, monkeypatch) -> None:
    provider, pool = pooled
    limits: list[tuple[float, tuple]] = []

    class _Timer:
        def __init__(self, seconds, _function, args=()):
            limits.append((seconds, args))
            self.daemon = True

        def start(self):
            pass

    monkeypatch.setattr(module.threading, "Timer", _Timer)
    provider.warm_live_turn([ChatMessage("system", "You are Aria."), ChatMessage("user", "warm-up")])

    (seconds, (kind, process)), = limits
    assert seconds == pool.LIVE_IDLE_SECONDS > pool.IDLE_SECONDS
    assert len(pool._warm) == 1
    pool._expire(kind, process)
    assert pool._warm == {}
    assert len(_WaitingPopen.killed) == 1


class _StreamingPopen(_WaitingPopen):
    """A process still writing its reply when the caller stops reading."""

    def poll(self):
        return None if self.alive else 0


def test_stopping_reading_a_reply_ends_the_cli_call(monkeypatch) -> None:
    _FakePopen.calls = []
    _WaitingPopen.killed = []
    monkeypatch.setattr(module, "resolve_claude_executable", lambda _path: "claude")
    monkeypatch.setattr(module.subprocess, "Popen", _StreamingPopen)
    monkeypatch.setattr(module, "_WARM_POOL", module._WarmPool())
    _FakePopen.stdout_text = _events("one ", "two")
    provider = module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli"))

    stream = provider.chat_completion([ChatMessage("user", "go")], stream=True)
    assert next(stream).content == "one "
    stream.close()

    assert len(_WaitingPopen.killed) == 1
    assert not Path(_FakePopen.calls[0]["cwd"]).exists()


class _StderrUntilKilled:
    """A real process's stderr: reading it ends only when the process does."""

    def __init__(self) -> None:
        self.ended = threading.Event()

    def read(self) -> str:
        self.ended.wait(timeout=10)
        return ""


class _RunningPopen(_StreamingPopen):
    def __init__(self, command, **kwargs):
        super().__init__(command, **kwargs)
        self.stderr = _StderrUntilKilled()

    def kill(self):
        self.stderr.ended.set()
        super().kill()


def test_stopping_reading_ends_the_call_at_once(monkeypatch) -> None:
    # Real: stderr was awaited before the kill, so every stopped call took a second longer than it needed. A judgement
    # of speech over a reply missed its deadline by that second, every time.
    _FakePopen.calls = []
    _WaitingPopen.killed = []
    monkeypatch.setattr(module, "resolve_claude_executable", lambda _path: "claude")
    monkeypatch.setattr(module.subprocess, "Popen", _RunningPopen)
    monkeypatch.setattr(module, "_WARM_POOL", module._WarmPool())
    _FakePopen.stdout_text = _events("one ", "two")
    provider = module.ClaudeCliProvider(ProviderConfig(provider_type="claude_cli"))

    stream = provider.chat_completion([ChatMessage("user", "go")], stream=True)
    next(stream)
    started = time.perf_counter()
    stream.close()

    assert time.perf_counter() - started < 0.5


def test_a_schema_call_streams_its_structured_answer_as_it_is_written(provider) -> None:
    rows = [
        {"type": "stream_event", "event": {"type": "content_block_delta",
                                           "delta": {"type": "input_json_delta", "partial_json": '{"blocks": [{"te'}}},
        {"type": "stream_event", "event": {"type": "content_block_delta",
                                           "delta": {"type": "input_json_delta", "partial_json": 'xt": "Hi"}]}'}}},
        {"type": "result", "is_error": False, "structured_output": {"blocks": [{"text": "Hi"}]}, "stop_reason": "end_turn"},
    ]
    _FakePopen.stdout_text = "\n".join(json.dumps(row) for row in rows) + "\n"
    schema_format = {"type": "json_schema", "json_schema": {"name": "x", "schema": {"type": "object"}}}
    chunks = list(provider.chat_completion([ChatMessage("user", "go")], stream=True, response_format=schema_format))

    assert [chunk.raw_response.get("structured_delta") for chunk in chunks[:-1]] == ['{"blocks": [{"te', 'xt": "Hi"}]}']
    assert all(chunk.content == "" for chunk in chunks[:-1])
    assert json.loads(chunks[-1].content) == {"blocks": [{"text": "Hi"}]}
    # A plain call still answers with the validated structured output only.
    _FakePopen.stdout_text = "\n".join(json.dumps(row) for row in rows) + "\n"
    answer = provider.chat_completion([ChatMessage("user", "go")], response_format=schema_format)
    assert json.loads(answer.content) == {"blocks": [{"text": "Hi"}]}
