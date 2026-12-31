"""A model call that can be stopped at any moment (npc-chatter.md, 8): at once, before its first word too, and
without touching anyone else's call."""
from __future__ import annotations

import threading
import time

import pytest

from app.apps.rpg.foundation.stoppable_call import stoppable_call
from app.providers.base import ChatMessage, ChatResponse, current_turn_owner
from app.runtime.cancellation import CancellationToken
from tests.support.waiting import wait_until

MESSAGES = [ChatMessage(role="user", content="hello")]


class _Provider:
    """A command line's shape: a process per owner, ended by ``cancel_active_request(owner)``."""

    provider_name = "claude_cli"

    def __init__(self, *, pieces=("A: Mm.\n", "B: Aye."), wait: float = 0.0, error: Exception | None = None) -> None:
        self.pieces, self.wait, self.error = pieces, wait, error
        self.ended: list[str | None] = []
        self.options: dict = {}
        self.running: dict[str | None, threading.Event] = {}

    def chat_completion(self, messages, stream=False, **options):
        self.options = options
        owner = current_turn_owner()
        stop = self.running[owner] = threading.Event()

        def run():
            stop.wait(self.wait)
            if self.error:
                raise self.error
            for piece in self.pieces:
                yield ChatResponse(content=piece, model="m")
            yield ChatResponse(content="", model="m", finish_reason="stop",
                               usage={"prompt_tokens": 900, "completion_tokens": 40})
        return run()

    def cancel_active_request(self, owner=None):
        self.ended.append(owner)
        self.running[owner].set()
        return True


def test_a_call_read_to_its_end_gives_its_text_its_tokens_and_why_it_ended() -> None:
    provider = _Provider()
    reply = stoppable_call(provider, MESSAGES, owner="chatter:1", cancel=CancellationToken(), timeout_s=5)
    assert (reply.text, reply.ended, reply.finish_reason) == ("A: Mm.\nB: Aye.", "done", "stop")
    assert reply.usage == {"prompt_tokens": 900, "completion_tokens": 40} and reply.called
    assert provider.ended == []


def test_a_stop_before_the_first_word_returns_at_once_and_ends_only_its_own_call() -> None:
    provider, cancel = _Provider(wait=30), CancellationToken()
    threading.Timer(0.1, cancel.cancel).start()
    started = time.monotonic()
    reply = stoppable_call(provider, MESSAGES, owner="chatter:1", cancel=cancel, timeout_s=20)
    assert time.monotonic() - started < 1.0
    assert reply.ended == "stopped" and reply.called
    assert wait_until(lambda: provider.ended, bool, timeout=5, interval=0.01) == ["chatter:1"]


def test_one_stopped_before_its_call_was_never_sent() -> None:
    provider, cancel = _Provider(), CancellationToken()
    cancel.cancel()
    reply = stoppable_call(provider, MESSAGES, owner="chatter:1", cancel=cancel, timeout_s=5)
    assert reply.ended == "stopped" and not reply.called and not provider.running


def test_running_out_of_time_is_not_being_stopped() -> None:
    provider = _Provider(wait=30)
    reply = stoppable_call(provider, MESSAGES, owner="chatter:1", cancel=CancellationToken(), timeout_s=0.1)
    assert reply.ended == "timeout"


def test_what_the_provider_raised_is_raised() -> None:
    with pytest.raises(ConnectionError):
        stoppable_call(_Provider(error=ConnectionError("down")), MESSAGES, owner="o", cancel=CancellationToken(), timeout_s=5)


def test_a_local_model_gets_the_token_and_no_thinking() -> None:
    provider = _Provider()
    provider.provider_name = "lmstudio"
    stoppable_call(provider, MESSAGES, owner="o", cancel=CancellationToken(), timeout_s=5)
    assert provider.options["thinking"] is False and isinstance(provider.options["cancel"], CancellationToken)
