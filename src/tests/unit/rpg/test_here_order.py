"""Who is here, in the order that matters to the hero, and how many of them a scene names (rules/here_order.py)."""
from __future__ import annotations

from app.apps.rpg.rules import here_order
from app.apps.rpg.session.scene_telling import people_here
from tests.unit.rpg.test_routines import SQUARE, _at, _simulation

NOON = _at(12)


def _street(count: int, *, activity: str = "", light: bool = True, **asked) -> tuple[dict, list[str]]:
    """A square with ``count`` made people, each at a trade of their own or all at ``activity``."""
    simulation = _simulation(hero_at=SQUARE, **asked)
    crowd = [f"npc:made{n:02}" for n in range(count)]
    world = simulation["world_model"]
    world["npcs"].update({npc: {"name": f"Made {n:02}", "location_id": SQUARE, **({"light": True} if light else {})}
                          for n, npc in enumerate(crowd)})
    world["routines"] += [{"npc_id": npc, "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": SQUARE, "activity": activity or f"trade {n}"}]}
        for n, npc in enumerate(crowd)]
    return simulation, crowd


def _spoke(simulation: dict, npc_id: str, tick: int) -> None:
    simulation.setdefault("dialogue", {}).setdefault("exchanges", {})[npc_id] = [{"tick": tick, "player": "Hello."}]


def test_a_congregation_is_a_number_after_the_people_worth_a_name() -> None:
    """A look at a chapel during its service listed 28 people, 25 of them "(observance)"."""
    simulation, crowd = _street(6, activity="observance", party=("npc:cy",), scene=("npc:bo",))
    here = lambda ids: here_order.who_is_here(simulation, ids, NOON)  # noqa: E731
    assert here(["npc:bo", *crowd, "npc:cy"]) == ["Here: Bo, 6 others (observance).", "With you: Cy."]
    assert here(crowd) == ["Here: 6 people (observance)."]
    assert here(crowd[:2]) == ["Here: Made 00 (observance), Made 01 (observance)."]
    simulation["world_model"]["npcs"][crowd[0]].pop("light")  # someone the hero has met keeps their name
    assert here(crowd) == ["Here: Made 00 (observance), 5 others (observance)."]


def test_a_full_street_is_five_names_and_a_number() -> None:
    """The playtest: a wait in Lantern Street told 75 people by name, each at a trade of their own."""
    simulation, crowd = _street(20, scene=("npc:bo",), party=("npc:cy",))
    here, beside = here_order.who_is_here(simulation, [*crowd, "npc:bo", "npc:cy"], NOON)
    assert beside == "With you: Cy."  # a companion is one of the five
    assert "Bo" in here and here.count("Made") == here_order.SCENE_NAMED - 2
    assert here.endswith("17 more at their own business.")


def test_whoever_was_asked_for_or_just_spoken_to_is_named_however_many_are_here() -> None:
    simulation, crowd = _street(20, activity="observance")
    simulation["tick"] = 40
    [asked] = here_order.who_is_here(simulation, crowd, NOON, asked=crowd[-1])
    assert asked == "Here: Made 19 (observance), 19 others (observance)."
    _spoke(simulation, crowd[7], 39)
    [spoken] = here_order.who_is_here(simulation, crowd, NOON)
    assert spoken == "Here: Made 07 (observance), 19 others (observance)."
    everyone = [f"npc:old{n}" for n in range(5)]  # five who matter more, and the one just asked for is still named
    simulation["world_model"]["npcs"].update({npc: {"name": f"Old {n}", "location_id": SQUARE} for n, npc in enumerate(everyone)})
    named = here_order.named_in_scene(simulation, [*crowd, *everyone], asked=crowd[-1])
    assert len(named) == here_order.SCENE_NAMED and crowd[-1] in named


def test_the_order_is_companions_and_kin_then_who_waits_on_the_hero_then_the_rest() -> None:
    simulation, crowd = _street(12, party=("npc:cy",))
    simulation["tick"] = 500
    world = simulation["world_model"]
    world["npcs"]["npc:author"] = {"name": "Zed the storyteller", "location_id": SQUARE}  # the world's own person
    simulation["quest_state"] = {"quests": [
        {"quest_id": "quest:rats", "status": "available", "giver_id": crowd[9], "title": "Rats"},
        {"quest_id": "quest:end", "status": "available", "giver_id": crowd[8], "tier": "finale"}]}
    for tick, npc in enumerate(crowd[2:6]):  # the first of the four is known, the last three lately spoken to
        _spoke(simulation, npc, 100 + tick)
    simulation["relationship_state"] = {crowd[1]: {"trust": 4}}
    order = here_order.ranks(simulation, [*crowd, "npc:author", "npc:cy"])
    assert list(order)[:8] == ["npc:cy", crowd[9], crowd[3], crowd[4], crowd[5], crowd[1], crowd[2], "npc:author"]
    assert [order[npc] for npc in ("npc:cy", crowd[9], crowd[3], crowd[1], "npc:author")] == [
        here_order.FAMILY, here_order.FOR_YOU, here_order.SPOKEN, here_order.KNOWN, here_order.OTHERS]
    assert list(order)[8:] == [npc for npc in crowd if npc not in (*crowd[1:6], crowd[9])]  # by name, then by id
    assert list(here_order.ranks(simulation, reversed([*crowd, "npc:author", "npc:cy"]))) == list(order)


def test_an_open_debt_either_way_is_something_for_the_hero() -> None:
    simulation, crowd = _street(4)
    assert here_order.with_something(simulation, crowd) == set()
    simulation["world_economy"] = {"loans": {
        "loan:1": {"lender_id": crowd[0], "borrower": "hero", "borrower_id": "", "state": "open"},
        "loan:2": {"lender_id": "", "borrower": "npc:account", "borrower_id": crowd[1], "state": "defaulted"},
        "loan:3": {"lender_id": crowd[2], "borrower": "hero", "borrower_id": "", "state": "repaid"}}}
    assert here_order.with_something(simulation, crowd) == {crowd[0], crowd[1]}


def test_the_narrator_is_handed_five_names_and_the_number_of_the_others() -> None:
    simulation, crowd = _street(20, light=False)
    told = people_here(simulation, "The hero looks around. Made 19 waves.", crowd)
    names = [row["name"] for row in told["people_here"]]
    assert names[0] == "Made 19" and len(names) == here_order.SCENE_NAMED
    assert told["people_here_more"] == 15
    assert people_here(simulation, "", []) == {}
    assert "people_here_more" not in people_here(simulation, "", crowd[:5])


def test_a_trade_is_said_only_where_it_can_be_seen() -> None:
    """A world may write what somebody really is in their role."""
    simulation, crowd = _street(2)
    people = simulation["world_model"]["npcs"]
    people[crowd[0]]["role"] = "chandler"
    people["npc:author"] = {"name": "Zed", "role": "the masked killer", "location_id": SQUARE}
    assert here_order.trades(simulation, [*crowd, "npc:author"]) == {crowd[0]: "chandler"}
