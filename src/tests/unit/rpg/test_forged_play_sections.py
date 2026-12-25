"""What a world World Forge wrote is published with when its author saved no play sections (worlds/forged_play_sections.py),
and how the editor is told of it (worlds/forged_notes.py; world-forge.md, 4c)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.worlds import forged_play_sections as F
from app.apps.rpg.genesis.worlds.contracts import WorldReleaseDocument, WorldRevisionDocument
from app.apps.rpg.genesis.worlds.forged_notes import choice_notes, drafted_notes
from app.apps.rpg.genesis.worlds.play_section_generation import generate_play_sections
from app.apps.rpg.genesis.worlds.play_section_publication import PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document

CURRENCY = {"units": [{"id": "copper", "name": "chit", "plural": "chits", "worth": 1}]}


def _person(name: str, role: str, place: str, **more: object) -> dict[str, object]:
    return {"id": f"ent:actors:{name.lower()}", "kind": "npc", "name": name, "role": role, "location_id": f"ent:places:{place}", **more}


ENTITIES = {row["id"]: row for row in [
    _person("Mara", "innkeeper", "station", goal="Find her past", public_truth="She runs the station inn."),
    _person("Oren", "merchant", "market"),
    {"id": "ent:regions:sump", "kind": "region", "name": "The Sump"},
    {"id": "ent:places:station", "kind": "location", "name": "Rain Station", "region_id": "ent:regions:sump"},
    {"id": "ent:places:market", "kind": "location", "name": "Night Market", "region_id": "ent:regions:sump"},
    {"id": "ent:groups:ward", "kind": "faction", "name": "The Ward", "leader": "ent:actors:mara"},
    {"id": "ent:threats:wasps", "kind": "cyberpunk_threat", "name": "Glass Wasps", "threat_level": "dangerous"},
    {"id": "ent:quests:quiet", "kind": "quest", "name": "Quiet the Market", "objective": "Find who cut the power.",
     "locations": ["ent:places:market"], "giver_id": "ent:actors:mara"},
]}
WORLD = {"id": "world:lore", "genre": "cyberpunk", "metadata": {}}


def _made(**canon: object) -> tuple[WorldRevisionDocument, WorldReleaseDocument]:
    revision = compile_world_revision(world_id="world:lore", revision=1, title="Lore", canon={"entities": ENTITIES, **canon},
                                      entity_manifest={}, topology={"locations": ["ent:places:station", "ent:places:market"]})
    return revision, compile_world_release(revision, release=1)


def test_a_forged_world_nobody_wrote_sections_for_is_published_with_its_lores() -> None:
    revision, release = _made()
    assert merge_authored_play_sections(revision, release, None, world=WORLD) == (revision, release)  # not forged: as compiled
    merged, merged_release = merge_authored_play_sections(revision, release, None, world=WORLD, forged=True)
    assert merged.provenance[F.DRAFTED] == ["economy", "routines", "knowledge", "pressures", "brokers", "word", "professions"]
    assert merged.provenance["authored_play_sections"] == ""  # the author's hash: they saved none
    assert merged_release.world_revision_hash == merged.content_hash
    assert [row["provider_id"] for row in merged.canon["economy"]["providers"]] == ["ent:actors:mara"]
    [broker] = merged.canon["brokers"]
    assert merged.canon["group_members"] == [{"group_id": broker["group_id"], "members": ["ent:actors:mara"]}]
    # a quest keeps its writer's objective, and a creature is read from its lore as before
    assert merged.canon["entities"] == revision.canon["entities"] and not {"quests", "bestiary"} & set(merged.canon)
    again, _ = merge_authored_play_sections(*_made(), None, world=WORLD, forged=True)
    assert again.content_hash == merged.content_hash


def test_what_the_world_wrote_stands_and_the_authors_own_sections_are_the_whole() -> None:
    word = {"crier": "the wire"}
    revision, release = _made(word=word, economy={"currency": CURRENCY, "typical_prices": {"meal": "2 chits"}})
    merged, _ = merge_authored_play_sections(revision, release, None, world=WORLD, forged=True)
    assert merged.canon["word"] == word and "word" not in merged.provenance[F.DRAFTED]
    assert merged.canon["economy"]["currency"] == CURRENCY and merged.canon["economy"]["providers"]
    assert merged.canon["economy"]["typical_prices"] == {"meal": "2 chits"}
    saved = {"metadata": {PLAY_SECTIONS_KEY: {"document": {"routines": [{"npc_id": "ent:actors:oren"}]}}}}
    # a world republished with a draft its author has saved since says nothing more of what was drafted
    own, _ = merge_authored_play_sections(merged, release, authored_play_sections(saved), world=WORLD, forged=True)
    assert [row["npc_id"] for row in own.canon["routines"]] == ["ent:actors:oren"] and "providers" not in own.canon["economy"]
    assert F.DRAFTED not in own.provenance and own.provenance["authored_play_sections"]


def test_a_section_the_world_could_not_be_published_with_is_left_out_and_told(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuses_brokers(revision: object, world: object) -> tuple[str, ...]:
        canon = revision.canon  # type: ignore[attr-defined]
        return ("its own trouble", *(("play_section_unknown_group:brokers:x",) if canon.get("brokers") else ()))

    monkeypatch.setattr(F, "play_section_release_findings", refuses_brokers)
    revision, _ = _made()
    canon, said = F.forged_play_sections(revision, WORLD)
    assert said == {F.DRAFTED: ["economy", "routines", "knowledge", "pressures", "word", "professions"],
                    F.DRAFTED_LEFT_OUT: ["brokers"]}
    assert "brokers" not in canon and "group_members" not in canon and canon["routines"]
    told = SimpleNamespace(provenance={**said, "choices_dropped": ["ent:actors:mara:debt_to_nobody"]})
    assert drafted_notes(told) == [*(f"play_section_drafted:{one}" for one in said[F.DRAFTED]),
                                   "play_section_draft_left_out:brokers"]
    assert choice_notes(told) == ["play_section_choice_dropped:ent:actors:mara:debt_to_nobody"]
    assert choice_notes(None) == drafted_notes(None) == []


def test_the_draft_adds_nothing_a_release_refuses() -> None:
    revision, _ = _made()
    canon, _ = F.forged_play_sections(revision, WORLD, priced=True)
    assert play_section_release_findings(revision.model_copy(update={"canon": canon}), WORLD) == ()


def test_drafting_keeps_the_money_the_facts_and_the_budgets_a_world_wrote() -> None:
    """The editor saves the draft whole, so what the draft left out was lost."""
    effect = {"when": {"the-power-is-back": True}, "standing": {"group": "ent:groups:ward", "delta": 5}}
    revision, _ = _made(economy={"currency": CURRENCY}, fact_effects=[effect])
    written, drafted = play_sections_document(revision.canon), generate_play_sections(revision, genre="cyberpunk", world=WORLD)
    assert written["fact_effects"] and drafted["fact_effects"] == written["fact_effects"]
    assert drafted["economy"]["currency"] == written["economy"]["currency"] and drafted["economy"]["providers"]
