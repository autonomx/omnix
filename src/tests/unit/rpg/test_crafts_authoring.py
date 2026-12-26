"""What a world says of its trades (docs/rpg/design/professions.md, section 11): from its author's draft through the
release to a campaign, what a release refuses, what it notes, and the version of the bundle that holds it."""
from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.play_section_authoring import _tree, _view, draft_findings
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.profession_checks import ranges, uses_professions
from app.apps.rpg.genesis.worlds.profession_notes import UNREAD, begun, professions_notes
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document
from app.apps.rpg.rules.crafts import patterns as P, recipes as R
from app.apps.rpg.rules.interactions import items
from tests.unit.rpg.crafts_world import FINE, KNIFE, forge_city, give, pattern, trade
from app.apps.rpg.foundation.state.place_condition import ruined

FORGE, MINE = "place:forge", "place:mine"
KNIFE_, BLADE, CROWN, ORE, NOTES = "item:knife", "item:blade", "item:crown-sword", "item:ore", "item:notes"
SMITH = "npc:oda"


def _gear(name: str, rarity: str, **more: Any) -> dict[str, Any]:
    return {"kind": "equipment", "name": name, "item_type": "weapon", "short_summary": "Steel.", "rarity": rarity, **more}


ENTITIES: dict[str, dict[str, Any]] = {
    SMITH: {"kind": "npc", "name": "Oda", "role": "Smith", "location_id": FORGE,
            "trades": [{"trade": "smithing", "level": "master"}], "teaches_patterns": [{"item_id": BLADE, "price": 90}]},
    "region:town": {"kind": "region", "name": "Town"},
    FORGE: {"kind": "location", "name": "The Forge", "region_id": "region:town"},
    MINE: {"kind": "location", "name": "The Mine", "region_id": "region:town"},
    KNIFE_: _gear("Plain Knife", "common"),
    BLADE: _gear("Oath Blade", "rare"),
    CROWN: _gear("Crown Sword", "unique"),
    ORE: {"kind": "equipment", "name": "Star Ore", "item_type": "material", "short_summary": "It rings.", "value": 60},
    NOTES: {"kind": "equipment", "name": "Smith's Notes", "item_type": "book", "short_summary": "Soot on every page.",
            "teaches_patterns": [BLADE]},
}
RECIPE = {"makes": {"item_id": BLADE, "quantity": 1}, "goods": [{"group": "metal", "share": 1000}],
          "items": [{"item_id": ORE, "quantity": 1}], "note": "Quenched in oil."}
SECTION = {"trade_words": {"smithing": "ironcraft"}, "recipes": [RECIPE],
           "yields": [{"place": MINE, "goods": [{"good": "metal", "rich": "rich"}]}],
           "finds": [{"place": MINE, "things": [{"item_id": ORE, "weight": 3, "once": True}]}]}


def _revision(**entities: Any) -> Any:
    lore = {key: {"id": key, **row} for key, row in copy.deepcopy({**ENTITIES, **entities}).items()}
    return compile_world_revision(
        world_id="world:x", revision=1, title="X", canon={"entities": lore}, entity_manifest={}, topology={
            "locations": [FORGE, MINE], "routes": [{"id": "road:1", "from": FORGE, "to": MINE}]})


def _merged(section: dict[str, Any], **entities: Any) -> Any:
    revision = _revision(**entities)
    draft = {**play_sections_document(revision.canon), "professions": section}
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": draft}}})
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), saved)[0]


def _findings(section: dict[str, Any], **entities: Any) -> str:
    """What the publication says as it refuses."""
    with pytest.raises(ValueError, match="world_play_sections_invalid:") as refused:
        _merged(section, **entities)
    return str(refused.value).removeprefix("world_play_sections_invalid:play_section_")


