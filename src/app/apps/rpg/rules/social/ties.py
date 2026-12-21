"""Ties: what two people are to each other, kin aside (docs/rpg/design/social-life.md, section 3). Pure.

A tie has two parts. **How they know each other** (``how``) is read from what is already true (one household,
neighbours, workmates, one creed's services) or kept in the row when something made it so (``KEPT``). **Warmth** is one
number for each side, -3 (enemies) to 3 (close friend), and the two sides are separate. Where nothing moved it, a side
is where it starts (``start``): the author's number, else -1 to 1 from the campaign's seed and the person's bent (never
the written profile, so nobody's feelings change because a profile was written later). A written line with no number
starts at 0 or more, so code never contradicts "an old friend"; a side the author left out starts no lower than 0 when
the other side was written above it.

Most ties are never stored: a row is written only when something moved it (``TieMoved``, ``moved``), and fades back a
step after ``FADE_DAYS`` with nothing new (``faded``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import StateChange, TieMoved

WORDS = ("household", "neighbour", "work", "teaching", "faith", "business", "outside_the_law", "regular")
AUTHORED_MOST = 8
FADE_DAYS = 60
KEPT_FADE_DAYS = 365
WEEK = 7
START_SPREAD = 25  # in a hundred, for a bent of warmth 3: cool, else friendly, else they know each other
NEIGHBOUR_BLOCKS = {"hamlet": 2, "village": 4, "town": 8, "city": 16}  # households a settlement's homes fall into
DEVOUT = ("observant", "devout", "zealous")
MANNERS = ((2, "easy with each other"), (1, "easy with each other"), (0, ""), (-1, "polite and no more"),
           (-2, "stiff with each other"), (-3, "stiff with each other"))


def _i(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return _d(_d(_world(simulation).get("npcs")).get(npc_id))


def rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(name): _d(row) for name, row in _d(_d(_sections.social_of(simulation)).get(B.TIES)).items()}


def row_of(simulation: Mapping[str, Any], one: str, other: str) -> dict[str, Any]:
    return rows(simulation).get(B.key(one, other)) or {}


# -- what an author wrote --------------------------------------------------------------------------------------------

def authored(simulation: Mapping[str, Any], npc_id: str) -> dict[str, dict[str, Any]]:
    """``npc_id``'s written ``ties``, by the other's id: ``{"how": [...], "warmth": n or None}``, at most
    ``AUTHORED_MOST``, only for people in the world."""
    people = _d(_world(simulation).get("npcs"))
    found: dict[str, dict[str, Any]] = {}
    for raw in _l(_person(simulation, npc_id).get("ties"))[:AUTHORED_MOST]:
        row = _d(raw)
        other = _s(row.get("with"))
        if not other or other == npc_id or other not in people:
            continue
        warmth = row.get("warmth")
        found[other] = {"how": [word for word in (_s(one) for one in _l(row.get("how"))) if word in WORDS],
                        "warmth": max(-B.WARMTH_MOST, min(B.WARMTH_MOST, _i(warmth))) if warmth is not None else None}
    return found


def _written_line(simulation: Mapping[str, Any], npc_id: str, other: str) -> bool:
    return bool(_s(_d(_person(simulation, npc_id).get("relationships")).get(other)))


# -- how they know each other ----------------------------------------------------------------------------------------

def _home(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.acquaintance import _sleeps_in

    return _sleeps_in(simulation, npc_id)


def _household_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_person(simulation, npc_id).get("household")) or _home(simulation, npc_id) or npc_id


def _block(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> int:
    """The block of homes a household falls in, by the campaign's seed: a household keeps its block for good, so a
    newcomer only ever adds neighbours and never parts two."""
    from app.apps.rpg.rules.acquaintance import size_of

    blocks = NEIGHBOUR_BLOCKS.get(size_of(simulation, settlement), NEIGHBOUR_BLOCKS["town"])
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    return rng_for(seed, 0, "social:block", stable_sub_index(_household_of(simulation, npc_id))).randrange(blocks)


def neighbours(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """Their homes are next to each other: one place (not one household), or, where a home is in no place, the same
    block of their settlement's homes."""
    from app.apps.rpg.rules.acquaintance import household, settlement_of

    if household(simulation, one, other):
        return False
    here, there = _home(simulation, one), _home(simulation, other)
    if here and there:
        return here == there
    settlement = settlement_of(simulation, one)
    if not settlement or settlement != settlement_of(simulation, other):
        return False
    return _block(simulation, one, settlement) == _block(simulation, other, settlement)


