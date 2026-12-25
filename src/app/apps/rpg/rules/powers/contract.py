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
from app.apps.rpg.rules.combat import afflictions
from app.apps.rpg.rules.powers import harm as harms, leavings

# The sources a world's powers may have: what its hero's are called is the world's own (``name`` on the row).
SOURCES = ("mundane", "martial", "magic", "technology", "psionic", "divine", "occult", "mutation", "mythic",
           "social_power", "scrap", "custom")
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
ABILITY_FIELDS = ("power", "harm", "shape", "range", "carried_by", "rolls_with", "plain", "opens", "needs", "takes", "uses",
                  "had_by", "risk", "shows", "working", "leaves", "pushes")
BLOWS = ("melee", "ranged")  # what ``range`` may say of an ability that is no power and pushes (fight-tactics.md, 13)
SOURCE_FIELDS = ("had_by", "risk", "shows", "beyond_pool")  # a source's row, beside its name and kinds of harm (section 9)

# A working (section 10): a power that takes hours, used where no fight is on. What it does is its kind's alone.
WARDING, SEEKING, UNWARDING, MENDING, CLEANSING = "ward", "seek", "open", "mend", "cleanse"
WORKINGS = (WARDING, SEEKING, UNWARDING, MENDING)
LATER_WORKINGS = (CLEANSING,)  # refused by name until the rule it needs is built (disease-and-medicine.md)
HOURS_MOST = 8
WORKING_TOLD = {WARDING: "Guards the camp you make here tonight", SEEKING: "Tells where someone or something you know of is",
                UNWARDING: "Makes a ward give way", MENDING: "Makes a broken ride whole, or brings a companion's health back"}

# How a power is had, what it risks, whether it shows (section 9): the source's own answer, or the power's in its place.
DRILL, STUDY, GEAR, BOND, GIFT = "drill", "study", "gear", "bond", "gift"
WAYS = (DRILL, STUDY, GEAR, BOND, GIFT)
NO_RISK, BACKLASH, TRAIL = "none", "backlash", "trail"
RISKS = (NO_RISK, BACKLASH, TRAIL)
OPEN, QUIET = "open", "quiet"
SHOWS = (OPEN, QUIET)
OPEN_HARMS = {"heat", "cold", "shock", "blast"}  # nobody misses these, whatever the world says
NEEDS = ("tool", "creed", "patron")
SUPPLY_MOST, USES_MOST = 5, 10
CREED_SOURCE = "divine"  # the only source a creed can stand behind

_FOE = {"target", "enemy"}

# What a power finds (section 6): the clue its author names, and what the card says of it. Only a power finds; an
# ordinary ability's stay the story's alone.
FINDS: dict[str, str] = {
    "hidden_route": "Finds what is hidden here", "hidden_context": "Finds what is hidden here",
    "hidden_threat": "Names the next danger of this site, which can't surprise you then",
    "local_tracks": "Names what lives here and where it went: +2 to your next hunt",
    "local_rumor": "Brings one true piece of word you had not heard",
    "social_leverage": "Tells what someone openly wants: +2 to your next try with them"}
WEAKNESS_CLUE = "weakness"  # of a foe, by any ability (enemies.md, 13b)
OPENING_OPS = ("unlock_scene_affordance", "unlock_travel_option")
LOCKS = "locks"
OPENS_UP_TO = {1: 13, 2: 16, 3: 19}  # the hardest lock each tier opens; the fourth, any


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
    strength: int = 1  # of what it leaves that does harm by the turn: its tier (Q-813)
    condition: str = ""  # what it leaves on whoever it hits (section 5)
    finds: tuple[str, ...] = ()
    opens: tuple[str, ...] = ()
    risk: str = ""  # its own answer of section 9, in place of its source's; "" for one that gives none
    shows: str = ""
    working: str = ""  # the kind of its working, for one that takes hours (section 10)
    hours: int = 0
    leaves: leavings.Leaves | None = None  # what it puts on the ground of a fight (fight-tactics.md, 12)
    pushes: int = 0  # the squares it sends back whoever it hits

    def can_open(self, difficulty: int) -> bool:
        """Whether its tier is enough for a lock or a ward this hard."""
        return difficulty <= OPENS_UP_TO.get(self.strength, difficulty)

    @property
    def unwards(self) -> tuple[str, ...]:
        """The sources whose wards it makes give way, in one act or by a working."""
        return tuple(name for name in self.opens if name != LOCKS)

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


