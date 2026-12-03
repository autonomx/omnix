from app.platform.chat import ChatMessage, ChatSessionStore, CreateChatSessionRequest
from app.platform.chat.research_citations import validate_completed_research_reply
from app.platform.research.api import ChatResearchAdapter
import pytest

# Uses the PostgreSQL-backed runtime; runs in the test-postgres job.
pytestmark = pytest.mark.postgres


def test_completed_quick_reply_persists_validation_and_manifest(tmp_path) -> None:
    store = ChatSessionStore(tmp_path / "chat.json")
    session = store.create_session(CreateChatSessionRequest(title="Research"))
    user = ChatMessage(
        id="msg:user",
        role="user",
        content="What changed?",
        created_at="2026-07-06T00:00:00Z",
    )
    assistant = ChatMessage(
        id="msg:assistant",
        role="assistant",
        content="The release changed today [S1].",
        created_at="2026-07-06T00:00:01Z",
    )
    session.messages.extend((user, assistant))
    session.message_count = len(session.messages)
    store._save_session(session)  # noqa: SLF001 - persistence fixture

    context_items = [
        {
            "source_id": "web_search",
            "title": "[S1] Release",
            "content": "Citation label: [S1].",
            "url": "https://example.test/release",
            "metadata": {
                "citation_label": "S1",
                "source_record_id": "source:one",
                "snapshot_id": "snapshot:one",
                "source_manifest_id": "manifest:one",
            },
        }
    ]
    # Research supplies the citation rendering through chat's CHAT_RESEARCH port.
    updated = validate_completed_research_reply(
        store, session.id, user.id, context_items, render=ChatResearchAdapter().render_cited_reply,
    )

    assert updated is not None
    saved = updated.messages[-1]
    assert saved.metadata["research_mode"] == "quick"
    assert saved.metadata["research_status"] == "completed"
    assert saved.metadata["source_manifest_id"] == "manifest:one"
    assert saved.metadata["citation_validation"]["valid"] is True
    assert "Research validation note" not in saved.content  # its citations hold: no note for the reader
    assert "structured_output_unavailable" in saved.metadata["citation_validation"]["warnings"]


def test_a_reply_routed_to_an_agent_is_not_checked_against_web_sources(tmp_path) -> None:
    # A chat with quick research on asked for today's email; the agent's Gmail summary was stamped with a
    # "could not be linked to the retrieved source labels" note from the web search run for the chat's setting.
    store = ChatSessionStore(tmp_path / "chat.json")
    session = store.create_session(CreateChatSessionRequest(title="Mail"))
    user = ChatMessage(id="msg:user", role="user", content="Summarize today's email",
                       created_at="2026-11-29T00:00:00Z")
    reply = "You have two emails today: an invoice and a meetup reminder."
    assistant = ChatMessage(id="msg:assistant", role="assistant", content=reply, created_at="2026-11-29T00:00:01Z",
                            metadata={"request_mode": {"mode": "agent", "source": "classifier", "priority": 1}})
    session.messages.extend((user, assistant))
    session.message_count = len(session.messages)
    store._save_session(session)  # noqa: SLF001 - persistence fixture
    context_items = [{"source_id": "web_search", "title": "[S1] Page", "content": "Citation label: [S1].",
                      "metadata": {"citation_label": "S1", "source_manifest_id": "manifest:one"}}]

    updated = validate_completed_research_reply(
        store, session.id, user.id, context_items, render=ChatResearchAdapter().render_cited_reply,
    )

    assert updated is not None
    saved = updated.messages[-1]
    assert saved.content == reply
    assert "research_mode" not in saved.metadata
