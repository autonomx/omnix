"""Whether a companion is well armed, and what in the hero's pack would serve them better (docs/rpg/design/party.md,
section 5). Pure.

It is worked out from the numbers the fight itself uses (``fighters.member_blow``, ``fighters.worn_armor``), so their card
can never disagree with the fight. It is only shown, never said in the scene: handing the thing over is the item rule's
turn (``interactions.items.hand_to_member``).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.reads import quest_things
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import (
    blow_price, calling_numbers, calling_rank, common_blade, member_blow, member_shoots, weapon_shoots, worn_armor,
)
from app.apps.rpg.rules.combat.shots import matters
from app.apps.rpg.rules.combat.tactics import member_role
from app.apps.rpg.rules.economy.carrying import is_hired
from app.apps.rpg.rules.interactions.equipment_runtime import (
    gear_of, item_equipment, project_equipment_stats, worn_snapshots,
)
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.rules.interactions.items import inventory_items, is_worn, member_slot
from app.apps.rpg.rules.wording import sentence, the

UNDER_ARMED_FIFTHS = 3  # of a common blade's average at their level: a blow that does less is a weak one
SLOTS = ("weapon", "armour", "trinket")  # a member's three places, in the order they matter in
HANGS_BACK = "They keep back, and strike only a foe that reaches them, unless told to; with a weapon that shoots they would strike."


def arming(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """What a member's card says of how they are armed: a ``line``, and ``item_id`` and ``item_name`` of the best thing in
    the pack that would serve them better, a weapon before armour. One who is no fighter keeps back (combat.md, part 1),
    and their card says so. {} for one well armed, or not with the hero."""
    row = next((one for one in active_members(simulation) if _s(one.get("npc_id")) == npc_id), None)
    if row is None:
        return {}
    back = [HANGS_BACK] if _no_fighter(simulation, npc_id) and not member_shoots(simulation, npc_id) else []
    best = next((offer for offer in offers(simulation, row) if offer.better), None)
    if best:
        name = _s(best.item.get("name"))
        return {"line": " ".join([f"{sentence(the(name))} would serve them better.", *([] if weapon_shoots(best.item) else back)]),
                "item_id": _s(best.item.get("item_id")), "item_name": name}
    weak = [f"Under-armed: their blows are weak for level {_level(row)}."] if under_armed(simulation, npc_id) else []
    return {"line": " ".join([*weak, *back])} if weak or back else {}


def _no_fighter(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether they keep back in a fight unless what they hold shoots: a merchant, a scholar."""
    person = world_view(simulation).person(npc_id).row
    return member_role(person, ranged=False, heals=False, numbers_rank=calling_rank(person)) == "keeps_back"


def under_armed(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a member's blow does on average less than three fifths of what a common blade does at their level."""
    row = next((one for one in active_members(simulation) if _s(one.get("npc_id")) == npc_id), {})
    return _weak(simulation, _blow(simulation, npc_id), _level(row))


def _weak(simulation: Mapping[str, Any], blow: tuple[int, int], level: int) -> bool:
    return sum(blow) * 5 < sum(common_blade(simulation, level)) * UNDER_ARMED_FIFTHS


def hero_told(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero is told of a weapon of theirs that has fallen behind them, by the same measure ("is there a better
    one I could use?" was answered with a list). Bare hands are no weapon to replace."""
    held = next((item for where, item, _ in worn_snapshots(simulation, "player") if where == "main_hand"), None)
    stats, level = _d(project_equipment_stats(simulation, actor_id="player").get("stats")), _level(_d(simulation.get("player_state")))
    if held is None or not _weak(simulation, (int(stats["damage_min"]), int(stats["damage_max"])), level):
        return []
    return [f"{sentence(the(_s(held.get('name'))))} strikes weakly for level {level}: a weapon nearer your level would do more."]


@dataclass(frozen=True)
class Offer:
    """A thing in the pack that fits one of a member's three places: ``worth`` to them there, and whether that is more
    than what they fight with now. A trinket is worth what it says it is, so it is never called better here."""
    slot: str
    item: Mapping[str, Any]
    worth: tuple[bool, float]
    better: bool


def offers(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[Offer]:
    """Everything in the hero's pack a member could be handed to hold or wear, weapons before armour before trinkets and
    the best of each first. What the hero wears, a quest or a clue needs, or is hired is not theirs to give. For one who
    keeps back anything that shoots is worth more than anything that doesn't: with it they strike every turn."""
    npc_id, level = _s(row.get("npc_id")), _level(row)
    needed = quest_things(simulation)
    far_first = _no_fighter(simulation, npc_id)
    now = {"weapon": (far_first and member_shoots(simulation, npc_id), _worth(_blow(simulation, npc_id), blow_price(simulation, npc_id))),
           "armour": (False, _armour(simulation, row))}
    others = worn_armor(row) - _worn_there(simulation, npc_id, "armour", level)
    found = []
    for item in inventory_items(simulation):
        slot = member_slot(simulation, item)
        if (slot not in SLOTS or is_worn(simulation, item) or matters(item) or _s(item.get("clue")) or is_hired(item)
                or definition_id_of(item) in needed):
            continue
        snap = gear_of(simulation, item)
        stats = _d(item_equipment({**item, "gear": snap}, level).get("stats"))
        worth: tuple[bool, float] = (False, 0)
        if slot == "weapon":
            blow = member_blow(simulation, npc_id, (int(stats.get("damage_min") or 1), int(stats.get("damage_max") or 1)))
            worth = (far_first and weapon_shoots(item), _worth(blow, points.weapon_price(_s(snap.get("kind")), snap.get("points"))))
        elif slot == "armour":
            worth = (False, max(_calling_armour(simulation, npc_id), others + int(stats.get("armor") or 0)))
        found.append(Offer(slot, item, worth, slot in now and worth > now[slot]))
    return sorted(found, key=lambda one: (SLOTS.index(one.slot), not one.worth[0], -one.worth[1]))


def _worth(blow: tuple[int, int], price: int) -> float:
    """What a companion's turn of such blows does: a cheap weapon strikes weaker, and more often (action-points.md, 3)."""
    return sum(blow) / 2 * price / points.FULL * (points.BASE // price)


def _blow(simulation: Mapping[str, Any], npc_id: str) -> tuple[int, int]:
    stats = _d(project_equipment_stats(simulation, actor_id=npc_id).get("stats"))
    return member_blow(simulation, npc_id, (int(stats["damage_min"]), int(stats["damage_max"])))


def _calling_armour(simulation: Mapping[str, Any], npc_id: str) -> int:
    return calling_numbers(world_view(simulation).person(npc_id).row)["armor"]


def _armour(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    return max(_calling_armour(simulation, _s(row.get("npc_id"))), worn_armor(row))


def _worn_there(simulation: Mapping[str, Any], npc_id: str, slot: str, level: int) -> int:
    return sum(int(_d(item_equipment(item, level).get("stats")).get("armor") or 0)
               for where, item, _ in worn_snapshots(simulation, npc_id) if where == slot)


def _level(row: Mapping[str, Any]) -> int:
    return max(1, int(row.get("level") or 1))


__all__ = ["HANGS_BACK", "UNDER_ARMED_FIFTHS", "Offer", "arming", "hero_told", "offers", "under_armed"]
