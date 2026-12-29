"""The nearest settlement of every place, kept over a day of the world (docs/rpg/design/after-hollowmere-plan.md, section
0a), and the other answers a day asks of one person at a time: each is what the older, whole way of asking gives."""
from __future__ import annotations

import copy
import gzip
import json
import random
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c, kinship
from app.apps.rpg.rules import occupation, routines
from app.apps.rpg.rules.economy import works as W
from app.apps.rpg.rules.places.authored import BRIDGE
from app.apps.rpg.rules.word import nearest as N, travel as T
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.world_tick import world_tick
from app.apps.rpg.session.turn.turn_world import TurnWorld
from tests.rehearsal.rpg.turn_overhead import large_campaign
from tests.unit.rpg.nature_country import DAY, NOON, country, flood, with_flood
from tests.unit.rpg.test_word import _document, _place, _route

FIXTURES = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5"


def _campaign(name: str) -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress((FIXTURES / f"{name}.json.gz").read_bytes())))


def _asked(towns: N.Nearest, simulation: dict, minute: int | None = None) -> dict[str, tuple[str, int]]:
    """Both ways asked of every place, one that is in no world and none at all: the answers, once they agree."""
    places = [*simulation["world_model"]["locations"], "nowhere", ""]
    kept = {place: towns.of(simulation, place, minute) for place in places}
    assert kept == {place: T.nearest_settlement(simulation, place, minute) for place in places}
    return kept


def _same(simulation: dict, minute: int | None = None) -> dict[str, tuple[str, int]]:
    return _asked(N.Nearest(), simulation, minute)


# -- the same answer ------------------------------------------------------------------------------------------------------
def test_two_towns_as_many_days_away_are_told_apart_by_id_and_not_by_minutes() -> None:
    simulation = _document()["simulation_state"]
    simulation["world_model"]["locations"]["camp"] = _place("Camp", "", "camp")
    simulation["world_model"]["routes"] += [_route("camp", "millbrook", "2 hours"), _route("camp", "ashford", "9 hours")]
    assert _same(simulation)["camp"] == ("ashford", 1)  # both a day of travel: the first by id, though further by hours


def test_a_road_that_runs_one_way_leads_nowhere_back() -> None:
    simulation = _document()["simulation_state"]
    world = simulation["world_model"]
    world["locations"] |= {"weir": _place("Weir", "", "camp"), "pool": _place("Pool", "", "camp")}
    world["routes"] += [_route("weir", "ashford", "1 hour", one_way=True), _route("millbrook", "weir", "3 days"),
                        _route("isle", "pool", "1 hour", one_way=True)]
    asked = _same(simulation)
    assert asked["weir"] == ("ashford", 1) and asked["pool"] == ("", 0)


def test_a_place_that_gives_its_name_to_a_settlement_starts_from_all_its_places() -> None:
    simulation = _document()["simulation_state"]
    world = simulation["world_model"]
    world["locations"] |= {"croft": _place("Croft", "", "camp"), "barn": _place("Barn", "croft", "building")}
    world["routes"] += [_route("barn", "hills", "1 day")]
    _same(simulation)


@pytest.mark.parametrize("means", [
    {"coverage": "all", "divisor": 4}, {"coverage": "all", "divisor": 10, "bypass": True},
    {"coverage": ["ashford", "fen", "road"], "divisor": 3}, {"coverage": ["hills", "road"], "divisor": 2, "bypass": True}])
def test_the_means_of_word_that_cover_all_or_some_or_need_no_road(means: dict) -> None:
    simulation = _document()["simulation_state"]
    world = simulation["world_model"]
    world["means_of_word"] = means
    world["locations"] |= {"camp": _place("Camp", "", "camp"), "lost": _place("Lost Hut", "", "hut")}
    world["routes"].append(_route("camp", "fen", "4 days"))
    _same(simulation)


