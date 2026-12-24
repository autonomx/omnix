"""A beast won with food and kept (docs/rpg/design/living-nature.md, section 5; scenarios 14 to 16, 22 to 24, 27)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.nature import animal_food, animals, winning
from src.tests.unit.rpg.nature_country import DAY, NOON, country, flood, with_flood

TODAY = NOON // DAY
WOLF = {"definition_id": "wolf", "name": "Grey Wolf", "kind": "beast", "tags": ["wolf"], "level": 1, "rank": "normal",
        "hp": 12, "diet": "meat", "habitats": {"terrains": ["hills"], "site_kinds": []}}
RABBIT = {**WOLF, "definition_id": "rabbit", "name": "Brown Rabbit", "tags": ["rabbit"], "hp": 4, "diet": "plants"}
HORSE = {**WOLF, "definition_id": "horse", "name": "Wild Horse", "tags": ["horse"], "diet": "plants", "large": True}


def _food(name: str, kcal: int, quantity: int, **more: Any) -> dict[str, Any]:
    return {"item_id": name.casefold().replace(" ", "_"), "name": name, "type": "food", "quantity": quantity,
            "kcal": kcal, **more}


def _hills(*pack: dict[str, Any], here: str = "hill", minute: int = NOON, creatures: tuple[dict[str, Any], ...] = (WOLF, HORSE),
           ) -> dict[str, Any]:
    document = country(here=here, minute=minute)
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"] = {"creatures": {row["definition_id"]: dict(row) for row in creatures}}
    simulation["player_state"]["inventory_state"]["items"] = [dict(row) for row in pack]
    simulation["player_state"]["level"] = 1
    return document


RATIONS = _food("Trail Ration", 2500, 9)


def _kept(document: dict[str, Any], creature: dict[str, Any] = WOLF, *, day: int = TODAY, **more: Any) -> dict[str, Any]:
    simulation = document["simulation_state"]
    kept = animals.first_row(simulation, creature, trust="won", day=day).animal
    return reduce(document, [c.AnimalJoined(animal={**kept, **more})])[0]


def _day(document: dict[str, Any], day: int, **more: Any) -> tuple[dict[str, Any], list[str]]:
    changes, lines = animals.day(document["simulation_state"], day, **more)
    return reduce(document, changes)[0], lines


def _animal(document: dict[str, Any]) -> dict[str, Any]:
    return animals.animal(document["simulation_state"])


def _rolls(monkeypatch: Any, *bands: str, natural: int = 9) -> None:
    left = list(bands)

    def check(*_args: Any, **_kwargs: Any) -> Any:
        band = left.pop(0)
        margin = {"success": 3, "cost": -1}.get(band, -12 if band == "bad" else -5)
        return SimpleNamespace(changes=[], lines=[], rolls=(), band="failure" if band == "bad" else band,
                               record={"natural": natural, "margin": margin})

    monkeypatch.setattr(checks, "check", check)


def _try(document: dict[str, Any], day: int, creature: dict[str, Any] = WOLF, **more: Any) -> tuple[dict[str, Any], Any]:
    asked = {"creature": creature["definition_id"], "level": 1, "rank": "normal", "affixes": (), "place_id": "hill",
             "turn_key": str(day), **more}
    tried = winning.attempted(document["simulation_state"], day=day, **asked)
    return reduce(document, tried.changes)[0], tried


# -- winning one (scenarios 14 and 24) ------------------------------------------------------------------------------------
def test_three_days_of_food_with_a_failure_between_win_it(monkeypatch):
    _rolls(monkeypatch, "success", "failure", "success", "success")
    document = _hills(RATIONS)
    for day in (0, 1, 3):
        document, tried = _try(document, TODAY + day)
        assert not tried.follows and not _animal(document)
    document, tried = _try(document, TODAY + 6)
    assert tried.follows and "it follows" in tried.lines[-1]
    row = _animal(document)
    assert (row["creature"], row["trust"], row["place"], row["hp"]) == ("wolf", 40, "with", row["max_hp"])
    assert not winning.attempt(document["simulation_state"])  # it is won: nothing is under way


def test_the_day_after_the_week_it_has_gone(monkeypatch):
    _rolls(monkeypatch, "success", "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    document, _ = _try(document, TODAY + 1)
    document, lines = _day(document, TODAY + 6)
    assert winning.attempt(document["simulation_state"]) and not lines
    document, lines = _day(document, TODAY + 7)
    assert not winning.attempt(document["simulation_state"]) and lines == ["The grey wolf you were feeding has moved on."]


def test_a_try_a_day_and_nothing_without_a_days_food(monkeypatch):
    _rolls(monkeypatch, "success", "cost")
    document, _ = _try(_hills(RATIONS), TODAY)
    _, again = _try(document, TODAY)
    assert "enough of you for today" in again.refused and not again.changes
    document, tried = _try(document, TODAY + 1)  # at a cost: it wants another day's food
    assert [change.quantity for change in tried.changes if isinstance(change, c.ItemRemoved)] == [2]
    _, poor = _try(_hills(_food("Apple", 90, 1)), TODAY)
    assert "haven't a day's meat" in poor.refused and not poor.changes  # nothing taken, no hour spent


def test_another_beast_is_asked_about_first(monkeypatch):
    _rolls(monkeypatch, "success", "success")
    document = _hills(RATIONS, creatures=(WOLF, RABBIT))
    document, _ = _try(document, TODAY)
    _, asked = _try(document, TODAY + 1, RABBIT)
    assert asked.asks and "grey wolf" in asked.refused and not asked.changes
    document, _ = _try(document, TODAY + 1, RABBIT, confirmed=True)
    assert winning.attempt(document["simulation_state"])["creature"] == "rabbit"


def test_a_bad_failure_turns_a_meat_eater_and_ends_it(monkeypatch):
    _rolls(monkeypatch, "success", "bad", "bad")
    document, _ = _try(_hills(RATIONS, creatures=(WOLF, RABBIT)), TODAY)
    before = document["simulation_state"]
    document, tried = _try(document, TODAY + 1)
    assert tried.turned and not winning.attempt(document["simulation_state"])
    assert winning.comes_at(before)["members"] == [{"definition_id": "wolf", "level": 1, "rank": "normal", "affixes": []}]
    _, tried = _try(document, TODAY + 1, RABBIT)
    assert not tried.turned


def test_the_kinds_that_can_be_won():
    simulation = _hills()["simulation_state"]
    stored = {"definition_id": "x", "name": "The Glimmer", "kind": "beast"}
    assert winning.tameable(simulation, WOLF)
    assert not winning.tameable(simulation, stored)  # no word told what it is
    assert winning.tameable(simulation, {**stored, "tame": True})
    assert winning.tameable(simulation, {**stored, "kind_told": True})
    assert not winning.tameable(simulation, {**WOLF, "tame": False})
    assert not winning.tameable(simulation, {**WOLF, "kind": "person"})


# -- meeting one (scenarios 22 and 23) ------------------------------------------------------------------------------------
def _met(document: dict[str, Any], context: str, **more: Any) -> dict[str, Any]:
    met = fight(document["simulation_state"], action="confront", turn_key="9",
                encounter={"members": [{"definition_id": "wolf", "level": 1, "rank": "normal", "affixes": []}],
                           "context": context, **more})
    return reduce(document, met.changes)[0]


@pytest.mark.parametrize(("context", "offered"), [("passing", True), ("scavenging", True), ("defending", False),
                                                  ("hunting", False)])
def test_what_means_no_harm_may_be_handled(context, offered):
    simulation = _met(_hills(RATIONS), context)["simulation_state"]
    assert bool(winning.willing(simulation, simulation["combat_state"])) is offered


def test_the_first_try_ends_the_meeting(monkeypatch):
    _rolls(monkeypatch, "success")
    document = _met(_hills(RATIONS), "passing")
    turn = fight(document["simulation_state"], action="handle", turn_key="10")
    assert turn.ended == "let_pass"
    assert not [one for one in turn.changes if isinstance(one, (c.ExperienceGained, c.ItemAdded))]
    document, _ = reduce(document, turn.changes)
    assert document["simulation_state"]["combat_state"]["active"] is False
    assert winning.attempt(document["simulation_state"])["place_id"] == "hill"


def test_a_natural_one_with_a_passing_wolf_and_the_fight_goes_on(monkeypatch):
    _rolls(monkeypatch, "bad", natural=1)
    document = _met(_hills(RATIONS), "passing")
    turn = fight(document["simulation_state"], action="handle", turn_key="10")
    document, _ = reduce(document, turn.changes)
    combat = document["simulation_state"]["combat_state"]
    assert not turn.ended and combat["active"] is True
    assert not winning.willing(document["simulation_state"], combat)


def test_no_handling_after_a_blow():
    document = _met(_hills(RATIONS), "passing")
    turn = fight(document["simulation_state"], action="attack", target_ref="wolf", turn_key="10")
    document, _ = reduce(document, turn.changes)
    combat = document["simulation_state"]["combat_state"]
    if combat["active"]:
        assert not winning.willing(document["simulation_state"], combat)
        refused = fight(document["simulation_state"], action="handle", turn_key="11")
        assert refused.refused


def test_striking_one_of_its_kind_there_ends_it(monkeypatch):
    _rolls(monkeypatch, "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    changes, lines = winning.struck(document["simulation_state"], "wolf", TODAY)
    assert not winning.attempt(reduce(document, changes)[0]["simulation_state"]) and lines
    assert winning.struck(document["simulation_state"], "horse", TODAY) == ([], [])


# -- keeping it (scenario 15 and 24) --------------------------------------------------------------------------------------
def test_unfed_it_loses_its_trust_until_it_goes():
    document = _kept(_hills(here="town", creatures=(WOLF, HORSE)))  # a town: nothing to find for itself
    for day in range(1, 4):
        document, lines = _day(document, TODAY + day)
        document["simulation_state"]["environment"]["absolute_minutes"] += DAY
    assert _animal(document)["trust"] == 40 - 20  # the day it joined was fed
    for day in range(4, 6):
        document, lines = _day(document, TODAY + day)
    assert not _animal(document) and any("no trust left" in line for line in lines)


def test_four_rations_feed_a_small_one_eight_days_and_a_large_one_four():
    for creature, days in ((WOLF, 8), (HORSE, 4)):
        document = _kept(_hills({**RATIONS, "quantity": 4}, here="town"), creature)
        trust = []
        for day in range(2, 2 + days):
            document, _ = _day(document, TODAY + day)
            trust.append(_animal(document)["trust"])
        assert trust == [40 + 3 * (one + 1) for one in range(days)]
        assert not document["simulation_state"]["player_state"]["inventory_state"]["items"]
        document, lines = _day(document, TODAY + 2 + days)
        assert _animal(document)["trust"] == trust[-1] - 10 and "goes hungry" in lines[0]


def test_a_snack_is_no_days_food_and_stays_in_the_pack():
    document = _hills(_food("Jerky", 200, 1), here="town")
    document, _ = _day(_kept(document), TODAY + 2)
    assert document["simulation_state"]["player_state"]["inventory_state"]["items"][0]["quantity"] == 1
    assert _animal(document)["trust"] == 30


def test_one_that_feeds_itself_where_there_is_prey():
    document = _kept(_hills(creatures=(WOLF, {**RABBIT, "habitats": WOLF["habitats"]})))
    assert animal_food.finds_its_own(document["simulation_state"], _animal(document), WOLF, "hill", NOON)
    document, lines = _day(document, TODAY + 2)
    assert _animal(document)["trust"] == 43 and not lines
    burning = with_flood(document, flood(kind="wildfire", places=("hill",)))["simulation_state"]
    assert not animal_food.finds_its_own(burning, animals.animal(burning), WOLF, "hill", NOON)


def test_hurt_in_a_fight_it_is_back_on_the_fourth_day_with_half_its_health():
    document = _kept(_hills(RATIONS), hp=0, state="away", away_until=TODAY + 3)
    for day in (1, 2):
        document, _ = _day(document, TODAY + day)
        assert _animal(document)["state"] == "away"
    document, lines = _day(document, TODAY + 3)
    row = _animal(document)
    assert (row["state"], row["hp"], row["trust"]) == ("well", row["max_hp"] // 2, 30)
    document, _ = _day(document, TODAY + 4)
    assert _animal(document)["hp"] == row["hp"] + max(1, row["max_hp"] // 10)


def test_care_once_a_day_and_a_name():
    document = _kept(_hills(), hp=2)
    cared = animals.act(document["simulation_state"], "care", minute=NOON)
    document, _ = reduce(document, cared.changes)
    assert _animal(document)["trust"] == 44 and _animal(document)["hp"] > 2 and cared.minutes == 30
    assert animals.act(document["simulation_state"], "care", minute=NOON).refused
    document, _ = reduce(document, animals.act(document["simulation_state"], "name", name=' "Ash" ').changes)
    assert animals.called(document["simulation_state"], _animal(document)) == "Ash"
    assert animals.act(document["simulation_state"], "name").refused


# -- where it is (scenario 16) --------------------------------------------------------------------------------------------
def _goes(document: dict[str, Any], place: str) -> tuple[dict[str, Any], list[str]]:
    document["simulation_state"]["player_state"]["location_id"] = place
    document["simulation_state"]["location_id"] = place
    changes, lines = animals.comes_along(document["simulation_state"])
    return reduce(document, changes)[0], lines


def test_a_large_one_waits_at_the_edge_of_a_town_through_a_visit():
    document = _kept(_hills({**RATIONS}), HORSE)
    document, lines = _goes(document, "town")
    assert lines == ["The wild horse waits for you at the edge of town."] and _animal(document)["place"] == "waiting"
    for day in (2, 3, 4, 5, 6):  # however long: the hero is near, and feeds it
        document, _ = _day(document, TODAY + day)
        document, lines = _goes(document, "town")
        assert not lines
    assert _animal(document)["trust"] == 55
    document, lines = _goes(document, "ford")
    assert lines == ["The wild horse joins you again."] and _animal(document)["place_id"] == "ford"


def test_a_large_one_comes_after_the_hero_from_one_town_to_the_next():
    document, _ = _goes(_kept(_hills({**RATIONS}), HORSE), "town")
    document, lines = _goes(document, "city")  # in one turn, by whatever road
    assert lines == ["The wild horse waits for you at the edge of town."]
    assert (_animal(document)["place"], _animal(document)["place_id"]) == ("waiting", "city")
    assert _goes(document, "city")[1] == []  # said once
    changes, lines = animals.left_at_stop(document["simulation_state"], "city")  # and a line leaves it here, not there
    document, _ = reduce(document, changes)
    assert "can't come aboard" in lines[0] and _animal(document)["place_id"] == "city"
    document, _ = _goes(document, "hill")
    assert _animal(document)["place_id"] == "city"


def test_a_large_one_left_outside_a_roof_waits_near_it():
    document = _kept(_hills({**RATIONS}), HORSE)
    places = document["simulation_state"]["world_model"]["locations"]
    places["hall"] = {"name": "The Hall", "region_id": "vale", "environment": {"exposure": "indoor"}}
    assert not animals.admits(document["simulation_state"], "hall", HORSE)
    routes = document["simulation_state"]["world_model"]["routes"]
    routes.append({"id": "farm~hall", "from": "farm", "to": "hall", "travel_time": "1 hours"})
    document, lines = _goes(document, "hall")
    assert lines == ["The wild horse waits for you outside."] and _animal(document)["place_id"] in {"farm", "hill"}


def test_a_small_one_goes_everywhere():
    document, lines = _goes(_kept(_hills()), "town")
    assert not lines and _animal(document)["place"] == "with" and _animal(document)["place_id"] == "town"


def test_one_told_to_stay_waits_to_be_called_and_minds_being_left():
    document = _kept(_hills(creatures=(WOLF, {**RABBIT, "habitats": WOLF["habitats"]})))
    document, _ = reduce(document, animals.act(document["simulation_state"], "stay").changes)
    document, _ = _goes(document, "ford")
    assert _animal(document)["place"] == "staying" and _animal(document)["place_id"] == "hill"
    assert animals.act(document["simulation_state"], "come").refused
    trust = []
    for day in range(1, 7):
        document, _ = _day(document, TODAY + day)
        trust.append(_animal(document)["trust"])
    assert trust == [40, 43, 46, 46, 46, 46]  # fed by the land, and from the fourth night on missing the hero
    document, _ = _goes(document, "hill")
    assert _animal(document)["place"] == "staying"
    document, _ = reduce(document, animals.act(document["simulation_state"], "come").changes)
    assert _animal(document)["place"] == "with"


def test_a_line_takes_a_small_one_and_leaves_a_large_one_at_its_stop():
    small = _kept(_hills())
    assert animals.left_at_stop(small["simulation_state"], "hill") == ([], [])
    large = _kept(_hills(), HORSE)
    changes, lines = animals.left_at_stop(large["simulation_state"], "hill")
    large, _ = reduce(large, changes)
    assert "can't come aboard" in lines[0]
    large, lines = _goes(large, "ford")
    assert not lines and _animal(large)["place_id"] == "hill"  # it stays at the stop, not wherever the hero gets out
    large, lines = _goes(large, "hill")
    assert _animal(large)["place"] == "with"


def test_one_left_at_a_stop_bears_as_many_nights_as_one_told_to_stay():
    trusts = []
    for left in (lambda sim: animals.left_at_stop(sim, "hill")[0], lambda sim: animals.act(sim, "stay").changes):
        document = _kept(_hills(), HORSE)
        document, _ = reduce(document, left(document["simulation_state"]))
        document, _ = _goes(document, "ford")
        trusts.append([])
        for day in range(1, 7):
            document, _ = _day(document, TODAY + day)
            trusts[-1].append(_animal(document)["trust"])
    assert trusts[0] == trusts[1] and trusts[0][2] > trusts[0][1] and trusts[0][5] <= trusts[0][2]


def test_one_waiting_where_a_fire_comes_goes_to_the_next_place():
    document = _kept(_hills(), place="staying")
    document = with_flood(document, flood(kind="wildfire", places=("hill",)))
    document, _ = _goes(document, "town")
    assert _animal(document)["place_id"] == "city"  # a road away, as the town is, and before it by name


# -- what it does (5.4) ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("trust", "does"), [(24, (False, False, False)), (25, (True, False, False)), (40, (True, True, False)),
                                             (70, (True, True, True))])
def test_what_its_trust_brings(trust, does):
    simulation = _kept(_hills(), trust=trust)["simulation_state"]
    assert (animals.keeps_watch(simulation), animals.tracks(simulation), animals.fights(simulation)) == does


def test_it_counts_as_one_more_to_be_seen_and_is_no_person():
    from app.apps.rpg.rules.intrigue import hiding
    from app.apps.rpg.rules.routines import with_hero

    document = _hills()
    before = hiding.difficulty(document["simulation_state"], [])
    simulation = _kept(document)["simulation_state"]
    assert hiding.difficulty(simulation, []) == before + 1 and not with_hero(simulation)
