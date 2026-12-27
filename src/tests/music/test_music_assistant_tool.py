"""The assistant's tool for making songs: when a request reaches it, that it asks first, and what it queues."""
from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest

from app.capabilities.registry import TOOL_DECLARATIONS, default_capability_registry
from app.platform.agent_runtime import semantic_task_parser
from app.platform.agent_runtime.evidence import compile_task_authority
from app.platform.agent_runtime.contracts import AgentRunSpec, ModelRef
from app.platform.agent_runtime.pi_runtime import PiAgentRuntime
from app.platform.agent_runtime.profiles import get_agent_profile
from app.platform.agent_runtime.semantic_task import SemanticOperation, SemanticTask, compile_semantic_task
from app.platform.assistant_tools.contracts import AssistantToolRequest
from app.platform.assistant_tools.gate import review_assistant_tool_request
from app.capabilities import executor
from app.persistence.tenant import LOCAL_USER_ID
from app.platform.music import assistant_tool, contracts, engines, offers, service
from app.platform.music.assistant_tool import MAKE_SONG, MusicTool
from app.runtime.ports import PortBinding, PortBindings, install_port_bindings, installed_port_bindings
from app.runtime.tenant_context import AGENT_RUN_ROLE, TenantContext, pop_tenant, push_tenant

ASK = "make a birthday song for Sam"
SONG = {"title": "Sam's Day", "style": "cheerful pop, piano, female voice", "lyrics": "[Chorus]\nHappy birthday, Sam",
        "length_seconds": 40}


