import json
import re
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.platform.chat import ChatMessage, ChatSession
from app.platform.chat import live_chat_speculation as speculation
from app.platform.live_voice.chat_integration import create_live_voice_chat_port
from app.providers import service as provider_service
from tests.support.routers import include_router_registrar


class _FakeProvider:
    def chat_completion(self, **_kwargs):
        return iter(
            [
                SimpleNamespace(content="Hello ", model="fake", usage=None),
                SimpleNamespace(content="there.", model="fake", usage=None),
            ]
        )


class _FakeStore:
    def __init__(self) -> None:
        self.live_voice_chat_port = create_live_voice_chat_port()
        self.begin_calls = 0
        self.complete_calls = 0
        self.get_session_calls = 0
        self.last_request = None
        self.last_metadata = None
        self.last_prompt_metadata = None
        self.session = ChatSession(
            id="session-1",
            title="Speculation",
            provider_id="fake-provider",
            model_id="fake-model",
            created_at="2026-08-02T00:00:00+00:00",
            updated_at="2026-08-02T00:00:00+00:00",
        )

    def get_session(self, session_id: str):
        self.get_session_calls += 1
        return self.session if session_id == self.session.id else None
    def build_provider_prompt(self, _session, user_message, _context_items):
        self.last_prompt_metadata = dict(user_message.metadata)
        rendered = SimpleNamespace(
            messages=[SimpleNamespace(role="user", content=user_message.content)]
        )
        return SimpleNamespace(sources=[]), rendered

    def begin_user_message(self, session_id, request):
        assert session_id == self.session.id
        self.begin_calls += 1
        self.last_request = request
        message = ChatMessage(
            id="accepted-user",
            role="user",
            content=request.content,
            created_at="2026-08-02T00:00:01+00:00",
        )
        return self.session, message

    def complete_streamed_reply(self, session_id, user_message_id, content, metadata):
        assert session_id == self.session.id
        assert user_message_id == "accepted-user"
        assert metadata["speculative_generation"] is True
        self.complete_calls += 1
        self.last_metadata = metadata
        self.session.messages = [
            ChatMessage(
                id="accepted-user",
                role="user",
                content="Tell me a story",
                created_at="2026-08-02T00:00:01+00:00",
            ),
            ChatMessage(
                id="accepted-assistant",
                role="assistant",
                content=content,
                created_at="2026-08-02T00:00:02+00:00",
                metadata=metadata,
            ),
        ]
        return self.session


def test_session_singleflight_registry_is_bounded_expiring_and_invalidatable(monkeypatch):
    monkeypatch.setattr(speculation, "_MAX_SESSION_LOADS", 2)
    monkeypatch.setattr(speculation, "_SESSION_LOAD_TTL_SECONDS", 5.0)
    speculation.clear_live_speculation_session_cache()

    with speculation._SPECULATION_LOCK:
        first, owns_first = speculation._session_load_locked("session-a", 10.0)
        second, owns_second = speculation._session_load_locked("session-b", 10.0)
        third, owns_third = speculation._session_load_locked("session-c", 10.0)
    assert owns_first and owns_second and owns_third
    assert first.event.is_set()
    assert len(speculation._SESSION_LOADS) == 2

    with speculation._SPECULATION_LOCK:
        fourth, owns_fourth = speculation._session_load_locked("session-d", 16.0)
    assert owns_fourth
    assert second.event.is_set()
    assert third.event.is_set()
    assert len(speculation._SESSION_LOADS) == 1

    speculation.clear_live_speculation_session_cache()
    assert not speculation._SESSION_LOADS
    assert fourth.event.is_set()


def _event_payloads(body: str) -> list[dict]:
    payloads = []
    for block in body.split("\n\n"):
        line = next(
            (line for line in block.splitlines() if line.startswith("data: ")),
            None,
        )
        if line:
            payloads.append(json.loads(line[6:]))
    return payloads


def test_transcript_compatibility_is_strict_about_words() -> None:
    assert speculation.transcripts_are_compatible(
        "Tell me a story",
        "tell me a story!",
    )
    assert not speculation.transcripts_are_compatible(
        "Tell me a story",
        "Tell me the story",
    )
    assert speculation.transcript_is_speculation_safe("Hello")
    assert not speculation.transcript_is_speculation_safe("Hi")
    assert not speculation.transcript_is_speculation_safe(
        "Wait, no I mean tell me a story"
    )


