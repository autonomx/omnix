"""Where a creature lives as the year turns (docs/rpg/design/living-nature.md, 3): its seasonal grounds and its passage
behind ``lives_at``, who asks for today and who for any season, and what a world may say of them (scenarios 1 to 4)."""
from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.nature_checks import grounds_findings, uses_nature
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    draft_findings, parse_play_sections, play_section_findings, play_sections_document, with_play_sections)
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.meetings import not_met_here
from app.apps.rpg.rules.exploration import huntable
from app.apps.rpg.rules.nature import ranges
from tests.unit.rpg.test_enemy_habitats import _document, _sim, BAT, BEAR, WOLF

DAY = 24 * 60
SEASON = 60  # a season's days in the year a world has by default
WINTER, SPRING, SUMMER = 5 * SEASON, SEASON, 2 * SEASON
ELK = {**WOLF, "definition_id": "creature:elk", "name": "Elk", "behaviour": "flees",
       "habitats": {"terrains": ["mountain", "forest"], "site_kinds": []},
       "grounds": [{"seasons": ["winter"], "terrains": ["fields"]}]}
HUNTER = {**WOLF, "follows": "creature:elk"}  # keeps to the fields and forest of its own


def _on(day: int, *creatures: dict, here: str = "loc:wood", calendar: dict | None = None) -> dict[str, Any]:
    document = _document(*creatures, here=here)
    _sim(document)["environment"] = {"absolute_minutes": day * DAY + 600, "calendar": {
        "year": 1, "day_of_year": 1, "days_per_year": 360, **(calendar or {})}}
    return document


def _passage(sim: dict, creature: dict, season: int) -> ranges.Passage:
    found = ranges.passage(sim, creature, season * DAY)
    assert found is not None
    return found


# -- the grounds of a season ----------------------------------------------------------------------------------------------
def test_a_creature_goes_where_its_season_has_it_and_comes_back() -> None:
    for day, at_home, away in ((SUMMER + 30, True, False), (WINTER + 30, False, True), (SPRING + 30, True, False)):
        sim = _sim(_on(day, ELK))
        elk = ecology.definitions(sim)["creature:elk"]
        assert ecology.lives_at(sim, elk, "loc:wood") is at_home, day
        assert ecology.lives_at(sim, elk, "loc:meadow") is away, day
        assert ecology.lives_at(sim, elk, "loc:wood", anytime=True) and ecology.lives_at(sim, elk, "loc:meadow", anytime=True)
        assert not ecology.lives_at(sim, elk, "loc:fen", anytime=True)


def test_what_an_entry_leaves_out_stays_the_creatures_own() -> None:
    bear = {**BEAR, "regions": ["region:vale"], "grounds": [{"seasons": ["winter"], "regions": ["region:north"]},
                                                          {"seasons": ["winter", "summer"], "terrains": ["fields"]}]}
    sim = _sim(_on(0, bear))
    winter, summer = (ranges.in_season(sim, bear, season) for season in ("winter", "summer"))
    assert winter == ranges.Grounds(frozenset({"region:north"}), frozenset({"mountain", "forest"}), frozenset({"cave"}))
    assert summer.terrains == {"fields"} and summer.kinds == {"cave"}  # the first entry naming the season counts
    assert ranges.in_season(sim, bear, "spring") == ranges.own(bear)


def test_one_that_follows_takes_the_others_entries_with_its_own_ground_for_the_rest() -> None:
    sim = _sim(_on(WINTER + 30, ELK, HUNTER))
    assert ranges.in_season(sim, HUNTER, "winter").terrains == {"fields"}
    assert ranges.in_season(sim, HUNTER, "summer") == ranges.own(HUNTER)
    twice = {**BEAR, "follows": "creature:wolf"}
    assert ranges.entries(_sim(_on(0, ELK, HUNTER, twice)), twice) == []  # one step only


def test_one_of_a_kind_keeps_to_its_lair() -> None:
    assert ranges.entries(_sim(_on(0, ELK)), {**ELK, "unique": True}) == []


