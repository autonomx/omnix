"""The word that a fight is going nowhere, and what can really be done about it (improvements-after-vesper-9.md, section
2.5): at the pace of the last five rounds, the foes wouldn't be down within ten more.

It comes as the hero's turn begins, because breaking away takes the whole of it. Code works out when, from what the foes
have lost, and names only ways the rules allow just then: each is checked by the rule that would play it
(``ways_out.py``, the hero's gear, a bomb carried). Never talking or paying: the game refuses both once blows are struck.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import ItemEquipped
from app.apps.rpg.rules.combat import hero_turn, shots, ways_out
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import blow_price, common_blade, numbers_of
from app.apps.rpg.rules.combat.offers import item_price
from app.apps.rpg.rules.fight_core import living_enemy_ids, participant
from app.apps.rpg.rules.interactions.equipment_runtime import gear_of, item_equipment
from app.apps.rpg.rules.interactions.gear_items import hero_level
from app.apps.rpg.rules.interactions.items import bomb_of, equip_item, is_worn
from app.apps.rpg.rules.powers import harm as harms

OVER_ROUNDS = 5  # the pace is that of the last so many
WITHIN_ROUNDS = 10  # and the foes ought to be down within so many more
STRONGER = 1.25  # a weapon worth naming does so much more in a turn than the one in hand
KEPT = OVER_ROUNDS + 1


def _health(combat: Mapping[str, Any]) -> int:
    return sum(max(0, int(participant(dict(combat), foe).get("hp") or 0)) for foe in living_enemy_ids(dict(combat)))


def began(combat: dict[str, Any]) -> None:
    """The hero's turn of a round begins: what health the foes have between them is kept, for the last few rounds."""
    now, health = int(combat.get("round") or 1), _d(combat.get("foes_health"))
    seen = [list(row) for row in _l(health.get("seen")) if isinstance(row, (list, tuple)) and len(row) == 2]
    if any(int(row[0]) == now for row in seen):
        return
    combat["foes_health"] = {**health, "seen": [*seen, [now, _health(combat)]][-KEPT:]}


def said(simulation: Mapping[str, Any], combat: dict[str, Any]) -> str:
    """The word, when it is due, and that it was said kept on the fight; "" when it isn't."""
    now, health = int(combat.get("round") or 1), _d(combat.get("foes_health"))
    earlier = [row for row in _l(health.get("seen")) if int(row[0]) <= now - OVER_ROUNDS]
    if not earlier or (health.get("said") and now < int(health["said"]) + OVER_ROUNDS):
        return ""
    since, had = earlier[-1]
    left = _health(combat)
    if left <= 0 or left * (now - since) <= (had - left) * WITHIN_ROUNDS:
        return ""
    combat["foes_health"] = {**health, "said": now}
    return " ".join([f"This fight is going nowhere: as it goes, they won't be down within {WITHIN_ROUNDS} more rounds.",
                     *_ways(simulation, combat)])


def _ways(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[str]:
    ways, leaves = [], ways_out.may_break_away(combat)
    if leaves:
        ways.append("try to break away")
    if ways_out.may_go_quietly(simulation, combat):
        ways.append("go quietly")
        leaves = True
    if weapon := stronger_weapon(simulation, combat):
        ways.append(f"take up the {weapon} you carry")
    if bomb := _bomb(simulation, combat):
        ways.append(f"throw the {bomb} you carry")
    out = [f"You could {_either(ways)}."] if ways else ["There is no getting away from this one."] if not leaves else []
    if leaves and not weapon and _poorly_armed(simulation):
        out.append("Once you are out of it, a better weapon would help you more than anything.")
    return out


def _either(ways: list[str]) -> str:
    return ways[0] if len(ways) == 1 else f"{', '.join(ways[:-1])} or {ways[-1]}"


def _a_turns_worth(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> float:
    """What the hero's blows of one turn do on average with what is in hand, past the armour of the foes standing."""
    held = shots.in_hand(simulation, combat)
    if held.empty:
        simulation = shots.bare(simulation)
    numbers = numbers_of(simulation, combat, "player")
    armour = min((harms.worn_away(participant(dict(combat), foe)) for foe in living_enemy_ids(dict(combat))), default=0)
    blow = (numbers["damage_min"] + numbers["damage_max"]) / 2 - max(0, armour - numbers["armor_pierce"])
    price = points.BARE_HANDS if held.empty else blow_price(simulation)
    return max(1.0, blow) * max(1, hero_turn.most(combat) // max(1, price))


def stronger_weapon(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> str:
    """The name of the weapon carried that would do clearly more than the one in hand, the best of them; "" for none."""
    from app.apps.rpg.rules.interactions.items import inventory_items

    now, best, name = _a_turns_worth(simulation, combat), 0.0, ""
    for item in inventory_items(simulation):
        shaped = {**item, "gear": gear_of(simulation, item)}
        if _s(item_equipment(shaped).get("slot") or _d(shaped["gear"]).get("slot")) != "main_hand" or is_worn(simulation, item):
            continue
        taken = equip_item(simulation, _s(item.get("item_id")))
        if taken.refused or not any(isinstance(change, ItemEquipped) for change in taken.changes):
            continue
        with_it = shots.tried(simulation, taken.changes)
        if shots.in_hand(with_it, combat).empty:  # a bow with no arrows
            continue
        worth = _a_turns_worth(with_it, combat)
        if worth >= now * STRONGER and worth > best:
            best, name = worth, _s(item.get("name"))
    return name


def _bomb(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.interactions.items import inventory_items

    carried = [(bomb["damage_min"] + bomb["damage_max"], _s(item.get("name"))) for item in inventory_items(simulation)
               if (bomb := bomb_of(simulation, _s(item.get("item_id")))) and item_price(simulation, item) <= hero_turn.left(combat)]
    return max(carried)[1] if carried else ""


def _poorly_armed(simulation: Mapping[str, Any]) -> bool:
    """Whether what is in the hero's hand does less than a common blade of their level would."""
    from app.apps.rpg.rules.interactions.equipment_runtime import project_equipment_stats

    stats = _d(project_equipment_stats(simulation).get("stats"))
    low, high = common_blade(simulation, hero_level(simulation))
    return int(stats.get("damage_min") or 0) + int(stats.get("damage_max") or 0) < low + high


__all__ = ["OVER_ROUNDS", "WITHIN_ROUNDS", "began", "said", "stronger_weapon"]
