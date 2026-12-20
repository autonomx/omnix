"""Who sees a wrong, and what each of them decides (docs/rpg/design/crime-and-law.md, section 7). Pure.

The action check (``steal``, ``pick_lock``, ``sneak``) decides whether the act works; the notice rolls decide who saw
it, one per person present for the roll, read at the action check's band. With nobody present there are no notice
rolls and the act is unseen; the action check still stands.

Each noticer's decision is made once, from their temperament and trust before the act, with no roll, and stored on the
act (``ActCommitted.decisions``); later steps carry it out and never decide it again. The rows apply in order, the
first that fits deciding.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.crime import law as L

# The notice table (section 7): the chance, in percent, of each kind of person noticing, by the action check's band.
NOTICE = {"strong": {"victim": 0, "watch": 10, "other": 0},
          "success": {"victim": 10, "watch": 30, "other": 10},
          "cost": {"victim": 50, "watch": 75, "other": 40},
          "failure": {"victim": 100, "watch": 100, "other": 100}}
DONE_BANDS = frozenset({"strong", "success", "cost"})
DAY_STARTS, NIGHT_STARTS = 6 * 60, 21 * 60
TRUSTING = 50
DECISIONS = ("arrest", "ask_back", "let_go", "attack", "call", "report_later", "quiet", "hush", "warn")
REPORTS = frozenset({"report_later"})


def is_night(minute: int) -> bool:
    """The fixed night of crime's first build (21:00 to 06:00); the rules read ``cover`` now."""
    of_day = minute % L.MINUTES_PER_DAY
    return of_day < DAY_STARTS or of_day >= NIGHT_STARTS


COVER_POINTS = 10  # "-2" on the d20 scale, as a percent chance (weather-and-seasons.md, 2.5)


def cover(simulation: Mapping[str, Any]) -> int:
    """The cover where the hero acts, 0 none to 3 full (weather-and-seasons.md, 2.5): the season's darkness, and the
    weather's visibility outdoors by Settings → Weather. Night alone is deep cover, crime's night as it was."""
    from app.apps.rpg.rules import weather

    return weather.level(simulation, weather.here(simulation, minute=L.now(simulation)))


def watched(chance: int, step: int) -> int:
    """A watcher's notice chance under cover ``step`` (2.5): some -2, deep halved, full halved and -2."""
    if step >= 2:
        chance //= 2
    if step in (1, 3):
        chance -= COVER_POINTS
    return max(0, chance)


def _step_at(world: Mapping[str, Any], npc_id: str, minute: int) -> dict[str, Any]:
    from app.apps.rpg.rules import routines

    schedule = routines._schedules(world).get(npc_id) or []
    index = routines._step(schedule, minute)
    return _d(schedule[index]) if index is not None and index < len(schedule) else {}


def asleep(world: Mapping[str, Any], npc_id: str, minute: int) -> bool:
    """Whether a person's day has them asleep now: their routine step's ``state`` (section 6), a closed marker."""
    return _s(_step_at(world, npc_id, minute).get("state")) == "asleep"


def next_step_minute(simulation: Mapping[str, Any], npc_id: str, minute: int) -> int:
    """The minute a person's day next turns to another part (their next routine step, as their day now is:
    ``routines.days_of``), at most a day on; eight hours on for someone with no routine."""
    from app.apps.rpg.rules import routines

    schedule = routines.days_of(simulation).get(npc_id) or []
    if not schedule:
        return minute + 8 * 60
    start = routines._step(schedule, minute)
    for later in range(minute + 30, minute + L.MINUTES_PER_DAY + 1, 30):
        if routines._step(schedule, later) != start:
            return later - later % 30
    return minute + L.MINUTES_PER_DAY


@dataclass(frozen=True)
class Present:
    """Who could see an act: those awake present for the roll (the victim among them, awake or asleep), and the
    sleepers left out of it, who wake and notice only on a failure."""

    awake: tuple[str, ...] = ()
    sleepers: tuple[str, ...] = ()
    victim: str = ""
    victim_asleep: bool = False

    @property
    def for_roll(self) -> tuple[str, ...]:
        return self.awake

    @property
    def witnesses(self) -> tuple[str, ...]:
        return tuple(npc for npc in self.awake if npc != self.victim)


def present(simulation: Mapping[str, Any], victim_id: str = "") -> Present:
    """Everyone at the hero's place who is awake, and the victim whether or not they are; the party's members are
    never among them (they witness as companions)."""
    from app.apps.rpg.rules import routines

    world = L.world_of(simulation)
    minute = L.now(simulation)
    party = set(routines.companions(simulation))
    people = _d(world.get("npcs"))
    at, presence = routines.present_now(simulation)
    here = [npc for npc in presence if npc in people and npc not in party] if at == routines.hero_location(
        simulation) else []  # a presence recorded elsewhere names no one here
    if victim_id and victim_id not in here and victim_id in people:
        here.append(victim_id)
    awake = tuple(npc for npc in here if npc == victim_id or not asleep(world, npc, minute))
    sleepers = tuple(npc for npc in here if npc != victim_id and asleep(world, npc, minute))
    return Present(awake=awake, sleepers=sleepers, victim=victim_id,
                   victim_asleep=bool(victim_id) and asleep(world, victim_id, minute))