def test_what_an_author_writes_is_what_the_campaign_plays() -> None:
    merged = _merged(SECTION)
    assert list(play_section_release_findings(merged)) == []
    world = session_world_model(merged, SimpleNamespace(starting_location_id=FORGE))
    played = world["professions"]
    assert played["trade_words"] == {"smithing": "ironcraft"}
    assert played["yields"] == SECTION["yields"] and played["finds"][0]["things"] == SECTION["finds"][0]["things"]
    recipe = R.recipe(begun(merged, {"metadata": {}}, (), _tree({})), BLADE)
    assert recipe["own"] and recipe["units"]["metal"] >= 1 and recipe["note"] == "Quenched in oil." and recipe["items"] == {ORE: 1}
    assert world["npcs"][SMITH]["teaches_patterns"] == [{"item_id": BLADE, "price": 90}]
    assert next(row for row in world["items"] if row["id"] == NOTES)["teaches_patterns"] == [{"item_id": BLADE}]
    # saved as it is read, a second time
    assert play_sections_document(merged.canon)["professions"] == play_sections_document(
        _merged(play_sections_document(merged.canon)["professions"]).canon)["professions"]


def test_who_teaches_a_making_is_no_part_of_what_the_page_or_the_model_reads() -> None:
    shown = str(project_published_canon(_merged(SECTION).canon, campaign_id="c", canon_revision=1))
    assert "Oda" in shown and "teaches_patterns" not in shown


@pytest.mark.parametrize(("section", "found"), [
    ({"recipes": [RECIPE, RECIPE]}, f"recipe_twice:professions:{BLADE}"),
    ({"recipes": [{**RECIPE, "items": [{"item_id": BLADE}]}]}, f"recipe_needs_itself:professions:{BLADE}"),
    ({"recipes": [{**RECIPE, "items": [{"item_id": "item:gone"}]}]}, "unknown_item:professions:item:gone"),
    ({"recipes": [{**RECIPE, "makes": {"item_id": CROWN}}]}, f"recipe_for_a_unique:professions:{CROWN}"),
    ({"recipes": [{**RECIPE, "makes": {"item_id": NOTES}, "trade": "fine_work"}]}, f"recipe_for_a_writing:professions:{NOTES}"),
    ({"recipes": [{**RECIPE, "makes": {"item_id": ORE}, "items": []}]}, f"recipe_without_a_trade:professions:{ORE}"),
    ({"recipes": [{**RECIPE, "makes": {"item_id": BLADE, "quantity": 2}}]}, f"recipe_makes_too_many:professions:{BLADE}"),
    ({"recipes": [{"makes": {"item_id": BLADE}, "items": [{"item_id": KNIFE_}]}]}, f"recipe_of_gear_alone:professions:{BLADE}"),
    ({"recipes": [{"makes": {"item_id": BLADE}, "items": [{"item_id": ORE}]}]}, f"recipe_pays_too_much:professions:{BLADE}"),
    ({"materials": [{"item_id": ORE, "group": "materials", "gives": "reserve:nonsense", "on": ["blade"]}]},
     f"material_gives_nothing:professions:{ORE}"),
    ({"yields": SECTION["yields"] * 2}, f"yield_twice:professions:{MINE}"),
    ({"yields": [{"place": "place:gone", "goods": []}]}, "unknown_place:professions:place:gone"),
    ({"finds": [{"ground": "hills", "things": [{"item_id": "item:gone"}]}]}, "unknown_item:professions:item:gone"),
])
def test_a_release_refuses(section: dict[str, Any], found: str) -> None:
    assert _findings(section) == found


def test_a_pattern_of_what_isnt_there_is_refused() -> None:
    assert _findings({}, **{NOTES: {**ENTITIES[NOTES], "teaches_patterns": ["item:gone"]}}) == (
        "unknown_item:teaches_patterns:item:gone")


@pytest.mark.parametrize(("section", "word"), [
    ({"recipes": [{"makes": {"item_id": BLADE}}]}, "recipe_takes_nothing"),
    ({"recipes": [{**RECIPE, "goods": [{"group": "materials", "share": 900}]}]}, "recipe_shares_not_1000"),
    ({"finds": [{"things": [{"item_id": ORE}]}]}, "finds_name_a_place_or_a_ground"),
])
def test_a_draft_of_the_wrong_shape_is_refused_with_a_word_the_editor_knows(section: dict[str, Any], word: str) -> None:
    draft, findings = draft_findings({"professions": section})
    assert draft is None and len(findings) == 1 and findings[0].startswith("play_section_invalid:professions") and word in findings[0]


