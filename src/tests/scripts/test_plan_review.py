"""The plan-review skill ends a review only when nothing blocking or major is open, and Codex only reads."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SKILL = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "plan-review"


@pytest.fixture(scope="module")
def tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("plan_review_codex", SKILL / "codex_review.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def finding(key: str, severity: str) -> dict[str, str]:
    return {"id": key, "severity": severity, "section": "1", "title": "", "problem": "", "evidence": "", "suggestion": ""}


def a_round(number: int, verdict: str, findings: list[dict[str, str]], **earlier: str) -> dict[str, Any]:
    states = [{"id": key.replace("_", "-"), "status": status, "note": ""} for key, status in earlier.items()]
    checked = [{"claim": "", "where": "", "result": "holds"}]
    cases = [{"rule": "", "case": "", "result": "holds"}]
    review = {"verdict": verdict, "summary": "", "checked": checked, "cases": cases, "earlier_findings": states}
    return {"round": number, "review": review | {"findings": findings, "owner_questions": [], "not_checked": []}}


def test_satisfied_with_only_minor_findings_open_is_settled(tool: ModuleType) -> None:
    assert tool.is_settled([a_round(1, "satisfied", [finding("R1-1", "minor")])])


@pytest.mark.parametrize("severity", ["blocking", "major"])
def test_a_serious_finding_holds_it_back_whatever_the_verdict_says(tool: ModuleType, severity: str) -> None:
    assert not tool.is_settled([a_round(1, "satisfied", [finding("R1-1", severity)])])


def test_no_open_finding_does_not_overrule_an_unsatisfied_reviewer(tool: ModuleType) -> None:
    assert not tool.is_settled([a_round(1, "not_satisfied", [])])
    assert not tool.is_settled([])


@pytest.mark.parametrize("left_out", ["checked", "cases"])
def test_satisfied_with_a_pass_left_out_does_not_count(tool: ModuleType, left_out: str) -> None:
    only = a_round(1, "satisfied", [])
    only["review"][left_out] = []
    assert not tool.is_settled([only])


@pytest.mark.parametrize(("status", "settled"), [("closed", True), ("withdrawn", True), ("open", False)])
def test_an_earlier_finding_counts_until_it_is_closed_or_withdrawn(
    tool: ModuleType, status: str, settled: bool
) -> None:
    rounds = [a_round(1, "not_satisfied", [finding("R1-1", "major")]), a_round(2, "satisfied", [], R1_1=status)]
    assert tool.is_settled(rounds) is settled


def test_a_finding_the_reviewer_forgets_stays_open(tool: ModuleType) -> None:
    rounds = [a_round(1, "not_satisfied", [finding("R1-1", "major")]), a_round(2, "satisfied", [])]
    assert not tool.is_settled(rounds)


def test_an_id_used_twice_does_not_hide_the_first_finding(tool: ModuleType) -> None:
    rounds = [
        a_round(1, "not_satisfied", [finding("R1-1", "major")]),
        a_round(2, "satisfied", [finding("R1-1", "minor")]),
    ]
    assert not tool.is_settled(rounds)


@pytest.mark.parametrize("thread", [None, "a-session"])
def test_codex_reads_only_and_without_the_users_plugins(
    tool: ModuleType, thread: str | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tool, "user_choices", lambda: {"model": "a-model", "sandbox_mode": "danger-full-access"})
    command = tool.codex_command("codex", thread, Path("out.json"), "high", None)
    assert 'sandbox_mode="read-only"' in command
    assert "--ignore-user-config" in command
    assert "features.plugins=false" in command
    assert not any("danger" in part for part in command)


def test_the_newest_extension_is_used(tool: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tool.shutil, "which", lambda _name: None)
    monkeypatch.setattr(tool.Path, "home", lambda: tmp_path)
    name = "codex.exe" if tool.os.name == "nt" else "codex"
    for version in ("26.905.1", "26.1215.61830"):
        path = tmp_path / ".vscode/extensions" / f"openai.chatgpt-{version}-win32-x64" / "bin/windows-x86_64" / name
        path.parent.mkdir(parents=True)
        path.touch()
    assert "26.1215.61830" in tool.find_codex()


def test_the_schema_asks_for_every_field(tool: ModuleType) -> None:
    """Codex refuses a schema with an object that leaves a property optional."""

    def check(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert set(node["required"]) == set(node["properties"])
                assert node["additionalProperties"] is False
            for value in node.values():
                check(value)

    check(json.loads(tool.SCHEMA.read_text(encoding="utf-8")))
