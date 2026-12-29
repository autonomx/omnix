"""A creature's rank and its affixes (docs/rpg/design/enemies.md, sections 8 and 9). Pure.

A rank (young, normal, elder, alpha, champion, boss) changes a creature's numbers, its part of its level range, what
it costs the danger budget, its experience, when it flees and its name; affixes, a closed list, change only what the
fight rules already have. Rolls are the encounter's (``ecology.compose_encounter``), so a stored encounter is met
again as it was.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s
from app.apps.rpg.rules.budgets import MAX_LEVEL
from app.apps.rpg.rules.creature_kinds import DEFAULT_KIND, KIND_TABLE

Rank = Literal["young", "normal", "elder", "alpha", "champion", "boss"]
RANKS: tuple[str, ...] = get_args(Rank)
Affix = Literal["armoured", "swift", "brutal", "tough", "keen", "rallying", "warded"]
AFFIXES: tuple[str, ...] = get_args(Affix)

# Section 8's table: health share, accuracy, damage, armour and experience; the cost is ``ecology.RANK_COST``. A
# champion's and a boss's numbers were lowered from the plan's after the playthrough (section 8, as built): at the plan's
# a lone level-1 hero beat a site's level-2 boss in none of 150 fights.
RANK_TABLE: dict[str, dict[str, float]] = {
    "young": {"hp": 0.7, "accuracy": -1, "damage": -1, "armor": 0, "xp": 0.5},
    "normal": {"hp": 1.0, "accuracy": 0, "damage": 0, "armor": 0, "xp": 1.0},
    "elder": {"hp": 1.3, "accuracy": 1, "damage": 1, "armor": 0, "xp": 1.5},
    "alpha": {"hp": 1.6, "accuracy": 1, "damage": 2, "armor": 1, "xp": 2.0},
    "champion": {"hp": 2.0, "accuracy": 1, "damage": 1, "armor": 0, "xp": 3.0},
    "boss": {"hp": 2.0, "accuracy": 1, "damage": 1, "armor": 0, "xp": 6.0},
}
RANK_ODDS = (("young", 25), ("normal", 55), ("elder", 20))  # an encounter's creatures, seeded (out of 100)
# A hero below level 3 meets fewer elders (owner, 2026-12-10: the starter world's early win rate): 5 in 100, the rest
# normal, on the same one roll.
EARLY_LEVEL = 3
EARLY_RANK_ODDS = (("young", 25), ("normal", 70), ("elder", 5))
LOWERED = {"elder": "normal", "normal": "young"}  # a rank lowered to fit the budget, highest first
# Below what share of its health a creature that flees when hurt tries to (section 8); the others never do.
FLEE_SHARES = {"young": 0.5, "normal": 0.3, "elder": 0.15}
ELDER_AFFIX_ODDS = 3  # an elder has one affix on a seeded 1 in 3
AFFIX_COUNT = {"champion": 1, "boss": 1}
CHAMPION_ODDS = 25  # a wild encounter is a champion's on a seeded 1 in 25, at the Hostile encounters setting's share
CHAMPION_ALLOWANCE = 2.0  # a champion's encounter: twice the danger budget
CHAMPION_ABOVE = 2  # a champion is met at the top of its range, up to two above it
GROUP_FACTOR = (1.0, 1.0, 0.85, 0.75, 0.7)  # an encounter's experience by the creatures brought down (section 9)
XP_CAP_PER_LEVEL = 75  # three times one normal creature's experience at the hero's level
OUTSIDE_THE_CAP = frozenset({"champion", "boss"})

# What each affix changes (section 8): only what the fight rules already have.
AFFIX_NUMBERS: dict[str, dict[str, float]] = {
    "armoured": {"armor": 1}, "swift": {"initiative": 3}, "brutal": {"damage": 2}, "tough": {"hp": 1.3},
    "keen": {"accuracy": 2}, "rallying": {}, "warded": {},
}
AFFIX_SAID = {"armoured": "armour +1", "swift": "acts first, initiative +3", "brutal": "damage +2",
              "tough": "health +30%", "keen": "accuracy +2", "rallying": "calls an ally once",
              "warded": "resists your weapon's material"}


def rank_of(row: Mapping[str, Any]) -> str:
    """A creature met's rank; one met before ranks is normal, a boss definition's a boss."""
    rank = _s(row.get("rank"))
    return rank if rank in RANKS else "boss" if row.get("boss") is True else "normal"


def rank_levels(rank: str, low: int, high: int) -> tuple[int, int]:
    """A rank's part of a creature's levels (section 8): young the lowest third, elder the upper half, alpha the top,
    a champion the top up to two above it (within the world's levels); the whole range when the part is empty."""
    span = high - low + 1
    if rank == "young" and span // 3:
        return low, low + span // 3 - 1
    if rank == "elder" and span // 2:
        return high - span // 2 + 1, high
    if rank == "alpha":
        return high, high
    if rank == "champion":
        return high, min(MAX_LEVEL, high + CHAMPION_ABOVE)
    return low, high


def rolled_rank(rng: Any, group: str = "", hero_level: int = EARLY_LEVEL) -> str:
    """An encounter's creature's rank: young 25, normal 55, elder 20 in a hundred (for a hero below ``EARLY_LEVEL``,
    elder 5 and normal 70); a swarm's has no elder."""
    roll, total = rng.randint(1, 100), 0
    for rank, odds in (EARLY_RANK_ODDS if hero_level < EARLY_LEVEL else RANK_ODDS):
        total += odds
        if roll <= total:
            return "normal" if rank == "elder" and group == "swarm" else rank
    return "normal"


def _nature(definition: Mapping[str, Any]) -> set[str]:
    """The affixes a creature's own nature already gives it, which it never gets again."""
    behaviour = _s(definition.get("behaviour"))
    return {"rallying"} if behaviour == "calls_allies" else {"swift"} if behaviour == "ambushes" else set()


def rolled_affixes(rng: Any, rank: str, definition: Mapping[str, Any], *, material: str = "") -> list[str]:
    """A creature's affixes, seeded by its encounter: an elder's on a 1 in 3, a champion's and a boss's always (one each); never
    one its nature repeats, and ``warded`` only against a weapon with a material it doesn't already resist."""
    count = AFFIX_COUNT.get(rank, 0)
    if rank == "elder":
        count = 1 if rng.randint(1, ELDER_AFFIX_ODDS) == 1 else 0
    resists = {_s(row).casefold() for row in _l(definition.get("resists"))}
    choices = [affix for affix in AFFIXES if affix not in _nature(definition)
               and (affix != "warded" or (material and material.casefold() not in resists))]
    picked: list[str] = []
    while choices and len(picked) < count:
        picked.append(choices.pop(rng.randrange(len(choices))))
    return [affix for affix in AFFIXES if affix in picked]


def ranked(numbers: Mapping[str, Any], rank: str, affixes: Iterable[str] = ()) -> dict[str, Any]:
    """A creature's numbers at its rank and with its affixes (section 8)."""
    row = RANK_TABLE.get(rank, RANK_TABLE["normal"])
    shares = [row, *(AFFIX_NUMBERS.get(affix, {}) for affix in affixes)]
    hp = max(1, int(numbers.get("hp") or 1))
    for share in shares:
        hp = max(1, round(hp * float(share.get("hp", 1.0))))
    added = {key: sum(int(share.get(key, 0)) for share in shares) for key in ("accuracy", "damage", "armor",
                                                                              "initiative")}
    top = max(1, int(numbers.get("damage_max") or 1) + added["damage"])
    xp = int(numbers.get("xp_value") or 0)
    # One that names its attacks has its rank's harder blows once a turn, on the first that lands (action-points.md, 6).
    once = {"once_a_turn": int(numbers.get("once_a_turn") or 0) + added["damage"]} if numbers.get("attacks") else {}
    return {**numbers, **once, "hp": hp, "max_hp": hp, "damage_max": top,
            "damage_min": max(1, min(top, int(numbers.get("damage_min") or 1) + added["damage"])),
            "accuracy_bonus": int(numbers.get("accuracy_bonus") or 0) + added["accuracy"],
            "armor": int(numbers.get("armor") or 0) + added["armor"],
            "initiative_bonus": int(numbers.get("initiative_bonus") or 0) + added["initiative"],
            "xp_value": round(xp * float(row["xp"])) if xp else 0}


def rank_name(name: str, rank: str, kind: str) -> str:
    """A rank shown in a creature's name with its kind's rank words (Q-189): Young Wolf, Elder Wolf, Alpha Wolf."""
    words = KIND_TABLE.get(kind, KIND_TABLE[DEFAULT_KIND])["ranks"]
    word = {"young": words[0], "elder": words[1], "alpha": words[2]}.get(rank, "")
    return f"{word} {_bare(name)}" if word else name


def _bare(name: str) -> str:
    """A name without its own article, where a word goes before it: not "the Greater The Hushed Choir"."""
    return name[4:] if name.casefold().startswith("the ") else name


_NOT_PLURAL = ("ss", "us", "is", "as", "os", "ops")  # Colossus, Atlas, Cyclops: one of them already


def one_named(name: str) -> str:
    """What one of a creature is called when its lore names them all: "Licensed Debt Collectors" is met as a Licensed
    Debt Collector, so that a fight reads "the Collector misses you". A name that isn't a plain plural stays."""
    head, _, last = name.rpartition(" ")
    word = last.casefold()
    if len(word) < 5 or not word.endswith("s") or word.endswith(_NOT_PLURAL):
        return name
    if word.endswith("ies"):
        last = last[:-3] + "y"
    elif word.endswith("wolves"):
        last = last[:-3] + "f"
    elif word.endswith(("ches", "shes", "xes", "sses")):
        last = last[:-2]
    else:
        last = last[:-1]
    return f"{head} {last}" if head else last


def champion_name(definition: Mapping[str, Any], used: Iterable[str], affixes: list[str]) -> tuple[str, bool]:
    """A champion's name (section 8): the next of its creature's ``champion_names`` not yet used, else code's ("the
    Brutal Wolf"); whether it came from the list (and so is now used)."""
    taken = {_s(name) for name in used}
    listed = next((_s(name) for name in _l(definition.get("champion_names")) if _s(name) and _s(name) not in taken),
                  "")
    if listed:
        return listed, True
    word = affixes[0].capitalize() if affixes else "Great"
    return f"the {word} {_bare(one_named(_s(definition.get('name'))))}", False


def flee_share(rank: str) -> float | None:
    return FLEE_SHARES.get(rank)


def encounter_experience(fallen: Iterable[Mapping[str, Any]], hero_level: int) -> int:
    """What an encounter pays (section 9): its fallen creatures' experience times the group factor, capped at three
    times one normal creature's at the hero's level; a champion's or a boss's own paid outside the cap."""
    inside, outside = [], 0
    for row in fallen:
        xp = int(row.get("xp_value") or 0) or 25 * max(1, int(row.get("level") or 1))
        if rank_of(row) in OUTSIDE_THE_CAP:
            outside += xp
        else:
            inside.append(xp)
    factor = GROUP_FACTOR[min(len(inside), len(GROUP_FACTOR) - 1)]
    return min(round(sum(inside) * factor), XP_CAP_PER_LEVEL * max(1, hero_level)) + outside


def affix_line(affixes: Iterable[str]) -> str:
    return " · ".join(affixes)


__all__ = ["AFFIXES", "AFFIX_NUMBERS", "AFFIX_SAID", "Affix", "CHAMPION_ABOVE", "CHAMPION_ALLOWANCE",
           "CHAMPION_ODDS", "EARLY_LEVEL", "EARLY_RANK_ODDS", "ELDER_AFFIX_ODDS", "FLEE_SHARES", "GROUP_FACTOR", "LOWERED", "RANKS", "RANK_ODDS",
           "RANK_TABLE", "Rank", "XP_CAP_PER_LEVEL", "affix_line", "champion_name", "encounter_experience",
           "flee_share", "one_named", "rank_levels", "rank_name", "rank_of", "ranked", "rolled_affixes", "rolled_rank"]