def _notes(section: dict[str, Any], **entities: Any) -> set[str]:
    merged = _merged(section, **entities)
    return {one.removeprefix("play_section_") for one in professions_notes(merged, {"metadata": {}}, (), _tree({}))}


def test_the_notes_say_how_far_a_trade_goes_and_stop_when_the_world_mends_it() -> None:
    bare = _notes({})
    assert {"trade_nobody:professions:weaving", "trade_no_start:professions:weaving"} <= bare
    assert "trade_nobody:professions:smithing" not in bare
    assert "trade_closed:professions:smithing" in bare  # a smith lives there, and there is nothing to make a blade of
    assert not {one for one in _notes(SECTION) if one.endswith((":smithing", ORE))}  # the ore is to be found at the mine
    nowhere = _notes({**SECTION, "finds": []})
    assert {f"recipe_input_nowhere:professions:{ORE}", "trade_closed:professions:smithing"} <= nowhere


def test_a_pattern_nobody_has_is_noted() -> None:
    silent = {SMITH: {key: value for key, value in ENTITIES[SMITH].items() if key != "teaches_patterns"} | {"teaches": "nobody"},
              NOTES: {key: value for key, value in ENTITIES[NOTES].items() if key != "teaches_patterns"}}
    assert f"pattern_nowhere:professions:{BLADE}" in _notes(SECTION, **silent)
    assert f"pattern_nowhere:professions:{BLADE}" not in _notes(SECTION)


def test_teaching_what_nobody_has_to_learn_is_noted_and_no_lesson_is_longer_than_a_day() -> None:
    taught = {SMITH: {**ENTITIES[SMITH], "teaches_patterns": [{"item_id": BLADE, "hours": 40}, {"item_id": KNIFE_}]}}
    noted = {one for one in _notes(SECTION, **taught) if one.startswith("teaches_no_pattern")}
    assert noted == {f"teaches_no_pattern:professions:{KNIFE_}"}
    assert not {one for one in _notes(SECTION) if one.startswith("teaches_no_pattern")}
    simulation = begun(_merged(SECTION, **taught), {"metadata": {}}, (), _tree({}))
    rows = {row["definition_id"]: row for row in P.teaches(simulation, SMITH)}
    assert set(rows) == {BLADE} and rows[BLADE]["hours"] == P.HOURS_MOST  # forty hours are a day's work
    for gone in ("item:gone", {"item_id": "item:gone"}, ["item:gone"]):  # however its author wrote the row
        wrong = {SMITH: {**ENTITIES[SMITH], "teaches_patterns": gone}}
        assert "unknown_item:teaches_patterns:item:gone" in _findings(SECTION, **wrong)


def test_a_world_begins_for_its_notes_as_a_campaign_does() -> None:
    merged = _merged(SECTION)
    simulation = begun(merged, {"metadata": {}}, (), _tree({}))
    assert simulation["player_state"]["current_location_id"] in (FORGE, MINE)
    assert simulation["world_model"]["professions"] == session_world_model(
        merged, SimpleNamespace(starting_location_id=FORGE))["professions"]
    assert not simulation.get("place_works")


def test_the_notes_see_the_ruins_the_author_wrote(monkeypatch: pytest.MonkeyPatch) -> None:
    """A seller whose place lies in ruins sells nothing in the campaign, and the notes have to know it."""
    from app.apps.rpg.genesis.worlds import profession_notes

    made = profession_notes.begun_world

    def with_a_ruin(*args: Any) -> Any:
        model, pack = made(*args)
        return {**model, "place_works": {"places": {MINE: {"condition": "ruined"}}}}, pack

    monkeypatch.setattr(profession_notes, "begun_world", with_a_ruin)
    simulation = begun(_merged(SECTION), {"metadata": {}}, (), _tree({}))
    assert ruined(simulation, MINE) and not ruined(simulation, FORGE)