def ways_of(row: Mapping[str, Any]) -> tuple[str, ...]:
    """The ways a row (a source's, or a power's own) names; () for one that says nothing."""
    named = row.get("had_by")
    return tuple(_s(way) for way in (named if isinstance(named, (list, tuple)) else [named]) if _s(way))


def had_by(ability: Mapping[str, Any], source: Mapping[str, Any]) -> tuple[str, ...]:
    """How a power is had: by its own answer, else its ``source`` row's, else points alone."""
    return (ways_of(ability) or ways_of(source) or (DRILL,)) if is_power(ability) else (DRILL,)


def tool_of(ability: Mapping[str, Any]) -> str:
    return _s(_d(ability.get("needs")).get("tool"))


def supply_of(ability: Mapping[str, Any]) -> tuple[str, int]:
    """What a use of it uses up, a kind of thing or a thing of the world, and how many; ("", 0) for nothing."""
    takes = _d(ability.get("takes"))
    supply = _s(takes.get("supply"))
    return (supply, max(1, number(takes.get("count")) or 1)) if supply else ("", 0)


def device_of(ability: Mapping[str, Any]) -> str:
    return _s(_d(ability.get("takes")).get("device"))


def uses_of(ability: Mapping[str, Any]) -> tuple[str, int]:
    """How often it is used: ("fight", so many), ("day", so many), or ("", 0) for as often as it can be paid."""
    uses = _d(ability.get("uses"))
    return next(((per, number(uses.get(per)) or 0) for per in ("fight", "day") if number(uses.get(per))), ("", 0))


def working_of(ability: Mapping[str, Any]) -> tuple[str, int]:
    """The kind of a working and its hours; ("", 0) for a power that is no working."""
    row = _d(ability.get("working"))
    kind = _s(row.get("kind")) if is_power(ability) else ""
    return (kind, max(1, min(HOURS_MOST, number(row.get("hours")) or 1))) if kind else ("", 0)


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
    working, hours = working_of(ability)
    return Power(_s(ability.get("ability_id")), _s(ability.get("name")), source, carrier, _s(ability.get("harm")), shape,
                 squares, _s(ability.get("rolls_with")), math.ceil(harm_written(ability) / DAMAGE_PER_BONUS),
                 ability.get("plain") is True, max(1, min(afflictions.STRENGTH_MOST, number(ability.get("tier")) or 1)),
                 next((name for name in statuses(ability, "apply_status") if name in afflictions.KINDS), ""),
                 tuple(dict.fromkeys(tag for tag in _clues(ability) if tag in FINDS)),
                 tuple(_s(name) for name in _l(ability.get("opens"))) if working == UNWARDING or _opens(ability) else (),
                 _s(ability.get("risk")), _s(ability.get("shows")), working, hours, leavings.leaves_of(ability), leavings.pushes_of(ability))


def statuses(ability: Mapping[str, Any], op: str) -> list[str]:
    """The conditions an ability's ``apply_status`` or ``clear_status`` effects name."""
    return [_s(row.get("status")).strip().casefold() for row in map(_d, _l(ability.get("effect_ops"))) if _s(row.get("op")) == op]


def clears(ability: Mapping[str, Any]) -> tuple[str, ...]:
    """The conditions it ends on whoever it mends; no mark is needed for that (section 6)."""
    return tuple(name for name in dict.fromkeys(statuses(ability, "clear_status")) if name in afflictions.KINDS)


