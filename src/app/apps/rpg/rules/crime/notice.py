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
from app.apps.rpg.foundation.state.world_view import WorldView
from app.apps.rpg.rules import routines, weather
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue.esteem import trust_met

# The notice table (section 7): the chance, in percent, of each kind of person noticing, by the action check's band.
NOTICE = {"strong": {"victim": 0, "watch": 10, "other": 0},
          "success": {"victim": 10, "watch": 30, "other": 10},
          "cost": {"victim": 50, "watch": 75, "other": 40},
          "failure": {"victim": 100, "watch": 100, "other": 100}}
DONE_BANDS = frozenset({"strong", "success", "cost"})
DAY_STARTS, NIGHT_STARTS = 6 * 60, 21 * 60
NAMED_MOST = 4  # of a crowd, how many are named before "and 12 others"
TRUSTING = 50
ESTRANGED = -20  # their own family at this trust or under owes them no silence
DECISIONS = ("arrest", "ask_back", "let_go", "attack", "call", "report_later", "quiet", "hush", "warn")
REPORTS = frozenset({"report_later"})


def is_night(minute: int) -> bool:
    """The fixed night of crime's first build (21:00 to 06:00); the rules read ``cover`` now."""
    of_day = minute % L.MINUTES_PER_DAY
    return of_day < DAY_STARTS or of_day >= NIGHT_STARTS


COVER_POINTS = 10  # "-2" on the d20 scale, as a percent chance (weather-and-seasons.md, 2.5)


def cover(simulation: Mapping[str, Any], place: str = "", minute: int | None = None) -> int:
    """The cover at a place and minute (the hero's, now, by default), 0 none to 3 full (weather-and-seasons.md, 2.5):
    the season's darkness, and the weather's visibility outdoors by Settings → Weather. Night alone is deep cover,
    crime's night as it was."""
    return weather.level(simulation, weather.here(simulation, place, L.now(simulation) if minute is None else minute))


def watched(chance: int, step: int) -> int:
    """A watcher's notice chance under cover ``step`` (2.5): some -2, deep halved, full halved and -2."""
    if step >= 2:
        chance //= 2
    if step in (1, 3):
        chance -= COVER_POINTS
    return max(0, chance)


def _step_at(world: Mapping[str, Any], npc_id: str, minute: int) -> dict[str, Any]:
    schedule = routines.written_day(world, npc_id)
    index = routines.step_index_at(schedule, minute)
    return _d(schedule[index]) if index is not None and index < len(schedule) else {}


def asleep(world: Mapping[str, Any], npc_id: str, minute: int) -> bool:
    """Whether a person's day has them asleep now: their routine step's ``state`` (section 6), a closed marker."""
    return _s(_step_at(world, npc_id, minute).get("state")) == "asleep"


def next_step_minute(simulation: Mapping[str, Any], npc_id: str, minute: int) -> int:
    """The minute a person's day next turns to another part (their next routine step, as their day now is:
    ``routines.days_of``), at most a day on; eight hours on for someone with no routine."""
    schedule = routines.person_day(simulation, npc_id)
    if not schedule:
        return minute + 8 * 60
    start = routines.step_index_at(schedule, minute)
    for later in range(minute + 30, minute + L.MINUTES_PER_DAY + 1, 30):
        if routines.step_index_at(schedule, later) != start:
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


def arrived(simulation: Mapping[str, Any], place_id: str, *, before: int, after: int) -> list[str]:
    """Who came to a place between two minutes, or woke there: awake there at ``after`` and not at ``before``. Read
    from the clock; the party is never among them."""
    world, party = L.world_of(simulation), set(routines.companions(simulation))
    then, now = routines.whereabouts(simulation, before), routines.whereabouts(simulation, after, since=before)
    return [npc for npc, at in now.items()
            if at.location_id == place_id and npc not in party and not asleep(world, npc, after)
            and (npc not in then or then[npc].location_id != place_id or asleep(world, npc, before))]


def companions_at(simulation: Mapping[str, Any]) -> list[str]:
    """The active members with the hero, who witness and judge an act but never report it (party.md decides who)."""
    return routines.with_hero(simulation)