def companions_at(simulation: Mapping[str, Any]) -> list[str]:
    """The active members with the hero, who witness and judge an act but never report it (party.md decides who)."""
    from app.apps.rpg.rules import routines

    return routines.with_hero(simulation)


def column(world: Mapping[str, Any], npc_id: str, *, victim_id: str, law_id: str) -> str:
    if npc_id == victim_id:
        return "victim"
    return "watch" if law_id and L.law_of_guard(world, npc_id) == law_id else "other"


def notices(simulation: Mapping[str, Any], who: Present, *, band: str, kind: str, turn_key: str, law_id: str
            ) -> list[str]:
    """Who noticed, in order: each person present for the roll rolls ``crime:notice:<turn>:<kind>:<npc>`` against the
    notice table at the action check's band, scaled by the Law setting and the row's strictness and lessened by cover
    (``watched``: night halves it) except for the victim; on a failure everyone notices, the sleepers too."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    world = L.world_of(simulation)
    step = cover(simulation)
    scale = L.scale(simulation, law_id)
    seen: list[str] = []
    for npc in who.awake:
        col = column(world, npc, victim_id=who.victim, law_id=law_id)
        chance = NOTICE.get(band, NOTICE["failure"])[col]
        if band != "failure":
            chance = min(100, int(round(chance * scale)))
            if col != "victim":
                chance = watched(chance, step)
            if col == "victim" and who.victim_asleep:  # a sleeping victim notices only as anyone else would
                chance = min(chance, NOTICE.get(band, NOTICE["failure"])["other"])
        if chance >= 100 or deterministic_roll(f"crime:notice:{turn_key}:{kind}:{npc}", 1, 100) <= chance:
            seen.append(npc)
    if band == "failure":
        seen += [npc for npc in who.sleepers if npc not in seen]
    return seen


def _trait(simulation: Mapping[str, Any], npc_id: str, name: str) -> int:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, npc_id).trait(name)


def decide(simulation: Mapping[str, Any], npc_id: str, *, victim_id: str, law_id: str, took: bool) -> str:
    """One noticer's decision (section 7), from temperament and trust before the act; the first row that fits."""
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.economy.crime import FENCES

    world = L.world_of(simulation)
    if law_id and L.law_of_guard(world, npc_id) == law_id:
        return "arrest"
    trust = trust_of(simulation, npc_id)
    temper, caution = _trait(simulation, npc_id, "temper"), _trait(simulation, npc_id, "caution")
    if npc_id == victim_id:
        if trust >= TRUSTING:
            return "ask_back" if took else "let_go"
        if temper >= 4 and caution <= 2 and npc_id not in protected(simulation):
            return "attack"
        if (temper >= 4 and caution >= 3) or caution >= 4:
            return "call"
        return "report_later"
    from app.apps.rpg.rules.occupation import role_of

    if trust >= TRUSTING or FENCES.search(role_of(simulation, npc_id)):  # work outside the law, as it is now
        return "quiet"
    if _trait(simulation, npc_id, "greed") >= 4:
        return "hush"
    if _trait(simulation, npc_id, "candour") >= 3 or caution >= 4:
        return "report_later"
    return "quiet"


def decisions(simulation: Mapping[str, Any], noticed: Sequence[str], *, victim_id: str, law_id: str, took: bool
              ) -> list[dict[str, Any]]:
    """Each noticer's decision, with the minute it falls due (a report at their next routine step; a hush at the end
    of the day)."""
    minute = L.now(simulation)
    out = []
    for npc in noticed:
        decision = decide(simulation, npc, victim_id=victim_id, law_id=law_id, took=took)
        due = (next_step_minute(simulation, npc, minute) if decision == "report_later"
               else (minute // L.MINUTES_PER_DAY + 1) * L.MINUTES_PER_DAY if decision == "hush" else minute)
        out.append({"npc_id": npc, "decision": decision, "due": due})
    return out


@dataclass(frozen=True)
class Seen:
    present: Present = field(default_factory=Present)
    noticed: tuple[str, ...] = ()
    decisions: tuple[dict[str, Any], ...] = ()
    companions: tuple[str, ...] = ()


def seen(simulation: Mapping[str, Any], who: Present, *, band: str, kind: str, turn_key: str, law_id: str,
         took: bool) -> Seen:
    noticed = notices(simulation, who, band=band, kind=kind, turn_key=turn_key, law_id=law_id)
    made = decisions(simulation, noticed, victim_id=who.victim, law_id=law_id, took=took)
    return Seen(present=who, noticed=tuple(noticed), decisions=tuple(made),
                companions=tuple(companions_at(simulation)))


def named(world: Mapping[str, Any], npc_ids: Sequence[str]) -> str:
    """People by name, joined in a sentence."""
    names = [_s(_d(_d(world.get("npcs")).get(npc)).get("name")) or npc for npc in npc_ids]
    if not names:
        return ""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


__all__ = ["DECISIONS", "DONE_BANDS", "NOTICE", "Present", "Seen", "asleep", "column", "decide",
           "cover", "decisions", "is_night", "named", "next_step_minute", "notices", "present", "seen"]
