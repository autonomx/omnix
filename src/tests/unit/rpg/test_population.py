"""A town's people (docs/rpg/design/population.md): the package's checks, code's prices, the fold, light people
deepened, home steps, the crowd, the area fill standing aside and a slice a turn."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules import population as pop
from app.apps.rpg.rules import routines
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.proposals import _capped, fold_in

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
TOWN = "location:aurelia:starfall-village"
GUILD = "location:aurelia:wayfarer-guild"


def _document() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))


def _inputs(make: int = 3, missing: tuple[str, ...] = ("drink",)) -> dict:
    return {"unit": {"id": TOWN, "kind": "town", "size": "village", "anchor": TOWN, "places": [TOWN, GUILD]},
            "make": make, "places": [{"id": TOWN, "missing": []}, {"id": GUILD, "missing": list(missing)}],
            "authored": [{"name": "Elyra Moonroot"}], "names_taken": ["Elyra Moonroot", "Taken Name"],
            "secrets": ["Hollis Venn forged the ledger"]}


def _person(name: str, workplace: str = TOWN, sells: list | None = None, day: list | None = None) -> dict:
    return {"name": name, "job": "baker", "workplace": workplace, "household": "the Brook family",
            "line": "Flour on her sleeves.", "sells": sells or [],
            "day": day if day is not None else [{"from_hour": 22, "to_hour": 6, "where": "home", "doing": "asleep"},
                                                 {"from_hour": 6, "to_hour": 22, "where": workplace, "doing": "working"}]}


def _answer() -> dict:
    return {"people": [_person("Ada Brook"), _person("Cole Brook"),
                       _person("Dara Vell", GUILD, [{"kind": "drink", "name": "Pear cider", "value": "cheap"},
                                                    {"kind": "weapon", "name": "Sword"}])],
            "crowd": [{"place": TOWN, "part_of_day": "evening", "count": 30}, {"place": "elsewhere", "count": 3}]}


WORLD = {"offers": {"npc:x": [{"service_kind": "drink", "price": {"copper": 4}},
                              {"service_kind": "drink", "price": {"silver": 1}},
                              {"service_kind": "drink", "price": {"copper": 2}}]}}


def test_a_good_answer_is_kept_whole_with_prices_set_by_code() -> None:
    package, dropped, failure = pop.checked_package(_answer(), _inputs(), WORLD)
    assert failure == "" and dropped == []
    assert [person["name"] for person in package["people"]] == ["Dara Vell", "Ada Brook", "Cole Brook"]  # traders first
    trader = package["people"][0]
    assert trader["sells"] == [{"kind": "drink", "name": "Pear cider", "description": "", "price": {"gold": 0, "silver": 0, "copper": 2}}]
    assert trader["id"] == pop.person_id(TOWN, "Dara Vell") and trader["id"].startswith("pop:")
    assert package["crowd"] == {TOWN: {"evening": 30}} and package["digest"]
    # A made seller's goods are plain things: priced by what a meal costs, not by the world's arms and gear.
    gear = {"offers": {"smith": [{"service_kind": "shop_goods", "price": {"gold": 3}}],
                       "cook": [{"service_kind": "meal", "price": {"copper": 3}}]}}
    assert pop.price_for(gear, "shop_goods") == {"gold": 0, "silver": 1, "copper": 0}
    assert pop.price_for({}, "lodging") == {"gold": 0, "silver": 5, "copper": 0}  # a world selling none: the fallback


def test_wrong_people_are_dropped_one_by_one_and_the_day_is_tidied() -> None:
    answer = _answer()
    answer["people"] += [_person("Taken Name"), _person("Elyra Swift"), _person("Hollis Venn"),
                         _person("Odd Place", workplace="location:elsewhere"),
                         _person("Twice Over", day=[{"from_hour": 6, "to_hour": 12, "where": TOWN},
                                                    {"from_hour": 10, "to_hour": 14, "where": TOWN}])]
    package, dropped, failure = pop.checked_package(answer, _inputs(make=3), WORLD)
    assert failure == "" and len(package["people"]) == 3
    assert {line.split(":")[0] for line in dropped} == {"Taken Name", "Elyra Swift", "Hollis Venn", "Odd Place", "Twice Over"}
    day, why = pop._day([{"from_hour": 8, "to_hour": 12, "where": TOWN}, {"from_hour": 12, "to_hour": 18, "where": TOWN}],
                        {TOWN, "home"})
    assert why == "" and day == [{"from_hour": 18, "to_hour": 8, "where": "home", "doing": "at home"},
                                 {"from_hour": 8, "to_hour": 18, "where": TOWN, "doing": ""}]


def test_the_unit_fails_when_too_few_are_left_or_a_trade_has_no_seller() -> None:
    assert pop.checked_package({"people": [_person("Ada Brook")]}, _inputs(make=6), WORLD)[2].startswith("1 people kept")
    answer = _answer()
    answer["people"][2]["sells"] = []
    assert pop.checked_package(answer, _inputs(), WORLD)[2] == f"no one sells drink at {GUILD}"


def _folded(document: dict, package: dict, index: int = 0) -> dict:
    payload = pop.slices(package)[index]
    folded = pop.fold_population(document, payload)
    assert not folded.refused, folded.refused
    return reduce(document, list(folded.changes))[0]


def test_a_slice_folds_in_once_and_a_trader_sells() -> None:
    document = _document()
    package = pop.checked_package(_answer(), _inputs(), WORLD)[0]
    after = _folded(document, package)
    simulation = after["simulation_state"]
    world = simulation["world_model"]
    trader = pop.person_id(TOWN, "Dara Vell")
    assert world["npcs"][trader]["light"] is True and world["providers"][trader]["location_id"] == GUILD
    assert world["offers"][trader][0]["price"] == {"gold": 0, "silver": 0, "copper": 2}
    assert "drink" in world["locations"][GUILD]["services"]
    assert pop.complete(simulation, TOWN) and pop.peopled(simulation, GUILD) == TOWN
    assert pop.fold_population(after, pop.slices(package)[0]).refused  # a second fold of the slice
    try:
        reduce(after, list(pop.fold_population(document, pop.slices(package)[0]).changes))
        raise AssertionError("folded twice")
    except ChangeRejected:
        pass


def test_a_name_the_campaign_has_is_skipped_not_the_town() -> None:
    document = _document()
    answer = _answer()
    answer["people"][0]["name"] = "Ada Brook"
    package = pop.checked_package(answer, _inputs(), WORLD)[0]
    document["simulation_state"]["world_model"]["npcs"]["gm:c:ada"] = {"name": "Ada Brook"}
    change = pop.fold_population(document, pop.slices(package)[0]).changes[0]
    assert change.skipped == ["Ada Brook"] and len(change.people) == 2


def test_home_keeps_a_person_in_no_place_and_the_crowd_is_a_phrase() -> None:
    package = pop.checked_package(_answer(), _inputs(), WORLD)[0]
    simulation = _folded(_document(), package)["simulation_state"]
    ada = pop.person_id(TOWN, "Ada Brook")
    assert routines.whereabouts(simulation, 23 * 60)[ada].location_id == ""
    assert routines.whereabouts(simulation, 9 * 60)[ada].location_id == TOWN
    assert ada not in routines.present_at(simulation, TOWN, 23 * 60)
    assert pop.crowd_line(simulation, TOWN, 19 * 60) == ["It is busy, full of people."]
    assert pop.crowd_line(simulation, TOWN, 9 * 60) == []
    # a world with a place whose id is "home" keeps it a place
    simulation["world_model"]["locations"][routines.HOME] = {"name": "Home Farm"}
    assert routines.whereabouts(simulation, 23 * 60)[ada].location_id == routines.HOME


def test_a_light_person_is_deepened_once() -> None:
    package = pop.checked_package(_answer(), _inputs(), WORLD)[0]
    document = _folded(_document(), package)
    ada = pop.person_id(TOWN, "Ada Brook")
    rows = [{"type": "dialogue_exchanged", "npc_id": ada}, {"type": "dialogue_exchanged", "npc_id": "npc:elyra-moonroot"}]
    assert pop.deepen_triggers(document["simulation_state"], rows) == [ada]
    assert pop.deepen_triggers(document["simulation_state"], [*rows, {"type": "trade_remembered", "provider_id": ada}]) == []
    folded = pop.fold_deepen(document, {"npc_id": ada, "goals": [{"summary": "Open a second oven", "topics": ["bread"]}],
                                        "secret": "She sells yesterday's bread as fresh.",
                                        "knowledge": [{"text": "The mill wheel sticks in frost.", "topics": ["mill"]}]})
    after = reduce(document, list(folded.changes))[0]
    person = after["simulation_state"]["world_model"]["npcs"][ada]
    assert "light" not in person and person["secrets"] == ["She sells yesterday's bread as fresh."]
    assert pop.fold_deepen(after, {"npc_id": ada}).refused


def test_the_area_fill_stands_aside_in_a_peopled_town() -> None:
    from app.apps.rpg.rules.inventions import fold_area_entry

    package = pop.checked_package(_answer(), _inputs(), WORLD)[0]
    document = _folded(_document(), package)
    region = document["simulation_state"]["world_model"]["locations"][TOWN]["region_id"]
    entry = {"kind": "person", "name": "Fen Marsh", "description": "A carter.", "play": {"location_id": TOWN, "role": "carter"}}
    assert fold_area_entry(document, {"area_id": region, "entry": entry}).refused == "the town there is peopled already"


NAMES = ["Ada", "Bram", "Cole", "Dara", "Edda", "Finn", "Gale", "Hale", "Ivo", "Jory", "Kell"]


def test_a_turn_folds_one_slice_and_the_document_upgrades() -> None:
    answer = _answer()
    answer["people"] += [_person(f"{name} Marsh") for name in NAMES]
    package = pop.checked_package(answer, _inputs(make=14), WORLD)[0]
    parts = pop.slices(package)
    assert [len(part["people"]) for part in parts] == [8, 6] and "crowd" in parts[0] and "crowd" not in parts[1]
    proposals = [Proposal(proposal_id=f"p{index}", kind="population", source="game_master", after_revision=1,
                          payload=parts[index]) for index in (1, 0)]
    assert [proposal.proposal_id for proposal in _capped(proposals)] == ["p0"]  # one slice a turn, the first first
    document, record = fold_in(_document(), proposals)
    assert len(record.folded) == 1 and not pop.complete(document["simulation_state"], TOWN)
    document, record = fold_in(document, proposals[:1])  # the next turn: p0 is spent
    assert len(record.folded) == 1 and pop.complete(document["simulation_state"], TOWN)
    assert len([npc for npc in document["simulation_state"]["world_model"]["npcs"] if npc.startswith("pop:")]) == 14
    assert _document()["simulation_state"]["population"] == {}


def test_ids_tell_apart_names_that_slug_alike_and_a_repeated_name_is_dropped() -> None:
    assert pop.person_id(TOWN, "Zoë Brook") != pop.person_id(TOWN, "Zoe Brook")
    assert pop.person_id(TOWN, "Ada  Brook") == pop.person_id(TOWN, "ada brook")
    assert pop.person_id(TOWN, "Ada Brook") != pop.person_id(GUILD, "Ada Brook")
    answer = _answer()
    answer["people"] += [_person("Zoë Brook"), _person("Zoe Brook"), _person("ada  brook")]
    package, dropped, failure = pop.checked_package(answer, _inputs(make=5), WORLD)
    assert failure == "" and len({person["id"] for person in package["people"]}) == len(package["people"]) == 5
    assert [line.split(":")[0] for line in dropped] == ["ada brook"]


def test_a_whole_day_at_home_is_one_step() -> None:
    day, why = pop._day([{"from_hour": 0, "to_hour": 24, "where": "home", "doing": "abed"}], {TOWN, "home"})
    assert why == "" and day == [{"from_hour": 0, "to_hour": 24, "where": "home", "doing": "abed"}]
    assert pop._hours({"from_hour": 6, "to_hour": 6}) is None and pop._hours({"from_hour": 24, "to_hour": 0}) is None


def test_people_of_a_place_the_campaign_has_not_found_are_skipped() -> None:
    document = _document()
    document["simulation_state"]["world_model"]["locations"][GUILD]["hidden"] = True
    package = pop.checked_package(_answer(), _inputs(), WORLD)[0]
    change = pop.fold_population(document, pop.slices(package)[0]).changes[0]
    assert change.skipped == ["Dara Vell"] and len(change.people) == 2


def test_the_area_fill_leaves_a_town_peopled_on_arrival_to_the_town(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import area_call
    from app.apps.rpg.narration.game_master.area_call import checked

    monkeypatch.setattr(area_call, "_wanted", lambda simulation, area_id: {"person": 2})

    document = _document()
    region = document["simulation_state"]["world_model"]["locations"][TOWN]["region_id"]
    rows = [{"kind": "person", "name": "Fen Marsh", "description": "A carter.", "play": {"location_id": TOWN}}]
    kept, dropped = checked(document, region, rows, townsfolk_at=frozenset({TOWN, GUILD}))
    assert kept == [] and dropped == ["person: the town there is peopled on arrival"]
    assert checked(document, region, rows)[0] == rows


def test_a_made_person_may_carry_a_hire_a_broker_can_list() -> None:
    from app.apps.rpg.rules.brokers.opportunities import hireable_goals

    inputs = {**_inputs(), "creatures": [{"id": "creature:echo-wolf", "name": "Echo Wolf"}]}
    answer = _answer()
    answer["people"][0]["hire"] = {"summary": "Wolves take her hens; she wants them gone.", "pay": 12,
                                   "creature": "creature:echo-wolf", "count": 2}
    answer["people"][1]["hire"] = {"summary": "A dragon.", "pay": 12, "creature": "creature:dragon"}  # not the world's
    answer["people"][2]["hire"] = {"summary": "Too dear.", "pay": 9000, "creature": "creature:echo-wolf"}
    package, dropped, failure = pop.checked_package(answer, inputs, WORLD)
    assert failure == "" and dropped == []  # a hire that fails is dropped alone; its person stays
    hired = {person["name"]: person.get("hire") for person in package["people"]}
    assert hired["Ada Brook"] == {"summary": "Wolves take her hens; she wants them gone.", "pay": 12,
                                  "done_when": {"kind": "defeat", "subject": "creature:echo-wolf", "count": 2}}
    assert hired["Cole Brook"] is None and hired["Dara Vell"] is None
    without = pop.checked_package(_answer(), inputs, WORLD)[0]
    assert without["digest"] != package["digest"]  # the hire is part of the package the world keeps
    after = _folded(_document(), package)
    [(npc_id, goal)] = [(npc, goal) for npc, goal in hireable_goals(after["simulation_state"])
                        if npc == pop.person_id(TOWN, "Ada Brook")]
    assert goal["goal_id"] == f"goal:{npc_id}:hire" and goal["hire"]["pay"] == 12
