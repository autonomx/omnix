"""Distance in a fight (combat.md, "Planned: combat depth", part 3): engagement, foe by party member.

On the hero's map everybody has a square and the squares say it all (fight-tactics.md, 3): ``read_squares`` is the one
writer there, of who stands beside whom (``engaged``, ``company``), whom each one's hand gets to (``reaches``), who is
reached from opposite sides (``opposite``) and who has no way to anybody (``cut_off``). Everyone asks here, and nothing
else reads those keys.

In a text fight a foe's row keeps ``engaged``, the ids of those on the hero's side it stands beside; it is far from
everyone else. A melee blow needs the two engaged; a ranged blow reaches anyone, at ``ENGAGED_SHOT`` to hit while the
shooter is engaged with anyone. Those fighting beside the hero for a turn of the road (``ALLY``) stand outside it there:
they reach and are reached as before. Pure helpers on the fight's section: the fight decides when to call them, and its log keeps each
engagement made (``engage``) and ended (``fall_back``).
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.runtime_core import living_actor_ids, living_enemy_ids, living_party_ids, participant
from app.apps.rpg.rules.combat.tactics import foe_target

ENGAGED_SHOT = -2  # a ranged blow while the shooter stands beside a foe (a core named term)
CHARGE_DAMAGE = 1  # a charge's blow lands harder ...
CHARGE_DEFENCE = 2  # ... and the one who charged is easier to hit until their next turn
REACH = 1  # a foe's: how far it shoots is no reach
UNENGAGED_BREAK = 5  # breaking away when no foe stands beside any of the party
# What has a meaning on the map only, on a fighter's row: it goes with the squares, and with whoever goes down or flees.
RELATIONS = ("reaches", "company", "opposite", "cut_off", "walled_off")
SQUARE_KEYS = ("cell", *RELATIONS, "post", "goes_round", "no_way_round", "no_guard", "comes_back", "came", "stays_by", "struck_by_hand",
               "idle", "watched", "took_place", "stooping", "stepped_away", "walked_back", "burned", "flanks",
               "stood_in")
_BESIDE_THE_HERO = "ally"  # ``fighters.ALLY``: one who fights beside the hero for a turn, not of the party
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


# -- size, reach and pace (fight-tactics.md, 9) ------------------------------------------------------------------------
SIZES, REACHES, PACES = (1, 2, 3), (1, 2), ("slow", "ordinary", "quick")
SIZE_WORDS = {"ordinary": 1, "large": 2, "huge": 3}  # what a creature's build is called where a model chooses it


def size_of(row: Mapping[str, Any]) -> int:
    """How many squares a side somebody's body has: one, but for a big creature."""
    size = row.get("size")
    return size if isinstance(size, int) and not isinstance(size, bool) and size in SIZES else 1


def size_now(row: Mapping[str, Any]) -> int:
    """How many it covers now: one while it stoops."""
    return 1 if row.get("stooping") else size_of(row)


def pace_of(row: Mapping[str, Any]) -> str:
    """``slow`` or ``quick``; "" for an ordinary pace."""
    pace = _s(row.get("pace"))
    return pace if pace in {"slow", "quick"} else ""


def paced(pace: str, cost: int) -> int:
    """What a whole way costs at a pace: double for a slow one, half and rounded up for a quick one."""
    return cost * 2 if pace == "slow" else (cost + 1) // 2 if pace == "quick" else cost


def at_pace(pace: str, most: int) -> int:
    """How dear a way ``most`` points pay for at a pace, by its squares alone."""
    return most // 2 if pace == "slow" else most * 2 if pace == "quick" else most


def ranged_foe(row: Mapping[str, Any]) -> bool:
    """A foe with a shot: its definition's attacks, ``attack`` or tags say so, or its name or role is a shooter's."""
    attacks = [_s(_d(attack).get("mode")) for attack in _l(row.get("attacks"))]
    if any(attacks):  # each of its attacks says which it is (fight-tactics.md, 10)
        return "shot" in attacks
    if _s(row.get("attack")) == "ranged" or "ranged" in map(_s, _l(row.get("tags"))):
        return True
    return bool((_words(row.get("name")) | _words(row.get("role"))) & (_SHOOTER_WORDS | _RANGED_WORDS))


