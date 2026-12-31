"""What RPG sends its models, and what came back (takes-inspector-pacing-settings.md, part 2).

Every provider RPG acquires comes from ``provider_access.provider_for``, wrapped in ``model_calls.ModelBoundary``,
which hands each call to ``begin`` and ``finish`` here. A record has three stages:

1. the **application request** as RPG hands it to the provider service: the messages as passed and the keywords
   that affect the model, from an allowlist (any other keyword by name alone; credentials, headers and clients
   never);
2. the provider's result: the reply or its error, with latency and tokens where reported;
3. the outcome, attached by the code that owns the answer (``attach_outcome``) inside the ``model_call`` it opened.

A record is handed to the sinks once, whole: when its outcome is attached, or when the ``model_call`` closes
without one (``outcome unknown``), or at once for a call made outside any ``model_call``. Nothing reads a record to
decide anything in play, and the latency is measured with ``perf_counter`` (no wall clock on the turn path, AL013).

Sinks are process-wide, so calls on any thread are seen: a gate's ``recording_required()`` (whose counter sits on
the wrapper itself and must equal the records it received), a gate's ``prompts_written_to(directory)``, and the
operator's in-play recorder.
"""
from __future__ import annotations

import json
import logging
import string
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# The keywords that affect what the model does, recorded with their values. Any other keyword is recorded by name.
MODEL_KEYWORDS = frozenset({
    "model", "temperature", "top_p", "top_k", "max_tokens", "max_output_tokens", "stop", "response_format",
    "json_schema", "schema", "tools", "tool_choice", "stream", "seed", "reasoning_effort", "thinking", "effort",
    "provider", "route", "presence_penalty", "frequency_penalty",
})
OUTCOMES = frozenset({"accepted", "malformed", "refused", "repaired", "fallback", "retried", "unknown"})
WHOLE = "whole"


@dataclass(frozen=True)
class Part:
    """One labelled piece of a prompt; a prompt's parts, joined in order, are its text."""

    label: str
    text: str


@dataclass(frozen=True)
class Assembled:
    text: str
    parts: tuple[Part, ...]


def assemble(template: Any, variables: Mapping[str, Any] | None = None, *,
             then: Sequence[tuple[str, str]] = (), names: Mapping[str, str] | None = None) -> Assembled:
    """A template's text with ``variables`` formatted in, then the labelled ``then`` pieces appended, and the parts
    that make it: the template's literal pieces (``template``), each variable's value under its name (``names`` gives
    a plainer one), and each appended piece under its label. ``text`` is exactly ``template.format(**variables)`` plus the pieces."""
    values = dict(variables or {})
    text_template = str(getattr(template, "text", template))
    parts: list[Part] = []
    for literal, name, spec, conversion in string.Formatter().parse(text_template):
        if literal:
            parts.append(Part("template", literal))
        if name is not None:
            value = values[name]
            if conversion:
                shown_by: dict[str, Callable[[object], str]] = {"r": repr, "s": str, "a": ascii}
                value = shown_by[conversion](value)
            parts.append(Part((names or {}).get(name, name), format(value, spec or "")))
    parts.extend(Part(label, piece) for label, piece in then if piece)
    joined = "".join(part.text for part in parts)
    formatted = (template.format(**values) if hasattr(template, "format") and not isinstance(template, str)
                 else text_template.format(**values)) + "".join(piece for _, piece in then)
    if joined != formatted:  # a template feature the split does not follow: record it whole rather than wrongly
        return Assembled(formatted, (Part(WHOLE, formatted),))
    return Assembled(formatted, tuple(_merged(parts)))


def json_parts(payload: Mapping[str, Any], *, sort_keys: bool = True) -> tuple[Part, ...]:
    """A JSON message by its top-level keys, joining to ``json.dumps(payload, ensure_ascii=False)`` exactly; whole
    when it does not split so."""
    text = json.dumps(dict(payload), ensure_ascii=False, sort_keys=sort_keys)
    keys = sorted(payload) if sort_keys else list(payload)
    pieces = [Part(str(key), ("{" if index == 0 else ", ")
                   + json.dumps({key: payload[key]}, ensure_ascii=False, sort_keys=sort_keys)[1:-1])
              for index, key in enumerate(keys)]
    pieces.append(Part("json", "}" if pieces else "{}"))
    return tuple(pieces) if "".join(piece.text for piece in pieces) == text else (Part(WHOLE, text),)


def _merged(parts: list[Part]) -> Iterator[Part]:
    held: Part | None = None
    for part in parts:
        if held is not None and held.label == part.label == "template":
            held = Part("template", held.text + part.text)
            continue
        if held is not None:
            yield held
        held = part
    if held is not None:
        yield held


