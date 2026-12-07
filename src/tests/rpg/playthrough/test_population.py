"""Playthrough: a town's people, made when the hero first arrives (docs/rpg/design/population.md). The job after an
arrival is run here by hand, with a scripted maker in place of the model; the turns after fold the people in, a slice a
turn. An arrival peoples the town; the made barmaid sells a drink; two campaigns share a town's people and go their own
ways; a hero who left before the people were ready still gets them; a rewind past the fold copies them again."""
from __future__ import annotations

from typing import Any

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES
SQUARE, FLAGON = "location:market-road:market-square", "location:market-road:rusty-flagon"


@pytest.fixture(autouse=True)
def _no_town_peopled_yet():
    """Every launch of a world shares its id: each test starts with no town of it peopled."""
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_world_population")
        work.commit()


class Maker:
    """A scripted model: the people the digest asks for, a barmaid at every place that needs drink sold."""

    def __init__(self, before: Any = None) -> None:
        self.calls = 0
        self.before = before

    def __call__(self, digest: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        if self.before is not None:
            self.before()
        people = [{"name": "Dilys Frost", "job": "barmaid", "workplace": FLAGON, "household": "the Frost cottage",
                   "line": "Quick with a jug.", "sells": [{"kind": "drink", "name": "Pear Cider", "value": "cheap"},
                                                          {"kind": "shop_goods", "name": "Tallow Candle"}],
                   "day": [{"from_hour": 2, "to_hour": 8, "where": "home", "doing": "asleep"},
                           {"from_hour": 8, "to_hour": 2, "where": FLAGON, "doing": "pouring"}]}]
        for index in range(int(digest["make"]) - 1):
            people.append({"name": f"Townsfolk {chr(65 + index % 26)}{index}", "job": "carter", "workplace": SQUARE,
                           "household": f"household {index // 3}", "line": "Mud on the boots.", "sells": [],
                           "day": [{"from_hour": 20, "to_hour": 7, "where": "home", "doing": "asleep"},
                                   {"from_hour": 7, "to_hour": 20, "where": SQUARE, "doing": "hauling"}]})
        return {"people": people, "crowd": [{"place": SQUARE, "part_of_day": "morning", "count": 40}]}


def _arrive(play, maker: Maker) -> dict[str, Any]:
    from app.apps.rpg.genesis.worlds.population_authoring import people_for_arrival

    return people_for_arrival(play.session_id, play.stored(), play.revision(), maker=maker)


def _in_town(play) -> None:
    if play.location() not in {SQUARE, FLAGON}:
        play.turn("go to Market Square")
    assert play.location() in {SQUARE, FLAGON}


def _fold_all(play, turns: int = 6) -> dict[str, Any]:
    from app.apps.rpg.rules.population import complete

    for _ in range(turns):
        play.turn("look around")
        if complete(play.simulation(), SQUARE):
            break
    record = play.simulation()["population"][SQUARE]
    assert len(record["slices"]) == record["slice_count"]
    return record


def test_an_arrival_peoples_the_town_and_the_made_barmaid_sells_a_drink(launch) -> None:
    from app.apps.rpg.rules.population import person_id

    play = launch("starter")
    _in_town(play)
    maker = Maker()
    report = _arrive(play, maker)
    assert report["reason"] == "made" and report["proposed"] >= 2 and maker.calls == 1, report
    record = _fold_all(play)
    world = play.simulation()["world_model"]
    barmaid = person_id(SQUARE, "Dilys Frost")
    assert world["npcs"][barmaid]["light"] is True and len(record["people"]) == report["people"]
    assert world["offers"][barmaid][0]["label"] == "Pear Cider"
    play.turn("go to Rusty Flagon")
    copper = play.purse()
    bought = play.turn("I buy a Pear Cider from Dilys Frost.")
    assert play.purse() < copper, bought["visible_response"]
    assert _arrive(play, maker)["reason"] == "peopled" and maker.calls == 1  # made once; folded once


def test_a_partly_peopled_town_asked_again_is_not_given_its_people_twice(launch) -> None:
    # After every turn the town stands only partly folded in, its people are asked for again
    # (game_master_job._partly_peopled): the slices folded or still pending are not proposed again.
    from app.apps.rpg.rules.population import complete

    play = launch("starter")
    _in_town(play)
    maker = Maker()
    made = _arrive(play, maker)
    assert made["reason"] == "made" and made["proposed"] >= 2, made
    play.turn("look around")  # one slice a turn
    assert not complete(play.simulation(), SQUARE)
    again = _arrive(play, maker)
    assert again["reason"] == "ready" and again["proposed"] == 0 and maker.calls == 1, again
    _fold_all(play, turns=made["proposed"] + 1)


def test_a_town_made_anew_is_not_given_to_a_campaign_peopled_from_the_old(launch) -> None:
    # A campaign holding some of a town's people from one package is not given another's every turn: each slice
    # would be refused ("peopled from another package").
    from app.persistence.unit_of_work import unit_of_work

    play = launch("starter")
    _in_town(play)
    made = _arrive(play, Maker())
    assert made["reason"] == "made" and made["proposed"] >= 2, made
    play.turn("look around")  # one slice folded in
    with unit_of_work() as work:  # the author made the town anew since
        work.connection.execute("UPDATE omnix_rpg_world_population"
                                " SET package = jsonb_set(package, '{digest}', '\"another\"')")
        work.commit()
    again = _arrive(play, Maker())
    assert again["reason"] == "peopled from another package" and again["proposed"] == 0, again


def test_two_campaigns_share_a_towns_people_and_go_their_own_ways(launch) -> None:
    from app.apps.rpg.foundation.state.proposals import Proposal
    from app.apps.rpg.rules.population import person_id
    from app.apps.rpg.session.turn.proposals import record_proposals

    first, second = launch("starter"), launch("starter")
    for play in (first, second):
        _in_town(play)
    maker = Maker()
    assert _arrive(first, maker)["reason"] == "made"
    assert _arrive(second, maker)["reason"] == "ready" and maker.calls == 1  # the world's: made once
    _fold_all(first), _fold_all(second)
    assert first.simulation()["population"] == second.simulation()["population"]
    carter = person_id(SQUARE, "Townsfolk A0")
    record_proposals(first.session_id, [Proposal(
        proposal_id=f"deepen:{first.session_id}:{carter}", kind="gm_deepen", source="game_master",
        after_revision=first.revision(), payload={"npc_id": carter, "goals": [{"summary": "Buy a second cart"}],
                                                  "secret": "He owes the toll keeper."})])
    first.turn("look around")
    assert "light" not in first.simulation()["world_model"]["npcs"][carter]
    assert second.simulation()["world_model"]["npcs"][carter]["light"] is True  # each campaign its own


def test_a_hero_who_left_before_the_people_were_ready_still_gets_them(launch) -> None:
    first, second = launch("starter"), launch("starter")
    for play in (first, second):
        _in_town(play)
    waited: dict[str, Any] = {}

    def meanwhile() -> None:  # while the first campaign's job makes them, the second arrives, waits, and leaves
        waited.update(_arrive(second, Maker()))
        second.turn("go to Northern Road")

    assert _arrive(first, Maker(before=meanwhile))["reason"] == "made"
    assert waited["reason"] == "waiting"
    assert second.location() not in {SQUARE, FLAGON}
    _fold_all(second)  # folded in wherever the hero is by then


def test_a_rewind_past_the_fold_copies_the_people_again(launch) -> None:
    play = launch("starter")
    _in_town(play)
    maker = Maker()
    _arrive(play, maker)
    _fold_all(play)
    for _ in range(8):
        if play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={}).status_code != 200:
            break
        if SQUARE not in play.simulation()["population"]:
            break
    assert SQUARE not in play.simulation()["population"]
    _in_town(play)
    assert _arrive(play, maker)["reason"] == "ready" and maker.calls == 1
    _fold_all(play)