def _clues(ability: Mapping[str, Any]) -> list[str]:
    return [_s(op.get("clue_tag")) for op in map(_d, _l(ability.get("effect_ops"))) if _s(op.get("op")) == "reveal_clue"]


def _opens(ability: Mapping[str, Any]) -> bool:
    return any(_s(op.get("op")) in OPENING_OPS for op in map(_d, _l(ability.get("effect_ops"))))


def kept_effect(ability: Mapping[str, Any], op: Mapping[str, Any]) -> bool:
    """Whether a rule keeps an effect that is neither a pool's nor a check's: what a power lays on its target, finds or
    opens, and a condition ended by any ability; the rest is the story's alone."""
    kind = _s(op.get("op"))
    if kind == "clear_status":
        return _s(op.get("status")).strip().casefold() in afflictions.KINDS
    if kind == "reveal_clue" and _s(op.get("clue_tag")) == WEAKNESS_CLUE:
        return True
    power = power_of(ability)
    if power is None:
        return False
    return (kind == "apply_status" and bool(power.condition) or kind == "reveal_clue" and _s(op.get("clue_tag")) in power.finds
            or kind in OPENING_OPS and bool(power.opens))


def strikes(ability: Mapping[str, Any]) -> bool:
    """Whether an ability is a blow of its own in a fight: a power with a carrier, whatever is written on it; any other
    ability when it takes a foe's health or pushes them (fight-tactics.md, 13)."""
    return (_s(ability.get("carried_by")) in CARRIERS if is_power(ability)
            else harm_written(ability) > 0 or leavings.pushes_of(ability) > 0)


def only_leaves(ability: Mapping[str, Any]) -> bool:
    """Whether all a power does is to leave something on the ground of a fight: it hits nobody as it is used."""
    return is_power(ability) and leavings.leaves_of(ability) is not None and not _s(ability.get("carried_by")) and not _l(ability.get("effect_ops"))


def aimed_at_a_foe(ability: Mapping[str, Any]) -> bool:
    """Whether a power is for someone unwilling: it strikes, it has an area, or something written on it is a foe's."""
    if not is_power(ability):
        return False
    return (strikes(ability) or (_s(ability.get("shape")) or "one") != "one"
            or bool(statuses(ability, "apply_status"))
            or any(_s(op.get("target")) in _FOE and not _mends(op) and not _finds_or_opens(op) or _s(op.get("check")).startswith("enemy")
                   for op in map(_d, _l(ability.get("effect_ops")))))


def _finds_or_opens(op: Mapping[str, Any]) -> bool:
    return _s(op.get("op")) in OPENING_OPS or _s(op.get("op")) == "reveal_clue" and _s(op.get("clue_tag")) in FINDS


def only_finds_or_opens(ability: Mapping[str, Any]) -> bool:
    """Whether finding and opening are all a power does: nothing of it is of use in a fight."""
    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    return (power_of(ability) is not None and not strikes(ability) and leavings.leaves_of(ability) is None
            and bool(ops) and all(_finds_or_opens(op) for op in ops))


def _mends(op: Mapping[str, Any]) -> bool:
    return _s(op.get("op")) == "clear_status" or (_s(op.get("op")) == "resource_delta" and (number(op.get("amount")) or 0) > 0)


def mends_told(ability: Mapping[str, Any]) -> str:
    """What an ability's card says of whom it mends and what it ends; "" for one that mends nobody else."""
    heals = any(_s(op.get("resource")) == "hp" and _mends(op) for op in map(_d, _l(ability.get("effect_ops"))))
    ends = [name.replace("_", " ") for name in clears(ability)]
    if not heals and not ends:
        return ""
    return " ".join((["Mends you or a companion."] if heals else []) + ([f"Ends {', '.join(ends)} on them."] if ends and heals else
                    [f"Ends {', '.join(ends)} on you or a companion."] if ends else []))