# -- the passage ----------------------------------------------------------------------------------------------------------
def test_it_sets_out_in_the_seasons_first_days_and_lives_in_both_on_the_way() -> None:
    sim = _sim(_on(0, ELK))
    change = _passage(sim, ELK, WINTER)
    assert WINTER <= change.sets_out < WINTER + ranges.SETTING_OUT and change.arrived - change.sets_out == ranges.PASSAGE_DAYS
    assert change == _passage(sim, ELK, WINTER + 59)  # the same all season
    grounds = {day: len(ranges.today(sim, ELK, day * DAY)) for day in range(WINTER, WINTER + 20)}
    assert [day for day, count in grounds.items() if count == 2] == list(range(change.sets_out, change.arrived))
    assert ranges.today(sim, ELK, (change.sets_out - 1) * DAY) == (change.old,)
    assert ranges.today(sim, ELK, change.arrived * DAY) == (change.new,)
    assert ranges.passage(sim, ELK, SUMMER * DAY) is None  # nothing changes in summer


def test_each_year_and_creature_has_its_own_day() -> None:
    sim = _sim(_on(0, ELK))
    days = {_passage(sim, ELK, WINTER + 360 * year).sets_out - 360 * year for year in range(8)}
    assert len(days) > 2


def test_a_short_season_is_left_early_and_a_year_without_winter_moves_nothing() -> None:
    short = _sim(_on(0, ELK, calendar={"days_per_year": 60, "season_days": [10, 10, 10, 10, 10, 10]}))
    assert 50 <= _passage(short, ELK, 50).sets_out < 52
    mild = _sim(_on(0, ELK, calendar={"days_per_year": 300, "season_days": [60, 60, 60, 60, 60, 0]}))
    assert "winter" not in ranges.of_the_year(mild, ELK) and not ranges.moves(mild, ELK)


# -- who asks for today, and who for any season ---------------------------------------------------------------------------
def test_the_hunt_and_the_refusal_go_by_today() -> None:
    summer, winter = _on(SUMMER + 30, ELK), _on(WINTER + 30, ELK)
    assert huntable(_sim(summer), "loc:wood") and not huntable(_sim(winter), "loc:wood")
    assert huntable(_sim(winter), "loc:meadow")
    said = not_met_here(_sim(winter), ELK)
    assert "time of year" in said and "fields" not in said  # one never met: not where it went
    refused = fight(_sim(winter), action="attack", target_ref="elk", turn_key="0")
    assert refused.refused


