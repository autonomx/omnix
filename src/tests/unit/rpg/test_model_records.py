"""The model-call recorder (takes-inspector-pacing-settings.md, part 2)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation import model_records
from app.apps.rpg.foundation.model_calls import ModelBoundary, counting_model_calls
from app.prompts import prompt_template

_TEMPLATE = prompt_template("rpg.test.recorder", "1", "Decide.\nWHY_NOW: {v0}\nCONTEXT: ")


class _Provider:
    provider_name = "double"

    def __init__(self, reply: str = '{"ok": true}', fail: bool = False) -> None:
        self.reply, self.fail = reply, fail

    def chat_completion(self, messages, model=None, stream=False, **kwargs):
        if self.fail:
            raise RuntimeError("provider down")
        if stream:
            return iter([SimpleNamespace(content="Hel"), SimpleNamespace(content="lo")])
        return SimpleNamespace(content=self.reply, model="m", usage={"prompt_tokens": 7, "completion_tokens": 3})


def _messages(text: str = "hi") -> list[dict]:
    return [{"role": "system", "content": text}, {"role": "user", "content": "go"}]


def test_assemble_parts_join_to_the_text() -> None:
    assembled = model_records.assemble(_TEMPLATE, {"v0": "a stall"}, then=[("CONTEXT", '{"a": 1}')])
    assert assembled.text == _TEMPLATE.format(v0="a stall") + '{"a": 1}'
    assert "".join(part.text for part in assembled.parts) == assembled.text
    assert [part.label for part in assembled.parts] == ["template", "v0", "template", "CONTEXT"]


def test_a_recorded_request_holds_the_messages_byte_for_byte_and_only_allowed_keywords() -> None:
    assembled = model_records.assemble(_TEMPLATE, {"v0": "why"})
    with model_records.recording_required() as recording:
        with model_records.model_call("direction", template=_TEMPLATE, parts=assembled.parts):
            ModelBoundary(_Provider()).chat_completion(
                messages=_messages(assembled.text), temperature=0.2, api_key="sk-secret", headers={"x": "y"})
            model_records.attach_outcome("accepted")
    [record] = recording.records
    row = record.as_dict()
    assert row["request"]["messages"][0]["content"] == assembled.text
    assert row["request"]["keywords"] == {"temperature": 0.2}
    assert sorted(row["request"]["other_keywords"]) == ["api_key", "headers"]
    assert "sk-secret" not in json.dumps(row)
    assert row["prompt_id"] == "rpg.test.recorder" and row["outcome"] == {"outcome": "accepted"}
    assert row["tokens_in"] == 7 and row["tokens_out"] == 3 and row["result"]["content"] == '{"ok": true}'


def test_a_record_without_its_outcome_reads_unknown_and_retries_are_marked() -> None:
    with model_records.recording_required() as recording:
        with model_records.model_call("direction"):
            provider = ModelBoundary(_Provider())
            provider.chat_completion(messages=_messages())
        with model_records.model_call("intent"):
            provider.chat_completion(messages=_messages())
            provider.chat_completion(messages=_messages())
            model_records.attach_outcome("malformed", "not JSON")
    outcomes = [record.as_dict()["outcome"] for record in recording.records]
    assert outcomes == [{"outcome": "unknown"}, {"outcome": "retried"},
                        {"outcome": "malformed", "reason": "not JSON"}]


def test_a_failed_call_is_recorded_with_its_error_and_still_counted() -> None:
    with counting_model_calls() as calls, model_records.recording_required() as recording:
        with pytest.raises(RuntimeError):
            ModelBoundary(_Provider(fail=True)).chat_completion(messages=_messages())
    assert recording.records[0].result == {"error": "RuntimeError", "message": "provider down"}
    assert calls["provider"] == 1


def test_an_uncounted_boundary_is_recorded_but_not_counted_for_the_turn() -> None:
    with counting_model_calls() as calls, model_records.recording_required() as recording:
        ModelBoundary(_Provider(), counted=False).chat_completion(messages=_messages())
    assert len(recording.records) == 1 and not calls


def test_a_stream_is_recorded_when_it_ends_with_the_chunks_read() -> None:
    with model_records.recording_required() as recording:
        chunks = ModelBoundary(_Provider()).chat_completion(messages=_messages(), stream=True)
        assert not recording.records
        assert "".join(chunk.content for chunk in chunks) == "Hello"
    assert recording.records[0].result == {"content": "Hello"}


def test_a_stream_closed_early_is_recorded_with_what_was_read() -> None:
    with model_records.recording_required() as recording:
        chunks = ModelBoundary(_Provider()).chat_completion(messages=_messages(), stream=True)
        next(chunks)
        chunks.close()
    assert recording.records[0].result == {"content": "Hel"}


def test_a_gate_fails_on_a_call_that_was_never_recorded() -> None:
    with pytest.raises(model_records.RecordingIncomplete):
        with model_records.recording_required():
            model_records.begin("chat_completion", (), {"messages": []}, provider=object())  # never finished


def test_prompts_are_written_whole_to_the_gate_directory(tmp_path) -> None:
    long = "x" * 300_000
    with model_records.prompts_written_to(tmp_path, case="case one"):
        ModelBoundary(_Provider()).chat_completion(messages=_messages(long))
    [path] = list((tmp_path / "case_one").iterdir())
    assert json.loads(path.read_text(encoding="utf-8"))["request"]["messages"][0]["content"] == long


def test_pictures_are_counted_never_recorded() -> None:
    with model_records.recording_required() as recording:
        ModelBoundary(_Provider()).chat_completion(
            messages=[{"role": "user", "content": "look", "vision_images": [{"data": "base64bytes"}]}])
    assert recording.records[0].request["messages"][0]["images"] == 1
    assert "base64bytes" not in json.dumps(recording.records[0].as_dict())


def test_every_provider_comes_wrapped(monkeypatch) -> None:
    from app.apps.rpg.foundation import provider_access
    from app.providers import registry, service

    double = _Provider()
    monkeypatch.setattr(service, "get_provider", lambda *args, **kwargs: double)
    monkeypatch.setattr(service, "get_routed_provider", lambda *args, **kwargs: double)
    monkeypatch.setattr(registry, "get_provider", lambda *args, **kwargs: double)
    for provider in (provider_access.provider_for(), provider_access.provider_for("lmstudio"),
                     provider_access.provider_for("lmstudio", config={"model": "m"}),
                     provider_access.routed_provider(counted=False)):
        assert isinstance(provider, ModelBoundary) and provider.unwrapped is double


def test_what_rpg_sends_hermes_is_recorded(monkeypatch) -> None:
    from app.apps.rpg.foundation import provider_access
    from app.providers import hermes_client

    class _Sidecar:
        def __init__(self, **options):
            self.options = options

        def rpg_plan(self, request):
            return {"plan": request["goal"]}

    monkeypatch.setattr(hermes_client, "HermesSidecarClient", _Sidecar)
    with model_records.recording_required() as recording:
        client = provider_access.hermes_client(api_key="sk-secret", timeout=4.0)
        assert client.rpg_plan({"goal": "find the well"}) == {"plan": "find the well"}
    [record] = recording.records
    assert record.kind == "hermes" and "sk-secret" not in json.dumps(record.as_dict())


@pytest.mark.parametrize(("call", "key"), [("area_call", "entries"), ("creature_call", "entries"), ("wayside_call", "cards")])
def test_an_answer_that_is_not_what_was_asked_is_malformed_and_an_empty_one_is_not(call, key) -> None:
    from importlib import import_module

    parse = import_module(f"app.apps.rpg.narration.game_master.{call}")._parse
    assert parse("I cannot help with that.") is None and parse('{"other": 1}') is None and parse('{"a": ') is None
    assert parse(json.dumps({key: []})) == []
    with model_records.recording_required() as recording:
        for rows in (None, []):
            with model_records.model_call("gm"):
                model_records.finish(model_records.begin("chat", (), {}, provider=None), result="words")
                model_records.attach_kept([], [], read=rows is not None)
    assert [record.outcome["outcome"] for record in recording.records] == ["malformed", "accepted"]


def test_a_stream_stopped_from_another_thread_is_recorded_after_its_label_closed() -> None:
    """Chatter's call is read on a thread of its own, which ends after the stop has let the caller go on."""
    import contextvars
    import threading

    closed, records = threading.Event(), []
    with model_records.recording_required(settle_s=2.0) as recording:
        with model_records.model_call("chatter"):
            begun = model_records.begin("chat_completion", (), {"messages": []}, provider=object())

            def read() -> None:
                closed.wait(5)
                model_records.finish(begun, text="half a li")

            reader = threading.Thread(target=contextvars.copy_context().run, args=(read,))
            reader.start()
        closed.set()
        reader.join(5)
        records = list(recording.records)
    assert [record.kind for record in records] == ["chatter"]