# -- the world's rows ----------------------------------------------------------------------------------------------------
def sources(tree: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's powers, a row for each source it uses, by the source."""
    return {_s(row.get("source")): row for row in map(_d, _l(tree.get("powers"))) if _s(row.get("source"))}


def harm_names(tree: Mapping[str, Any]) -> dict[str, str]:
    """The kinds of harm the world uses, each with the world's own name for it."""
    return {_s(row.get("kind")): _s(row.get("name")) or _s(row.get("kind"))
            for row in map(_d, _l(tree.get("harm_kinds"))) if _s(row.get("kind"))}


def _in_words(tree: Mapping[str, Any], kind: str) -> str:
    return harm_names(tree).get(kind) or kind


def told(tree: Mapping[str, Any], ability: Mapping[str, Any]) -> dict[str, Any]:
    """What a power's card says of it: its source, its kind of harm in the world's words and what that does, its shape
    and its reach; for an ability that is no power, how far it pushes, and {} for one that pushes nobody."""
    power = power_of(ability)
    if power is None:
        pushed = leavings.pushed_told(leavings.pushes_of(ability))
        return {"pushes": pushed} if pushed else {}
    aimed = aimed_at_a_foe(ability)
    shape = "" if not aimed else {"one": "One target", "burst": "A square and the eight around it", "line": "A line of up to six squares",
             "around": "Everyone beside you"}[power.shape if power.shape in SHAPES else "one"]
    lies = power.leaves is not None and not power.leaves.summons  # a creature comes beside its user: it has no reach
    reach = ("" if power.shape in AREA_REACH or not aimed and not mends_told(ability) and not lies
             else "as far as your weapon" if not power.own
             else "within reach of your hand" if power.squares == 1 else f"{power.squares} squares")
    skill = _d(next((row for row in map(_d, _l(tree.get("skills"))) if _s(row.get("skill_id")) == power.rolls_with), {}))
    up_to = "" if power.working or power.can_open(99) else f" up to {OPENS_UP_TO[power.strength]}"
    made_of = " or ".join(_s(_d(sources(tree).get(name)).get("name")) or name for name in power.unwards)
    opens = [*([f"a lock{up_to}" if up_to else "any lock"] if LOCKS in power.opens else []),
             *([f"a ward of {made_of}{up_to}"] if made_of else [])]
    return {"source": _s(_d(sources(tree).get(power.source)).get("name")) or power.source,
            "carried_by": power.carrier, "shape": shape, "reach": reach,
            "rolls_with": _s(skill.get("name")), **({"plain": True} if power.plain else {}),
            **({"leaves": afflictions.TOLD[power.condition]} if power.condition else {}),
            **({"puts_down": leavings.told(power.leaves, _in_words(tree, power.leaves.harm))} if power.leaves else {}),
            **({"pushes": leavings.pushed_told(power.pushes)} if power.pushes else {}),
            **({"finds": list(dict.fromkeys(FINDS[tag] for tag in power.finds))} if power.finds else {}),
            **({"opens": f"Opens {' and '.join(opens)}"} if opens else {}),
            **({"working": f"{WORKING_TOLD[power.working]}. Takes {power.hours} hour{'s' if power.hours != 1 else ''}, and is paid "
                           "for as it ends", "working_kind": power.working, "hours": power.hours} if power.working in WORKING_TOLD else {}),
            **({"harm": harm_names(tree).get(power.harm) or power.harm, "harm_kind": power.harm,
                "harm_does": harms.TOLD.get(power.harm, "")} if power.harm else {})}


# -- the check -----------------------------------------------------------------------------------------------------------
def later_fields(tree: Mapping[str, Any]) -> list[str]:
    """What a tree names that no rule reads yet: refused by name, never quietly dropped."""
    return [f"ability {_s(row.get('ability_id'))}: a working that {kind}s can't be used yet"
            for row in map(_d, _l(tree.get("abilities"))) if (kind := _s(_d(row.get("working")).get("kind"))) in LATER_WORKINGS]


def _working_errors(row: Mapping[str, Any], known: Mapping[str, Any], where: str) -> list[str]:
    """What is wrong with a working (section 10): its kind and hours, what it takes, and what it can't also be."""
    working, errors = _d(row.get("working")), []
    kind, hours = _s(working.get("kind")), number(working.get("hours"))
    if set(working) != {"kind", "hours"} or kind not in (*WORKINGS, *LATER_WORKINGS) or not 1 <= (hours or 0) <= HOURS_MOST:
        errors.append(f"{where}: working is a kind ({', '.join(WORKINGS)}) and its hours (1 to {HOURS_MOST})")
    if not supply_of(row)[0]:
        errors.append(f"{where}: a working takes a supply (takes)")
    if not _s(row.get("rolls_with")):
        errors.append(f"{where}: a working names the power skill it is rolled with (rolls_with)")
    if _l(row.get("effect_ops")):
        errors.append(f"{where}: a working has no effect_ops: its kind says what it does")
    errors += [f"{where}: a working has no {field}: it strikes nobody" for field in ("carried_by", "harm", "shape", "range", "plain", "points", "leaves", "pushes")
               if row.get(field) not in (None, "", [], {})]
    if _d(row.get("uses")).get("fight") is not None:
        errors.append(f"{where}: no working is made in a fight: count it by the day, or leave uses out")
    opens = _l(row.get("opens"))
    if (kind == UNWARDING) != bool(opens) or any(_s(name) not in known for name in opens):
        errors.append(f"{where}: a working of the kind {UNWARDING} says whose wards it opens (opens: sources of the world), and no other does")
    return errors


def world_errors(tree: Mapping[str, Any]) -> list[str]:
    """What is wrong with the world's own rows: its sources and the kinds of harm it uses."""
    errors: list[str] = []
    rows = [_d(row) for row in _l(tree.get("powers"))]
    for row in rows:
        if _s(row.get("source")) not in SOURCES:
            errors.append(f"powers: source must be one of {', '.join(SOURCES)}")
        elif not _s(row.get("name")):
            errors.append(f"powers {_s(row.get('source'))}: missing the world's name for it")
        errors += [f"powers {_s(row.get('source'))}: harm kind {_s(kind) or '?'} is not one of the world's (harm_kinds)"
                   for kind in _l(row.get("harm_kinds")) if _s(kind) not in harm_names(tree)]
        errors += _answer_errors(row, f"powers {_s(row.get('source'))}")
        if row.get("beyond_pool") not in (None, True):
            errors.append(f"powers {_s(row.get('source'))}: beyond_pool is true, or left out")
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


def _answer_errors(row: Mapping[str, Any], where: str) -> list[str]:
    """What is wrong with a row's own answers of section 9: a source's, or a power's in their place."""
    errors, ways = [], ways_of(row)
    if any(way not in WAYS for way in ways) or len(ways) > 2 or len(set(ways)) != len(ways):
        errors.append(f"{where}: had_by is one or two of {', '.join(WAYS)}")
    elif GIFT in ways and len(ways) > 1:
        errors.append(f"{where}: a gift is had by nothing else: leave its other way out")
    if row.get("risk") not in (None, "", *RISKS):
        errors.append(f"{where}: risk is one of {', '.join(RISKS)}")
    if row.get("shows") not in (None, "", *SHOWS):
        errors.append(f"{where}: shows is one of {', '.join(SHOWS)}")
    return errors


def _step_errors(row: Mapping[str, Any], source: Mapping[str, Any], where: str) -> list[str]:
    """What is wrong with how a power is had, what it needs, what a use takes and how often (sections 3 and 9)."""
    errors, ways = _answer_errors(row, where), had_by(row, source)
    needs, takes, uses = _d(row.get("needs")), _d(row.get("takes")), _d(row.get("uses"))
    tool, (supply, _count), device = tool_of(row), supply_of(row), device_of(row)
    creed, patron = _s(needs.get("creed")), _s(needs.get("patron"))
    if row.get("needs") not in (None, "", {}) and (not needs or set(needs) - set(NEEDS) or not all(_s(value) for value in needs.values())):
        errors.append(f"{where}: needs names a tool, a creed or a patron, each by its id")
    if row.get("takes") not in (None, "", {}) and (set(takes) - {"supply", "count", "device"} or not (supply or device)
                                                 or bool(supply and device) and not row.get("working")):
        errors.append(f"{where}: takes is a supply with its count, or one use of a device (only a working takes both)")
    if takes.get("count") is not None and not (supply and 1 <= (number(takes.get("count")) or 0) <= SUPPLY_MOST):
        errors.append(f"{where}: a supply's count is from 1 to {SUPPLY_MOST}")
    if tool and tool in {supply, device}:
        errors.append(f"{where}: one thing is its tool or what it takes, never both")
    if row.get("uses") not in (None, "", {}) and (len(uses) != 1 or set(uses) - {"fight", "day"}
                                                or not 1 <= (number(next(iter(uses.values()), 0)) or 0) <= USES_MOST):
        errors.append(f"{where}: uses is so many a fight or so many a day (1 to {USES_MOST}), never both")
    if row.get("plain") is True and (takes or uses or _s(row.get("risk")) not in ("", NO_RISK)):
        errors.append(f"{where}: a plain power takes nothing, is never counted and risks nothing")
    if GEAR in ways and not (tool or supply or device):
        errors.append(f"{where}: had by gear, so it names its tool (needs) or its supply or device (takes)")
    if BOND in ways and bool(creed) == bool(patron):
        errors.append(f"{where}: had by a bond, so it names one creed or one patron (needs)")
    if BOND not in ways and (creed or patron):
        errors.append(f"{where}: a creed or a patron is for a power had by a bond (had_by)")
    if creed and _s(row.get("power")) != CREED_SOURCE:
        errors.append(f"{where}: only a {CREED_SOURCE} power has a creed: name a person as its patron")
    if GIFT in ways and next((risk for risk in (_s(row.get("risk")), _s(source.get("risk"))) if risk), NO_RISK) == NO_RISK:
        errors.append(f"{where}: a gift always risks something: {BACKLASH} or {TRAIL}")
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
        found = [f"{where}: {field} is a power's: say which of the world's powers it belongs to (power)"
                 for field in ("harm", "shape", "carried_by", "rolls_with", "plain", "opens", "needs", "takes", "uses", "had_by",
                               "risk", "shows", "working", "leaves") if row.get(field) not in (None, "", [], {})]
        if row.get("pushes") is not None and row.get("range") not in (None, "", *BLOWS):
            found.append(f"{where}: it pushes and is no power, so its range is melee or ranged: by hand, or a shot")
        return found + leavings.push_errors(row, where)
    errors = _step_errors(row, _d(known.get(_s(row.get("power")))), where)
    if row.get("working") in (None, "", [], {}):
        errors += [*leavings.errors(row, where, kinds), *_left_errors(row, where)]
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
                               or row.get("cooldown_turns") or row.get("a_turn") or row.get("points") not in (None, OWN_PRICE)
                               or row.get("leaves") or row.get("pushes")):
        errors.append(f"{where}: a plain power costs {OWN_PRICE} points and nothing else, and has no effect_ops: it is only its blow")
    left = statuses(row, "apply_status")
    if any(name not in afflictions.KINDS for name in left):
        errors.append(f"{where}: apply_status's status must be one of {', '.join(afflictions.KINDS)}")
    if len(left) > 1:
        errors.append(f"{where}: a power leaves one condition of its own")
    opens = row.get("opens")
    if row.get("working") not in (None, "", [], {}):
        errors += _working_errors(row, known, where)
    elif opens is not None and (not isinstance(opens, list) or not opens or any(name != LOCKS and name not in known for name in opens)):
        errors.append(f"{where}: opens is a list of what it opens: {LOCKS}, or a source of the world for its wards")
    elif bool(opens) != _opens(row):
        errors.append(f"{where}: a power that opens says what (opens: [\"{LOCKS}\"]) and has unlock_scene_affordance or "
                      "unlock_travel_option among its effect_ops")
    if (opens or any(tag in FINDS for tag in _clues(row))) and aimed_at_a_foe(row):
        errors.append(f"{where}: a power that finds or opens is aimed at nobody: make the harm another power")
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