@dataclass
class ModelCallRecord:
    kind: str
    prompt_id: str = ""
    prompt_version: str = ""
    request: dict[str, Any] = field(default_factory=dict)
    parts: tuple[Part, ...] = ()
    result: dict[str, Any] | None = None
    outcome: dict[str, Any] | None = None
    route: str = ""
    latency_ms: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    scope: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "prompt_id": self.prompt_id, "prompt_version": self.prompt_version,
                "request": self.request,
                "parts": [{"label": part.label, "text": part.text} for part in self.parts] or [{"label": WHOLE}],
                "result": self.result, "outcome": self.outcome or {"outcome": "unknown"}, "route": self.route,
                "latency_ms": self.latency_ms, "tokens_in": self.tokens_in, "tokens_out": self.tokens_out,
                **_scope_fields(self.scope)}


class TurnMark:
    """A turn under way, whose id is known only when it commits: ``settle`` names it, and what waits for it
    (``when_settled``) runs then, or when the turn ends without one (a refused turn)."""

    def __init__(self) -> None:
        self.turn_id = ""
        self.revision: int | None = None
        self._over = False
        self._waiting: list[Callable[[], None]] = []
        self._lock = threading.Lock()

    def settle(self, turn_id: str, revision: int | None) -> None:
        self.turn_id, self.revision = str(turn_id or ""), revision
        self.close()

    def close(self) -> None:
        with self._lock:
            self._over, waiting, self._waiting = True, self._waiting, []
        for run in waiting:
            run()

    def when_settled(self, run: Callable[[], None]) -> None:
        with self._lock:
            if not self._over:
                self._waiting.append(run)
                return
        run()


def _scope_fields(scope: Mapping[str, Any]) -> dict[str, Any]:
    mark = scope.get("turn")
    named = {"turn_id": mark.turn_id, "revision": mark.revision} if isinstance(mark, TurnMark) else {}
    return {key: value for key, value in {**scope, **named}.items()
            if value not in (None, "") and not isinstance(value, TurnMark)}


# --- labels: what the code making a call says about it -----------------------------------------------------------

@dataclass
class _Label:
    kind: str
    prompt_id: str
    prompt_version: str
    parts: tuple[Part, ...]
    pending: list[ModelCallRecord] = field(default_factory=list)
    closed: bool = False  # nobody waits for an outcome here any more: a call stopped in the middle ends after it


_LABEL: ContextVar[_Label | None] = ContextVar("rpg_model_call_label", default=None)
_SCOPE: ContextVar[dict[str, Any] | None] = ContextVar("rpg_model_call_scope", default=None)


@contextmanager
def model_call(kind: str, *, template: Any = None, parts: Sequence[Part] = (),
               hold: list[ModelCallRecord] | None = None) -> Iterator[None]:
    """Label the model calls the enclosed code makes: their kind, their template and the parts of their prompt. A
    call's record waits here for its outcome, and is handed on when the outcome is attached or this closes. With
    ``hold``, a record still waiting then is put there instead, for code that judges the answer later: it must
    ``take_up`` or ``settle_records`` them."""
    label = _Label(kind, str(getattr(template, "id", "") or ""), str(getattr(template, "version", "") or ""),
                   tuple(parts))
    token = _LABEL.set(label)
    try:
        yield
    finally:
        _LABEL.reset(token)
        label.closed = True
        if hold is not None:
            hold.extend(label.pending)
        else:
            for record in label.pending:
                _emit(record)
        label.pending.clear()


def describe_call(template: Any, parts: Sequence[Part] = ()) -> None:
    """The template and parts of the prompt the enclosing ``model_call`` is about to send, once it is built."""
    label = _LABEL.get()
    if label is not None:
        label.prompt_id = str(getattr(template, "id", "") or "")
        label.prompt_version = str(getattr(template, "version", "") or "")
        label.parts = tuple(parts)


def describe_messages(template: Any, payload: Mapping[str, Any], *, sort_keys: bool = True) -> None:
    """``describe_call`` for a call whose system message is the template's text and whose user message is ``payload``
    as JSON: the system text whole, then the payload by its top-level keys."""
    describe_call(template, (Part("template", str(getattr(template, "text", template))),
                             *json_parts(payload, sort_keys=sort_keys)))