def test_a_town_and_a_city_district_are_read_from_the_atlas(launch) -> None:
    from app.apps.rpg.genesis.worlds.map_atlas_source import campaign_map_inputs
    from app.apps.rpg.world.map_drawn import drawn_maps
    from app.apps.rpg.world.population_unit import digest, unit_at, unit_inputs

    for world, place, expected in (
            ("starter", FLAGON, {"id": SQUARE, "kind": "town", "size": "town", "anchor": SQUARE, "places": [SQUARE, FLAGON]}),
            ("vesper", "ent:places:undertone", {"id": "ent:regions:sump-levels", "kind": "district", "size": "district",
                                                "anchor": "ent:places:saint-voltage-market",
                                                "places": ["ent:places:saint-voltage-market", "ent:places:undertone"]})):
        play = launch(world)
        document = play.stored()
        atlas, lore = campaign_map_inputs(document)
        maps = drawn_maps(document, atlas=atlas, lore=lore, can_design=False)
        world_model = document["simulation_state"]["world_model"]
        assert unit_at(maps.atlas, world_model, place) == expected
        inputs = unit_inputs(expected, world_model, maps.atlas, place_text=maps.place_text)
        shown = digest(inputs, {"title": world})
        assert "secret" not in str(shown).casefold() and shown["make"] == inputs["count"] - len(inputs["authored"])
        if world == "vesper":  # the club sells no drink: someone made must
            assert {row["id"]: row["needs_trader_for"] for row in shown["places"]}["ent:places:undertone"]