def strikes_too(row: Mapping[str, Any]) -> bool:
    """Whether a foe has a blow by hand, besides any shot."""
    attacks = [_s(_d(attack).get("mode")) for attack in _l(row.get("attacks"))]
    return "blow" in attacks if any(attacks) else not ranged_foe(row)


def in_the_fight(row: Mapping[str, Any]) -> bool:
    return _s(row.get("status") or "active") == "active" and int(row.get("hp") or 0) > 0


def in_turn_order(combat: Mapping[str, Any]) -> list[str]:
    """Everyone in the fight, from the one whose turn comes next."""
    order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
    at = (int(combat.get("turn_index") or 0) + 1) % max(1, len(order))
    return list(dict.fromkeys([*order[at:], *order[:at], *sorted(_d(combat.get("participants")))]))


def on_the_grid(combat: Mapping[str, Any]) -> bool:
    """Whether the fight is fought on the map: written with its first foe's square, until it leaves the map for good."""
    return combat.get("on_grid") is True and not combat.get("off_grid")


def is_foe(combat: Mapping[str, Any], actor_id: str) -> bool:
    return _side(combat, actor_id) == "enemy"


def for_the_hero(combat: Mapping[str, Any]) -> list[str]:
    """Everyone standing who fights for the hero, them first, then the party, then the road's guards. On the map the
    party goes in the order of the fight: that of its rows comes from their ids, and would favour one of them always."""
    party = living_party_ids(dict(combat))
    if on_the_grid(combat):
        order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
        party.sort(key=lambda one: (order.index(one) if one in order else len(order), one))
    return [*(["player"] if "player" in party else []), *(one for one in party if one != "player"),
            *living_actor_ids(dict(combat), _BESIDE_THE_HERO)]


