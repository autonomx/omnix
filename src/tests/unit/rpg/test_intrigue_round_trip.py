"""Every field stealth-and-intrigue.md adds to a world (its section 17), from the world's own lore through the editor's
save, the release and the launch, compared at the end; and each taken out again the same way."""
from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

from app.apps.rpg.genesis.worlds.entity_play_fields import replaced
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document

WATCH, HALL, YARD, ODA, REN, JUDGE = "faction:watch", "place:hall", "place:yard", "npc:oda", "npc:ren", "npc:judge"
COURT = {"court_id": HALL, "judge_id": JUDGE, "court_name": "the Moot"}
HELD = {"at": YARD, "by": WATCH, "ransom": 40, "until_day": 9, "then": {"moved": HALL}}
ENTITIES: dict[str, dict[str, Any]] = {
    ODA: {"kind": "npc", "name": "Oda", "role": "Night Porter", "location_id": HALL},
    REN: {"kind": "npc", "name": "Ren", "role": "Watchman", "location_id": YARD},
    JUDGE: {"kind": "npc", "name": "Sefa", "role": "Elder", "location_id": HALL},
    WATCH: {"kind": "faction", "name": "The Watch", "polity": {"kit": "civic", "form": "council", "offices": {
        "office:bench": {"kind": "officer", "title": "the bench", "holder": JUDGE}}}},
    "quest:q": {"kind": "quest", "name": "The Roll"},
    "region:town": {"kind": "region", "name": "Town"},
    HALL: {"kind": "location", "name": "The Hall", "region_id": "region:town"},
    YARD: {"kind": "location", "name": "The Yard", "region_id": "region:town"},
    "item:coat": {"kind": "equipment", "name": "Watch Coat", "item_type": "clothing", "short_summary": "Blue wool."},
    "item:kit": {"kind": "equipment", "name": "Paints", "item_type": "tool", "short_summary": "Pots and brushes."},
}
WRITTEN: dict[str, dict[str, Any]] = {
    "item:coat": {"covers": True, "passes_for": WATCH}, "item:kit": {"disguise_kit": 3}, HALL: {"callers": ["porter"]},
    ODA: {"captive": HELD}}
WAYS = [{"guise": WATCH, "target": JUDGE}, {"freed": ODA}]


def _canon(fields: dict[str, dict[str, Any]], *, played: bool) -> dict[str, Any]:
    """The world's lore with ``fields`` saved on its entries as the editor saves them, and how it plays."""
    lore = {key: replaced({"id": key, **row}, fields.get(key, {})) for key, row in copy.deepcopy(ENTITIES).items()}
    watch = {"location_id": HALL, "npc_ids": [REN], "group_id": WATCH, "jail_id": YARD, **(COURT if played else {})}
    asks = WAYS if played else [{"talk": JUDGE}]
    return {"entities": lore, "watch": [watch], "quests": [
        {"id": "quest:q", "steps": [
            {"id": f"s{at}", "summary": "Do it", "all_of": [ask]} for at, ask in enumerate(asks)]}]}


def _played(canon: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """``canon`` through the editor's page and back, a publication, and the world a launch makes of it."""
    revision = compile_world_revision(
        world_id="world:x", revision=1, title="X", canon={"entities": canon["entities"]}, entity_manifest={}, topology={
            "locations": [HALL, YARD], "routes": [{"id": "road:1", "from": HALL, "to": YARD}]})
    release = compile_world_release(revision, release=1)
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": play_sections_document(canon)}}})
    merged, _ = merge_authored_play_sections(revision, release, saved)
    return session_world_model(merged, SimpleNamespace(starting_location_id=HALL)), list(play_section_release_findings(merged))


def _of(world: dict[str, Any]) -> dict[str, Any]:
    items = {row["id"]: row for row in world["items"]}
    [watch], [quest] = world["watch"], world["quests"].values()
    return {
        "item:coat": {key: items["item:coat"].get(key) for key in ("covers", "passes_for")},
        "item:kit": {"disguise_kit": items["item:kit"].get("disguise_kit")},
        HALL: {"callers": world["locations"][HALL].get("callers")},
        ODA: {"captive": world["npcs"][ODA].get("captive")},
        "watch": {key: watch.get(key) for key in COURT},
        "asks": [condition for step in quest["steps"] for condition in step["any_of"][0]["all_of"]]
        if quest["steps"][0].get("any_of") else [condition for step in quest["steps"] for condition in step["all_of"]]}


def test_every_field_goes_from_the_lore_to_the_campaign() -> None:
    world, findings = _played(_canon(WRITTEN, played=True))
    assert findings == []
    assert _of(world) == {**WRITTEN, "watch": COURT, "asks": WAYS}


def test_a_judge_by_office_goes_the_same_way() -> None:
    canon = _canon({}, played=False)
    canon["watch"][0].update(court_id=HALL, judge_office="office:bench")
    world, _ = _played(canon)
    assert (world["watch"][0]["judge_office"], world["watch"][0].get("judge_id") or "") == ("office:bench", "")


def test_each_field_taken_out_in_the_editor_is_gone_from_the_next_campaign() -> None:
    written = _canon(WRITTEN, played=True)
    cleared = {entry: dict.fromkeys(fields) for entry, fields in WRITTEN.items()}  # the form sends null for each
    canon = _canon({}, played=False)
    canon["entities"] = {key: replaced(row, cleared.get(key, {})) for key, row in written["entities"].items()}
    assert not any(field in canon["entities"][entry] for entry, fields in WRITTEN.items() for field in fields)
    found = _of(_played(canon)[0])
    assert not any(value for part in ("item:coat", "item:kit", HALL, ODA, "watch") for value in found[part].values())
    assert found["asks"] == [{"talk": JUDGE}]
