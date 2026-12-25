"""Action points, the sums of them (docs/rpg/design/action-points.md): how many a fighter has, what an action costs,
what a blow or an item does at its price, the size of a foe's health in a fight, which attacks a creature uses with so
many points, and how far it runs.

The one place these numbers are: the fight, the simulation, the check on a world, World Forge, the game master's
inventions and what the screens are sent all ask here, and a test looks for them elsewhere. Without state, and given
what it reads, so it imports only from ``foundation``.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.conditions import actor_has_condition

# -- how many (section 2) ------------------------------------------------------------------------------------------------
BASE, MOST_FROM_DEXTERITY, MOST = 8, 12, 14
WORN_MOST, AUGMENT_MOST, QUICKENED_MOST = 1, 1, 2  # what is worn, what is installed, what quickens for a while
QUICKENED_TURNS = 3  # how many of the hero's turns a drug's or an ability's points last
FOE_LEAST, FOE_MOST = 6, 14  # what a creature's definition may say

# -- prices (section 3) --------------------------------------------------------------------------------------------------
FULL = 4  # a weapon's numbers, and an item's, are written for a blow or a use of four points
PRICE_LEAST, PRICE_MOST = 2, 8
ABILITY_LEAST = 3
BARE_HANDS = 3
KIND_PRICES: dict[str, int] = {"knife": 2, "thrown": 3, "pistol": 3, "blade": 4, "blunt": 4, "polearm": 4, "bow": 4,
                               "rifle": 5, "heavy": 8, "crossbow": 8}
SQUARE, HARD_SQUARE, OPEN_GROUND = 1, 2, 10  # ground whose movement cost is over ``OPEN_GROUND`` is difficult
USE_ITEM, TAKE_IN_HAND, RELOAD, OPEN_DOOR, CLOSE_IN = 4, 4, 4, 2, 4
RELOAD_OF = {"pistol": 3}  # a light weapon is loaded again sooner than others are
STEP_CLEAR = 4  # of a whole turn's points, what leaving unstruck takes; the rest are squares
PLAIN_FOE_BLOW = 5  # a creature that names no attacks strikes once, needs this, and uses up all it has left
CHARGE_SQUARES = 6

# -- what perks change (perks-and-styles.md, 4.2) ------------------------------------------------------------------------
FREE_STEPS = 2  # of a turn's ordinary movement, with ``first_steps``
PRESS_ON = {False: 2, True: 3}  # what a felled foe gives back, by whether the perk is the stronger form

# -- foes (sections 3 and 6) ---------------------------------------------------------------------------------------------
FOE_HEALTH = 2  # what stands against the party has this many times its health, and what comes once a turn is as large
RUN = 16  # squares, or two for each point if that is more; half as far over difficult ground


def _whole(value: Any, default: int) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else default


def _kept(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def from_dexterity(modifier: int) -> int:
    """Eight, and one more for each step of dexterity's modifier up to twelve; a low one takes nothing away."""
    return _kept(BASE + int(modifier), BASE, MOST_FROM_DEXTERITY)


def heros(modifier: int, *, worn: int = 0, augments: int = 0, quickened: int = 0) -> list[tuple[str, int]]:
    """The parts of the hero's points this turn, each with what it adds, capped one by one and together."""
    parts = [("base", BASE), ("dexterity", from_dexterity(modifier) - BASE), ("gear", _kept(int(worn), 0, WORN_MOST)),
             ("augments", _kept(int(augments), 0, AUGMENT_MOST)),
             ("quickened", _kept(int(quickened), 0, QUICKENED_MOST))]
    left, out = MOST, []
    for source, amount in parts:
        amount = min(amount, left)
        left -= amount
        if amount:
            out.append((source, amount))
    return out


def foes(row: Mapping[str, Any], *, least: int | None = None) -> int:
    """A foe's, a companion's or an ally's: eight, unless its definition says otherwise; fewer when ``slowed``.
    ``least``: what its cheapest blow costs, when that isn't by its own attacks (a companion's weapon)."""
    most = _kept(_whole(row.get("points"), BASE), FOE_LEAST, FOE_MOST)
    return most - slowed(row, most, least_blow(row) if least is None else least)


SLOWED = 2  # what the condition takes of a turn's points (powers.md, 5)


def slowed(row: Mapping[str, Any], most: int, least: int) -> int:
    """How many of a turn's ``most`` points a slowed fighter goes without: never so many that they can't pay for one
    blow (``least``)."""
    return min(SLOWED, max(0, most - least)) if actor_has_condition(dict(row), "slowed") else 0


