"""The contract of a power (docs/rpg/design/powers.md, section 3): an ability whose author gave it a ``power``, naming a
source of its world's ``powers``. Which it is, what carries it, its shape, its reach and its kind of harm are read here
and nowhere else, and so is what an author may not write.

Nothing in it assumes the hero: a power is read the same way whoever uses it. Pure, and it imports nothing of the tree,
which asks it (``rules/player/tree.py``).
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.powers import harm as harms

# The sources a world's powers may have: what its hero's are called is the world's own (``name`` on the row).
SOURCES = ("martial", "magic", "technology", "psionic", "divine", "occult", "mutation", "mythic", "social_power", "scrap",
           "custom")
ITSELF, WEAPON = "itself", "weapon"
CARRIERS = (ITSELF, WEAPON)
SHAPES = ("one", "burst", "line", "around")
REACH = 6  # the squares a power goes when its author says nothing
REACH_MOST = 20
BY_HAND = 2  # a range of 1 or 2 is by hand
AREA_REACH = {"line": 6, "around": 1}  # the shape's own
OWN_PRICE = 4  # what a power that carries itself costs in action points, when its author names no price
DAMAGE_PER_BONUS = 4  # health damage is written on the hero's 100-point scale: every 4 is +1 to the blow

# What an ability gains with this contract, which a tree keeps.
ABILITY_FIELDS = ("power", "harm", "shape", "range", "carried_by", "rolls_with", "plain")
# What later steps add (section 12). Until its step a tree that names one is refused, by name.
LATER_ABILITY_FIELDS = ("opens", "needs", "takes", "uses", "had_by", "risk", "shows", "working")
LATER_SOURCE_FIELDS = ("harm_kinds", "had_by", "risk", "shows", "beyond_pool")

_FOE = {"target", "enemy"}


@dataclass(frozen=True)
class Power:
    """One power, as every rule reads it."""

    ability_id: str
    name: str
    source: str
    carrier: str = ""  # "itself", "weapon", or "" for one that strikes nobody
    harm: str = ""
    shape: str = "one"
    squares: int = 0  # how far it goes; 0 for one a weapon carries, which goes as far as the weapon's blow
    rolls_with: str = ""  # the power skill it is rolled with
    bonus: int = 0  # what its written harm adds to the blow, before it is doubled against a foe
    plain: bool = False  # used like a weapon's blow, as often as the points allow, and leaves nothing (Q-817)

    @property
    def strikes(self) -> bool:
        return bool(self.carrier)

    @property
    def area(self) -> bool:
        return self.shape != "one"

    @property
    def own(self) -> bool:
        """Rolled by its own sums, with no weapon in them: carried by itself, or by nothing."""
        return self.carrier != WEAPON

    @property
    def by_hand(self) -> bool:
        return self.own and self.shape == "one" and self.squares <= BY_HAND

    @property
    def ranged(self) -> bool:
        """What a foe beside the user makes less true: a range above two, a burst and a line."""
        return self.own and (self.shape in {"burst", "line"} or self.shape == "one" and self.squares > BY_HAND)


def number(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def harm_written(ability: Mapping[str, Any]) -> int:
    """The health its author wrote that it takes of a foe, as a positive number; 0 for none."""
    return sum(-(number(op.get("amount")) or 0) for op in map(_d, _l(ability.get("effect_ops")))
               if _s(op.get("op")) == "resource_delta" and _s(op.get("resource")) == "hp"
               and _s(op.get("target")) in _FOE and (number(op.get("amount")) or 0) < 0)


def is_power(ability: Mapping[str, Any]) -> bool:
    return bool(_s(ability.get("power")))


def power_of(ability: Mapping[str, Any]) -> Power | None:
    """The power an ability is, each thing its author left unsaid filled in; ``None`` for an ordinary act of skill."""
    source = _s(ability.get("power"))
    if not source:
        return None
    carrier, shape = _s(ability.get("carried_by")), _s(ability.get("shape")) or "one"
    squares = 0 if carrier == WEAPON else AREA_REACH.get(shape) or number(ability.get("range")) or REACH
    return Power(_s(ability.get("ability_id")), _s(ability.get("name")), source, carrier, _s(ability.get("harm")), shape,
                 squares, _s(ability.get("rolls_with")), math.ceil(harm_written(ability) / DAMAGE_PER_BONUS),
                 ability.get("plain") is True)


def strikes(ability: Mapping[str, Any]) -> bool:
    """Whether an ability is a blow of its own in a fight: a power with a carrier, whatever is written on it; any other
    ability when it takes a foe's health."""
    return _s(ability.get("carried_by")) in CARRIERS if is_power(ability) else harm_written(ability) > 0


def aimed_at_a_foe(ability: Mapping[str, Any]) -> bool:
    """Whether a power is for someone unwilling: it strikes, it has an area, or something written on it is a foe's."""
    if not is_power(ability):
        return False
    return (strikes(ability) or (_s(ability.get("shape")) or "one") != "one"
            or any(_s(op.get("target")) in _FOE and not _mends(op) or _s(op.get("check")).startswith("enemy")
                   for op in map(_d, _l(ability.get("effect_ops")))))