def column(world: Mapping[str, Any], npc_id: str, *, victim_id: str, law_id: str) -> str:
    if npc_id == victim_id:
        return "victim"
    return "watch" if law_id and L.law_of_guard(world, npc_id) == law_id else "other"


@dataclass(frozen=True)
class Scene:
    """The context of an act (undertakings.md, section 7), built once: the shared rules read nothing else about the
    scene. For the hero (``hero_scene``) it is their place, the clock, the weather there and their companions'
    absence, and ``regard`` None reads each one's trust in the hero; for another person (``rules/crime/others``) the
    place and minute of the act, who ``routines.whereabouts`` puts there, and a regard for the doer passed in."""

    doer: str = "hero"
    place: str = ""
    minute: int = 0
    law_id: str = ""
    cover: int = 0
    present: Present = field(default_factory=Present)
    regard: Mapping[str, int] | None = None

    @property
    def victim(self) -> str:
        return self.present.victim


def hero_scene(simulation: Mapping[str, Any], who: Present, *, law_id: str) -> Scene:
    """The context of the hero's act, as the rules read it before there was a context: where they stand, now."""
    return Scene(doer="hero", place=routines.hero_location(simulation), minute=L.now(simulation), law_id=law_id,
                 cover=cover(simulation), present=who, regard=None)


def notices_in(simulation: Mapping[str, Any], scene: Scene, *, band: str, kind: str, turn_key: str,
               others: str = "") -> list[str]:
    """Who noticed, in order: each person present for the roll rolls ``crime:notice:<turn>:<kind>:<npc>`` against the
    notice table at the action check's band, scaled by the Law setting and the row's strictness and lessened by cover
    (``watched``: night halves it) except for the victim; on a failure everyone notices, the sleepers too. ``others``:
    the band anybody but the victim notices it at, where that isn't the act's own (a theft from hiding)."""
    from app.apps.rpg.rules.fight_core import deterministic_roll

    world = L.world_of(simulation)
    who, law_id, step = scene.present, scene.law_id, scene.cover
    scale = L.scale(simulation, law_id)
    seen: list[str] = []
    for npc in who.awake:
        col = column(world, npc, victim_id=who.victim, law_id=law_id)
        held = band if col == "victim" else others or band
        chance = NOTICE.get(held, NOTICE["failure"])[col]
        if held != "failure":
            chance = min(100, int(round(chance * scale)))
            if col != "victim":
                chance = watched(chance, step)
            if col == "victim" and who.victim_asleep:  # a sleeping victim notices only as anyone else would
                chance = min(chance, NOTICE.get(held, NOTICE["failure"])["other"])
        if chance >= 100 or deterministic_roll(f"crime:notice:{turn_key}:{kind}:{npc}", 1, 100) <= chance:
            seen.append(npc)
    if (others or band) == "failure":
        seen += [npc for npc in who.sleepers if npc not in seen]
    return seen


def notices(simulation: Mapping[str, Any], who: Present, *, band: str, kind: str, turn_key: str, law_id: str
            ) -> list[str]:
    """Who noticed the hero's act (``notices_in`` on the hero's context)."""
    return notices_in(simulation, hero_scene(simulation, who, law_id=law_id), band=band, kind=kind, turn_key=turn_key)


def _trait(simulation: Mapping[str, Any], npc_id: str, name: str) -> int:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, npc_id).trait(name)


def _regard(simulation: Mapping[str, Any], scene: Scene, npc_id: str) -> int:
    if scene.regard is None:
        return trust_met(simulation, npc_id)
    return int(scene.regard.get(npc_id, 0))