def test_a_speculative_turn_on_claude_is_a_live_turn(monkeypatch) -> None:
    speculation.clear_live_speculation_session_cache()
    calls: list[dict] = []

    class _LiveTurnProvider(_FakeProvider):
        provider_name = "claude_cli"

        def chat_completion(self, **kwargs):
            calls.append(kwargs)
            return super().chat_completion(**kwargs)

    class _Store(_FakeStore):
        def build_provider_prompt(self, _session, user_message, _context_items):
            rendered = SimpleNamespace(messages=[
                SimpleNamespace(role="system", content="Likes tea.", per_turn=True),
                SimpleNamespace(role="user", content=user_message.content, per_turn=False),
            ])
            return SimpleNamespace(sources=[]), rendered

    store = _Store()
    monkeypatch.setattr(provider_service, "get_provider", lambda _provider_id: _LiveTurnProvider())
    app = FastAPI()
    include_router_registrar(app, speculation.register_live_chat_speculation_routes, chat_store_factory=lambda: store)

    response = TestClient(app).post(
        "/api/live/speculation/sessions/session-1/stream",
        json={"content": "Tell me a story", "segment_id": "segment-1", "source_sequence": 0},
    )

    assert response.status_code == 200
    (call,) = calls
    assert call["live_turn"] is True
    assert [message.per_turn for message in call["messages"]] == [True, False]


def test_generation_has_no_persistence_until_final_accept(monkeypatch) -> None:
    speculation.clear_live_speculation_session_cache()
    store = _FakeStore()
    monkeypatch.setattr(
        provider_service,
        "get_provider",
        lambda _provider_id: _FakeProvider(),
    )
    app = FastAPI()
    include_router_registrar(
        app,
        speculation.register_live_chat_speculation_routes,
        chat_store_factory=lambda: store,
    )
    client = TestClient(app)

    stream_response = client.post(
        "/api/live/speculation/sessions/session-1/stream",
        json={
            "content": "Tell me a story",
            "segment_id": "segment-1",
            "source_sequence": 0,
        },
    )
    assert stream_response.status_code == 200
    payloads = _event_payloads(stream_response.text)
    started = next(
        payload for payload in payloads if payload.get("type") == "speculation_started"
    )
    generation_id = started["generation_id"]
    assert stream_response.headers["x-omnix-speculation-generation-id"] == generation_id
    assert stream_response.headers["x-omnix-speculation-provider-id"] == "fake-provider"
    assert stream_response.headers["x-omnix-speculation-model-id"] == "fake-model"
    assert stream_response.headers["x-accel-buffering"] == "no"
    assert "no-store" in stream_response.headers["cache-control"]
    assert len(stream_response.text) >= speculation._SPECULATION_PREAMBLE_CHARS
    assert started["provider_id"] == "fake-provider"
    assert started["model_id"] == "fake-model"
    assert "".join(
        payload.get("text", "")
        for payload in payloads
        if payload.get("type") == "text_chunk"
    ) == "Hello there.", stream_response.text
    assert store.last_prompt_metadata["side_effects_allowed"] is False
    assert store.last_prompt_metadata["tools_allowed"] is False
    assert store.last_prompt_metadata["memory_writes_allowed"] is False
    assert store.last_prompt_metadata["user_turn_id"].startswith("voice-user-turn:spec-")
    assert store.last_prompt_metadata["speech_segment_id"] == "voice-segment:segment-1"
    assert store.get_session_calls == 1
    assert store.begin_calls == 0
    assert store.complete_calls == 0

    mismatch = client.post(
        f"/api/live/speculation/sessions/session-1/{generation_id}/accept",
        json={"final_text": "Tell me the story"},
    )
    assert mismatch.status_code == 409
    assert store.begin_calls == 0

    offloaded_functions: list[str] = []
    original_to_thread = speculation.asyncio.to_thread

    async def tracked_to_thread(function, /, *args, **kwargs):
        offloaded_functions.append(getattr(function, "__name__", "unknown"))
        return await original_to_thread(function, *args, **kwargs)

    monkeypatch.setattr(speculation.asyncio, "to_thread", tracked_to_thread)
    accepted = client.post(
        f"/api/live/speculation/sessions/session-1/{generation_id}/accept",
        json={
            "final_text": "tell me a story!",
            "user_turn_id": "voice-user-turn:test-1",
            "speech_segment_id": "voice-segment:test-1",
            "live_voice_turn_id": "voice-turn:test-1",
        },
    )
    assert accepted.status_code == 200
    assert accepted.json()["content"] == "Hello there."
    assert store.begin_calls == 1
    assert store.complete_calls == 1
    assert offloaded_functions[-2:] == [
        "begin_user_message",
        "complete_streamed_reply",
    ]
    assert store.last_request.user_turn_id == "voice-user-turn:test-1"
    assert store.last_request.speech_segment_id == "voice-segment:test-1"
    assert store.last_metadata["live_voice_turn_id"] == "voice-turn:test-1"
    assert re.fullmatch(r"spec-[0-9a-f]{32}", generation_id)