def _mends(op: Mapping[str, Any]) -> bool:
    return _s(op.get("op")) == "clear_status" or (_s(op.get("op")) == "resource_delta" and (number(op.get("amount")) or 0) > 0)


# -- the world's rows ----------------------------------------------------------------------------------------------------
def sources(tree: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's powers, a row for each source it uses, by the source."""
    return {_s(row.get("source")): row for row in map(_d, _l(tree.get("powers"))) if _s(row.get("source"))}


def harm_names(tree: Mapping[str, Any]) -> dict[str, str]:
    """The kinds of harm the world uses, each with the world's own name for it."""
    return {_s(row.get("kind")): _s(row.get("name")) or _s(row.get("kind"))
            for row in map(_d, _l(tree.get("harm_kinds"))) if _s(row.get("kind"))}


def told(tree: Mapping[str, Any], ability: Mapping[str, Any]) -> dict[str, Any]:
    """What a power's card says of it: its source, its kind of harm in the world's words and what that does, its shape
    and its reach; {} for an ability that is no power."""
    power = power_of(ability)
    if power is None:
        return {}
    shape = {"one": "One target", "burst": "A square and the eight around it", "line": "A line of up to six squares",
             "around": "Everyone beside you"}[power.shape if power.shape in SHAPES else "one"]
    reach = ("" if power.shape in AREA_REACH else "as far as your weapon" if not power.own
             else "within reach of your hand" if power.squares == 1 else f"{power.squares} squares")
    skill = _d(next((row for row in map(_d, _l(tree.get("skills"))) if _s(row.get("skill_id")) == power.rolls_with), {}))
    return {"source": _s(_d(sources(tree).get(power.source)).get("name")) or power.source,
            "carried_by": power.carrier, "shape": shape, "reach": reach,
            "rolls_with": _s(skill.get("name")), **({"plain": True} if power.plain else {}),
            **({"harm": harm_names(tree).get(power.harm) or power.harm, "harm_kind": power.harm,
                "harm_does": harms.TOLD.get(power.harm, "")} if power.harm else {})}


# -- the check -----------------------------------------------------------------------------------------------------------
def later_fields(tree: Mapping[str, Any]) -> list[str]:
    """The fields a tree names that no rule reads yet: refused by name, never quietly dropped."""
    errors = [f"ability {_s(row.get('ability_id'))}: {field} can't be used yet" for row in map(_d, _l(tree.get("abilities")))
              for field in LATER_ABILITY_FIELDS if row.get(field) not in (None, "", [], {})]
    return errors + [f"powers {_s(row.get('source'))}: {field} can't be used yet" for row in map(_d, _l(tree.get("powers")))
                     for field in LATER_SOURCE_FIELDS if row.get(field) not in (None, "", [], {})]


def world_errors(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with the world's own rows: its sources and the kinds of harm it uses."""
    errors: list[str] = []
    rows = [_d(row) for row in _l(tree.get("powers"))]
    for row in rows:
        if _s(row.get("source")) not in SOURCES:
            errors.append(f"powers: source must be one of {', '.join(SOURCES)}")
        elif not _s(row.get("name")):
            errors.append(f"powers {_s(row.get('source'))}: missing the world's name for it")
    if len(sources(tree)) != len(rows):
        errors.append("powers: each source once")
    kinds = [_s(_d(row).get("kind")) for row in _l(tree.get("harm_kinds"))]
    for row in map(_d, _l(tree.get("harm_kinds"))):
        if _s(row.get("kind")) not in harms.KINDS:
            errors.append(f"harm_kinds: kind must be one of {', '.join(harms.KINDS)}")
        elif not _s(row.get("name")):
            errors.append(f"harm_kinds {_s(row.get('kind'))}: missing the world's name for it")
    if len(set(kinds)) != len(kinds):
        errors.append("harm_kinds: each kind once")
    if kinds and not harms.IN_A_WORLD[0] <= len(kinds) <= harms.IN_A_WORLD[1]:
        errors.append(f"harm_kinds: a world uses {harms.IN_A_WORLD[0]} to {harms.IN_A_WORLD[1]} kinds")
    return errors


def power_errors(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with a tree's powers, in words a writer can repair; [] for a tree that has none."""
    errors = [*later_fields(tree), *world_errors(tree)]
    known, kinds = sources(tree), harm_names(tree)
    skills = {_s(row.get("skill_id")): row for row in map(_d, _l(tree.get("skills")))}
    on_path = {_s(row.get("path_id")): {_s(item) for item in _l(row.get("skills"))} for row in map(_d, _l(tree.get("paths")))}
    for row in map(_d, _l(tree.get("abilities"))):
        errors += _ability_errors(row, known, kinds, skills, on_path.get(_s(row.get("path_id")), set()))
    plain = [_s(row.get("path_id")) for row in map(_d, _l(tree.get("abilities"))) if row.get("plain") is True]
    errors += [f"path {path_id}: one plain power is all a path has" for path_id in sorted(set(plain)) if plain.count(path_id) > 1]
    return errors


def _ability_errors(row: Mapping[str, Any], known: Mapping[str, Any], kinds: Mapping[str, str],
                    skills: Mapping[str, Mapping[str, Any]], own_skills: set[str]) -> list[str]:
    where = f"ability {_s(row.get('ability_id')) or '?'}"
    if not is_power(row):
        return [f"{where}: {field} is a power's: say which of the world's powers it belongs to (power)"
                for field in ("harm", "shape", "carried_by", "rolls_with", "plain") if row.get(field) not in (None, "")]
    errors: list[str] = []
    source, carrier, shape = _s(row.get("power")), _s(row.get("carried_by")), _s(row.get("shape")) or "one"
    harm, reach = _s(row.get("harm")), row.get("range")
    if source not in known:
        errors.append(f"{where}: power names a source the world's powers do not list")
    if _s(row.get("kind") or "active") != "active":
        errors.append(f"{where}: a power is an active ability")
    if carrier and carrier not in CARRIERS:
        errors.append(f"{where}: carried_by is itself or weapon, or left out for a power that strikes nobody")
    if shape not in SHAPES:
        errors.append(f"{where}: shape must be one of {', '.join(SHAPES)}")
    if harm and harm not in kinds:
        errors.append(f"{where}: harm must be one of the kinds the world uses ({', '.join(kinds) or 'it names none'})")
    if carrier == ITSELF and not harm:
        errors.append(f"{where}: a power carried by itself names its kind of harm")
    if not carrier and harm_written(row):
        errors.append(f"{where}: it does harm, so it says what carries it (carried_by): itself, or weapon")
    if carrier == WEAPON and shape != "one":
        errors.append(f"{where}: no weapon carries an area: carry it by itself, or strike one")
    if reach is not None:
        if carrier == WEAPON:
            errors.append(f"{where}: a power a weapon carries goes as far as the weapon: leave range out")
        elif shape in AREA_REACH:
            errors.append(f"{where}: a {shape} has its own reach: leave range out")
        elif not 1 <= (number(reach) or 0) <= REACH_MOST:
            errors.append(f"{where}: range from 1 to {REACH_MOST} squares")
    if shape != "one" and any(_mends(op) for op in map(_d, _l(row.get("effect_ops")))):
        errors.append(f"{where}: an area is for foes: a power that mends or helps is for one")
    if row.get("plain") not in (None, True):
        errors.append(f"{where}: plain is true, or left out")
    elif row.get("plain") and (carrier != ITSELF or shape != "one"):
        errors.append(f"{where}: a plain power is carried by itself and strikes one")
    elif row.get("plain") and (_l(row.get("effect_ops")) or any(_d(row.get("resource_cost")).values())
                               or row.get("cooldown_turns") or row.get("a_turn") or row.get("points") not in (None, OWN_PRICE)):
        errors.append(f"{where}: a plain power costs {OWN_PRICE} points and nothing else, and has no effect_ops: it is only its blow")
    rolls_with = _s(row.get("rolls_with"))
    if rolls_with:
        skill = _d(skills.get(rolls_with))
        if _s(skill.get("role")) != "power" or rolls_with not in own_skills:
            errors.append(f"{where}: rolls_with names a power skill of its own path")
        elif not _s(skill.get("attribute")):
            errors.append(f"{where}: skill {rolls_with} names the attribute its powers are rolled with")
    elif carrier != WEAPON and aimed_at_a_foe(row):
        errors.append(f"{where}: a power aimed at a foe names the power skill it is rolled with (rolls_with)")
    return errors


def one_kind_errors(tree: Mapping[str, Any]) -> list[str]:
    """The paths that live by powers of one kind of harm only: whatever is untouched by it leaves such a hero nothing.
    Asked of a tree as it is written, never of one adopted before."""
    errors = []
    for path in map(_d, _l(tree.get("paths"))):
        path_id = _s(path.get("path_id"))
        kinds = [_s(row.get("harm")) for row in map(_d, _l(tree.get("abilities")))
                 if _s(row.get("path_id")) == path_id and is_power(row) and strikes(row)]
        if len(kinds) > 1 and len(set(kinds)) == 1 and kinds[0]:
            errors.append(f"path {path_id}: its powers all do {kinds[0]}: give one of them another kind of harm")
    return errors


__all__ = ["ABILITY_FIELDS", "CARRIERS", "DAMAGE_PER_BONUS", "ITSELF", "LATER_ABILITY_FIELDS", "LATER_SOURCE_FIELDS",
           "Power", "REACH", "SHAPES", "SOURCES", "WEAPON", "aimed_at_a_foe", "harm_names", "harm_written", "is_power",
           "later_fields", "one_kind_errors", "power_errors", "power_of", "sources", "strikes", "told", "world_errors"]