@pytest.mark.parametrize("seed", range(12))
def test_worlds_drawn_at_random(seed: int) -> None:
    draw = random.Random(seed)
    towns = [f"t{index}" for index in range(5)]
    places = {f"p{index}": _place(f"P{index}", draw.choice([*towns, "", "", ""])) for index in range(24)}
    routes = [_route(*draw.sample(sorted(places), 2), f"{draw.choice([1, 5, 20, 24, 30, 48, 90])} hours",
                     **({"one_way": True} if draw.random() < 0.3 else {}), **({"status": "closed"} if draw.random() < 0.1 else {}))
              for _ in range(30)]
    simulation = _document()["simulation_state"]
    simulation["world_model"] |= {"locations": places, "routes": routes, "npcs": {}}
    if seed % 3 == 0:
        simulation["politics"] = {"sieges": {"siege:1": {"place": "t1"}}}
    _same(simulation)


# -- what changes it ------------------------------------------------------------------------------------------------------
def test_a_flood_begins_and_ends_with_nothing_else_written() -> None:
    event = flood("ford~farm", "town~ford")
    simulation = with_flood(country(), event)["simulation_state"]
    towns = N.Nearest()
    told = {}
    for minute in (event["high_from"] - 1, event["high_from"], event["after_from"] - 1, event["after_from"], NOON):
        told[minute] = _asked(towns, simulation, minute)["farm"]
        simulation["environment"]["absolute_minutes"] = minute  # and by the campaign's own clock
        assert _asked(towns, simulation)["farm"] == told[minute]
    assert list(told.values()) == [("city", 1), ("", 0), ("", 0), ("city", 1), ("", 0)]


def test_a_bridge_counts_from_the_midnight_after_it_was_finished() -> None:
    simulation, towns = _document()["simulation_state"], N.Nearest()
    simulation["world_model"]["locations"]["camp"] = _place("Camp", "", "camp")
    simulation["world_model"]["routes"].append(_route("camp", "ashford", "28 hours"))  # a fifth less is under a day
    simulation["world_economy"] = {"works": {"work:1": {
        "kind": W.RAISE, "state": W.DONE, "closed": 8, "plan": {"building": BRIDGE, "road": "route:camp-ashford"}}}}
    minutes = (9 * DAY - 1, 9 * DAY)
    assert [_asked(towns, simulation, minute)["camp"] for minute in minutes] == [("ashford", 2), ("ashford", 1)]


def test_a_road_a_season_shuts() -> None:
    simulation = _document()["simulation_state"]
    world = simulation["world_model"]
    world["locations"]["camp"] = _place("Camp", "", "camp")
    world["routes"].append(_route("camp", "ashford", "1 day", closed_in=["winter"]))
    towns = N.Nearest()
    over = {_asked(towns, simulation, day * DAY)["camp"] for day in range(0, 400, 7)}
    assert over == {("ashford", 1), ("", 0)}


def test_what_a_fold_wrote_that_can_move_a_road() -> None:
    moves = ["", "/simulation_state", "/simulation_state/world_model", "/simulation_state/world_model/routes/3/status",
             "/simulation_state/world_model/locations/new", "/simulation_state/world_model/means_of_word",
             "/simulation_state/flags/bridge_down", "/simulation_state/world_flags", "/simulation_state/politics",
             "/simulation_state/politics/sieges/siege:1"]
    stays = ["/simulation_state/world_model/npcs/npc:a/location_id", "/simulation_state/politics/polities/p/treasury",
             "/simulation_state/word/rows", "/runtime_state/flags/x", "/state/player", "/simulation_state/jobs/npc:a"]
    assert all(map(N.moves_roads, moves)) and not any(map(N.moves_roads, stays))


def test_a_siege_and_a_road_closed_by_a_fold_are_asked_afresh() -> None:
    document = _document()
    simulation = document["simulation_state"]
    simulation["world_model"]["locations"]["camp"] = _place("Camp", "", "camp")
    simulation["world_model"]["routes"].append(_route("camp", "ashford", "2 days"))
    towns = N.Nearest()
    assert _asked(towns, simulation)["camp"] == ("ashford", 2)
    simulation["politics"] = {"sieges": {"siege:1": {"place": "ashford"}}}
    towns.wrote(["/simulation_state/politics/sieges"])
    assert _asked(towns, simulation)["camp"] == ("", 0)
    simulation["politics"] = {}
    towns.wrote(["/simulation_state/politics/sieges/siege:1"])
    simulation["world_model"]["routes"][-1]["status"] = "blocked"
    towns.wrote(["/simulation_state/world_model/routes/5/status"])
    assert _asked(towns, simulation)["camp"] == ("", 0)


