"""A dossier's rewrite whose prose is refused is asked for once more, with what was wrong."""
from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_dossier_quality import short_paragraphs
from app.apps.rpg.genesis.worlds import dossier_authoring

ENTRY = {"id": "ent:threats:013", "name": "Skeletons", "manifest_slot_id": "slot:threats:013"}


def _dossier(first_words: int) -> dict[str, Any]:
    def words(label: str, count: int) -> str:
        return " ".join(f"{label}{number}" for number in range(count))

    return {
        "schema_version": dossier_authoring.DOSSIER_SCHEMA_VERSION, "subtitle": "Bones", "quote": None, "quick_facts": [],
        "related_entity_ids": [],
        "sections": [{"id": f"part-{index}", "title": f"Part {index}",
                      "paragraphs": [words(f"w{index}x", first_words if index == 0 else 110)]} for index in range(5)],
    }


@pytest.fixture
def rewrite(monkeypatch):
    """Runs a rewrite against a model that answers with the given lengths of first paragraph, one per call."""
    asked: list[dict[str, Any]] = []
    topic = {"topic_id": "threats", "content": {"entities": [ENTRY]}}
    work = SimpleNamespace(rollback=lambda: None,
                           world_generation=SimpleNamespace(list_topics=lambda *_args, **_kwargs: [topic]))

    @contextmanager
    def unit(_database):
        yield work

    monkeypatch.setattr(dossier_authoring, "unit_of_work", unit)
    monkeypatch.setattr(dossier_authoring, "current_tenant", lambda: None)
    monkeypatch.setattr(dossier_authoring, "_assert_writable_topic",
                        lambda *_args, **_kwargs: ({"draft_revision": 1, "seed": 7}, topic))
    monkeypatch.setattr(dossier_authoring, "_latest_run", lambda *_args: {})
    monkeypatch.setattr(dossier_authoring, "_topic_node",
                        lambda *_args: CampaignTopicNode(topic_id="threats", title="Threats", category="threats"))
    monkeypatch.setattr(dossier_authoring, "trusted_targeted_generator", lambda generator, **_kwargs: generator)
    monkeypatch.setattr(dossier_authoring, "_store_editorial_replacement",
                        lambda *_args, **kwargs: {"ok": True, "dossier": kwargs["dossier"]})

    def run(*lengths: int) -> dict[str, Any]:
        answers = iter(lengths)

        def generate(node, **_kwargs):
            asked.append(node.metadata["entity_dossier_regeneration"]["directives"])
            row = {"id": ENTRY["id"], "short_summary": "Bones that hum.", "dossier": _dossier(next(answers))}
            return SimpleNamespace(entities=(row,), provenance={})

        return dossier_authoring.regenerate_world_entity_dossier(
            "world:one", "threats", ENTRY["id"], expected_draft_revision=1, expected_content_hash="sha256:old",
            directives={"focus": "lore"}, generator=SimpleNamespace(generate=generate))

    return SimpleNamespace(run=run, asked=asked)


def test_short_paragraphs_are_named_by_section_and_length() -> None:
    assert short_paragraphs(_dossier(19)) == [{"section": "Part 0", "paragraph": 1, "words": 19}]
    assert short_paragraphs(_dossier(24)) == []


def test_refused_prose_is_asked_for_again_with_the_reason(rewrite) -> None:
    result = rewrite.run(19, 60)

    assert result["ok"] and result["dossier"]["generated_from_legacy"] is False
    assert rewrite.asked[0] == {"focus": "lore"}
    told = rewrite.asked[1]["previous_attempt_refused_for"]
    assert told["issues"] == ["dossier_paragraph_too_short"]
    assert [(row["paragraph"], row["words"]) for row in told["paragraphs_too_short"]] == [(1, 19)]


def test_prose_refused_twice_is_reported_and_nothing_is_stored(rewrite) -> None:
    with pytest.raises(ValueError, match="requires_llm_authored_prose:dossier_paragraph_too_short"):
        rewrite.run(19, 20)
    assert len(rewrite.asked) == 2


def test_good_prose_is_asked_for_once(rewrite) -> None:
    rewrite.run(60)
    assert len(rewrite.asked) == 1