@pytest.fixture
def offered(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("OMNIX_MUSIC_URL", "http://127.0.0.1:1")
    monkeypatch.delenv("OMNIX_MUSIC_ENABLED", raising=False)
    previous = installed_port_bindings()
    install_port_bindings(PortBindings.build([PortBinding(TOOL_DECLARATIONS, MusicTool(), owner="music")]))
    yield
    install_port_bindings(previous)


def task(kind: str, target: str = "music") -> SemanticTask:
    return SemanticTask(intent=ASK, operations=[SemanticOperation(kind=kind, target=target)], reason_code="song")


def request(proposal_id: str | None = "proposal-0001", **changes: Any) -> AssistantToolRequest:
    return AssistantToolRequest(tool_id="music", action_id=MAKE_SONG, session_id="chat-1", proposal_id=proposal_id,
                                input={**SONG, **changes})


def test_a_request_for_a_song_gets_that_one_tool(offered: None) -> None:
    read = compile_semantic_task(ASK, task("create"))
    assert (read.lane, read.profile_id, read.requires_clarification) == ("agent", "personal-assistant", False)
    issued = compile_task_authority(get_agent_profile("personal-assistant"), ASK, read.evidence_decision,
                                    semantic_action_intents=read.action_intents, allow_text_semantic_fallback=False)
    assert issued.required_external == (MAKE_SONG,)
    assert "music = making a new song" in semantic_task_parser._system_prompt()


def test_without_a_music_service_no_song_is_offered(offered: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMNIX_MUSIC_URL", "")
    assert "music = making a new song" not in semantic_task_parser._system_prompt()
    assert compile_semantic_task(ASK, task("create")).action_intents == []


def test_talk_about_music_is_only_talk(offered: None) -> None:
    for kind in ("explain", "compose", "read"):
        read = compile_semantic_task("what makes a good chorus?", task(kind))
        assert (read.lane, read.action_intents, read.requires_clarification) == ("chat", [], False)


def test_the_agent_is_told_the_names_of_the_fields(offered: None) -> None:
    spec = AgentRunSpec(run_id="run-song", task=ASK, profile="personal-assistant", external_capabilities=[MAKE_SONG],
                        model=ModelRef(provider_id="omnix", model_id="test"))
    prompt = PiAgentRuntime._initial_prompt(spec)
    assert f'use exactly these names: {{"{MAKE_SONG}": ' in prompt
    assert all(f'"{name}": ' in prompt for name in assistant_tool._FIELDS)
    without = PiAgentRuntime._initial_prompt(spec.model_copy(update={"external_capabilities": []}))
    assert "use exactly these names" not in without


def test_a_field_under_another_name_is_refused_by_name(offered: None) -> None:
    wrong = assistant_tool.make_song(request(prompt="happy", duration_seconds=60))
    assert wrong.error == "music_song_invalid"
    assert wrong.result_summary.startswith("A song has no duration_seconds, prompt. Its fields are: title, style, ")
    assert "needs its style" in assistant_tool.make_song(request(style=" ")).result_summary


def test_without_music_nothing_changes() -> None:
    assert default_capability_registry().get(MAKE_SONG) is None
    assert semantic_task_parser._system_prompt() == semantic_task_parser.SYSTEM_PROMPT_TEMPLATE.text
    read = compile_semantic_task(ASK, task("create"))
    assert (read.lane, read.action_intents, read.requires_clarification) == ("chat", [], False)


def test_no_other_profile_may_make_songs() -> None:
    from app.platform.agent_runtime.profiles import _PROFILES, profile_external_ceiling

    assert [name for name, profile in _PROFILES.items() if MAKE_SONG in profile_external_ceiling(profile)] == [
        "personal-assistant"]


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL")
def test_every_song_is_asked_about_first(offered: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(assistant_tool, "is_enabled", lambda: True)
    row = default_capability_registry().get(MAKE_SONG)
    assert row is not None and row.approval_policy == "always_ask"
    decision = review_assistant_tool_request(request())
    assert decision.approval_required and not decision.executable


def test_a_song_described_badly_is_refused_before_anything_is_queued(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(assistant_tool, "ask_for_song", lambda *_a, **_k: pytest.fail("queued"))
    monkeypatch.setattr(assistant_tool, "why_no_songs", lambda _person: "")
    for changes, words in (({"lyrics": ""}, "Write some lyrics"), ({"length_seconds": 9000}, "length_seconds"),
                           ({"style": "x" * 9_000}, "style")):
        answer = MusicTool().run(request(**changes))
        assert (answer.error, answer.state_changed) == ("music_song_invalid", False)
        assert words in answer.result_summary
    monkeypatch.setattr(assistant_tool, "why_no_songs", lambda _person: "The music engine is off.")
    assert MusicTool().run(request()).result_summary == "The music engine is off."


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL")
def test_an_approved_song_is_queued_once(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    studio.engine.wanted = True
    first = MusicTool().run(request())
    studio.engine.wanted = False
    again = MusicTool().run(request())
    assert "isn't loaded" not in first.result_summary and "once it is loaded" in again.result_summary
    assert (first.error, first.state_changed) == (None, True)
    assert first.output["request_id"] == again.output["request_id"]
    other = MusicTool().run(request(proposal_id=None, title="Another"))
    assert other.output["request_id"] != first.output["request_id"]
    made = contracts.read_request(str(first.output["request_id"]))
    assert made.title == "Sam's Day" and made.project_id == contracts.project_named(assistant_tool.PROJECT)
    studio.work_all()
    assert contracts.read_request(made.id).takes[0].state == "ready"


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL")
def test_an_agent_run_asks_for_a_song_that_no_person_owns(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The run's own request names the run as its user, and a job can't belong to someone who isn't a user."""
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    run = TenantContext(user_id="agent-run:run-1", workspace_id=studio.context.workspace_id, membership_id="run:run-1",
                        roles=frozenset({AGENT_RUN_ROLE}))
    token = push_tenant(run)
    try:
        answer = MusicTool().run(request("agent:run-1:call_1"))
    finally:
        pop_tenant(token)
    assert (answer.error, answer.state_changed) == (None, True)
    made = contracts.read_request(str(answer.output["request_id"]))
    assert all(take.job_id for take in made.takes)
    studio.work_all()
    assert [take.state for take in contracts.read_request(made.id).takes] == ["ready", "ready"]


@pytest.mark.postgres
@pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="needs OMNIX_TEST_DATABASE_URL")
def test_with_an_engine_for_the_owner_alone_the_one_who_approved_counts(studio: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """An agent's run is nobody: only that the owner said yes to it lets it use an engine licensed to them."""
    monkeypatch.setattr(offers, "is_enabled", lambda: True)
    monkeypatch.setitem(engines.ENGINES, "fake", engines.ENGINES["fake"].model_copy(update={"owner_only": True}))
    run = TenantContext(user_id="agent-run:run-2", workspace_id=studio.context.workspace_id, membership_id="run:run-2",
                        roles=frozenset({AGENT_RUN_ROLE}))
    before = len(service.list_projects(*studio.where))
    token = push_tenant(run)
    try:
        for approver in (None, "", "user:guest", run.user_id):
            approved = executor._APPROVER.set(approver)
            try:
                refused = MusicTool().run(request("agent:run-2:call_1"))
            finally:
                executor._APPROVER.reset(approved)
            assert (refused.state_changed, "Only the owner" in refused.result_summary) == (False, True), approver
        assert len(service.list_projects(*studio.where)) == before
        approved = executor._APPROVER.set(LOCAL_USER_ID)
        try:
            answer = MusicTool().run(request("agent:run-2:call_1"))
        finally:
            executor._APPROVER.reset(approved)
    finally:
        pop_tenant(token)
    assert (answer.error, answer.state_changed) == (None, True)
    # The worker asks again, for the same person.
    studio.work_all()
    assert contracts.read_request(str(answer.output["request_id"])).takes[0].state == "ready"
