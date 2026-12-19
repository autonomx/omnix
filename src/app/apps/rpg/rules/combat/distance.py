"""Distance in a fight (combat.md, "Planned: combat depth", part 3): engagement, foe by party member.

A foe's row keeps ``engaged``, the ids of those on the hero's side it stands beside; it is far from everyone else. A
melee blow needs the two engaged; a ranged blow reaches anyone, at ``ENGAGED_SHOT`` to hit while the shooter is engaged
with anyone. Those fighting beside the hero for a turn of the road (``ALLY``) stand outside it: they reach and are
reached as before. Pure helpers on the fight's section: the fight decides when to call them, and its log keeps each
engagement made (``engage``) and ended (``fall_back``).
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, living_party_ids, participant
from app.apps.rpg.rules.combat.tactics import foe_target

ENGAGED_SHOT = -2  # a ranged blow while the shooter stands beside a foe (a core named term)
CHARGE_DAMAGE = 1  # a charge's blow lands harder ...
CHARGE_DEFENCE = 2  # ... and the one who charged is easier to hit until their next turn
UNENGAGED_BREAK = 5  # breaking away when no foe stands beside any of the party
_RANGED_WORDS = frozenset({"bow", "longbow", "shortbow", "crossbow", "sling"})
_SHOOTER_WORDS = frozenset({"archer", "archers", "bowman", "crossbowman", "slinger", "marksman", "sniper"})


def _words(text: Any) -> set[str]:
    return set(re.findall(r"[a-z]+", _s(text).casefold()))


def ranged_item(item: Mapping[str, Any]) -> bool:
    """A weapon that shoots: tagged ``ranged`` (its own tags or its kind's), or a bow, crossbow or sling by name."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    if not item:
        return False
    tags = {*map(_s, _l(item.get("tags"))), *map(_s, _l(item_equipment(dict(item)).get("tags")))}
    return "ranged" in tags or bool(_words(item.get("name")) & _RANGED_WORDS)


def hero_weapon(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The item in the hero's main hand, or {}."""
    from app.apps.rpg.foundation.state import access as _sections

    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    worn = _s(_d(store.get("equipment")).get("main_hand"))
    return next((_d(row) for row in _l(store.get("items")) if worn and _s(_d(row).get("item_id")) == worn), {})


def melee_reach(item: Mapping[str, Any]) -> int:
    """How far a melee weapon reaches on the grid: its own ``range`` (a polearm's 2), else 1. In text a melee blow of
    any reach needs the foe engaged."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    if not item or ranged_item(item):
        return 1
    raw = _d(item_equipment(dict(item)).get("stats")).get("range")
    return max(1, min(2, int(raw))) if isinstance(raw, int) and not isinstance(raw, bool) else 1


def ranged_foe(row: Mapping[str, Any]) -> bool:
    """A foe whose attack is ranged: its definition's ``attack`` or tags say so, or its name or role is a shooter's."""
    if _s(row.get("attack")) == "ranged" or "ranged" in map(_s, _l(row.get("tags"))):
        return True
    return bool((_words(row.get("name")) | _words(row.get("role"))) & (_SHOOTER_WORDS | _RANGED_WORDS))


def _side(combat: Mapping[str, Any], actor_id: str) -> str:
    return _s(participant(dict(combat), actor_id).get("side"))


def engaged_with(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Who stands beside ``actor_id``, still standing: a foe's engaged party members, or the foes engaged with one of
    the party."""
    combat = dict(combat)
    if _side(combat, actor_id) == "enemy":
        standing = set(living_party_ids(combat))
        return [member for member in map(_s, _l(participant(combat, actor_id).get("engaged"))) if member in standing]
    return [foe for foe in living_enemy_ids(combat) if actor_id in map(_s, _l(participant(combat, foe).get("engaged")))]


def engaged(combat: Mapping[str, Any], first: str, second: str) -> bool:
    """Whether the two stand beside each other. One of a foe and one beside the hero for a turn (``ALLY``) always
    do; so do two on the same side."""
    sides = {_side(combat, first), _side(combat, second)}
    if sides != {"enemy", "party"}:
        return True
    foe, member = (first, second) if _side(combat, first) == "enemy" else (second, first)
    return member in map(_s, _l(participant(dict(combat), foe).get("engaged")))


def engage(combat: dict[str, Any], mover: str, other: str, *, only: bool = False) -> dict[str, Any]:
    """``mover`` closes on ``other``: the two are engaged. A foe moving to its chosen target leaves every other
    engagement (``only``: foes don't kite). The log's entry, for the narrator."""
    foe, member = (mover, other) if _side(combat, mover) == "enemy" else (other, mover)
    row = participant(combat, foe)
    if only:
        row["engaged"] = [member]
    elif member not in map(_s, _l(row.get("engaged"))):
        row["engaged"] = [*map(_s, _l(row.get("engaged"))), member]
    entry = {"kind": "engage", "round": int(combat.get("round") or 1), "actor_id": mover, "target_id": other}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def parted(combat: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Each foe engaged with someone, and the one it would strike as they part: the hero if beside them, else the
    first beside it."""
    pairs = []
    for foe in living_enemy_ids(dict(combat)):
        beside = engaged_with(combat, foe)
        if beside:
            pairs.append((foe, "player" if "player" in beside else beside[0]))
    return pairs


def fall_back(combat: dict[str, Any]) -> dict[str, Any]:
    """Every engagement ends (the party falls back together); the log's entry."""
    for foe in living_enemy_ids(combat):
        participant(combat, foe)["engaged"] = []
    entry = {"kind": "fall_back", "round": int(combat.get("round") or 1), "actor_id": "player"}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def begin(combat: dict[str, Any], *, seen_first: bool = False, opened_on: str = "") -> None:
    """How a fight starts: each foe engaged with the target its tactics choose; none engaged when the party saw it
    first (scouting ahead, a ready watch), and a ranged foe never. A foe the hero opened on with a melee blow
    (``opened_on``) stands beside them too. That the party saw it first is kept until their first blow, which has an
    edge for it (``party_saw_first``)."""
    if seen_first:
        combat["party_saw_first"] = True
    for foe in living_enemy_ids(combat):
        row = participant(combat, foe)
        target = "" if seen_first or ranged_foe(row) else foe_target(combat, foe)
        row["engaged"] = [target] if target and _side(combat, target) == "party" else []
    if opened_on and _side(combat, opened_on) == "enemy":
        row = participant(combat, opened_on)
        if "player" not in map(_s, _l(row.get("engaged"))):
            row["engaged"] = [*map(_s, _l(row.get("engaged"))), "player"]


def everyone_engaged(combat: dict[str, Any]) -> None:
    """An open fight from before distance (the version 35 upgrade): each foe beside every party member standing."""
    party = [actor_id for actor_id, row in _d(combat.get("participants")).items()
             if _s(_d(row).get("side")) == "party" and _s(_d(row).get("status") or "active") == "active"
             and int(_d(row).get("hp") or 0) > 0]
    for row in _d(combat.get("participants")).values():
        if _s(_d(row).get("side")) == "enemy" and "engaged" not in _d(row):
            row["engaged"] = list(party)


__all__ = ["CHARGE_DAMAGE", "CHARGE_DEFENCE", "ENGAGED_SHOT", "UNENGAGED_BREAK", "begin", "engage", "engaged",
           "engaged_with", "everyone_engaged", "fall_back", "hero_weapon", "melee_reach", "parted", "ranged_foe",
           "ranged_item"]