def describe_conversation(template: Any, conversation: Sequence[Mapping[str, Any]]) -> None:
    """``describe_call`` for a drafting conversation: the template, the digest, then each answer and its repair."""
    labels = {"system": "template", "assistant": "answer", "user": "repair"}
    rows = [Part(labels.get(str(row.get("role")), "message"), str(row.get("content") or "")) for row in conversation]
    first = next((index for index, row in enumerate(rows) if row.label == "repair"), None)
    if first is not None:
        rows[first] = Part("digest", rows[first].text)
    describe_call(template, rows)


def attach_structured(outcome: Any) -> None:
    """The outcome of a ``StructuredOutputGateway`` answer: accepted when it fitted its contract."""
    error = getattr(outcome, "error", None)
    if getattr(outcome, "succeeded", False) and getattr(outcome, "value", None) is not None:
        attach_outcome("accepted")
    else:
        attach_outcome("malformed", type(error).__name__ if error else "empty")


def attach_kept(kept: Sequence[Any], dropped: Sequence[Any] = (), *, read: bool = True) -> None:
    """The outcome of an answer read as rows and checked one by one: malformed when no rows could be ``read`` from it
    (an answer of no rows is one), refused when every row was dropped."""
    outcome = "malformed" if not read else "refused" if dropped and not kept else "accepted"
    attach_outcome(outcome, "; ".join(str(row) for row in dropped))


def attach_outcome(outcome: str, reason: str = "") -> None:
    """What the code that owns the answer made of it (``accepted``, ``malformed``, ``refused``, ``repaired`` or
    ``fallback``), for the latest call in the enclosing ``model_call``; earlier calls waiting there were retried."""
    label = _LABEL.get()
    if label is None or not label.pending:
        return
    *earlier, latest = label.pending
    label.pending.clear()
    for record in earlier:
        record.outcome = record.outcome or {"outcome": "retried"}
        _emit(record)
    _settle(latest, outcome, reason)


def attach_latest(outcome: str, reason: str = "") -> None:
    """``attach_outcome`` for an answer written in several calls: the latest's alone, the ones before it waiting on."""
    label = _LABEL.get()
    if label is not None and label.pending:
        _settle(label.pending.pop(), outcome, reason)


def attach_all(outcome: str, reason: str = "") -> None:
    """The outcome of every call waiting in the enclosing ``model_call``: together they wrote one answer."""
    label = _LABEL.get()
    if label is not None:
        settle_records(label.pending, outcome, reason)


def settle_records(records: list[ModelCallRecord], outcome: str, reason: str = "") -> None:
    """Hand on ``records`` with one outcome; a call that failed gave no answer to judge and keeps its error alone."""
    while records:
        record = records.pop(0)
        if "error" in (record.result or {}):
            _emit(record)
        else:
            _settle(record, outcome, reason)


def take_up(records: list[ModelCallRecord]) -> None:
    """Calls held back on another thread now wait here: the enclosing code judges their answer."""
    label = _LABEL.get()
    if label is None:
        settle_records(records, "unknown")
        return
    label.pending.extend(records)
    records.clear()


def _settle(record: ModelCallRecord, outcome: str, reason: str) -> None:
    record.outcome = {"outcome": outcome if outcome in OUTCOMES else "unknown",
                      **({"reason": str(reason)[:500]} if reason else {})}
    _emit(record)


@contextmanager
def recording_scope(**scope: Any) -> Iterator[None]:
    """The campaign, turn and revision the enclosed calls belong to (where known)."""
    token = _SCOPE.set({**(_SCOPE.get() or {}), **scope})
    try:
        yield
    finally:
        _SCOPE.reset(token)


@contextmanager
def recording_turn(campaign_id: str) -> Iterator[TurnMark]:
    """The calls of one turn of ``campaign_id``, whose id ``settle_turn`` gives once it has committed."""
    mark = TurnMark()
    with recording_scope(campaign_id=campaign_id, turn=mark):
        try:
            yield mark
        finally:
            mark.close()


def settle_turn(turn_id: Any, revision: Any) -> None:
    """The enclosing turn has committed as ``turn_id`` (its interaction id) at ``revision``."""
    mark = (_SCOPE.get() or {}).get("turn")
    if isinstance(mark, TurnMark):
        mark.settle(str(turn_id or ""), _int(revision))


def current_scope() -> dict[str, Any]:
    return dict(_SCOPE.get() or {})


# --- the wrapper's side ------------------------------------------------------------------------------------------

@dataclass
class _Call:
    record: ModelCallRecord
    started: float


