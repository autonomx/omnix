from __future__ import annotations

from app.platform.chat import assistant_turns, delivery_sync
from app.platform.chat.assistant_turns import AssistantTurnCoordinator, AssistantTurnRecord
from app.platform.chat.models import ChatMessage, MessageContentPurpose, project_message_content


def _coordinator(tmp_path, monkeypatch) -> tuple[AssistantTurnCoordinator, list[AssistantTurnRecord]]:
    coordinator = AssistantTurnCoordinator(tmp_path / "turns.json")
    synced: list[AssistantTurnRecord] = []
    monkeypatch.setattr(assistant_turns, "default_assistant_turn_coordinator", lambda database=None: coordinator)
    monkeypatch.setattr(delivery_sync, "sync_delivery_metadata", lambda record: synced.append(record) or True)
    return coordinator, synced


def _checkpoint(**extra: object) -> dict[str, object]:
    return {
        "generated_phrase_count": 4,
        "audio_delivered_phrase_count": 1,
        "audio_played_samples": 24_000,
        "visual_delivered_text_end": 20,
        "context_delivered_text_end": 20,
        **extra,
    }


def test_checkpoint_without_turn_id_finds_the_turn_by_chat_and_user_turn(tmp_path, monkeypatch) -> None:
    coordinator, synced = _coordinator(tmp_path, monkeypatch)
    record = coordinator.start(session_id="chat:1", user_message_id="m1", user_turn_id="turn-1")

    delivery_sync.persist_live_voice_delivery(
        _checkpoint(assistant_turn_id=None, session_id="chat:1", user_turn_id="turn-1", audio_interrupted_phrase_index=1)
    )

    assert [item.assistant_turn_id for item in synced] == [record.assistant_turn_id]
    assert synced[0].audio_interrupted_phrase_index == 1
    assert synced[0].context_delivered_text_end == 20


def test_checkpoint_naming_no_turn_is_dropped(tmp_path, monkeypatch) -> None:
    coordinator, synced = _coordinator(tmp_path, monkeypatch)
    coordinator.start(session_id="chat:1", user_message_id="m1", user_turn_id="turn-1")

    delivery_sync.persist_live_voice_delivery(_checkpoint(session_id="chat:1", user_turn_id="turn-other"))
    delivery_sync.persist_live_voice_delivery(_checkpoint(user_turn_id="turn-1"))

    assert synced == []


def test_a_reply_stopped_with_phrases_unplayed_is_marked_interrupted() -> None:
    stopped = AssistantTurnRecord(
        assistant_turn_id="t1",
        session_id="chat:1",
        user_message_id="m1",
        user_turn_id="turn-1",
        audio_interrupted_phrase_index=1,
        context_delivered_text_end=20,
        visual_delivered_text_end=20,
    )
    played = stopped.model_copy(update={"audio_interrupted_phrase_index": None})

    assert delivery_sync._metadata(stopped)["delivery_status"] == "interrupted"
    assert "delivery_status" not in delivery_sync._metadata(played)


def test_history_keeps_only_the_heard_part_of_a_stopped_reply() -> None:
    record = AssistantTurnRecord(
        assistant_turn_id="t1",
        session_id="chat:1",
        user_message_id="m1",
        user_turn_id="turn-1",
        audio_interrupted_phrase_index=1,
        context_delivered_text_end=len("Nice shot, really."),
        visual_delivered_text_end=len("Nice shot, really."),
    )
    message = ChatMessage(
        id="a1",
        created_at="2026-11-28T07:46:00Z",
        role="assistant",
        content="Nice shot, really. Now watch the left flank before they push.",
        metadata={"assistant_turn_id": "t1", **delivery_sync._metadata(record)},
    )

    assert project_message_content(message, MessageContentPurpose.MODEL) == "Nice shot, really."