def test_a_turns_folds_tell_its_towns_and_a_stretch_of_the_turn_shares_them() -> None:
    document = _document()
    locations = document["simulation_state"]["world_model"]["locations"]
    locations["camp"] = _place("Camp", "", "camp")
    locations["cave"] = {**_place("Cave", "", "camp"), "hidden": True, "roads": [
        {"to": "camp", "travel_time": "1 hour"}, {"to": "hills", "travel_time": "1 hour"}]}
    world = TurnWorld.of(document)
    part = world.part()
    assert part.towns is world.towns and _asked(world.towns, world.simulation)["camp"] == ("", 0)
    world.fold([c.JournalWritten()])
    assert world.towns._clock is not None  # nothing of the roads: the answers are kept
    part.fold([c.SiteFound(location_id="cave")])
    assert _asked(world.towns, world.simulation)["camp"] == ("hills", 1)


# -- over days of a world -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["aurelia", "vesper", "starter"])
def test_a_months_days_ask_what_they_asked_before(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every answer a month of the world asks for, against the older way of asking, at the moment it is asked."""
    kept, seen = N.Nearest.of, set()

    def both(self: N.Nearest, simulation, place, minute=None):
        answer = kept(self, simulation, place, minute)
        own = T.settlement_of(T.world_of(simulation), place)
        if not own and (place, minute, id(self)) not in seen:
            seen.add((place, minute, id(self)))
            assert answer == T.nearest_settlement(simulation, place, minute)
        return answer

    monkeypatch.setattr(N.Nearest, "of", both)
    document = _campaign(name)
    for turn in range(10):
        changes, _, _ = world_tick(document, minutes=3 * DAY, turn_key=f"turn:{turn}")
        document = reduce(document, changes)[0]



def test_a_day_builds_the_road_network_a_few_times_and_not_for_each_person(monkeypatch: pytest.MonkeyPatch) -> None:
    """It was built 3,289 times in one day of a long campaign: once for every asking about everybody."""
    document, built, real = large_campaign(), [], T.open_edges
    monkeypatch.setattr(T, "open_edges", lambda *args, **more: built.append(1) or real(*args, **more))
    world_tick(document, minutes=DAY, turn_key="turn:day")
    people = len(document["simulation_state"]["world_model"]["npcs"])
    assert people >= 80 and len(built) <= 20


# -- one person at a time -------------------------------------------------------------------------------------------------
def _later(name: str) -> dict:
    document = _campaign(name)
    changes, _, _ = world_tick(document, minutes=5 * DAY, turn_key="turn:later")
    return reduce(document, changes)[0]["simulation_state"]


@pytest.mark.parametrize("name", ["aurelia", "vesper", "starter"])
def test_one_persons_day_ties_and_workmates_are_what_everybodys_say(name: str) -> None:
    simulation = _later(name)
    people = [*simulation["world_model"]["npcs"], "npc:nobody"]
    working = copy.deepcopy(simulation)  # and with somebody in work taken since
    working.setdefault("jobs", {})[people[0]] = {"what": "smith", "where": next(iter(simulation["world_model"]["locations"]), "")}
    for state in (simulation, working):
        everybody = routines.days_of(state)
        assert {npc: routines.person_day(state, npc) for npc in people} == {npc: everybody.get(npc) or [] for npc in people}
        for ended in (False, True):
            ties = sorted(kinship.ties(state, include_ended=ended).items())
            for npc in people:
                assert kinship.ties_of(state, npc, include_ended=ended) == [
                    tie for _, tie in ties if npc in (tie["a"], tie["b"])]
        for npc in people:
            work = occupation.work_of(state, npc)
            if work and work.place:
                assert set(occupation._perhaps_at(state, work.place)) >= {npc} | set(occupation.workmates(state, npc))