def begin(method: str, args: Sequence[Any], kwargs: Mapping[str, Any], *, provider: Any) -> _Call | None:
    """Stage 1, before the call. None when nothing records (the wrapper then calls straight through)."""
    _count_call()
    if not _SINKS:
        return None
    label = _LABEL.get()
    try:
        request = _request(method, args, kwargs, label)
    except Exception as exc:  # what cannot be described is said so: a recorder never fails the call it records
        request = {"label": "application request", "method": method, "undescribed": type(exc).__name__, "messages": []}
    record = ModelCallRecord(
        kind=label.kind if label else "provider", prompt_id=label.prompt_id if label else "",
        prompt_version=label.prompt_version if label else "", request=request, parts=label.parts if label else (),
        route=str(getattr(provider, "provider_name", "") or type(provider).__name__), scope=current_scope())
    return _Call(record, time.perf_counter())


def _request(method: str, args: Sequence[Any], kwargs: Mapping[str, Any], label: _Label | None) -> dict[str, Any]:
    messages = kwargs.get("messages", args[0] if args else None)
    request: dict[str, Any] = {"label": "application request", "method": method,
                               "messages": [_message(row) for row in messages or ()] if _rows(messages)
                               else _plain(messages)}
    for key, value in kwargs.items():
        if key == "messages":
            continue
        if key in MODEL_KEYWORDS:
            request.setdefault("keywords", {})[key] = _plain(value)
        else:
            request.setdefault("other_keywords", []).append(str(key))
    if len(args) > 1:
        request["positional"] = [_plain(value) for value in args[1:3] if isinstance(value, (str, int, float, bool))]
    if label is not None and label.parts:
        request["parts_cover"] = _cover(label.parts, request["messages"])
    return request


def recorded(kind: str, method: str, args: Sequence[Any], kwargs: Mapping[str, Any], *, provider: Any,
             call: Callable[[], Any]) -> Any:
    """``call()``, recorded as ``kind``: for a model reached by another way than the provider wrapper (Hermes)."""
    with model_call(kind):
        begun = begin(method, args, kwargs, provider=provider)
        try:
            result = call()
        except Exception as exc:
            finish(begun, error=exc)
            raise
        finish(begun, result=result)
        return result


def finish(call: _Call | None, *, result: Any = None, error: BaseException | None = None,
           text: str | None = None) -> None:
    """Stage 2: the reply or the error. The record then waits for its outcome in the enclosing ``model_call``."""
    if call is None:
        return
    record = call.record
    record.latency_ms = int((time.perf_counter() - call.started) * 1000)
    if error is not None:
        record.result = {"error": type(error).__name__, "message": str(error)[:500]}
    else:
        try:
            record.result = _result(result, text)
        except Exception as exc:  # as in ``begin``
            record.result = {"undescribed": type(exc).__name__}
        usage = getattr(result, "usage", None) if result is not None else None
        if isinstance(usage, Mapping):
            record.tokens_in = _int(usage.get("prompt_tokens", usage.get("input_tokens")))
            record.tokens_out = _int(usage.get("completion_tokens", usage.get("output_tokens")))
    label = _LABEL.get()
    if label is not None and not label.closed:
        label.pending.append(record)
    else:
        _emit(record)


def streamed(call: _Call | None, chunks: Iterator[Any]) -> Iterator[Any]:
    """A streamed reply passed through; stage 2 is recorded when the stream ends, raises or is closed, with the
    text of the chunks the caller read."""
    read: list[str] = []
    try:
        for chunk in chunks:
            content = getattr(chunk, "content", chunk if isinstance(chunk, str) else "")
            if isinstance(content, str):
                read.append(content)
            yield chunk
    except BaseException as exc:
        finish(call, error=exc if isinstance(exc, Exception) else None, text="".join(read))
        raise
    finish(call, text="".join(read))


# --- sinks ------------------------------------------------------------------------------------------------------

_SINKS: list[Callable[[ModelCallRecord], None]] = []
_COUNTERS: list[list[int]] = []
_LOCK = threading.Lock()


def add_sink(sink: Callable[[ModelCallRecord], None]) -> None:
    with _LOCK:
        _SINKS.append(sink)


def remove_sink(sink: Callable[[ModelCallRecord], None]) -> None:
    with _LOCK:
        if sink in _SINKS:
            _SINKS.remove(sink)


def _count_call() -> None:
    with _LOCK:
        for counter in _COUNTERS:
            counter[0] += 1


def _emit(record: ModelCallRecord) -> None:
    for sink in list(_SINKS):
        try:
            sink(record)
        except Exception:  # a recorder never fails the call it records

            logging.getLogger(__name__).warning("rpg_model_record_sink_failed", exc_info=True)


class RecordingIncomplete(AssertionError):
    """A gate's model calls and its records differ: a call was not recorded."""


@dataclass
class RequiredRecording:
    records: list[ModelCallRecord] = field(default_factory=list)
    counter: list[int] = field(default_factory=lambda: [0])

    @property
    def calls(self) -> int:
        return self.counter[0]


