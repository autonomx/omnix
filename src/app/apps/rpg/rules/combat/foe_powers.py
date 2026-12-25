"""The powers of the hero's foes (docs/rpg/design/powers.md, section 7): what each is as its user joins the fight, which
are prepared in the open, what a target allows, what a prepared one locks, how long each rests, and what stops one.

A foe's ``powers`` stand beside its ``attacks`` and no rule of those reads them. What is being prepared is kept on the foe
(``preparing``): the power, whom or which squares it will strike, and the health lost since it began. The turn itself is
``foe_casting``'s. Pure, but for the fight's own section, which every rule of a fight writes."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import afflictions, distance, laying, summoning
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.fight_core import current_actor_id, deterministic_roll, living_actor_ids, participant
from app.apps.rpg.rules.powers import harm as harms, leavings, world
from app.apps.rpg.rules.powers.contract import AREA_REACH, BY_HAND, ITSELF, OWN_PRICE, REACH, Power

SCATTERED_AT = 40  # the hundredths of its full health a foe loses before what it is preparing is lost
STRENGTH_BY_LEVEL = ((9, 4), (6, 3), (3, 2), (1, 1))  # of a condition its author gave no strength
AT_MOST, AT_LEAST = 3, 2  # what a prepared power may do, in tops of a lone creature's band
MARKED_REST, MARKED_TIMES = 2, 2  # a marked creature's power, whose author wrote none
MORE_NAMED = 2  # whom an area takes besides the one it is aimed at, where nobody has a square
DENYING = ("pinned", "stunned")


# -- what they are, as a foe joins ---------------------------------------------------------------------------------------
def top(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """The most a lone creature of its level does in a turn, with what its rank adds. A person has no level but the
    hero's, whom they are met by."""
    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.ecology import hero_level
    from app.apps.rpg.rules.ranks import RANK_TABLE, rank_of

    level = max(1, int(row.get("level") or 0) or hero_level(simulation))
    return budget(simulation, level).creature.damage_max.high + max(0, int(RANK_TABLE[rank_of(row)]["damage"]))


def price_of(power: Mapping[str, Any]) -> int:
    return points.price(power.get("points"), OWN_PRICE)


def in_the_open(power: Mapping[str, Any], row: Mapping[str, Any], most: int) -> tuple[bool, bool]:
    """Whether a power is prepared, and whether its damage is the only reason: it has an area, or leaves something on
    one (fight-tactics.md, 12), it can cost a turn, or it doesn't fit in an ordinary one, whose most is ``most``."""
    leaves = leavings.leaves_of(power)
    shaped = ((_s(power.get("shape")) or "one") != "one" or _s(power.get("condition")) in DENYING
              or leaves is not None and leaves.wide)
    does = int(power.get("damage_max") or 0)
    left = max(0, points.foes({**row, "status_effects": []}) - price_of(power))
    heavy = does > 0 and does + points.worst_turn(row, most=left) > most
    return shaped or heavy, heavy and not shaped