def test_the_towns_people_at_home_are_drawn_in_its_houses(launch) -> None:
    from app.apps.rpg.rules.routines import clock, whereabouts

    play = launch("starter")
    _in_town(play)
    _arrive(play, Maker())
    record = _fold_all(play)
    map_id = f"settlement:generated:{SQUARE}"
    for _ in range(30):  # the carters go home at eight in the evening
        found = whereabouts(play.simulation(), clock(play.simulation()))
        home = [npc for npc in record["people"] if npc in found and not found[npc].location_id]
        if home:
            break
        play.turn("wait three hours")
    assert home, clock(play.simulation())
    overlay = play.client.get(f"/api/rpg/sessions/{play.session_id}/maps/{map_id}/overlay")
    assert overlay.status_code == 200, overlay.text
    drawn = {marker["id"] for marker in overlay.json()["overlay"]["markers"] if marker["kind"] == "npc"}
    assert {f"marker:npc:{npc}" for npc in home[:60]} <= drawn


def test_a_switched_off_world_gives_the_towns_it_made_and_makes_no_more(launch, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import population_authoring
    from app.persistence.unit_of_work import unit_of_work

    first, second = launch("starter"), launch("starter")
    for play in (first, second):
        _in_town(play)
    monkeypatch.setattr(population_authoring, "_can_make", lambda: False)
    assert SQUARE not in population_authoring.town_places(first.stored())  # no model: the area fill peoples it
    monkeypatch.setattr(population_authoring, "_can_make", lambda: True)
    assert SQUARE in population_authoring.town_places(first.stored())  # the area fill leaves the town to its people
    maker = Maker()
    assert _arrive(first, maker)["reason"] == "made"
    monkeypatch.setattr(population_authoring, "settings_of", lambda world: (False, "normal"))
    assert _arrive(second, maker)["reason"] == "ready" and maker.calls == 1  # a town made is given whatever the switch
    assert population_authoring.town_places(second.stored()) >= {SQUARE, FLAGON}
    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_world_population")
        work.commit()
    assert _arrive(second, maker)["reason"] == "switched off" and maker.calls == 1
    assert SQUARE not in population_authoring.town_places(second.stored())


def test_a_failed_town_regenerated_is_made_at_once_for_those_waiting(launch) -> None:
    from app.apps.rpg.genesis.worlds.population_authoring import regenerate, world_population
    from app.apps.rpg.foundation.state.sections import WorldSection

    play = launch("starter")
    _in_town(play)

    def broken(digest: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("the model is down")

    assert _arrive(play, broken)["reason"].startswith("maker_failed")
    assert _arrive(play, Maker())["reason"] == "not due"  # a failure waits its turn to be tried again
    world_id = WorldSection.from_document(play.stored()).world_id
    assert [row["status"] for row in world_population(world_id)] == ["failed"]
    assert regenerate(world_id, SQUARE)  # due at once, the campaign still waiting on it
    assert _arrive(play, Maker())["reason"] == "made"
    _fold_all(play)