def decide_in(simulation: Mapping[str, Any], scene: Scene, npc_id: str, *, took: bool) -> str:
    """One noticer's decision (section 7), from temperament and regard for the doer before the act; the first row
    that fits."""
    from app.apps.rpg.foundation.state.kin import kin_of
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.economy.crime import FENCES

    world = L.world_of(simulation)
    law_id, victim_id = scene.law_id, scene.victim
    if law_id and L.law_of_guard(world, npc_id) == law_id:
        return "arrest"
    trust = _regard(simulation, scene, npc_id)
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
    greedy = _trait(simulation, npc_id, "greed") >= 4
    if not greedy and _trait(simulation, npc_id, "candour") < 3 and caution < 4:
        return "quiet"
    if trust > ESTRANGED and _d(kin_of(simulation, scene.doer, within=1).get(npc_id)).get("close"):
        return "quiet"  # their own mother, brother or wife says nothing, and asks no coin for it
    return "hush" if greedy else "report_later"


def decide(simulation: Mapping[str, Any], npc_id: str, *, victim_id: str, law_id: str, took: bool) -> str:
    """One noticer's decision about the hero's act (``decide_in`` on the hero's context)."""
    scene = Scene(minute=L.now(simulation), law_id=law_id, present=Present(victim=victim_id))  # cover unread
    return decide_in(simulation, scene, npc_id, took=took)


def decisions_in(simulation: Mapping[str, Any], scene: Scene, noticed: Sequence[str], *, took: bool
                 ) -> list[dict[str, Any]]:
    """Each noticer's decision, with the minute it falls due, counted from the act's minute (a report at their next
    routine step; a hush at the end of the day)."""
    minute = scene.minute
    out = []
    for npc in noticed:
        decision = decide_in(simulation, scene, npc, took=took)
        due = (next_step_minute(simulation, npc, minute) if decision == "report_later"
               else (minute // L.MINUTES_PER_DAY + 1) * L.MINUTES_PER_DAY if decision == "hush" else minute)
        out.append({"npc_id": npc, "decision": decision, "due": due})
    return out


def decisions(simulation: Mapping[str, Any], noticed: Sequence[str], *, victim_id: str, law_id: str, took: bool
              ) -> list[dict[str, Any]]:
    """Each noticer's decision about the hero's act (``decisions_in`` on the hero's context)."""
    scene = Scene(minute=L.now(simulation), law_id=law_id, present=Present(victim=victim_id))  # cover unread
    return decisions_in(simulation, scene, noticed, took=took)


@dataclass(frozen=True)
class Seen:
    present: Present = field(default_factory=Present)
    noticed: tuple[str, ...] = ()
    decisions: tuple[dict[str, Any], ...] = ()
    companions: tuple[str, ...] = ()


def seen_in(simulation: Mapping[str, Any], scene: Scene, *, band: str, kind: str, turn_key: str, took: bool,
            others: str = "") -> tuple[tuple[str, ...], tuple[dict[str, Any], ...]]:
    """Who noticed an act and what each decided, for any doer: the shared rules on one context."""
    noticed = notices_in(simulation, scene, band=band, kind=kind, turn_key=turn_key, others=others)
    return tuple(noticed), tuple(decisions_in(simulation, scene, noticed, took=took))


def seen(simulation: Mapping[str, Any], who: Present, *, band: str, kind: str, turn_key: str, law_id: str,
         took: bool, others: str = "") -> Seen:
    noticed, made = seen_in(simulation, hero_scene(simulation, who, law_id=law_id), band=band, kind=kind,
                            turn_key=turn_key, took=took, others=others)
    return Seen(present=who, noticed=noticed, decisions=made, companions=tuple(companions_at(simulation)))


def named(world: Mapping[str, Any], npc_ids: Sequence[str]) -> str:
    """People by name, joined in a sentence; of a crowd the first few, and how many more there were."""
    names = [WorldView(world).person(npc).called() for npc in npc_ids]
    if not names:
        return ""
    if len(names) > NAMED_MOST + 1:
        names = [*names[:NAMED_MOST], f"{len(names) - NAMED_MOST} others"]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


__all__ = ["DECISIONS", "DONE_BANDS", "NOTICE", "Present", "Scene", "Seen", "arrived", "asleep", "column", "cover", "decide",
           "decide_in", "decisions", "decisions_in", "hero_scene", "is_night", "named", "next_step_minute", "notices",
           "notices_in", "present", "seen", "seen_in"]