def joined(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A foe as it joins the fight, its powers rested and each known for quick or prepared; one with an explicit mark
    and no power of its own has the mark's. As it was, for anyone with neither."""
    held = [_d(power) for power in _l(row.get("powers"))]
    written = [power for power in (_calling(simulation, row, power) for power in held) if power is not None]
    if written != held:
        row = {**row, "powers": written}
    if not held:
        written = _marked(simulation, row)
    if not written or all("prepared" in power for power in written):
        return dict(row)
    most, level = top(simulation, row), int(row.get("level") or 0)
    strength = next(worth for least, worth in STRENGTH_BY_LEVEL if max(1, level) >= least)
    powers = []
    for power in written:
        prepared = in_the_open(power, row, most)[0]
        powers.append({**{key: value for key, value in power.items() if key != "resting"}, "prepared": prepared,
                       "points": price_of(power), "rest": max(int(prepared), int(power.get("rest") or 0)),
                       "strength": int(power.get("strength") or strength)})
    return {**row, "powers": powers}


def _calling(simulation: Mapping[str, Any], row: Mapping[str, Any], power: dict[str, Any]) -> dict[str, Any] | None:
    """A power as its user has it in this fight (fight-tactics.md, 12): one that only calls a creature is no power of
    somebody who was called themselves, or where the world hasn't got the creature. How big the creature is goes with
    it, for whether there is room for it is asked with no world at hand."""
    leaves = leavings.leaves_of(power)
    if leaves is None or not leaves.summons:
        return power
    called = None if row.get("summoned_by") else campaign_creature_definition(simulation, leaves.creature)
    if called is not None and _s(called.get("definition_id")) == leaves.creature:
        size = distance.size_of(called)
        return {**power, "comes_size": size} if size > 1 else power
    return {key: value for key, value in power.items() if key != "leaves"} if strikes(power) else None


def _marked(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The power of one its author only marked (``power_user``, naming a source of the world): the same for every one of
    its kind, each time it is met."""
    source = world.source(simulation, _s(row.get("power_user")))
    known = world.harm_kinds(simulation)
    kinds = [kind for kind in map(_s, _l(source.get("harm_kinds"))) if kind in known] or [
        kind for kind in known if kind != "signal"]
    kinds = [kind for kind in kinds if kind != "spirit"] or kinds
    if not source or not kinds:
        return []
    who = _s(row.get("definition_id")) or _s(row.get("npc_id")) or _s(row.get("actor_id"))
    kind = kinds[deterministic_roll(f"{_sections.rng_seed_of(simulation)}|power:kind|{who}", 1, len(kinds)) - 1]
    does = MARKED_TIMES * top(simulation, row)
    return [{"name": f"{_s(source.get('name'))}: {known[kind]}", "power": _s(source.get("source")), "points": OWN_PRICE,
             "shape": "one", "range": REACH, "harm": kind, "damage_min": does // 2, "damage_max": does, "rest": MARKED_REST}]


def powers_of(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(power) for power in _l(row.get("powers"))]


def as_power(power: Mapping[str, Any], number: int = 0) -> Power:
    """A foe's row as every rule reads a power. Its written damage is all of it: no bonus."""
    shape = _s(power.get("shape")) or "one"
    return Power(ability_id=f"foe-power-{number + 1}", name=_s(power.get("name")), source=_s(power.get("power")),
                 carrier=ITSELF if int(power.get("damage_max") or 0) > 0 else "", harm=_s(power.get("harm")), shape=shape,
                 squares=AREA_REACH.get(shape) or int(power.get("range") or REACH),
                 strength=max(1, int(power.get("strength") or 1)), condition=_s(power.get("condition")),
                 leaves=leavings.leaves_of(power), pushes=leavings.pushes_of(power))


# -- what a target allows ------------------------------------------------------------------------------------------------
def lands(target: Mapping[str, Any], power: Mapping[str, Any], *, quick: bool = False) -> bool:
    """Whether some part of a power can land on someone: harm that can touch them, or a condition they aren't immune to.
    A quick one that is only a condition isn't wasted on one who has it, or is recovering from it."""
    if int(power.get("damage_max") or 0) > 0 and harms.stance(target, _s(power.get("harm"))) != "untouched":
        return True
    kind = _s(power.get("condition"))
    if not kind or kind == afflictions.STUNNED and _s(target.get("actor_id")) == "player":
        return False
    if kind in {_s(name).strip().casefold() for name in _l(target.get("condition_immunities"))}:
        return False
    if afflictions.HARM.get(kind) and harms.stance(target, afflictions.HARM[kind]) == "untouched":
        return False
    if quick and not int(power.get("damage_max") or 0):
        return not afflictions.has(target, kind) and kind not in _d(target.get("recovering"))
    return True


def strikes(power: Mapping[str, Any]) -> bool:
    """Whether a foe's power hits anybody as it is used: one that only leaves something on the ground doesn't."""
    return int(power.get("damage_max") or 0) > 0 or bool(_s(power.get("condition"))) or leavings.pushes_of(power) > 0


def _would_do(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str, power: Mapping[str, Any]) -> bool:
    """Whether a power is worth using on somebody: some part of it lands on them, or it sends them back, or it lays
    something under them, which only squares allow (fight-tactics.md, 12). One that strikes leaves nothing under its
    user's own."""
    target, leaves = participant(dict(combat), target_id), leavings.leaves_of(power)
    quick = not power.get("prepared")
    if not strikes(power) and leaves is not None and leaves.summons:
        return not summoning.servant_of(combat, foe_id) and summoning.has_room(
            combat, ground, {"summoned_by": foe_id, "size": int(power.get("comes_size") or 1)})
    if not strikes(power):
        return laying.worth_laying(combat, ground, foe_id, leaves, target_id)
    if quick and laying.on_their_own(combat, ground, foe_id, laying.squares_on(combat, ground, foe_id, leaves, target_id)):
        return False
    return lands(target, power, quick=quick) or _only_moves(combat, foe_id, target, power)


def _only_moves(combat: Mapping[str, Any], foe_id: str, target: Mapping[str, Any], power: Mapping[str, Any]) -> bool:
    """Whether a power that does nothing but send somebody back would move this one: on squares, one no bigger."""
    return (leavings.pushes_of(power) > 0 and not int(power.get("damage_max") or 0) and not _s(power.get("condition"))
            and distance.on_the_grid(combat)
            and distance.size_of(target) <= distance.size_of(participant(dict(combat), foe_id)))


def reaches(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str, power: Mapping[str, Any]) -> bool:
    """Whether they are in a power's range from where its user stands: by squares and sight on the map, whoever they are;
    in a text fight, beside its user for one by hand and one around them, and any longer one reaches anybody."""
    shape, leaves = _s(power.get("shape")) or "one", leavings.leaves_of(power)
    if leaves is not None and leaves.summons and not strikes(power):  # what it calls comes to its own side
        return True
    squares = AREA_REACH.get(shape) or int(power.get("range") or REACH)
    if distance.on_the_grid(combat):
        return ground is not None and ground.foe_reaches(combat, foe_id, shape, squares, target=target_id)
    if shape == "around" or shape == "one" and squares <= BY_HAND:
        return distance.engaged(combat, foe_id, target_id)
    return True


def first(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str, *, prepared: bool, left: int = 0,
          beside: bool = False) -> int | None:
    """The first of a foe's powers, in its author's order, that is rested and that its target allows: one it must
    prepare, or a quick one that ``left`` points pay for; ``beside``: as if it stood beside them already."""
    row, target = participant(dict(combat), foe_id), participant(dict(combat), target_id)
    if afflictions.has(row, "silenced") or not distance.in_the_fight(target):
        return None
    return next((number for number, power in enumerate(powers_of(row))
                 if bool(power.get("prepared")) == prepared and not power.get("resting")
                 and (prepared or price_of(power) <= left) and _would_do(combat, ground, foe_id, target_id, power)
                 and (beside or reaches(combat, ground, foe_id, target_id, power))
                 and not (prepared and _on_its_own(combat, ground, foe_id, target_id, power))), None)


def _on_its_own(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str, power: Mapping[str, Any]) -> bool:
    """Whether the squares an area would take hold one of its user's own side now: it is not begun then
    (fight-tactics.md, 11)."""
    kept = _locks(combat, ground, foe_id, target_id, power)
    if laying.on_their_own(combat, ground, foe_id, _cells(kept.get("lies"))):
        return True
    cells = _cells(kept.get("squares"))
    if not cells:
        return False
    foe = distance.is_foe(combat, foe_id)
    return any(one != foe_id and distance.is_foe(combat, one) == foe and not cells.isdisjoint(body)
               for one, body in ground.bodies(combat).items())


def cheapest_beside(combat: Mapping[str, Any], foe_id: str, target_id: str) -> int:
    """The least a rested quick power costs that its target would allow a foe standing beside them; 0 for none."""
    row, target = participant(dict(combat), foe_id), participant(dict(combat), target_id)
    if afflictions.has(row, "silenced"):
        return 0
    return min((price_of(power) for power in powers_of(row) if not power.get("prepared") and not power.get("resting")
                and (lands(target, power, quick=True) or _only_moves(combat, foe_id, target, power))), default=0)


def before_the_hero(combat: Mapping[str, Any], foe_id: str) -> bool:
    """Whether the hero has had no turn yet in this fight: nothing is prepared then, for they couldn't answer it. What
    fights for the hero needn't wait."""
    if not distance.is_foe(combat, foe_id):
        return False
    order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
    return (int(combat.get("round") or 1) <= 1 and foe_id in order and "player" in order
            and order.index(foe_id) < order.index("player"))


def begins(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str) -> int | None:
    """The power a foe begins to prepare this turn, if any."""
    if before_the_hero(combat, foe_id):
        return None
    return first(combat, ground, foe_id, target_id, prepared=True)


# -- preparing one -------------------------------------------------------------------------------------------------------
def preparing(row: Mapping[str, Any]) -> dict[str, Any]:
    return _d(row.get("preparing"))


def any_prepared(combat: Mapping[str, Any]) -> bool:
    """Whether a foe still fighting is preparing something."""
    return any(preparing(_d(row)) and distance.in_the_fight(_d(row)) for row in _d(combat.get("participants")).values())



def _named(combat: Mapping[str, Any], foe_id: str, target_id: str, shape: str) -> list[str]:
    """Whom an area will strike where nobody has a square: the one aimed at, and those with them (section 7)."""
    others = [one for one in distance.against(combat, foe_id) if one != target_id]
    if shape == "around":
        return [target_id, *(one for one in others if distance.engaged(combat, foe_id, one))]
    if not distance.is_foe(combat, foe_id):  # a creature the hero called: the foes stand with one another
        return [target_id, *others[:MORE_NAMED]]
    foes = living_actor_ids(dict(combat), "enemy")
    beside = [foe for foe in foes if distance.engaged(combat, foe, target_id)]
    if beside:
        foe = foe_id if foe_id in beside else beside[0]
        return [target_id, *[one for one in others if distance.engaged(combat, foe, one)][:MORE_NAMED]]
    party = set(living_actor_ids(dict(combat), "party"))
    alone = [one for one in others if one not in party or not any(distance.engaged(combat, foe, one) for foe in foes)]
    return [target_id, *alone[:MORE_NAMED]]


def _locks(combat: Mapping[str, Any], ground: Any, foe_id: str, target_id: str, power: Mapping[str, Any]) -> dict[str, Any]:
    """What a prepared power will strike: an area on the map its squares, whoever it is aimed at; anything else those it
    names. Where it leaves something, that lies on squares settled now as well (``lies``), and ``squares`` are all of
    them: whoever stays there is in one or the other."""
    shape = _s(power.get("shape")) or "one"
    lies = laying.squares_on(combat, ground, foe_id, leavings.leaves_of(power), target_id)
    left = {"lies": [list(cell) for cell in sorted(lies)]} if lies else {}
    if shape != "one" and ground is not None and distance.on_the_grid(combat):
        squares = AREA_REACH.get(shape) or int(power.get("range") or REACH)
        cells, middle = ground.area_of(combat, foe_id, shape, squares, target=target_id)
        return {"squares": [list(cell) for cell in sorted(cells | lies)], **({"middle": list(middle)} if middle else {}),
                **({"struck": [list(cell) for cell in sorted(cells)]} if lies - cells else {}), **left}
    return {"names": [target_id] if shape == "one" else _named(combat, foe_id, target_id, shape),
            **({"squares": left["lies"], **left} if left else {})}


def _cells(rows: Any) -> set[tuple[int, int]]:
    return {(int(cell[0]), int(cell[1])) for cell in _l(rows)}


def locked(combat: Mapping[str, Any], actor_id: str) -> set[tuple[int, int]]:
    """The squares somebody walks through and doesn't stop in, for something breaks over them soon (fight-tactics.md,
    11): a foe, those of its fellows; one of the hero's side, anybody's, unless the hero told them where to stay. The
    hero stands where they are sent."""
    foe, row = distance.is_foe(combat, actor_id), participant(dict(combat), actor_id)
    if actor_id == "player" or not foe and told_to_stay(row):
        return set()
    return {(int(cell[0]), int(cell[1])) for other, one in _d(combat.get("participants")).items()
            if other != actor_id and distance.in_the_fight(_d(one)) and (not foe or distance.is_foe(combat, other))
            for cell in _l(preparing(_d(one)).get("squares"))}


def told_to_stay(row: Mapping[str, Any]) -> bool:
    """Whether an order of the hero's keeps a companion where they are: a square, somebody to guard, or to stay by."""
    return bool(row.get("post") or row.get("ordered_guard") or row.get("stays_by"))


def begin(combat: dict[str, Any], ground: Any, foe_id: str, target_id: str, number: int) -> None:
    """A foe gathers a power: the whole of its turn. What it will strike is settled now, and told at the turn's end."""
    row = participant(combat, foe_id)
    power = powers_of(row)[number]
    row["preparing"] = {"power": number, "name": _s(power.get("name")), "target_id": target_id, "lost": 0,
                        **_locks(combat, ground, foe_id, target_id, power)}


def rests(combat: dict[str, Any], foe_id: str, number: int, *, times: int = 1) -> None:
    """A power is used, or lost: its rest begins with its user's next own turn. One ended in a turn of its own has
    that turn's end still before it. ``times``: so many of its rests, for one that turned on its user (section 9)."""
    row = participant(combat, foe_id)
    powers = powers_of(row)
    rest = int(powers[number].get("rest") or 0) * times
    if rest:
        powers[number]["resting"] = rest + (1 if current_actor_id(combat) == foe_id else 0)
    row["powers"] = powers


def turn_over(row: dict[str, Any]) -> None:
    """A turn of its own is behind a foe, taken or lost: one less of each rest."""
    for power in _l(row.get("powers")):
        left = int(_d(power).get("resting") or 0) - 1
        if left > 0:
            power["resting"] = left
        else:
            _d(power).pop("resting", None)


def struck_when_it_comes(combat: Mapping[str, Any], ground: Any, foe_id: str) -> list[tuple[str, bool]]:
    """Whom what a foe prepared strikes as it comes, each with whether they are only caught beside the one aimed at:
    those it named who are still in the fight and haven't got clear; whoever stands in its squares now, whichever side
    they are on (fight-tactics.md, 11)."""
    row = participant(dict(combat), foe_id)
    kept = preparing(row)
    power = powers_of(row)[int(kept.get("power") or 0)]
    if not strikes(power):
        return []
    if "squares" in kept and "names" not in kept:
        if ground is None:
            return []
        cells, middle, aimed = _cells(kept.get("struck") or kept["squares"]), kept.get("middle"), _s(kept.get("target_id"))
        inside = {one: body for one, body in ground.bodies(combat).items() if one != foe_id and not cells.isdisjoint(body)}
        whole = aimed if aimed in inside and (not middle or tuple(middle) in inside[aimed]) else ""
        order = [one for one in (*distance.for_the_hero(combat), *living_actor_ids(dict(combat), "enemy")) if one in inside]
        return [(one, one != whole) for one in sorted(order, key=lambda one: one != aimed)]
    struck = [one for one in map(_s, _l(kept.get("names"))) if distance.in_the_fight(participant(dict(combat), one))]
    if distance.on_the_grid(combat):
        struck = [one for one in struck if reaches(combat, ground, foe_id, one, power)]
    return [(one, one != _s(kept.get("target_id"))) for one in struck]


# -- what stops one ------------------------------------------------------------------------------------------------------
def broke(combat: dict[str, Any], foe_id: str, why: str) -> None:
    """What a foe was preparing is lost, and rests; nothing is paid. It is told with whatever did it (``scattered``)."""
    row = participant(combat, foe_id)
    kept = _d(row.pop("preparing", None))
    if not kept:
        return
    rests(combat, foe_id, int(kept.get("power") or 0))
    if distance.in_the_fight(row):
        entry = {"kind": "power_scattered", "round": int(combat.get("round") or 1), "actor_id": foe_id,
                 "power_name": _s(kept.get("name")), "why": why}
        combat.setdefault("combat_log", []).append(entry)
        combat["scattered"] = [*_l(combat.get("scattered")), entry]


def scattered(combat: dict[str, Any]) -> list[dict[str, Any]]:
    """What has been stopped and not yet told, once."""
    for foe_id, row in _d(combat.get("participants")).items():
        if preparing(_d(row)) and (_d(row).get("breaking") or not distance.in_the_fight(_d(row))):
            broke(combat, foe_id, "nerve")
    return _l(combat.pop("scattered", None))


def hurt(combat: dict[str, Any], foe_id: str, amount: int) -> None:
    """Health a foe loses while it prepares, added up as it is lost; healing takes nothing off it."""
    row = participant(combat, foe_id)
    if amount <= 0 or not preparing(row):
        return
    row["preparing"]["lost"] = int(row["preparing"].get("lost") or 0) + int(amount)
    if row["preparing"]["lost"] * 100 > SCATTERED_AT * max(1, int(row.get("max_hp") or 1)):
        broke(combat, foe_id, "hurt")


def struck(combat: dict[str, Any], foe_id: str, blow: Mapping[str, Any]) -> None:
    """What a blow does to what its target prepares: a strong hit with shock, silence or a stun, or hurting it badly."""
    if not preparing(participant(combat, foe_id)):
        return
    landed = {_s(_d(row).get("kind")) for row in _l(blow.get("conditions")) if _d(row).get("result") == "landed"}
    why = ("shock" if blow.get("strong") and blow.get("harm") == "shock" and not blow.get("harm_untouched") else
           "silenced" if "silenced" in landed else "stunned" if "stunned" in landed else "")
    if why:
        broke(combat, foe_id, why)
    else:
        hurt(combat, foe_id, int(blow.get("damage_applied") or 0))


# -- getting clear, and the map ------------------------------------------------------------------------------------------
def fell_back(combat: dict[str, Any]) -> None:
    """The party falls back together, and whoever of it was named is clear of what is coming, even if a foe reaches them
    again before it does; guards aren't the party's to call back. On the map it does nothing: everybody is judged by
    where they stand (fight-tactics.md, 11)."""
    if distance.on_the_grid(combat):
        return
    party = set(living_actor_ids(combat, "party"))
    for row in _d(combat.get("participants")).values():
        if "names" in preparing(_d(row)):
            row["preparing"]["names"] = [one for one in map(_s, _l(row["preparing"]["names"])) if one not in party]


def laid(combat: dict[str, Any], ground: Any) -> None:
    """The fight has just got its squares, and what was begun before them is put on them, whoever it is aimed at: an area
    takes its squares in place of all its names, and one for somebody alone keeps them. What can't reach them from where
    its user came to stand is taken back, as if it had never been begun."""
    for foe_id, row in _d(combat.get("participants")).items():
        kept = preparing(_d(row))
        if not kept:
            continue
        power = powers_of(row)[int(kept.get("power") or 0)]
        aimed = _s(kept.get("target_id"))
        if distance.waiting(combat, foe_id) or not reaches(combat, ground, foe_id, aimed, power):
            row.pop("preparing")
        else:
            row["preparing"] = {**{key: value for key, value in kept.items() if key != "names"},
                                **_locks(combat, ground, foe_id, aimed, power)}


def off_the_grid(combat: dict[str, Any]) -> None:
    """The fight leaves the map for good, and nobody can say any longer who stands where: an area that had its squares
    comes to nothing, and so does what would only lie on the ground. What was locked by name stays so."""
    for foe_id, row in _d(combat.get("participants")).items():
        kept = preparing(_d(row))
        if "names" in kept and strikes(powers_of(_d(row))[int(kept.get("power") or 0)]):
            row["preparing"] = {key: value for key, value in kept.items() if key not in {"squares", "lies"}}
        elif "squares" in kept:
            broke(combat, foe_id, "grid")


__all__ = ["AT_LEAST", "AT_MOST", "SCATTERED_AT", "any_prepared", "as_power", "before_the_hero", "begin", "begins",
           "broke", "cheapest_beside", "fell_back", "first", "hurt", "in_the_open", "joined",
           "laid", "lands", "locked", "off_the_grid", "powers_of", "preparing", "price_of", "reaches", "rests",
           "scattered", "strikes", "struck", "struck_when_it_comes", "told_to_stay", "top", "turn_over"]
