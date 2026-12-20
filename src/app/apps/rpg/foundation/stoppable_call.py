"""One streamed model call that can be stopped at any moment, also before its first word (npc-chatter.md, 8).

The stream is read on a thread of its own, so the caller never waits for a provider that is slow to say anything: a
stop returns at once. How the provider itself is stopped depends on it: LM Studio closes its stream on the token, a
command line's process is ended by the call's own owner (never anyone else's), and any other stream is closed as soon
as its next piece comes. What the service went on writing after that may still be charged for, which is why the caller
counts a cut-off call in full.
"""
from __future__ import annotations

import contextvars
import logging
import queue
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app.providers.base import ChatMessage, provider_turn_owner
from app.runtime.cancellation import CancellationToken

logger = logging.getLogger(__name__)
_END = object()


@dataclass
class StoppableReply:
    """What came back: the text so far, why it ended, and the provider's own figures where it gave any."""

    text: str = ""
    ended: Literal["done", "stopped", "timeout"] = "done"
    called: bool = False  # whether the request was sent: one stopped before it costs nothing
    finish_reason: str = ""
    usage: dict[str, int] = field(default_factory=dict)  # prompt_tokens and completion_tokens, when known
    first_word_seconds: float | None = None
    seconds: float = 0.0


def _read(provider: Any, messages: Sequence[ChatMessage], options: Mapping[str, Any], owner: str,
          cancel: CancellationToken, out: "queue.Queue[Any]") -> None:
    stream = None
    try:
        with provider_turn_owner(owner):
            stream = provider.chat_completion(messages=list(messages), stream=True, **options)
            for chunk in stream:
                if cancel.cancelled:
                    break
                out.put(chunk)
    except Exception as exc:  # noqa: BLE001 - handed to the caller, who may have stopped listening
        out.put(exc)
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            try:
                close()
            except Exception:  # noqa: BLE001
                logger.debug("rpg_stoppable_stream_close_failed", exc_info=True)
        out.put(_END)


def stoppable_call(provider: Any, messages: Sequence[ChatMessage], *, owner: str, cancel: CancellationToken,
                   timeout_s: float, options: Mapping[str, Any] | None = None) -> StoppableReply:
    """Make the call and read it to its end, its stop or its limit. Raises what the provider raised."""
    from app.providers.catalog import CANCELLATION, LOCAL_DEVICE, provider_supports

    reply = StoppableReply()
    if cancel.cancelled:
        reply.ended = "stopped"
        return reply
    given = {"request_timeout_seconds": float(timeout_s), **dict(options or {})}
    if provider_supports(provider, LOCAL_DEVICE):  # thinking would use up a short answer before its first word
        given |= {"thinking": False, "chat_template_kwargs": {"enable_thinking": False}}
    inner = CancellationToken()  # ours alone, so running out of time isn't mistaken for being stopped
    if provider_supports(provider, CANCELLATION):
        given["cancel"] = inner
    out: "queue.Queue[Any]" = queue.Queue()
    started = time.monotonic()
    context = contextvars.copy_context()
    reader = threading.Thread(target=context.run, args=(_read, provider, messages, given, owner, inner, out),
                              name="rpg-stoppable-call", daemon=True)
    unregister = cancel.on_cancel(lambda: out.put(_END))
    reply.called = True
    reader.start()
    ended_by_itself = False
    try:
        while True:
            left = timeout_s - (time.monotonic() - started)
            try:
                item = out.get(timeout=max(0.0, left)) if left > 0 else _timed_out()
            except queue.Empty:
                reply.ended = "timeout"
                break
            if cancel.cancelled:
                reply.ended = "stopped"
                break
            if item is _END:
                ended_by_itself = True
                break
            if isinstance(item, Exception):
                ended_by_itself = True
                raise item
            _take(reply, item, started)
        return reply
    finally:
        unregister()
        reply.seconds = round(time.monotonic() - started, 3)
        if not ended_by_itself:
            _stop(provider, owner, inner)


def _timed_out() -> Any:
    raise queue.Empty


def _take(reply: StoppableReply, chunk: Any, started: float) -> None:
    text = str(getattr(chunk, "content", "") or "")
    if text:
        if reply.first_word_seconds is None:
            reply.first_word_seconds = round(time.monotonic() - started, 3)
        reply.text += text
    if getattr(chunk, "finish_reason", None):
        reply.finish_reason = str(chunk.finish_reason)
    usage = getattr(chunk, "usage", None)
    if isinstance(usage, Mapping):
        for key in ("prompt_tokens", "completion_tokens"):
            if isinstance(usage.get(key), int) and not isinstance(usage.get(key), bool):
                reply.usage[key] = int(usage[key])


def _stop(provider: Any, owner: str, inner: CancellationToken) -> None:
    """End the provider's side on a thread of its own: closing a connection may take a moment, and nobody waits."""
    def run() -> None:
        inner.cancel()
        stop = getattr(provider, "cancel_active_request", None)
        if callable(stop):
            try:
                stop(owner)  # this call's own process, never every call the server is making
            except Exception:  # noqa: BLE001
                logger.warning("rpg_stoppable_call_cancel_failed", exc_info=True)

    threading.Thread(target=run, name="rpg-stoppable-stop", daemon=True).start()


__all__ = ["StoppableReply", "stoppable_call"]