@contextmanager
def recording_required(*, settle_s: float = 0.0) -> Iterator[RequiredRecording]:
    """A gate's recording: every call through the wrapper is counted, inside a turn or not, and at the end the
    records must equal the count (``RecordingIncomplete`` otherwise). A call still running on another thread (a held
    reply, a job) is given ``settle_s`` to end."""
    recording = RequiredRecording()
    arrived = threading.Condition()

    def sink(record: ModelCallRecord) -> None:
        with arrived:
            recording.records.append(record)
            arrived.notify_all()

    with _LOCK:
        _COUNTERS.append(recording.counter)
    add_sink(sink)
    try:
        yield recording
        with arrived:
            arrived.wait_for(lambda: len(recording.records) >= recording.calls, timeout=settle_s)
    finally:
        remove_sink(sink)
        with _LOCK:
            _COUNTERS.remove(recording.counter)
    if len(recording.records) != recording.calls:
        raise RecordingIncomplete(f"{recording.calls} model calls, {len(recording.records)} records")


@contextmanager
def prompts_written_to(directory: str | Path, *, case: str = "", settle_s: float = 0.0) -> Iterator[RequiredRecording]:
    """A gate's ``--prompts DIR``: each record written whole as JSON under ``directory`` (in ``case``'s folder),
    numbered in the order they were handed on. Recording is required inside it."""
    folder = Path(directory) / _safe(case) if case else Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    written = [0]
    lock = threading.Lock()

    def sink(record: ModelCallRecord) -> None:
        with lock:
            written[0] += 1
            number = written[0]
        path = folder / f"{number:04d}-{_safe(record.kind)}.json"
        path.write_text(json.dumps(record.as_dict(), ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    add_sink(sink)
    try:
        with recording_required(settle_s=settle_s) as recording:
            yield recording
    finally:
        remove_sink(sink)


# --- shapes -----------------------------------------------------------------------------------------------------

def _cover(parts: Sequence[Part], messages: Any) -> str:
    """What the parts join to: ``all messages``, one ``message`` of them, or neither (``differs``: the caller, or the
    structured-output gateway, changed the prompt after it was assembled). The whole request stands beside them."""
    joined = "".join(part.text for part in parts).strip()
    texts = [str(row.get("content") or "") for row in messages if isinstance(row, Mapping)] if isinstance(
        messages, list) else []
    if joined == "".join(texts).strip():
        return "all messages"
    return "message" if any(joined == text.strip() for text in texts) else "differs"


def _rows(messages: Any) -> bool:
    return isinstance(messages, (list, tuple)) and all(not isinstance(row, (str, bytes)) for row in messages)


def _message(row: Any) -> dict[str, Any]:
    get = row.get if isinstance(row, Mapping) else (lambda key, default=None: getattr(row, key, default))
    content = get("content", "")
    message: dict[str, Any] = {"role": str(get("role", "") or ""),
                               "content": content if isinstance(content, str) else _plain(content)}
    for key in ("name", "tool_call_id"):
        if get(key, None):
            message[key] = str(get(key))
    if get("tool_calls", None):
        message["tool_calls"] = _plain(get("tool_calls"))
    if get("per_turn", False):
        message["per_turn"] = True
    images = get("vision_images", None)
    if images:
        message["images"] = len(images)  # how many pictures, never their bytes
    return message


def _result(result: Any, text: str | None) -> dict[str, Any]:
    if text is not None:
        return {"content": text}
    if isinstance(result, str):
        return {"content": result}
    if isinstance(result, Mapping):
        return {"content": _plain(result.get("content", result))}
    row: dict[str, Any] = {"content": getattr(result, "content", None) if result is not None else None}
    for key in ("model", "finish_reason", "thinking", "reasoning", "tool_calls"):
        value = getattr(result, key, None)
        if value:
            row[key] = _plain(value)
    if row["content"] is None and result is not None:
        row["content"] = str(result)[:2000]
    return row


def _plain(value: Any, depth: int = 0) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if depth > 8:
        return str(value)[:200]
    if isinstance(value, Mapping):
        return {str(key): _plain(item, depth + 1) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(item, depth + 1) for item in value]
    dump = getattr(value, "model_json_schema", None) or getattr(value, "model_dump", None)
    if not callable(dump):
        return type(value).__name__
    try:
        return _plain(dump(), depth + 1)
    except Exception as exc:  # a value that cannot describe itself is recorded by its type
        return f"{type(value).__name__} ({type(exc).__name__})"


def _int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(name))[:80] or "call"
