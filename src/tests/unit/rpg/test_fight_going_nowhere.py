"""The word that a fight is going nowhere (docs/rpg/improvements-after-vesper-9.md, section 2.5): when it comes, and
that it names only what the rules allow just then."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules.combat import going_nowhere, ways_out
from app.apps.rpg.rules.combat.fight import FightTurn
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.interactions import gear, gear_items
from tests.support.rpg_fights import whole_turn

COLLECTOR = {"definition_id": "creature:collector", "name": "Toll Collector", "rank": "normal", "level": 3, "hp": 400,
             "defense": 45, "damage_min": 1, "damage_max": 1, "accuracy_bonus": 0, "behaviour": "fearless"}
WORD = "This fight is going nowhere"


def _thing(item_id: str, name: str, level: int = 1, kind: str = "blade", **made: Any) -> dict[str, Any]:
    return {"item_id": item_id, "name": name, "qty": 1, "definition_id": item_id,
            "gear": gear.snapshot(gear.Made(item_id, kind, "common", level=level, **made), gear_items.band_of({}))}


def _document(*items: dict[str, Any], held: str = "", creature: dict[str, Any] = COLLECTOR) -> dict[str, Any]:
    return {
        "state": {"turn_count": 3, "player": {"xp": {"current": 0, "max": 100}, "level": 3}}, "manifest": {}, "runtime_state": {},
        "simulation_state": {
            "location_id": "loc:road",
            "campaign_mechanics": {"creatures": {"creature:collector": creature}},
            "world_model": {"items": [], "start_location_id": "loc:road",
                            "locations": {"loc:road": {"name": "The Road", "present_npcs": []}}},
            "player_state": {"location_id": "loc:road", "rest_point": "loc:road", "hp": 60, "level": 3, "xp": 0,
                             "xp_to_next": 900, "resources": {"hp": {"current": 60, "max": 60}},
                             "inventory_state": {"items": [deepcopy(row) for row in items], "currency": {"gold": 1},
                                                 "equipment": {"main_hand": held} if held else {}}},
        },
    }


def _rounds(document: dict[str, Any], count: int, *, start: int = 0) -> tuple[dict[str, Any], list[tuple[int, FightTurn]]]:
    """So many whole turns of blows: the round each leaves the fight at, with the turn that ended it."""
    seen = []
    for turn in range(start, start + count):
        document, _, last = whole_turn(document, action="attack", target_ref="creature:collector", turn_key=str(turn))
        seen.append((int(document["simulation_state"]["combat_state"]["round"]), last))
    return document, seen


def test_the_word_comes_after_five_rounds_and_not_again_for_five() -> None:
    _, seen = _rounds(_document(), 11)
    assert [number for number, turn in seen if turn.word] == [6, 11]
    word = next(turn.word for _, turn in seen if turn.word)
    assert word.startswith(WORD) and "You could try to break away." in word
    assert "a better weapon would help you more than anything" in word  # bare hands do less than a common blade
    assert not any(way in word.casefold() for way in ("talk", "pay", "parley"))
    assert not any(WORD in line for _, turn in seen for line in turn.lines)  # beside the telling, never in it


def test_a_fight_soon_over_says_nothing() -> None:
    sword = _thing("item:sword", "Long Sword", 3)
    _, seen = _rounds(_document(sword, held="item:sword", creature={**COLLECTOR, "hp": 30, "defense": 1}), 5)
    assert seen[-1][0] == 6 and not any(turn.word for _, turn in seen)


def test_a_foe_that_stops_losing_health_is_noticed_though_the_first_rounds_went_well() -> None:
    combat = {"active": True, "round": 9, "initiative_order": ["player", "foe"],
              "participants": {"player": {"side": "party", "hp": 10}, "foe": {"side": "enemy", "hp": 40, "max_hp": 100}},
              "foes_health": {"seen": [[4, 41], [5, 41], [6, 40], [7, 40], [8, 40]]}}
    going_nowhere.began(combat)
    assert [row[0] for row in combat["foes_health"]["seen"]] == [4, 5, 6, 7, 8, 9]
    assert going_nowhere.said(_document()["simulation_state"], combat).startswith(WORD)


def test_a_stronger_weapon_and_a_bomb_carried_are_named_and_a_lesser_blade_is_not() -> None:
    knife, sword = _thing("item:knife", "Bent Knife", 1), _thing("item:sword", "Long Sword", 3)
    document, _ = _rounds(_document(knife, sword, held="item:knife"), 1)
    simulation = document["simulation_state"]
    assert going_nowhere.stronger_weapon(simulation, simulation["combat_state"]) == "Long Sword"
    document, _ = _rounds(_document(knife, sword, held="item:sword"), 1)
    simulation = document["simulation_state"]
    assert going_nowhere.stronger_weapon(simulation, simulation["combat_state"]) == ""
    bomb = _thing("item:bomb", "Fire Bomb", 3, "bomb", use="throw")
    word = _stuck(_document(knife, sword, bomb, held="item:knife"))
    assert "You could try to break away, take up the Long Sword you carry or throw the Fire Bomb you carry." in word
    assert "Once you are out of it" not in word  # what they need is in the pack


def _stuck(document: dict[str, Any], **row: Any) -> str:
    """The word of a fight five rounds old, with ``row`` written on its foe."""
    document, _ = _rounds(document, 5)
    combat = deepcopy(document["simulation_state"]["combat_state"])
    combat["foes_health"].pop("said", None)
    for actor in combat["participants"].values():
        if actor.get("side") == "enemy":
            actor.update(row)
    return going_nowhere.said(document["simulation_state"], combat)


def test_no_breaking_away_is_named_from_a_foe_that_lets_no_one_go() -> None:
    word = _stuck(_document(), no_escape=True)
    assert word.startswith(WORD) and "break away" not in word and "There is no getting away from this one." in word
    assert "Once you are out of it" not in word


def test_a_pinned_hero_is_not_told_to_break_away() -> None:
    document, _ = _rounds(_document(), 5)
    combat = deepcopy(document["simulation_state"]["combat_state"])
    assert ways_out.may_break_away(combat)
    hero = combat["participants"]["player"]
    hero["status_effects"] = [{"kind": "pinned", "target_actor_id": "player", "duration_turns": 2}]
    assert not ways_out.may_break_away(combat)


def test_breaking_away_ends_it_and_a_failed_try_goes_on_without_the_word_again() -> None:
    outcomes = {"fled": False, "failed": False}
    for seed in range(12):
        document, seen = _rounds(_document(), 5, start=seed * 100)
        assert seen[-1][1].word
        tried = fight(document["simulation_state"], action="flee", turn_key=f"{seed}:flee")
        assert tried is not None and not tried.refused
        if tried.ended == "fled":
            outcomes["fled"] = True
        else:
            outcomes["failed"] = True
            assert tried.ended == "" and tried.word == ""
            after, _ = reduce(document, tried.changes)
            assert after["simulation_state"]["combat_state"]["active"] is True
    assert outcomes == {"fled": True, "failed": True}