def _left_errors(row: Mapping[str, Any], where: str) -> list[str]:
    """What can't stand on a power beside what it leaves, or beside its push (fight-tactics.md, 12 and 13)."""
    errors = []
    if row.get("pushes") is not None and not _s(row.get("carried_by")):
        errors.append(f"{where}: it pushes, so it has to hit: say what carries it (carried_by): itself, or weapon")
    leaves = leavings.leaves_of(row)
    if leaves is not None and leaves.barrier and (_s(row.get("carried_by")) or _l(row.get("effect_ops")) or row.get("pushes") is not None):
        errors.append(f"{where}: a power that leaves a barrier does nothing else: leave out carried_by, effect_ops and pushes")
    if only_leaves(row) and (row.get("shape") not in (None, "") or _s(row.get("rolls_with"))):
        errors.append(f"{where}: it only leaves something and hits nobody, so it has no shape and no rolls_with: "
                      "a hazard's size goes into leaves (squares: one or burst)")
    return errors


def effect_errors(tree: Mapping[str, Any]) -> list[str]:
    """The effects a new tree can't have, since no rule would keep them (section 6). Asked of a tree as it is written,
    never of one adopted before, where they are told only. What ``clear_status`` names is asked in
    ``player/tree.effect_check_errors``: a fight's conditions, or a wound or an illness."""
    errors = []
    for row in map(_d, _l(tree.get("abilities"))):
        where, power = f"ability {_s(row.get('ability_id'))}", is_power(row)
        names = ", ".join((*FINDS, WEAKNESS_CLUE)) if power else WEAKNESS_CLUE
        errors += [f"{where}: reveal_clue's clue_tag must be one of {names}" + ("" if power else ": only a power finds more")
                   for tag in _clues(row) if tag != WEAKNESS_CLUE and (not power or tag not in FINDS)]
        if not power and (_opens(row) or statuses(row, "apply_status")):
            errors.append(f"{where}: only a power opens things or leaves a condition: say which of the world's powers it belongs to (power)")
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


__all__ = ["ABILITY_FIELDS", "BACKLASH", "BOND", "CARRIERS", "DAMAGE_PER_BONUS", "DRILL", "FINDS", "GEAR", "GIFT", "ITSELF",
           "HOURS_MOST", "LATER_WORKINGS", "LOCKS", "MENDING", "SEEKING", "UNWARDING", "WARDING", "WORKINGS", "NO_RISK", "OPENING_OPS", "Power", "REACH", "RISKS", "SHAPES", "SHOWS", "SOURCES",
           "SOURCE_FIELDS", "STUDY", "TRAIL", "WAYS", "WEAPON", "device_of", "had_by", "supply_of",
           "tool_of", "uses_of", "ways_of", "working_of", "aimed_at_a_foe", "only_leaves", "clears", "effect_errors", "harm_names", "harm_written", "is_power", "kept_effect",
           "later_fields", "one_kind_errors", "power_errors", "power_of", "sources", "strikes", "told", "world_errors"]