def against(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Everyone standing on the other side from somebody."""
    return for_the_hero(combat) if is_foe(combat, actor_id) else living_enemy_ids(dict(combat))


def sides_in_order(combat: Mapping[str, Any]) -> list[str]:
    return [*for_the_hero(combat), *living_enemy_ids(dict(combat))]


def waiting(combat: Mapping[str, Any], actor_id: str) -> bool:
    """One the field has no square for yet (3.3): they are beside no one, and neither strike nor can be struck. The
    hero's square is the map's own, and they never wait."""
    return actor_id != "player" and on_the_grid(combat) and not participant(dict(combat), actor_id).get("cell")


def cut_off(combat: Mapping[str, Any], actor_id: str) -> bool:
    """A foe with no way over the ground to anybody of the other side: it can close on none of them."""
    return on_the_grid(combat) and bool(participant(dict(combat), actor_id).get("cut_off"))


def walled_off(combat: Mapping[str, Any], actor_id: str) -> bool:
    """A foe with no way to the hero over the ground as it was drawn: it can't bar their escape (Q-958)."""
    return on_the_grid(combat) and bool(participant(dict(combat), actor_id).get("walled_off"))


def gets_to(combat: Mapping[str, Any], actor_id: str, other: str) -> bool:
    """Whether somebody's hand gets to one of the other side from where they stand: in a text fight, one beside them."""
    if on_the_grid(combat):
        return other in map(_s, _l(participant(dict(combat), actor_id).get("reaches")))
    return engaged(combat, actor_id, other)


def in_hand(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Everyone of the other side whom somebody's hand gets to, still standing."""
    if on_the_grid(combat):
        reached = set(map(_s, _l(participant(dict(combat), actor_id).get("reaches"))))
        return [other for other in against(combat, actor_id) if other in reached]
    return engaged_with(combat, actor_id)


def shoots_now(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether one who strikes with attacks of their own shoots from where they stand: beside somebody they use their
    blows, if they have any, and otherwise their shots (fight-tactics.md, 10). A creature that fights for the hero in a
    text fight stands beside every foe (12)."""
    row = participant(dict(combat), actor_id)
    beside = (row.get("summoned_by") or row.get("animal")) and not on_the_grid(combat) and not is_foe(combat, actor_id)
    return ranged_foe(row) and not (strikes_too(row) and (beside or in_hand(combat, actor_id)))


def in_reach(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether the hero's blow by hand gets to a foe from where they stand: in a text fight, one beside them."""
    return actor_id in in_hand(combat, "player")


def beside_own(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Those of somebody's own side who stand beside them, on the map."""
    return list(map(_s, _l(participant(dict(combat), actor_id).get("company")))) if on_the_grid(combat) else []


def read_squares(combat: dict[str, Any], said: Mapping[str, Mapping[str, Any]]) -> None:
    """What the squares say of everybody, written down: the one writer of who is beside whom on the map
    (fight-tactics.md, 3). ``said``: for each one who has a square. Who is out of the fight gives theirs up."""
    if not on_the_grid(combat):
        return
    for actor, row in _d(combat.get("participants")).items():
        if not in_the_fight(_d(row)):
            for name in SQUARE_KEYS:
                row.pop(name, None)
            continue
        told = said.get(actor, {})
        for name in RELATIONS:
            if told.get(name):
                row[name] = told[name]
            else:
                row.pop(name, None)
        if _s(row.get("side")) == "enemy":
            row["engaged"] = list(told.get("engaged") or ())


def leave_the_grid(combat: dict[str, Any]) -> None:
    """The fight leaves the map for good: those who waited for a square are ordinary opponents, beside no one, and a
    power that was to strike squares comes to nothing (powers.md, 7). What squares gave goes with them."""
    from app.apps.rpg.rules.combat import foe_powers

    foe_powers.off_the_grid(combat)
    combat["off_grid"] = True
    for name in ("on_grid", "ground"):
        combat.pop(name, None)
    for row in _d(combat.get("participants")).values():
        for name in SQUARE_KEYS:
            _d(row).pop(name, None)


def _side(combat: Mapping[str, Any], actor_id: str) -> str:
    return _s(participant(dict(combat), actor_id).get("side"))


def engaged_with(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Who of the other side stands beside ``actor_id``, still standing: a foe's party members, on the map the road's
    guards among them, or the foes beside one of those."""
    combat = dict(combat)
    if _side(combat, actor_id) == "enemy":
        standing = set(for_the_hero(combat) if on_the_grid(combat) else living_party_ids(combat))
        return [member for member in map(_s, _l(participant(combat, actor_id).get("engaged"))) if member in standing]
    return [foe for foe in living_enemy_ids(combat) if actor_id in map(_s, _l(participant(combat, foe).get("engaged")))]


def engaged(combat: Mapping[str, Any], first: str, second: str) -> bool:
    """Whether the two stand beside each other. In a text fight a foe and one beside the hero for a turn (``ALLY``)
    always do; so do two on the same side anywhere."""
    sides = {_side(combat, first), _side(combat, second)}
    if sides != {"enemy", "party"} and not (on_the_grid(combat) and len(sides) == 2 and "enemy" in sides):
        return True
    foe, member = (first, second) if _side(combat, first) == "enemy" else (second, first)
    return member in map(_s, _l(participant(dict(combat), foe).get("engaged")))


def engage(combat: dict[str, Any], mover: str, other: str, *, only: bool = False, path: Any = ()) -> dict[str, Any]:
    """``mover`` closes on ``other``: in a text fight the two are engaged, and a foe moving to its chosen target leaves
    every other engagement (``only``: foes don't kite); on the map the squares say who stands beside whom. The log's
    entry, for the narrator, with the way it came (``path``)."""
    if not on_the_grid(combat):
        foe, member = (mover, other) if _side(combat, mover) == "enemy" else (other, mover)
        row = participant(combat, foe)
        if only:
            row["engaged"] = [member]
        elif member not in map(_s, _l(row.get("engaged"))):
            row["engaged"] = [*map(_s, _l(row.get("engaged"))), member]
    entry = {"kind": "engage", "round": int(combat.get("round") or 1), "actor_id": mover, "target_id": other,
             **({"path": [list(cell) for cell in path]} if len(path) > 1 else {})}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def comes_nearer(combat: dict[str, Any], actor_id: str, path: Any, *, toward: str = "player") -> dict[str, Any]:
    """Somebody other than the hero walks toward one of the other side and doesn't get to them; the log's entry, with
    the way they came."""
    entry = {"kind": "approach", "round": int(combat.get("round") or 1), "actor_id": actor_id, "target_id": toward,
             "path": [list(cell) for cell in path]}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def walked(combat: dict[str, Any], path: Any, *, actor: str = "player", toward: str = "", squares_left: int = 0,
           clear: bool = False, charge: bool = False, how: str = "") -> dict[str, Any]:
    """Somebody walks over the map (``toward`` a foe, or ``clear`` of them all); the log's entry. ``how``: what a
    companion's walk is for (``beside`` one of their own, ``to_mend`` them, to their ``post``, ``back`` from the foes), or
    what anybody's is: ``to_see`` the one they mean to shoot at, ``away`` from the one beside them, ``to_cover``,
    ``to_place``, back to the one they hold, ``out`` of squares something is about to break over,
    ``out_of_it``, off what burns there, or ``to_barrier``, to strike what bars the way."""
    entry = {"kind": "step", "round": int(combat.get("round") or 1), "actor_id": actor,
             "path": [list(cell) for cell in path], **({"target_id": toward} if toward else {}),
             **({"squares_left": squares_left} if squares_left > 0 else {}), **({"clear": True} if clear else {}),
             **({"charge": True} if charge else {}), **({"how": how} if how else {})}
    combat.setdefault("combat_log", []).append(entry)
    return entry


def parted(combat: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Each foe with somebody in its reach, and the one it would strike as they part: the hero if it gets to them, else
    the first it does."""
    pairs = []
    for foe in living_enemy_ids(dict(combat)):
        reached = in_hand(combat, foe)
        if reached:
            pairs.append((foe, "player" if "player" in reached else reached[0]))
    return pairs


def can_strike(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether a fighter is one to reckon with from behind (fight-tactics.md, 7): as ``can_react``, whether or not they
    have given their reaction."""
    row = participant(dict(combat), actor_id)
    return can_react({"participants": {actor_id: {**row, "reacted": False}}}, actor_id)


def no_back(row: Mapping[str, Any]) -> bool:
    """A swarm: there is no getting behind it (fight-tactics.md, 7)."""
    return _s(row.get("archetype")) == "swarm"


def opposite(combat: Mapping[str, Any], actor_id: str, target_id: str) -> bool:
    """Whether somebody of one's own side stands on the far side of a target (``across``)."""
    return bool(across(combat, actor_id, target_id))


def across(combat: Mapping[str, Any], actor_id: str, target_id: str) -> str:
    """Whoever of one's own side stands on the far side of a target, both with a hand on it and able to strike
    (fight-tactics.md, 7); "" for nobody."""
    target = participant(dict(combat), target_id)
    pairs = [] if no_back(target) else [list(map(_s, pair)) for pair in _l(target.get("opposite"))]
    others = [one for pair in pairs if actor_id in pair for one in pair if one != actor_id]
    if not (on_the_grid(combat) and can_strike(combat, actor_id)):
        return ""
    return next((one for one in others if can_strike(combat, one)), "")


def can_react(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether a fighter has a reaction to give (3.1): once between their turns, and none for one who is down, gone,
    stunned, reeling or breaking."""
    from app.apps.rpg.rules.combat.conditions import actor_has_condition

    row = participant(dict(combat), actor_id)
    return bool(row) and in_the_fight(row) and not any(row.get(name) for name in (
        "reacted", "loses_turn", "reeling_until", "breaking")) and not actor_has_condition(dict(row), "stunned")


def fall_back(combat: dict[str, Any]) -> dict[str, Any]:
    """The party falls back together, and in a text fight every engagement ends; the log's entry."""
    if not on_the_grid(combat):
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


__all__ = ["CHARGE_DAMAGE", "CHARGE_DEFENCE", "ENGAGED_SHOT", "PACES", "REACH", "REACHES", "SIZES", "SQUARE_KEYS",
           "UNENGAGED_BREAK", "against", "at_pace", "begin", "pace_of", "paced", "size_now", "size_of",
           "beside_own", "can_react", "can_strike", "comes_nearer", "cut_off", "engage", "engaged", "engaged_with", "everyone_engaged",
           "fall_back", "for_the_hero", "gets_to", "hero_weapon", "in_hand", "in_reach", "in_the_fight", "in_turn_order",
           "is_foe", "leave_the_grid", "melee_reach", "no_back", "on_the_grid", "opposite", "parted", "ranged_foe", "ranged_item", "read_squares",
           "shoots_now", "sides_in_order", "strikes_by_hand", "strikes_too", "waiting", "walked", "walled_off"]