def price(authored: Any, default: int, *, least: int = PRICE_LEAST) -> int:
    """What a thing costs: what its author wrote, inside the bounds, else ``default``."""
    return _kept(_whole(authored, default), least, PRICE_MOST)


def weapon_price(kind: str, authored: Any = None) -> int:
    """A blow's or a shot's: the weapon's own, else its kind's; bare hands' without one."""
    return price(authored, KIND_PRICES.get(kind, BARE_HANDS))


def ability_price(authored: Any, *, strikes: bool, weapon: int, powered: bool = False) -> int:
    """An ability's: its own; else the weapon's when it strikes and isn't paid from the power pool (``powered``);
    else four."""
    return price(authored, weapon if strikes and not powered else FULL, least=ABILITY_LEAST)


def square(movement_cost: Any) -> int:
    """One square of ground: the ground's own price alone, whichever way the step goes."""
    return HARD_SQUARE if _whole(movement_cost, OPEN_GROUND) > OPEN_GROUND else SQUARE


# -- what it does at its price -------------------------------------------------------------------------------------------
def share(amount: int, points: int) -> int:
    """A blow's price's share of ``amount``, rounded once, halves up."""
    return (2 * int(amount) * int(points) + FULL) // (2 * FULL)


def damage(*, rolled: int, points: int = FULL, once: int = 0, armour: int = 0, resisted: bool = False) -> int:
    """A blow's damage (section 3, steps 1 to 5): its roll with everything each blow adds, the price's share of that,
    what comes once a turn, less armour, halved when resisted; never less than 1."""
    done = max(1, share(rolled, points) + int(once) - max(0, int(armour)))
    return max(1, done // 2) if resisted else done


# -- a power's (docs/rpg/design/powers.md, section 4) --------------------------------------------------------------------
def counted(armour: int, how: str) -> int:
    """What so much armour stops of a kind of harm: ``all`` of it, ``half`` rounded down, or ``none``."""
    return {"none": 0, "half": max(0, int(armour)) // 2}.get(how, max(0, int(armour)))


def carried_damage(*, rolled: int, points: int, power: int, armour: int = 0, counts: str = "all", material: bool = False,
                   kind: bool = False) -> int:
    """A power a weapon carries: the weapon's part less armour, and of the armour left over what the kind of harm lets
    count off the power's; a resisted ``material`` halves the one and a resisted ``kind`` the other. 1 at least."""
    armour = max(0, int(armour))
    weapon = share(rolled, points)
    part = max(0, int(power) - counted(armour - weapon, counts))
    weapon = max(0, weapon - armour)
    return max(1, (weapon // 2 if material else weapon) + (part // 2 if kind else part))


def power_damage(*, rolled: int, points: int, power: int, armour: int = 0, counts: str = "all", resisted: bool = False,
                 aside: bool = False) -> int:
    """A power's own blow: its roll's share and its bonus, less what armour counts, halved when resisted, and halved
    for one caught in an area who isn't the one aimed at. 1 at least, each time."""
    done = max(1, share(rolled, points) + int(power) - counted(armour, counts))
    for halved in (resisted, aside):
        done = max(1, done // 2) if halved else done
    return done


def for_a_foe(amount: int) -> int:
    """What is written as a number and does a foe harm, or is its health: as large as foes are in a fight."""
    return int(amount) * FOE_HEALTH


def drained(amount: int) -> int:
    """What the hero gets of health drained from a foe, whose health is doubled and theirs isn't."""
    return int(amount) // FOE_HEALTH


def item_share(amount: int, points: int) -> int:
    """What a thing used up does at its price: rounded down once, at least 1 (0 stays 0)."""
    return max(1, int(amount) * int(points) // FULL) if amount > 0 else 0


# -- what a creature does with its points (section 6) --------------------------------------------------------------------
def attacks_of(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A creature's attacks, in the order its author wrote them; none when it names none."""
    return [_d(attack) for attack in _l(row.get("attacks")) if _d(attack)]


def attack_price(attack: Mapping[str, Any]) -> int:
    return price(attack.get("points"), FULL)


def attacks_fit(row: Mapping[str, Any], *, shoots: bool) -> list[dict[str, Any]]:
    """A creature's shots, or its blows by hand (fight-tactics.md, 10); one that doesn't say which it is is either."""
    return [attack for attack in attacks_of(row) if attack.get("mode") in {None, "", "shot" if shoots else "blow"}]


def attacks_used(row: Mapping[str, Any], points: int, *, shoots: bool) -> list[dict[str, Any]]:
    """The attacks a creature makes with ``points`` left, its shots or its blows: each in its order as often as its
    limit and the points allow, one it can't pay for passed over. One that names none strikes once, when it can pay
    for that."""
    named = attacks_fit(row, shoots=shoots)
    if not attacks_of(row):
        return [{}] if points >= PLAIN_FOE_BLOW else []
    used: list[dict[str, Any]] = []
    for attack in named:
        cost, limit = attack_price(attack), _whole(attack.get("a_turn"), 0)
        times = points // cost
        times = min(times, limit) if limit > 0 else times
        used += [attack] * times
        points -= times * cost
    return used


def least_blow(row: Mapping[str, Any], *, shoots: bool | None = None) -> int:
    """The fewest points with which a creature strikes at all: with a shot or by hand (``shoots``), or either."""
    named = attacks_of(row) if shoots is None else attacks_fit(row, shoots=shoots)
    return min((attack_price(attack) for attack in named), default=PLAIN_FOE_BLOW)


def worst_turn(row: Mapping[str, Any], *, most: int | None = None) -> int:
    """The most damage a creature's whole turn can do, with any number of points it could have left (up to ``most``)."""
    return max((sum(_whole(attack.get("damage_max"), _whole(row.get("damage_max"), 0))
                    for attack in attacks_used(row, left, shoots=shoots))
                for left in range((foes(row) if most is None else most) + 1) for shoots in (False, True)), default=0)


def run(points: int) -> int:
    """How far a foe runs that can't reach its target and strike this turn."""
    return max(RUN, 2 * int(points))


def comes_after(points: int) -> int:
    """How far one goes that makes up for a turn it lost: the run it missed besides this turn's."""
    return 2 * run(points)


# -- what is left (section 5) --------------------------------------------------------------------------------------------
def unspent(left: int, most: int) -> int:
    """The defence a turn's unspent points leave until the next: 2 for all of them, 1 for half or more."""
    if most <= 0 or left <= 0:
        return 0
    return 2 if left >= most else 1 if 2 * left >= most else 0


def affordable(prices: Iterable[int], left: int) -> bool:
    return any(cost <= left for cost in prices)


def next_from_dexterity(score: int) -> str:
    """The next point dexterity would give, for the hero's sheet: "10 points at dexterity 14"; "" at the most it can."""
    now = from_dexterity((int(score) - 10) // 2)
    if now >= MOST_FROM_DEXTERITY:
        return ""
    return f"{now + 1} points at dexterity {10 + 2 * (now + 1 - BASE)}"


SOURCE_WORDS = {"base": "everyone", "gear": "what you wear", "augments": "what is installed in you",
                "quickened": "what quickens you"}


def told(parts: Sequence[tuple[str, int]]) -> str:
    """"9 points: 8, and 1 from dexterity"."""
    total = sum(amount for _, amount in parts)
    more = [f"{amount} from {SOURCE_WORDS.get(_s(source), _s(source))}" for source, amount in parts
            if source != "base" and amount > 0]
    less = sum(-amount for _, amount in parts if amount < 0)
    base = next((amount for source, amount in parts if source == "base"), 0)
    made_of = f"{base}, and {' and '.join(more)}" if more else str(base) if less else ""
    return f"{total} points" + (f": {made_of}" if made_of else "") + (f", less {less} while you are slowed" if less else "")


__all__ = ["ABILITY_LEAST", "BARE_HANDS", "CHARGE_SQUARES", "CLOSE_IN", "FOE_HEALTH", "FOE_LEAST",
           "FOE_MOST", "FREE_STEPS", "FULL", "HARD_SQUARE", "KIND_PRICES", "MOST", "OPEN_DOOR", "OPEN_GROUND", "PLAIN_FOE_BLOW", "PRESS_ON",
           "PRICE_LEAST", "PRICE_MOST",
           "QUICKENED_MOST", "QUICKENED_TURNS", "RELOAD", "RELOAD_OF", "SLOWED", "SOURCE_WORDS", "SQUARE", "STEP_CLEAR", "TAKE_IN_HAND", "USE_ITEM", "ability_price", "affordable",
           "attack_price", "attacks_of", "attacks_used", "carried_damage", "comes_after", "counted", "damage", "drained", "foes", "for_a_foe",
           "from_dexterity", "heros", "item_share", "least_blow", "next_from_dexterity", "power_damage", "price", "run", "share", "slowed", "square", "told", "unspent",
           "weapon_price", "worst_turn"]
