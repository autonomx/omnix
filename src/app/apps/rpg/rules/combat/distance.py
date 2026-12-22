"""Distance in a fight (combat.md, "Planned: combat depth", part 3): engagement, foe by party member.

On the hero's map the squares say who is beside the hero (edge-reactions-and-sustain.md, 3.3): ``read_squares`` writes
their part of each foe's list from what the map answers, and marks the foes their blow reaches (``in_reach``) and those
with no way to them (``cut_off``); only a foe that closes on the hero writes it too. Everyone asks here, and nothing
else reads ``engaged``.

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
REACH = 1  # a foe's: how far it shoots is no reach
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


def strikes_by_hand(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero has a blow to give by hand, as a reaction (3.1): with a melee weapon, nothing, or a thrown one
    held back; not with a weapon that shoots."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    item = hero_weapon(simulation)
    return not ranged_item(item) or "thrown" in map(_s, _l(item_equipment(dict(item)).get("tags")))


def melee_reach(item: Mapping[str, Any]) -> int:
    """How far a melee weapon reaches on the grid: its own ``range`` (a polearm's 2), else 1. In text a melee blow of
    any reach needs the foe engaged."""
    from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

    if not item or ranged_item(item):
        return 1
    raw = _d(item_equipment(dict(item)).get("stats")).get("range")
    return max(1, min(2, int(raw))) if isinstance(raw, int) and not isinstance(raw, bool) else 1


def ranged_foe(row: Mapping[str, Any]) -> bool:
    """A foe whose attack is ranged: its definition's attacks, ``attack`` or tags say so, or its name or role is a shooter's."""
    attacks = [_s(_d(attack).get("mode")) for attack in _l(row.get("attacks"))]
    if any(attacks):  # its attacks say which they are, all alike (action-points.md, 6)
        return "shot" in attacks
    if _s(row.get("attack")) == "ranged" or "ranged" in map(_s, _l(row.get("tags"))):
        return True
    return bool((_words(row.get("name")) | _words(row.get("role"))) & (_SHOOTER_WORDS | _RANGED_WORDS))


def in_the_fight(row: Mapping[str, Any]) -> bool:
    return _s(row.get("status") or "active") == "active" and int(row.get("hp") or 0) > 0


def in_turn_order(combat: Mapping[str, Any]) -> list[str]:
    """Everyone in the fight, from the one whose turn comes next."""
    order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
    at = (int(combat.get("turn_index") or 0) + 1) % max(1, len(order))
    return list(dict.fromkeys([*order[at:], *order[:at], *sorted(_d(combat.get("participants")))]))


def on_the_grid(combat: Mapping[str, Any]) -> bool:
    """Whether the fight is fought on the map: a foe of it has a square."""
    return not combat.get("off_grid") and any(_d(row).get("cell") for row in _d(combat.get("participants")).values())


def waiting(combat: Mapping[str, Any], actor_id: str) -> bool:
    """A foe the field has no square for yet (3.3): it is beside no one, and neither strikes nor can be struck."""
    row = participant(dict(combat), actor_id)
    return on_the_grid(combat) and _s(row.get("side")) == "enemy" and not row.get("cell")


def cut_off(combat: Mapping[str, Any], actor_id: str) -> bool:
    """A foe with no way to the hero over the ground: it can't close on them, nor bar their escape."""
    return on_the_grid(combat) and bool(participant(dict(combat), actor_id).get("cut_off"))


def in_reach(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether the hero's blow by hand gets to a foe from where they stand: in a text fight, one beside them."""
    row = participant(dict(combat), actor_id)
    return (on_the_grid(combat) and bool(row.get("in_reach"))) or actor_id in engaged_with(combat, "player")


def read_squares(combat: dict[str, Any], *, beside: set[str], in_reach: set[str], cut_off: set[str]) -> None:
    """What the squares say of the hero and each foe, written down: the one writer of the hero's part of ``engaged``
    on the map. What a foe's list says of companions is left alone: they have no squares."""
    if combat.get("off_grid"):
        return
    for actor, row in _d(combat.get("participants")).items():
        if _s(_d(row).get("side")) != "enemy":
            continue
        others = [member for member in map(_s, _l(row.get("engaged"))) if member != "player"]
        row["engaged"] = [*(["player"] if actor in beside else []), *others]
        for name, marked in (("in_reach", in_reach), ("cut_off", cut_off)):
            if actor in marked:
                row[name] = True
            else:
                row.pop(name, None)


def leave_the_grid(combat: dict[str, Any]) -> None:
    """The fight leaves the map for good: those who waited for a square are ordinary opponents, beside no one, and a
    power that was to strike squares comes to nothing (powers.md, 7)."""
    from app.apps.rpg.rules.combat import foe_powers

    foe_powers.off_the_grid(combat)
    combat["off_grid"] = True
    for row in _d(combat.get("participants")).values():
        for name in ("cell", "in_reach", "cut_off"):
            _d(row).pop(name, None)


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


def engage(combat: dict[str, Any], mover: str, other: str, *, only: bool = False, path: Any = ()) -> dict[str, Any]:
    """``mover`` closes on ``other``: the two are engaged. A foe moving to its chosen target leaves every other
    engagement (``only``: foes don't kite), but on the map the hero stays beside it while the squares say so. The
    log's entry, for the narrator, with the way it came (``path``)."""
    foe, member = (mover, other) if _side(combat, mover) == "enemy" else (other, mover)
    row = participant(combat, foe)
    if only:
        stays = on_the_grid(combat) and member != "player" and "player" in map(_s, _l(row.get("engaged")))
        row["engaged"] = ["player", member] if stays else [member]
    elif member not in map(_s, _l(row.get("engaged"))):
        row["engaged"] = [*map(_s, _l(row.get("engaged"))), member]
    entry = {"kind": "engage", "round": int(combat.get("round") or 1), "actor_id": mover, "target_id": other,
             **({"path": [list(cell) for cell in path]} if len(path) > 1 else {})}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def comes_nearer(combat: dict[str, Any], foe_id: str, path: Any) -> dict[str, Any]:
    """A foe runs toward the hero and doesn't reach them; the log's entry, with the way it came."""
    entry = {"kind": "approach", "round": int(combat.get("round") or 1), "actor_id": foe_id, "target_id": "player",
             "path": [list(cell) for cell in path]}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def walked(combat: dict[str, Any], path: Any, *, toward: str = "", squares_left: int = 0, clear: bool = False,
           charge: bool = False) -> dict[str, Any]:
    """The hero walks over the map (``toward`` a foe, or ``clear`` of them all); the log's entry."""
    entry = {"kind": "step", "round": int(combat.get("round") or 1), "actor_id": "player",
             "path": [list(cell) for cell in path], **({"target_id": toward} if toward else {}),
             **({"squares_left": squares_left} if squares_left > 0 else {}), **({"clear": True} if clear else {}),
             **({"charge": True} if charge else {})}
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


def can_react(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether a fighter has a reaction to give (3.1): once between their turns, and none for one who is down, gone,
    stunned, reeling or breaking."""
    from app.apps.rpg.rules.combat.conditions import actor_has_condition

    row = participant(dict(combat), actor_id)
    return bool(row) and in_the_fight(row) and not any(row.get(name) for name in (
        "reacted", "loses_turn", "reeling_until", "breaking")) and not actor_has_condition(dict(row), "stunned")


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


__all__ = ["CHARGE_DAMAGE", "CHARGE_DEFENCE", "ENGAGED_SHOT", "UNENGAGED_BREAK", "begin", "can_react", "comes_nearer", "cut_off",
           "engage", "engaged", "engaged_with", "everyone_engaged", "fall_back", "hero_weapon", "in_reach",
           "in_the_fight", "in_turn_order", "leave_the_grid", "melee_reach", "on_the_grid", "parted", "ranged_foe",
           "ranged_item", "read_squares", "strikes_by_hand", "waiting", "walked"]
