from __future__ import annotations

from typing import Any

import pytest

from app.capabilities import executor


def _grant(person: str) -> executor.CapabilityGrant:
    return executor.CapabilityGrant(source="chat", subject_id="session:1", approved_by=person)


def test_an_adapter_sees_who_approved_its_call_and_only_while_it_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str | None] = []

    def runtime(grant: executor.CapabilityGrant, request: Any, *, user_request: str = "") -> None:
        seen.append(executor.current_approver())
        if request == "outer":
            executor.execute_capability(_grant("user:other"), "inner")
            seen.append(executor.current_approver())
        if request == "fails":
            raise RuntimeError("the tool failed")

    monkeypatch.setattr(executor, "optional", lambda port: runtime)
    mine = _grant("user:one")
    executor.execute_capability(mine, "outer")
    assert seen == ["user:one", "user:other", "user:one"]
    with pytest.raises(RuntimeError, match="the tool failed"):
        executor.execute_capability(mine, "fails")
    assert executor.current_approver() is None
