"""One illness's course (disease-and-medicine.md, section 3): rolled once when caught, read from its stored minutes,
shortened by care by one rule. The same row serves a hero's or companion's ``illness`` condition and one of the world's
people in the ``health`` section:

``{kind: "illness", illness, caught, shows, grave?, recovers, ends, death_k?, told?, nursed?, dosed_at?, eased?, known?,
outbreak?}``, every minute the campaign's. Its id is ``<illness>|<caught>``.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.illness_kits import DAY, KITS, MOST_CHANCE, SPREADS, kit

ILLNESS, IMMUNE = "illness", "immune"
WAITING, SICK, GRAVE, RECOVERING, OVER = "waiting", "sick", "grave", "recovering", "over"
RECOVERING_DAYS = 2
WARNED_BEFORE = 12 * 60  # a grave day's roll is made only when the player was told this long before it ends (Q-747)
TEN_THOUSAND = 10_000


def course_id(course: Mapping[str, Any]) -> str:
    return f"{_s(course.get('illness'))}|{int(course.get('caught') or 0)}"


def _minute(course: Mapping[str, Any], key: str) -> int | None:
    value = course.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def courses(rows: Iterable[Any]) -> list[dict[str, Any]]:
    """The illnesses among an actor's rows, in the order they were caught."""
    return [_d(row) for row in rows or () if _d(row).get("kind") == ILLNESS]


def stage(course: Mapping[str, Any], now: int) -> str:
    """The stage a course is at, from its stored minutes."""
    grave = _minute(course, "grave")
    if now >= int(course.get("ends") or 0):
        return OVER
    if now >= int(course.get("recovers") or 0):
        return RECOVERING
    if grave is not None and now >= grave:
        return GRAVE
    return SICK if now >= int(course.get("shows") or 0) else WAITING


def stage_start(course: Mapping[str, Any], now: int) -> int:
    at = stage(course, now)
    key = {WAITING: "caught", SICK: "shows", GRAVE: "grave", RECOVERING: "recovers", OVER: "ends"}[at]
    return int(course.get(key) or 0)


def day_of(start: int, minute: int) -> int:
    """Which day of a stage begun at ``start`` a minute falls in, from 1."""
    return max(0, minute - start) // DAY + 1


def boundaries(course: Mapping[str, Any]) -> list[int]:
    """The minutes at which the course changes stage."""
    return [minute for key in ("shows", "grave", "recovers", "ends") if (minute := _minute(course, key)) is not None]


def immune(rows: Iterable[Any], illness: str, now: int) -> bool:
    return any(_d(row).get("kind") == IMMUNE and _d(row).get("illness") == illness
               and int(_d(row).get("until") or 0) > now for row in rows or ())


def can_catch(rows: Iterable[Any], illness: str, now: int) -> bool:
    """Whether an actor with these rows can fall ill of ``illness`` now (Q-506, Q-507): not of a kind they have or are
    immune to, and of at most one that spreads at a time."""
    held = {_s(row.get("illness")) for row in courses(rows) if stage(row, now) != OVER}
    if illness not in KITS or illness in held or immune(rows, illness, now):
        return False
    return KITS[illness].spread not in SPREADS or not any(
        KITS[other].spread in SPREADS for other in held if other in KITS)


def _strength(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, "sickness")


def daily_death(share: int | float, days: int) -> int:
    """The chance, in ten-thousandths, of dying on each of ``days`` so that all of them come to ``share`` percent."""
    p = min(float(MOST_CHANCE), max(0.0, float(share))) / 100
    return max(1, round(TEN_THOUSAND * (1 - (1 - p) ** (1 / max(1, days))))) if p > 0 else 0


def catch(simulation: Mapping[str, Any], actor_id: str, illness: str, *, caught: int, minor: bool = False,
          outbreak: str = "") -> dict[str, Any] | None:
    """The whole course of an illness caught at ``caught``, rolled once from the actor, the kind and the minute; ``None``
    with Sickness off or for no such kind. A minor's never turns grave (Q-490)."""
    found, strength = kit(simulation, illness), _strength(simulation)
    if found is None or strength <= 0:
        return None
    seed = f"illness|{actor_id}|{illness}|{caught}"
    wait = deterministic_roll(f"{seed}|wait", *found.wait)
    sick = deterministic_roll(f"{seed}|sick", *found.sick)
    shows = caught + wait * DAY
    recovers = shows + sick * DAY
    row: dict[str, Any] = {"kind": ILLNESS, "illness": illness, "caught": caught, "shows": shows, "recovers": recovers,
                           "ends": recovers + RECOVERING_DAYS * DAY}
    turns = min(MOST_CHANCE * 100, found.grave_chance * strength)  # in ten-thousandths
    if not minor and deterministic_roll(f"{seed}|turns", 1, TEN_THOUSAND) <= turns:
        days = min(sick, deterministic_roll(f"{seed}|grave", *found.grave))
        row.update(grave=recovers - days * DAY, death_k=daily_death(found.death * strength / 100, days))
    if outbreak:
        row["outbreak"] = outbreak
    return row


