"""A topic made in entity batches numbers its rows across the topic (providers/world_forge_generator.py)."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.providers.world_forge_generator import _merged_batch_rows


class _Row(dict):
    def model_dump(self, mode: str = "python") -> dict:
        return dict(self)


def _batch(facts: int, rules: list[str]) -> SimpleNamespace:
    """One batch as its materializer numbers it: from 001, each rule naming its fact as evidence."""
    return SimpleNamespace(
        facts=[_Row(id=f"fact:actors:{index:03d}", text=f"fact {index}") for index in range(1, facts + 1)],
        relationships=[_Row(id="rel:actors:001")],
        documents=[_Row(document_id="doc:actors:001")],
        knowledge_rules=[_Row(id=f"kr:actors:{index:03d}", evidence_id=evidence)
                         for index, evidence in enumerate(rules, start=1)],
        story_threads=[_Row(id="thread:actors:001")],
    )


def test_batches_are_numbered_across_the_topic_and_evidence_follows_its_fact() -> None:
    merged = _merged_batch_rows("actors", (_batch(2, ["fact:actors:002"]), _batch(1, ["fact:actors:001", ""])))
    assert [row["id"] for row in merged["facts"]] == ["fact:actors:001", "fact:actors:002", "fact:actors:003"]
    assert [row["id"] for row in merged["knowledge_rules"]] == ["kr:actors:001", "kr:actors:002", "kr:actors:003"]
    # The second batch's rule named its own first fact, which is the topic's third.
    assert [row["evidence_id"] for row in merged["knowledge_rules"]] == ["fact:actors:002", "fact:actors:003", ""]
    assert [row["document_id"] for row in merged["documents"]] == ["doc:actors:001", "doc:actors:002"]
    assert [row["id"] for row in merged["story_threads"]] == ["thread:actors:001", "thread:actors:002"]
    assert [row["id"] for row in merged["relationships"]] == ["rel:actors:001", "rel:actors:002"]


def test_one_batch_keeps_its_own_ids() -> None:
    merged = _merged_batch_rows("actors", (_batch(1, ["fact:actors:001"]),))
    assert merged["knowledge_rules"][0] == {"id": "kr:actors:001", "evidence_id": "fact:actors:001"}