def test_a_taken_quest_still_finds_it_at_its_ordinary_grounds(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.combat import meetings

    sim = _sim(_on(WINTER + 30, ELK))
    monkeypatch.setattr(meetings, "still_wanted", lambda simulation, creature: creature == "creature:elk")
    assert ecology.lives_at(sim, ELK, "loc:wood") and ecology.lives_at(sim, ELK, "loc:meadow")
    assert not ecology.lives_at(sim, ELK, "loc:fen")


def test_a_creature_on_its_way_weighs_twice_on_the_road_between_its_regions() -> None:
    goose = {**WOLF, "definition_id": "creature:goose", "name": "Goose", "regions": ["region:vale"], "habitats": {},
             "grounds": [{"seasons": ["winter"], "regions": ["region:north"]}]}
    document = _on(0, goose)
    model = _sim(document)["world_model"]
    model["routes"] = [{"id": "route:n", "from": "loc:meadow", "to": "loc:waste", "distance_miles": 9}]
    change = _passage(_sim(document), goose, WINTER)
    _sim(document)["environment"]["absolute_minutes"] = change.sets_out * DAY
    assert ranges.share(_sim(document), goose, "loc:meadow") == ranges.ON_PASSAGE
    assert ranges.share(_sim(document), goose, "loc:wood") == ranges.WHOLE
    _sim(document)["environment"]["absolute_minutes"] = change.arrived * DAY
    assert ranges.share(_sim(document), goose, "loc:meadow") == ranges.WHOLE


def test_a_world_that_names_no_grounds_is_asked_nothing_of_its_calendar() -> None:
    sim = _sim(_document(WOLF, BAT))  # no environment at all
    assert ranges.today(sim, WOLF) == (ranges.own(WOLF),) and ranges.lives_today(sim, WOLF, "loc:wood")


# -- from an author, or World Forge, to a campaign ------------------------------------------------------------------------
STATS = {"level": 2, "hp": 12, "defense": 11, "damage_min": 1, "damage_max": 4, "xp_value": 25}


def _canon(*rows: dict[str, Any]) -> dict[str, Any]:
    return {"regions": [{"id": "region:vale", "name": "Vale"}, {"id": "region:north", "name": "North"}],
            "bestiary": [{"name": row["id"].split(":")[1].title(), "threat": "low", "traits": [], "stats": STATS, **row}
                         for row in rows]}


def _told(canon: dict[str, Any]) -> dict[str, Any]:
    return bestiary_mechanics(SimpleNamespace(canon=canon, revision=1))["creatures"]


def _faults(canon: dict[str, Any]) -> list[str]:
    return [code for code in (*parse_play_sections(canon)[1], *play_section_findings(
        canon, location_ids=set(), region_ids={"region:vale", "region:north"}))
            if ":bestiary:" in code or "bestiary" in code]


def test_grounds_go_from_a_bundle_to_a_campaign_and_through_the_editor() -> None:
    entry = {"seasons": ["winter"], "terrains": ["fields"], "regions": ["region:north"]}
    canon = _canon({"id": "creature:elk", "grounds": [entry]}, {"id": "creature:wolf", "follows": "creature:elk"})
    draft, found = draft_findings(play_sections_document(canon))
    assert draft is not None and found == ()
    for world in (canon, with_play_sections(canon, draft)):
        told = _told(world)
        assert told["creature:elk"]["grounds"] == [entry] and told["creature:wolf"]["follows"] == "creature:elk"
        assert "grounds" not in told["creature:wolf"]
        assert bundle_version({"world": {}, "revision": {"canon": world}}) == 7
    assert not uses_nature({"revision": {"canon": _canon({"id": "creature:elk"})}})


@pytest.mark.parametrize("rows, fault", [
    ([{"id": "creature:elk", "grounds": [{"seasons": ["winter"], "regions": ["region:none"]}]}], "unknown_place"),
    ([{"id": "creature:elk", "follows": "creature:none"}], "unknown_creature"),
    ([{"id": "creature:elk", "follows": "creature:elk"}], "creature_follows_a_follower"),
    ([{"id": "creature:elk", "grounds": [{"seasons": ["monsoon"], "terrains": ["fields"]}]}], "grounds"),
    ([{"id": "creature:elk", "grounds": [{"seasons": ["winter"]}]}], "grounds"),
])
def test_an_author_is_told_what_a_world_does_not_have(rows: list[dict], fault: str) -> None:
    assert any(fault in code for code in _faults(_canon(*rows))), _faults(_canon(*rows))


def test_an_author_is_told_of_a_season_that_leaves_a_creature_nowhere(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.genesis.worlds import intrigue_checks

    model = _sim(_document())["world_model"]
    monkeypatch.setattr(intrigue_checks, "grounded_model", lambda revision, world: copy.deepcopy(model))
    for terrain, faults in (("volcanic", 1), ("fields", 0)):
        canon = _canon({"id": "creature:elk", "grounds": [{"seasons": ["winter"], "terrains": [terrain]}]})
        found = grounds_findings(SimpleNamespace(canon=canon, revision=1), parse_play_sections(canon)[0], {})
        assert len(found) == faults


def test_world_forge_sends_a_beast_and_no_ghost() -> None:
    row = {"id": "ent:threats:elk", "kind": "threats", "name": "Elk", "creature_kind": "beast", "away_season": "winter",
           "away_terrain": "fields"}
    told = _told({"bestiary": [row, {**row, "id": "ent:threats:shade", "name": "Shade", "creature_kind": "undead"}]})
    assert told["ent:threats:elk"]["grounds"] == [{"seasons": ["winter"], "terrains": ["fields"]}]
    assert "grounds" not in told["ent:threats:shade"]
    assert uses_nature({"revision": {"canon": {"bestiary": [row]}}})
    assert lore_rows({"bestiary": [row]}, "bestiary")[0]["away_season"] == "winter"
