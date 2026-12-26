"""What a world's author writes of its buildings and works (building-and-places.md, section 12)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    PlaySectionsDraft,
    draft_findings,
    play_sections_document,
    with_play_sections,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.arc.acts import fact_scope
from app.apps.rpg.foundation.state import arc_book as threads
from app.apps.rpg.rules.consequences import authored_outcome, effects_come, world_facts
from app.apps.rpg.rules.later import FactPass, known_all
from app.apps.rpg.rules.places import authored, condition as C, serving
from app.apps.rpg.rules.places.aftermath import aftermath
from app.apps.rpg.session.turn.turn_world import TurnWorld
from tests.unit.rpg.places_world import BARN, BRINDLE, DAY, GROVE, HALL, INN, LOFT, SMITHY, TOWN, document, hurt, made, sim
from app.apps.rpg.foundation.state.place_condition import condition_of

SECTION = {
    "settlements": {TOWN: {"plots": 4, "public_works": [{"kind": "granary", "place_id": BARN}]}},
    "names": {"granary": "tithe barn"},
    "places": {BARN: {"condition": "ruined", "line": "Two walls and a door that still locks.", "no_repair": True},
               HALL: {"keeps": True}},
    "place_outcomes": [{"when": {"the_fire": "set"}, "place": SMITHY, "condition": "ruined",
                        "line": "The forge stands open to the sky."}],
}


def _world(section: dict | None = None) -> dict:
    doc = document()
    if section is not None:
        doc["simulation_state"]["world_model"]["place_works"] = section
    return doc


def _model(doc: dict) -> dict:
    return doc["simulation_state"]["world_model"]


def _fact(doc: dict, fact: str, value: object) -> dict:
    return made(doc, c.FactSet(fact_id=fact, value=value))


def test_a_whole_section_reads_back_as_written() -> None:
    kept, problems = authored.clean(SECTION)
    assert problems == [] and kept == SECTION
    assert authored.clean({}) == ({}, []) and authored.clean(None) == ({}, [])


def test_what_is_wrong_in_the_shape_is_named_and_left_out() -> None:
    kept, problems = authored.clean({
        "settlements": {TOWN: {"plots": -1, "public_works": [{"kind": "tower"}, {"kind": "school", "road": "r"}]}},
        "names": {"moat": "ditch", "wall": "x" * 41}, "places": {SMITHY: {"condition": "gone"}},
        "place_outcomes": [{"when": {}, "place": SMITHY, "condition": "ruined"}], "extra": 1})
    assert kept == {}
    assert {"key:extra", f"settlements:{TOWN}:plots", f"settlements:{TOWN}:public_works", "names:moat", "names:wall",
            f"places:{SMITHY}:condition", "place_outcomes:0"} <= set(problems)


def test_a_section_that_fits_its_world_has_no_findings() -> None:
    assert authored.findings(SECTION, _model(_world())) == ()


def test_each_thing_that_does_not_fit_is_a_finding_and_a_launch_goes_without_it() -> None:
    world = _model(_world())
    section = {"settlements": {"loc:none": {"plots": 1}, TOWN: {"plots": 99, "public_works": [
        {"kind": "infirmary"}, {"kind": "granary", "place_id": GROVE}, {"kind": "bridge"}]}},
        "places": {"loc:lost": {"keeps": True}, GROVE: {"condition": "ruined"}}}
    size = authored.size_of(world, TOWN)
    found = set(authored.findings(section, world))
    assert {"play_section_unknown_settlement:place_works:loc:none", f"play_section_too_many_plots:place_works:{TOWN}",
            f"play_section_work_elsewhere:place_works:{TOWN}:{GROVE}", f"play_section_work_no_road:place_works:{TOWN}",
            "play_section_unknown_place:place_works:loc:lost", f"play_section_not_a_building:place_works:{GROVE}"} <= found
    assert (f"play_section_work_too_small:place_works:{TOWN}:infirmary" in found) is not authored.big_enough(size, "infirmary")
    kept = authored.held(section, world)
    assert kept["settlements"][TOWN]["plots"] == authored.PLOTS[size] * 2 and "places" not in kept
    assert authored.findings(kept, world) == ()


def test_a_quest_an_outcome_would_break_refuses_it_but_not_its_own_quest() -> None:
    doc = _world()
    _model(doc)["quests"] = {"q:sword": {"giver_id": BRINDLE, "steps": [], "locations": []}}
    code = f"play_section_ruins_a_quest:place_works:{SMITHY}:q:sword"
    assert code in authored.findings(SECTION, _model(doc))
    _model(doc)["quests"]["q:sword"]["sets"] = [{"fact": "the_fire", "value": "set"}]
    assert code not in authored.findings(SECTION, _model(doc))


def test_what_a_release_reports_without_refusing() -> None:
    world = _model(_world())
    assert authored.notes(None, world) == authored.notes({}, world)  # said of a world with no section too
    section = {"places": {place: {"keeps": True} for place in C.buildings_of({"world_model": world}, TOWN)}
               | {INN: {"condition": "ruined"}},
               "place_outcomes": [{"when": {"f": True}, "place": SMITHY, "condition": "shut"}]}
    notes = authored.notes(section, world)
    assert f"play_section_outcome_no_line:place_works:{SMITHY}" in notes
    assert f"play_section_last_lodging_falls:place_works:{INN}" in notes
    assert f"play_section_too_many_kept:place_works:{TOWN}" in notes


def test_what_serves_a_town() -> None:
    doc = _world()
    assert serving.kinds_in(sim(doc), TOWN)[serving.LODGING] == [INN]
    assert serving.kinds_in(sim(hurt(doc, INN, "ruined")), TOWN)[serving.LODGING] == [INN]  # whatever its condition


def test_a_campaign_begins_with_its_authors_ruins_known() -> None:
    rows = authored.opening(SECTION, 3 * DAY + 5)
    assert rows["conditions"][BARN] == {"condition": "ruined", "cause": "author", "by": "", "since": 3, "was": "sound",
                                        "line": "Two walls and a door that still locks."}
    assert rows["hero_knows"] == {BARN: {"condition": "ruined", "minute": 3 * DAY + 5}}
    assert authored.opening({"places": {HALL: {"keeps": True}}}, 0) == {}


def _come(state: dict) -> tuple[list, list[str]]:
    return effects_come(state, {}, after=world_facts(state), known=lambda facts: known_all(state, facts))


def test_an_outcome_comes_about_once_when_its_facts_come_to_hold() -> None:
    doc = _world(SECTION)
    lit = _fact(doc, "the_fire", "set")
    changes, _ = _come(sim(lit))
    [change] = [row for row in changes if isinstance(row, c.PlaceConditionChanged)]
    assert (change.place_id, change.condition, change.cause, change.line) == (
        SMITHY, "ruined", "author", "The forge stands open to the sky.")
    fallen = made(lit, change)
    assert condition_of(sim(fallen), LOFT) == "ruined"
    whole = made(fallen, c.PlaceConditionChanged(place_id=SMITHY, condition="sound", cause="repair", day=9))
    assert not [row for row in _come(sim(whole))[0] if isinstance(row, c.PlaceConditionChanged)]
    again = {**SECTION, "place_outcomes": [{**SECTION["place_outcomes"][0], "once": False}]}
    _model(whole)["place_works"] = again
    assert [row for row in _come(sim(whole))[0] if isinstance(row, c.PlaceConditionChanged)]


def test_its_facts_are_the_authors_and_local() -> None:
    simulation = sim(_world(SECTION))
    assert authored_outcome(simulation, "the_fire") and not authored_outcome(sim(_world()), "the_fire")
    assert fact_scope(simulation, "the_fire", "set", set()) >= threads.rank("local")
    assert fact_scope(simulation, "the_fire", "out", set()) == threads.rank("personal")


def test_the_hero_and_everyone_else_get_out_of_a_place_that_falls() -> None:
    doc = _world(SECTION)
    noon = 12 * 60
    doc = made(doc, c.LocationChanged(location_id=SMITHY, location_name="Gearwing's Smithy"),
               c.PresenceChanged(location_id=SMITHY, present_npc_ids=(BRINDLE,)))
    burnt = c.PlaceConditionChanged(place_id=SMITHY, condition="ruined", cause="fire", day=0)
    after = made(doc, burnt)
    changes, lines = aftermath(sim(after), [burnt], noon)
    out = made(after, *changes)
    assert routines.hero_location(sim(out)) == TOWN and len(lines) == 1 and "Gearwing's Smithy" in lines[0]
    assert sim(out)["npc_index"][BRINDLE]["location_id"] != SMITHY
    # on the road they are at no place, and are left there
    changes, lines = aftermath(sim(after), [burnt], noon, hero_at="")
    assert lines == [] and not [row for row in changes if isinstance(row, c.LocationChanged)]
    # a place that is only damaged turns nobody out
    cracked = c.PlaceConditionChanged(place_id=SMITHY, condition="damaged", cause="fire", day=0)
    assert aftermath(sim(made(doc, cracked)), [cracked], noon) == ([], [])


def test_the_day_scheduler_folds_the_outcome_and_what_follows() -> None:
    doc = _world(SECTION)
    work = TurnWorld.of(doc, FactPass(sim(doc)))
    work.fold([c.FactSet(fact_id="the_fire", value="set")])
    work.lead_on("")
    assert condition_of(work.simulation, SMITHY) == "ruined"


def test_the_section_goes_into_a_revision_and_out_again() -> None:
    draft, findings = draft_findings({"place_works": SECTION})
    assert findings == () or findings == []
    canon = with_play_sections({}, PlaySectionsDraft.model_validate(draft))
    assert canon["place_works"] == SECTION and play_sections_document(canon)["place_works"] == SECTION
    assert bundle_version({"canon": canon}) == 5 and bundle_version({"canon": {"place_works": {}}}) == 2