def test_a_shared_cameras_early_reply_takes_the_glance_and_keeps_its_description(monkeypatch) -> None:
    # Camera share: the early reply is written with the glance's description, and accepting it keeps the description
    # on the person's message like a turn does.
    from app.platform.chat.camera_glance import begin_glance, camera_share_look, reset_camera_glances_for_tests
    from tests.chat.test_live_call_camera import IMAGE, LOCAL, FakeVision

    speculation.clear_live_speculation_session_cache()
    reset_camera_glances_for_tests()
    contexts: list[list[dict]] = []
    recorded: list[dict] = []

    class _Store(_FakeStore):
        def build_provider_prompt(self, session, user_message, context_items):
            contexts.append(list(context_items))
            return super().build_provider_prompt(session, user_message, context_items)

        def update_user_message_metadata(self, *, session_id, message_id, metadata):
            recorded.append({"session_id": session_id, "message_id": message_id, **metadata})

    store = _Store()
    monkeypatch.setattr(provider_service, "get_provider", lambda _provider_id: _FakeProvider())
    app = FastAPI()
    include_router_registrar(app, speculation.register_live_chat_speculation_routes, chat_store_factory=lambda: store)
    client = TestClient(app)
    try:
        begin_glance("session-1", IMAGE, client_factory=lambda: FakeVision(reply="They are waving."),
                     assistant_settings=lambda: LOCAL)
        assert camera_share_look("session-1", wait_seconds=2).snapshot is not None

        shared = client.post(
            "/api/live/speculation/sessions/session-1/stream",
            json={"content": "Can you see me now", "segment_id": "segment-1", "source_sequence": 0,
                  "camera_shared": True},
        )
        unshared = client.post(
            "/api/live/speculation/sessions/session-1/stream",
            json={"content": "Tell me a story", "segment_id": "segment-2", "source_sequence": 0},
        )
        assert shared.status_code == 200 and unshared.status_code == 200
        generation_id = shared.headers["x-omnix-speculation-generation-id"]
        accepted = client.post(
            f"/api/live/speculation/sessions/session-1/{generation_id}/accept",
            json={"final_text": "can you see me now"},
        )
    finally:
        reset_camera_glances_for_tests()

    assert accepted.status_code == 200
    assert [item["content"] for item in contexts[0]] == ["They are waving."]
    assert contexts[1] == []
    # The web reuses the early reply only after the camera event says it saw: sent before any text.
    shared_events = [payload.get("type") for payload in _event_payloads(shared.text)]
    camera_event = next(payload for payload in _event_payloads(shared.text) if payload.get("type") == "camera")
    assert camera_event["looking"] is False
    assert shared_events.index("camera") < shared_events.index("text_chunk")
    assert "camera" not in [payload.get("type") for payload in _event_payloads(unshared.text)]
    (snapshot,) = recorded
    assert snapshot["message_id"] == "accepted-user"
    assert snapshot["camera_snapshot"]["description"] == "They are waving."


def test_an_early_reply_written_while_the_picture_is_described_says_so(monkeypatch) -> None:
    # No view yet and a glance still being described: the camera event says looking, so the web does not reuse
    # this reply and the final turn, a moment later, can see what it could not.
    from app.platform.chat.camera_glance import CameraShareLook

    speculation.clear_live_speculation_session_cache()
    looks: list[str] = []

    def _pending(session_id, *, wait_seconds):
        looks.append(session_id)
        return CameraShareLook([{"source_id": "camera", "title": "t", "content": "looking"}], None, True)

    monkeypatch.setattr(speculation, "camera_share_look", _pending)
    monkeypatch.setattr(provider_service, "get_provider", lambda _provider_id: _FakeProvider())
    app = FastAPI()
    include_router_registrar(app, speculation.register_live_chat_speculation_routes, chat_store_factory=_FakeStore)
    client = TestClient(app)

    response = client.post(
        "/api/live/speculation/sessions/session-1/stream",
        json={"content": "Can you see me now", "segment_id": "segment-1", "source_sequence": 0, "camera_shared": True},
    )

    assert response.status_code == 200
    assert looks == ["session-1"]
    camera_event = next(payload for payload in _event_payloads(response.text) if payload.get("type") == "camera")
    assert camera_event["looking"] is True