def _faith(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """Both keep one creed's services, observant or more, in one settlement."""
    from app.apps.rpg.rules.acquaintance import settlement_of
    from app.apps.rpg.rules.belief.creeds import creed_of, devotion_of

    creed = creed_of(simulation, one)
    return (bool(creed) and creed == creed_of(simulation, other)
            and devotion_of(simulation, one) in DEVOUT and devotion_of(simulation, other) in DEVOUT
            and bool(settlement_of(simulation, one)) and settlement_of(simulation, one) == settlement_of(simulation,
                                                                                                     other))


def _regular(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """Their daily rounds have both awake in one close place at the same hour (meetings don't count)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.social.together import close_place

    days = routines.days_of(simulation)

    def hours(npc: str) -> dict[int, str]:
        found: dict[int, str] = {}
        for step in map(_d, days.get(npc) or ()):
            place = _s(step.get("location_id"))
            if _s(step.get("state")) == "asleep" or not place or place == routines.HOME:
                continue
            start, end = float(step.get("from_hour") or 0), float(step.get("to_hour") or 24)
            for hour in range(24):
                if (start <= hour + 0.5 < end) if start <= end else (hour + 0.5 >= start or hour + 0.5 < end):
                    found.setdefault(hour, place)
        return found

    mine, theirs = hours(one), hours(other)
    return any(theirs.get(hour) == place and close_place(simulation, place) for hour, place in mine.items())


def how(simulation: Mapping[str, Any], one: str, other: str) -> list[str]:
    """How the two know each other, in ``WORDS`` order: read from what is true, kept in their row, or written."""
    from app.apps.rpg.rules.acquaintance import household
    from app.apps.rpg.rules.occupation import workmates

    found = set(_d(row_of(simulation, one, other).get("kept")))
    found |= set(_d(authored(simulation, one).get(other)).get("how") or ())
    found |= set(_d(authored(simulation, other).get(one)).get("how") or ())
    if household(simulation, one, other):
        found.add("household")
    elif neighbours(simulation, one, other):
        found.add("neighbour")
    if other in workmates(simulation, one):
        found.add("work")
    if _faith(simulation, one, other):
        found.add("faith")
    if not found and _regular(simulation, one, other):
        found.add("regular")
    return [word for word in WORDS if word in found]


# -- warmth ----------------------------------------------------------------------------------------------------------

def _rolled(simulation: Mapping[str, Any], one: str, other: str) -> int:
    from app.apps.rpg.rules.undertakings.bent import bent_of

    lean = (bent_of(simulation, one).trait("warmth") - 3) * 5
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    roll = rng_for(seed, 0, "social:start", stable_sub_index(f"{one}|{other}")).randrange(100)
    if roll < START_SPREAD - lean:
        return -1
    if roll >= 100 - START_SPREAD - lean:
        return 1
    return 0


def start(simulation: Mapping[str, Any], one: str, other: str) -> int:
    """Where ``one``'s warmth toward ``other`` starts."""
    written = _d(authored(simulation, one).get(other)).get("warmth")
    if written is not None:
        return int(written)
    rolled = _rolled(simulation, one, other)
    theirs = _d(authored(simulation, other).get(one)).get("warmth")
    if _written_line(simulation, one, other) or (theirs is not None and int(theirs) > 0):
        return max(0, rolled)
    return rolled


def warmth(simulation: Mapping[str, Any], one: str, other: str) -> int:
    """``one``'s warmth toward ``other`` now."""
    side = _d(_d(row_of(simulation, one, other).get("sides")).get(one))
    return int(side.get("warmth")) if "warmth" in side else start(simulation, one, other)


def manner(simulation: Mapping[str, Any], one: str, other: str) -> str:
    """How the two are with each other, as anyone in the room could see it: never why."""
    lowest = min(warmth(simulation, one, other), warmth(simulation, other, one))
    return dict(MANNERS).get(max(-3, min(2, lowest)), "")


def seen_how(simulation: Mapping[str, Any], one: str, other: str) -> str:
    """How they know each other where it is plain to see: one roof, one counter."""
    known = how(simulation, one, other)
    return "they live under one roof" if "household" in known else "they work together" if "work" in known else ""


# -- moving it -------------------------------------------------------------------------------------------------------

def _resting(simulation: Mapping[str, Any]) -> set[str]:
    """The rows an open trouble rests on: a trouble of one about the other."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    return {B.key(_s(row.get("who")), _s(row.get("about"))) for row in open_of(simulation)
            if _s(row.get("who")) and _s(row.get("about")) and _s(row.get("about")) != "hero"}


def _authored_pair(simulation: Mapping[str, Any], name: str) -> bool:
    one, other = name.split("|", 1)
    return other in authored(simulation, one) or one in authored(simulation, other)


def _distance(row: Mapping[str, Any]) -> int:
    return sum(abs(_i(_d(side).get("warmth")) - _i(_d(side).get("start"))) for side in _d(row.get("sides")).values())


def _room(simulation: Mapping[str, Any], one: str, other: str, *, strong: bool) -> tuple[bool, str]:
    """(room for the two's row, the row it replaces): a mild change isn't written when there is none."""
    kept = rows(simulation)
    name = B.key(one, other)
    if name in kept:
        return True, ""
    full = [npc for npc in (one, other) if len(B.rows_of(kept, npc)) >= B.PERSON_TIES_MOST]
    if len(kept) < B.TIES_MOST and not full:
        return True, ""
    if not strong:
        return False, ""
    pool = [row_name for row_name in kept if (not full or any(npc in row_name.split("|") for npc in full))]
    resting = _resting(simulation)
    choices = sorted((name_ for name_ in pool if name_ not in resting and not _authored_pair(simulation, name_)),
                     key=lambda name_: (_distance(kept[name_]), name_))
    if len(full) == 2 and choices and not all(npc in choices[0].split("|") for npc in full):
        return False, ""  # one row can make room for one of them only
    return (True, choices[0]) if choices else (False, "")


def moved(simulation: Mapping[str, Any], one: str, other: str, step: int, why: str, day: int, *,
          to: int | None = None, quarrel: bool = False, mended: bool = False) -> list[StateChange]:
    """``one``'s warmth toward ``other`` moved ``step`` (or set ``to``), for ``why``: at most once a week a side
    (``mended``, a quarrel made up through a go-between, whatever the week), kept within -3 to 3; [] when nothing
    would change or there is no room for a mild change."""
    side = _d(_d(row_of(simulation, one, other).get("sides")).get(one))
    if side and day - _i(side.get("day")) < WEEK and not mended:
        return []
    now = warmth(simulation, one, other)
    after = max(-B.WARMTH_MOST, min(B.WARMTH_MOST, now + step if to is None else to))
    if after == now:
        return []
    ok, replaces = _room(simulation, one, other, strong=abs(after - now) >= 2 or quarrel)
    if not ok:
        return []
    return [TieMoved(npc_id=one, other_id=other, warmth=after, start=start(simulation, one, other), why=why, day=day,
                     replaces=replaces)]


def kept_word(simulation: Mapping[str, Any], one: str, other: str, word: str, day: int) -> list[StateChange]:
    """A kept way of knowing each other, from ``day`` (a lesson agreed, an errand's business, a lawless plan's end)."""
    if word not in B.KEPT or word in _d(row_of(simulation, one, other).get("kept")):
        return []
    ok, replaces = _room(simulation, one, other, strong=True)
    if not ok:
        return []
    return [TieMoved(npc_id=one, other_id=other, kept=word, day=day, replaces=replaces)]


def faded(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What fades today: a side not renewed for ``FADE_DAYS`` comes a step back toward its start; a kept word with
    nothing between the two for ``KEPT_FADE_DAYS`` goes."""
    out: list[StateChange] = []
    for name, row in sorted(rows(simulation).items()):
        for npc, side in sorted(_d(row.get("sides")).items()):
            side = _d(side)
            now, began = _i(side.get("warmth")), _i(side.get("start"))
            if now != began and day - _i(side.get("day")) >= FADE_DAYS:
                other = next((one for one in _l(row.get("pair")) if one != npc), "")
                out.append(TieMoved(npc_id=npc, other_id=other, warmth=now + (1 if now < began else -1), start=began,
                                    why="faded", day=day))
        if day - _i(row.get("last")) >= KEPT_FADE_DAYS:
            low, high = (list(_l(row.get("pair"))) + ["", ""])[:2]
            out += [TieMoved(npc_id=low, other_id=high, unkept=word, day=day) for word in sorted(_d(row.get("kept")))]
    return out


__all__ = ["AUTHORED_MOST", "FADE_DAYS", "KEPT_FADE_DAYS", "WORDS", "authored", "faded", "how", "kept_word", "manner",
           "moved", "neighbours", "row_of", "rows", "seen_how", "start", "warmth"]
