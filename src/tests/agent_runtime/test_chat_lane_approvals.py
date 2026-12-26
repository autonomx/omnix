"""A typed "yes" or "no" decides a run's approval as the approval card does: by a person who may, whose name is kept."""
from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from app.platform.agent_runtime import chat_bridge
from app.platform.agent_runtime.contracts import AgentRunSpec, ModelRef
from app.platform.agent_runtime.router import route_omnix_request
from app.runtime.tenant_context import TenantContext, pop_tenant, push_tenant
from app.security import audit


class Service:
    def __init__(self) -> None:
        self.pending, self.commands = "approval:1", []

    def approvals(self, _run_id: str, state: str | None = None) -> list[Any]:
        assert state == "pending"
        return [SimpleNamespace(approval_id=self.pending)]

    def command(self, command: Any) -> Any:
        self.commands.append(command)
        return RUN


RUN = SimpleNamespace(run_id="run-1", status="waiting_for_approval", revision=1, last_error=None, spec=AgentRunSpec(
    run_id="run-1", task="Make a song", objective="Make a song", profile="personal-assistant",
    model=ModelRef(provider_id="test", model_id="model")))


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    kept: list[tuple[Any, ...]] = []
    monkeypatch.setattr(audit, "record", lambda action, *, target_id, outcome="success", details=None, **_more: kept.append(
        (action, target_id, outcome, (details or {}).get("decision"))))
    return kept


@pytest.fixture
def person() -> Iterator[Any]:
    tokens = []

    def become(user_id: str, *roles: str) -> None:
        tokens.append(push_tenant(TenantContext(user_id=user_id, workspace_id="workspace:1", membership_id="membership:1",
                                                roles=frozenset(roles))))

    yield become
    for token in reversed(tokens):
        pop_tenant(token)


def _say(service: Service, text: str) -> Any:
    return chat_bridge._continue_agent_run(service, RUN, text, route_omnix_request(text))


@pytest.mark.parametrize(("text", "decided"), [("yes", "approve"), ("no", "reject")])
def test_a_typed_answer_says_who_gave_it(person: Any, recorded: list[Any], text: str, decided: str) -> None:
    person("user:ada", "member", "approver")
    service = Service()
    _say(service, text)
    [command] = service.commands
    assert (command.command_type, command.payload) == (decided, {"approval_id": "approval:1", "issued_by": "user:ada"})
    assert recorded == [("approval.decide", "approval:1", "success", decided)]


@pytest.mark.parametrize("roles", [("member",), ("owner", "service"), ("agent_run",)])
@pytest.mark.parametrize("text", ["yes", "no"])
def test_somebody_who_may_not_approve_is_refused(person: Any, recorded: list[Any], roles: tuple[str, ...], text: str) -> None:
    person("user:guest", *roles)
    service = Service()
    answer = _say(service, text)
    assert service.commands == []
    assert "may not approve" in answer.content and answer.metadata["agent_command"]["accepted"] is False
    assert [row[2] for row in recorded] == ["denied"]


@pytest.mark.parametrize(("roles", "sent"), [(("owner",), "reject"), (("member",), "cancel")])
def test_cancel_ends_the_run_of_somebody_who_may_not_decide(person: Any, recorded: list[Any], roles: tuple[str, ...], sent: str) -> None:
    person("user:ada", *roles)
    service = Service()
    _say(service, "cancel")
    assert [command.command_type for command in service.commands] == [sent]
    assert [row[2:] for row in recorded] == ([("success", "reject")] if sent == "reject" else [])


def test_a_second_yes_is_about_the_next_approval(person: Any, recorded: list[Any]) -> None:
    person("user:ada", "owner")
    service = Service()
    _say(service, "yes")
    _say(service, "yes")
    service.pending = "approval:2"
    _say(service, "yes")
    first, again, second = (command.idempotency_key for command in service.commands)
    assert first == again != second