def _post_early_reply(store, **request):
    app = FastAPI()
    include_router_registrar(app, speculation.register_live_chat_speculation_routes, chat_store_factory=lambda: store)
    return TestClient(app).post(
        "/api/live/speculation/sessions/session-1/stream",
        json={"content": "Did you see that", "segment_id": "segment-1", "source_sequence": 0, **request},
    )


def test_no_early_reply_while_the_calls_model_looks_at_the_shared_screen_itself(monkeypatch) -> None:
    # A game call (2026-11-29): four of five replies were early ones, written without the frames the turn shows the
    # model, and none mentioned the game.
    from app.platform.chat import live_chat_speculation_handshake as handshake
    from app.platform.chat import live_chat_speculation_inline_stream as inline_stream

    speculation.clear_live_speculation_session_cache()
    sees = {"value": True}
    monkeypatch.setattr(speculation, "call_reply_sees_screen", lambda _store: sees["value"])
    monkeypatch.setattr(provider_service, "get_provider", lambda _provider_id: _FakeProvider())

    refused = _post_early_reply(_FakeStore(), screen_shared=True)
    unshared = _post_early_reply(_FakeStore())
    sees["value"] = False
    described = _post_early_reply(_FakeStore(), screen_shared=True)

    assert refused.status_code == 409
    assert refused.json()["detail"] == "speculation_sees_screen"
    assert unshared.status_code == 200 and described.status_code == 200
    # The other two routes that start one refuse it the same way.
    for module in (handshake, inline_stream):
        source = open(module.__file__, encoding="utf-8").read()
        assert "refuse_speculation_seeing_screen(store, request)" in source


def test_an_early_reply_with_the_screen_shared_keeps_to_two_sentences(monkeypatch) -> None:
    from app.platform.chat.camera_glance import CameraShareLook

    speculation.clear_live_speculation_session_cache()
    closed: list[bool] = []

    class _TalkativeProvider:
        def chat_completion(self, **_kwargs):
            try:
                for text in ["Nice dodge! ", "That ship ", "is down. ", "Now head left. ", "Then right."]:
                    yield SimpleNamespace(content=text, model="fake", usage=None)
            finally:
                closed.append(True)

    monkeypatch.setattr(speculation, "call_reply_sees_screen", lambda _store: False)
    monkeypatch.setattr(
        speculation,
        "screen_share_look",
        lambda _session_id, *, wait_seconds: CameraShareLook(
            [{"source_id": "screen", "title": "Screen", "content": "A space shooter."}], None, False,
        ),
    )
    monkeypatch.setattr(provider_service, "get_provider", lambda _provider_id: _TalkativeProvider())

    shared = _post_early_reply(_FakeStore(), screen_shared=True)

    assert shared.status_code == 200
    spoken = "".join(p["text"] for p in _event_payloads(shared.text) if p.get("type") == "text_chunk")
    assert spoken.strip() == "Nice dodge! That ship is down."
    assert closed == [True]


def test_primed_session_avoids_speculation_reload(monkeypatch) -> None:
    speculation.clear_live_speculation_session_cache()
    store = _FakeStore()
    speculation.prime_live_speculation_session(store.session)
    monkeypatch.setattr(
        provider_service,
        "get_provider",
        lambda _provider_id: _FakeProvider(),
    )
    app = FastAPI()
    include_router_registrar(
        app,
        speculation.register_live_chat_speculation_routes,
        chat_store_factory=lambda: store,
    )
    client = TestClient(app)

    response = client.post(
        "/api/live/speculation/sessions/session-1/stream",
        json={
            "content": "Tell me a story",
            "segment_id": "segment-primed",
            "source_sequence": 0,
        },
    )

    assert response.status_code == 200
    assert store.get_session_calls == 0
    assert any(
        payload.get("type") == "text_chunk"
        for payload in _event_payloads(response.text)
    )