def spared(course: Mapping[str, Any]) -> dict[str, Any]:
    """The course without its grave stage: its days stay sick days."""
    return {key: value for key, value in course.items() if key not in {"grave", "death_k"}}


def shortened(course: Mapping[str, Any], days: int, now: int) -> dict[str, Any]:
    """The course ``days`` shorter by care: the turn to recovery that much earlier, its end with it. The grave stage
    never comes sooner, the day under way is never cut, and a grave stage still to come keeps a day (section 3)."""
    recovers = int(course.get("recovers") or 0)
    at = stage(course, now)
    if at in {RECOVERING, OVER} or days <= 0:
        return dict(course)
    start = int(course.get("shows") or 0) if at == WAITING else stage_start(course, now)
    least = start + day_of(start, now) * DAY
    grave = _minute(course, "grave")
    if grave is not None and at != GRAVE:
        least = max(least, grave + DAY)
    sooner = min(recovers, max(least, recovers - days * DAY))
    return {**course, "recovers": sooner, "ends": int(course.get("ends") or 0) - (recovers - sooner)}


def grave_days(course: Mapping[str, Any]) -> int:
    grave = _minute(course, "grave")
    return 0 if grave is None else max(0, (int(course.get("recovers") or 0) - grave) // DAY)


def death_rolls(course: Mapping[str, Any]) -> list[tuple[int, int, int]]:
    """Every roll the grave stage holds that was warned of in time, as ``(minute, day, chance in ten-thousandths)``: at
    the end of each grave day, from the stored minutes, halved by a good nursing within that day (section 3)."""
    grave, told = _minute(course, "grave"), _minute(course, "told")
    if grave is None or told is None:
        return []
    nursed = _d(course.get("nursed"))
    found = []
    for k in range(1, grave_days(course) + 1):
        minute = grave + k * DAY
        if told > minute - WARNED_BEFORE:
            continue
        chance = int(course.get("death_k") or 0)
        if nursed.get("well") is True and minute - DAY <= int(nursed.get("at") or 0) < minute:
            chance = max(1, chance // 2)
        if chance > 0:
            found.append((minute, k, chance))
    return found


def dies(actor_id: str, course: Mapping[str, Any], day: int, chance: int) -> bool:
    return deterministic_roll(f"illness_death|{actor_id}|{course_id(course)}|{day}", 1, TEN_THOUSAND) <= chance


def immunity(simulation: Mapping[str, Any], course: Mapping[str, Any]) -> dict[str, Any]:
    """What an illness that is over leaves: a year of the world's calendar without it (Q-488)."""
    from app.apps.rpg.foundation.state.kinship import year_days

    return {"kind": IMMUNE, "illness": _s(course.get("illness")),
            "until": int(course.get("ends") or 0) + year_days(simulation) * DAY}


# -- today's one-day upset (Q-487): a timed effect of the hero's body, read here for the rest of health's rules ---------
FLUX = "flux"


def flux(simulation: Mapping[str, Any], now: int | None = None) -> bool:
    """Whether the hero has the upset of bad food or water: ``sick`` among the body's timed effects."""
    from app.apps.rpg.rules.routines import clock
    from app.apps.rpg.rules.survival import effects_now

    return any(row["kind"] == "sick" for row in effects_now(simulation, clock(simulation) if now is None else now))


__all__ = ["FLUX", "GRAVE", "ILLNESS", "IMMUNE", "OVER", "RECOVERING", "SICK", "WAITING", "WARNED_BEFORE", "boundaries",
           "can_catch", "catch", "course_id", "courses", "daily_death", "day_of", "death_rolls", "dies", "flux",
           "grave_days", "immune", "immunity", "shortened", "spared", "stage", "stage_start"]