def test_the_editor_keeps_a_section_an_older_draft_never_had() -> None:
    merged = _merged(SECTION)
    older = {key: value for key, value in play_sections_document(merged.canon).items() if key != "professions"}
    view = _view({"id": "world:x", "metadata": {PLAY_SECTIONS_KEY: {"document": older}}}, merged)
    assert view["findings"] == [] and not view["unpublished"]
    assert [row["makes"]["item_id"] for row in view["document"]["professions"]["recipes"]] == [BLADE]
    assert {"id": "smithing", "name": "smithing"} in view["references"]["making_trades"]
    assert {"stations", "goods_groups", "ground_goods", "grounds", "gear_kinds", "properties"} <= set(view["references"])
    assert any(one.startswith("play_section_trade_nobody:") for one in view["notes"])
    broken = {**older, "professions": {"recipes": [RECIPE, RECIPE]}}
    assert UNREAD in _view({"id": "world:x", "metadata": {PLAY_SECTIONS_KEY: {"document": broken}}}, merged)["notes"]


def test_a_bundle_with_any_of_it_is_version_5() -> None:
    assert bundle_version({"professions": {"trade_words": {"smithing": "ironcraft"}}}) == 5
    assert bundle_version({"characters": [{"id": SMITH, "teaches_patterns": [BLADE]}]}) == 5
    assert bundle_version({"characters": [{"id": SMITH, "teaches_patterns": BLADE}]}) == 5  # of the wrong shape, and there
    assert not uses_professions({"professions": {"recipes": []}, "characters": [{"id": SMITH, "teaches_patterns": []}],
                                 "lore": {"professions": "The guilds and their crafts.", "teaches_patterns": ["a chapter"]}})


def test_levels_are_told_in_runs() -> None:
    assert ranges([7, 1, 3, 2]) == "1-3, 7"


def _with_notes(*made: str) -> dict[str, Any]:
    doc = forge_city()
    doc["simulation_state"]["world_model"]["items"].append(
        {"id": "item:t:notes", "name": "Smith's Notes", "type": "book", "teaches_patterns": list(made)})
    doc["simulation_state"]["player_state"]["level"] = 10
    trade(doc, level="able", practice=60)
    return doc


def _carried(doc: dict[str, Any], item_id: str) -> bool:
    return any(row["item_id"] == item_id for row in A.inventory_state_of(A.player_state_of(doc["simulation_state"]))["items"])


def test_a_writing_is_read_for_an_hour_and_used_up() -> None:
    doc = _with_notes(FINE)
    held = give(doc, "item:t:notes")
    assert "use" in items.pack_actions(doc["simulation_state"], next(
        row for row in A.inventory_state_of(A.player_state_of(doc["simulation_state"]))["items"] if row["item_id"] == held))
    read = items.use_item(doc["simulation_state"], held)
    assert not read.refused and read.minutes == 60 and "Bright Sword" in read.lines[0]
    doc, _ = reduce(doc, read.changes)
    assert P.knows(doc["simulation_state"], FINE) and not _carried(doc, held)


def test_a_writing_with_something_left_in_it_is_kept_and_one_with_nothing_new_too() -> None:
    doc = _with_notes(FINE, "item:t:grand-sword")
    held = give(doc, "item:t:notes")
    read = items.use_item(doc["simulation_state"], held)
    assert [type(one) for one in read.changes] == [c.HandsUsed, c.PatternLearned]
    assert "The rest of it is beyond you for now." in read.lines
    doc, _ = reduce(doc, read.changes)
    assert _carried(doc, held)
    again = items.use_item(doc["simulation_state"], held)
    assert again.refused and "can't follow it yet" in again.lines[0]
    known = _with_notes(FINE)
    pattern(known, FINE)
    second = items.use_item(known["simulation_state"], give(known, "item:t:notes"))
    assert second.refused and "that you don't know already" in second.lines[0]


def test_a_common_thing_is_no_reason_to_read() -> None:
    doc = _with_notes(KNIFE)
    assert items.use_item(doc["simulation_state"], give(doc, "item:t:notes")).refused
