"""What people do for a living (undertakings.md, section 3, "Work and free hours"; npc-lives.md, section 7).

One reading of someone's work, ``work_of``: **what** they do, **where**, **which hours**, **whom for** and **with
whom**. It isn't a second schedule: where someone is stays ``routines.whereabouts``' to say, and this reads the same
day (``routines.days_of``). It reads marks, not prose: a routine step's ``kind`` (``work``, ``home``, ``leisure``,
``duty``) and a routine's ``job.for``, where the work can't be told from the rest.

Hours and place come from the first that fits: their row in ``jobs`` (a stall's included); a broker's floor; steps
marked ``work`` or ``duty``; the steps at the place they trade from. A day with no marks at all has its longest waking
step of six hours or more *taken for* work, and a whole-day step work from eight to six: that is ``guessed``, and a
guess is only for planning around. It never makes anyone a workmate or an employer.

Only a change of work is stored, in ``jobs`` (``WorkChanged``): what, where, for whom, which hours, since when, the
undertaking it came from, which step a guess took out, and the last three places left and how. ``role_of`` is the one
answer to what somebody's work is: a new job's name, from a closed list, else the world's ``role``, which is never
written to. Pure: reads the campaign, writes nothing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, broker_record as broker_state
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.place_condition import any_hurt, out_of_use, row_of
from app.apps.rpg.rules import broker_world, routines
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.homes import moved_to
from app.apps.rpg.rules.routines import MINUTES_PER_DAY

KINDS = ("work", "home", "leisure", "duty")
WORKING = ("work", "duty")
GUESS_HOURS = 6  # the shortest waking step a day with no marks has taken for its work
WHOLE_DAY_WORK = (8, 18)  # a whole-day step with no marks: work from eight to six,
WHOLE_DAY_FREE = (18, 21)  # free from six to nine in the evening,
WHOLE_DAY_SLEEP = (22, 6)  # and asleep from ten to six
FREE_EVENING = (18, 21)  # a written day with no free hour is given the evening, as a whole-day step is
JOBS_CAP = 150
SHUT_DAYS = 60  # how long a workplace can't be used before its people are out of work
LEFT_KEPT = 3  # the last places left, and how they parted
NONE = "none"  # a row whose work is gone: the work hours are spent at home until they find something

# A new job's name comes from this closed list, never from an employer's words (a "temple cleaner" matches a lender).
JOB_NAMES = {
    "stall": "stallkeeper",
    "hand": "hired hand",
    NONE: "",
}


@dataclass(frozen=True)
class Work:
    """Someone's work as one reading: ``hours`` are (from, to) pieces of the day, the last perhaps past midnight;
    ``for_`` a person or group id, a law for the watch, or ``""`` for nobody; ``with_`` their workmates."""

    npc_id: str
    what: str
    place: str
    hours: tuple[tuple[int, int], ...]
    for_: str = ""
    with_: tuple[str, ...] = ()
    guessed: bool = False
    source: str = ""  # "job", "floor", "marked", "trade" or "guess"

    def covers(self, hour: float) -> bool:
        return any(_covers(span, hour) for span in self.hours)


def _covers(span: Sequence[float], hour: float) -> bool:
    start, end = float(span[0]), float(span[1])
    return start <= hour < end if start < end else hour >= start or hour < end


def jobs_of(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The work taken since the world was written, by person: ``{"what", "where", "for", "hours", "since",
    "undertaking", "replaces", "left"}``."""
    return {_s(npc): _d(row) for npc, row in _d(_sections.jobs_of(simulation)).items() if _d(row)}


def job_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """One person's row of ``jobs_of``; {} when they have taken no work since."""
    return _d(_d(_sections.jobs_of(simulation)).get(npc_id))


def _routine(world: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return next((_d(row) for row in _l(world.get("routines")) if _s(_d(row).get("npc_id")) == npc_id), {})


def written_for(world: Mapping[str, Any], npc_id: str) -> str:
    """Whom the world says someone works for (``job.for``), when it says so."""
    return _s(_d(_routine(world, npc_id).get("job")).get("for"))


def marked(schedule: Sequence[Any]) -> bool:
    """Whether a day carries the world's marks: any step with a ``kind``."""
    return any(_s(_d(step).get("kind")) in KINDS for step in schedule)


def trades_from(world: Mapping[str, Any], npc_id: str) -> str:
    """The place someone sells or serves from, as a provider of the world (``""`` when none)."""
    row = _d(_d(world.get("providers")).get(npc_id))
    return _s(row.get("location_id")) if row and row.get("always_present") is not True else ""


def traders_at(world: Mapping[str, Any], place_id: str, jobs: Mapping[str, Mapping[str, Any]] | None = None) -> list[str]:
    """Who trades from a place: its providers, and anyone whose new job is a stall there, in id order."""
    found = {_s(_d(row).get("provider_id")) or str(npc) for npc, row in _d(world.get("providers")).items()
             if _s(_d(row).get("location_id")) == place_id and _d(row).get("always_present") is not True}
    found |= {npc for npc, row in _d(jobs).items() if _s(row.get("what")) == "stall" and _s(row.get("where")) == place_id}
    return sorted(npc for npc in found if npc)


def _moved_off(simulation: Mapping[str, Any], npc_id: str, place_id: str) -> bool:
    """Whether someone moved away from the town ``place_id`` is in (lives-that-change.md, section 3)."""
    home = moved_to(simulation, npc_id)
    return bool(home) and settlement_of(_world(simulation), place_id) != home


HANDED = "handed:"  # the mark on the heir's work row: the relocation that handed the counter on


def handed(simulation: Mapping[str, Any], keeper: str) -> str:
    """Who keeps the counter of a keeper who moved away (relocate's handover, Q-727): the one whose work is a hand
    there for them; ``""`` when the keeper stayed or nobody does."""
    place = trades_from(_world(simulation), keeper)
    if not place or not _moved_off(simulation, keeper, place):
        return ""
    # The row the handover wrote (``HANDED``), not a hand hired at the counter (employment's), however they moved on;
    # the latest handover, to one who still lives in the counter's town
    marked = [(int(row.get("since") or 0), npc) for npc, row in jobs_of(simulation).items()
              if _s(row.get("what")) == "hand" and _s(row.get("where")) == place and _s(row.get("for")) == keeper
              and _s(row.get("undertaking")).startswith(HANDED) and not _moved_off(simulation, npc, place)]
    return max(marked)[1] if marked else ""


def job_hours(work: Work | None, fallback: tuple[int, int]) -> tuple[int, int]:
    """The first span of someone's work that the jobs book keeps for another (within the day, not all of it), else
    ``fallback``."""
    return next(((start, end) for start, end in (work.hours if work else ()) if 0 <= start < end <= 24
                 and end - start < 24), fallback)


def handed_from(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The keeper who moved away and left ``npc_id`` their counter, else ``""``."""
    row = _d(jobs_of(simulation).get(npc_id))
    keeper = _s(row.get("for"))
    return keeper if _s(row.get("what")) == "hand" and keeper and handed(simulation, keeper) == npc_id else ""


def keepers_at(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    """Who keeps a place's counter now: the world's providers there who still live in its town, and in place of a
    keeper who moved away, whoever they handed it to."""
    found: list[str] = []
    for npc in traders_at(_world(simulation), place_id):
        keeper = handed(simulation, npc) if _moved_off(simulation, npc, place_id) else npc
        if keeper and keeper not in found:
            found.append(keeper)
    return found


def guessed_step(schedule: Sequence[Any]) -> tuple[int, int] | None:
    """The step a day with no marks has taken for its work: its longest waking step of six hours or more, the first
    of equals; a whole day's step is work from eight to six."""
    best: tuple[int, int] | None = None
    length = 0
    for step in map(_d, schedule):
        if _s(step.get("state")) == "asleep":
            continue
        start, end = int(step.get("from_hour") or 0), int(step.get("to_hour") or 24)
        hours = (end - start) if end > start else 24 - start + end
        if hours >= 24:
            return WHOLE_DAY_WORK
        if hours >= GUESS_HOURS and hours > length:
            best, length = (start, end), hours
    return best


def _working_steps(schedule: Sequence[Any], kinds: Sequence[str] = WORKING) -> list[dict[str, Any]]:
    return [_d(step) for step in schedule if _s(_d(step).get("kind")) in kinds and _s(_d(step).get("state")) != "asleep"]


def _place_of(steps: Sequence[Mapping[str, Any]]) -> str:
    """Where most of the hours are, the first of equals."""
    hours: dict[str, int] = {}
    for step in steps:
        start, end = int(step.get("from_hour") or 0), int(step.get("to_hour") or 24)
        place = _s(step.get("location_id"))
        hours[place] = hours.get(place, 0) + ((end - start) if end > start else 24 - start + end)
    return max(hours, key=lambda place: (hours[place], -list(hours).index(place))) if hours else ""


def _hours(steps: Sequence[Mapping[str, Any]]) -> tuple[tuple[int, int], ...]:
    return tuple((int(step.get("from_hour") or 0), int(step.get("to_hour") or 24)) for step in steps)


def _raw(simulation: Mapping[str, Any], npc_id: str) -> Work | None:
    """Someone's work before whom it is for and with whom are asked; none left behind in a town they moved from
    (lives-that-change.md, Q-726: as ``routines.days_of``)."""
    work = _raw_written(simulation, npc_id)
    home = moved_to(simulation, npc_id)
    if work is not None and home and settlement_of(_world(simulation), work.place) != home:
        return None
    if work is not None and _long_shut(simulation, work.place):
        return None
    return work


def _long_shut(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a workplace can't be used and hasn't been for so long that its people are out of work
    (building-and-places.md, 3.2)."""
    from app.apps.rpg.rules.routines import clock

    if not any_hurt(simulation) or not out_of_use(simulation, place_id):
        return False
    since = row_of(simulation, place_id).get("since")
    return isinstance(since, int) and clock(simulation) // MINUTES_PER_DAY - since >= SHUT_DAYS


def _raw_written(simulation: Mapping[str, Any], npc_id: str) -> Work | None:
    world = _world(simulation)
    if npc_id not in _d(world.get("npcs")):
        return None
    row = job_of(simulation, npc_id)
    if row:
        if _s(row.get("what")) == NONE:
            return None
        span = _l(row.get("hours"))
        hours = ((int(span[0]), int(span[1])),) if len(span) == 2 else ()
        return Work(npc_id, role_of(simulation, npc_id), _s(row.get("where")), hours, source="job")

    broker_id, worker = broker_state.worker_of(simulation, npc_id)
    if broker_id and isinstance(worker.get("floor_from"), int):
        place = next((_s(location) for location in _l(broker_world.broker(simulation, broker_id).get("location_ids"))
                      if _s(location)), "")
        if place:
            start = int(worker["floor_from"])
            return Work(npc_id, role_of(simulation, npc_id), place,
                        ((start, int(worker.get("floor_until") or start + 3)),), source="floor")
    schedule = routines.written_day(world, npc_id)
    if marked(schedule):
        steps = _working_steps(schedule)
        if not steps:
            return None
        return Work(npc_id, role_of(simulation, npc_id), _place_of(steps), _hours(steps), source="marked")
    trade = trades_from(world, npc_id)
    steps = [step for step in map(_d, schedule) if _s(step.get("location_id")) == trade
             and _s(step.get("state")) != "asleep"] if trade else []
    if steps:
        return Work(npc_id, role_of(simulation, npc_id), trade, _hours(steps), source="trade")
    guess = guessed_step(schedule)
    if guess is None:
        return None
    step = next((step for step in map(_d, schedule) if (int(step.get("from_hour") or 0),
                                                       int(step.get("to_hour") or 24)) == guess), {})
    place = _s(step.get("location_id")) or _s(next((_d(row).get("location_id") for row in map(_d, schedule)), ""))
    return Work(npc_id, role_of(simulation, npc_id), place, (guess,), guessed=True, source="guess")


def _for(simulation: Mapping[str, Any], work: Work) -> str:
    """Whom the work is for: ``job.for``; a new job's employer; the watch's law; whoever trades from a place works for
    themselves, and anyone else there for the one who trades from it, if there is only one. Otherwise nobody. A guess
    is for nobody."""
    if work.guessed:
        return ""
    world = _world(simulation)
    jobs = jobs_of(simulation)
    row = jobs.get(work.npc_id)
    if row:
        return _s(row.get("for")) or work.npc_id
    written = written_for(world, work.npc_id)
    if written:
        return written

    law = L.law_of_guard(world, work.npc_id)
    if law:
        return law
    traders = traders_at(world, work.place, jobs)
    if work.npc_id in traders:
        return work.npc_id
    return traders[0] if len(traders) == 1 else ""


def workplace_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where someone is known to work; "" for no work, or only a guess at it. Cheaper than ``work_of``, which also
    asks whom it is for and with whom."""
    work = _raw(simulation, npc_id)
    return work.place if work is not None and not work.guessed else ""


def work_of(simulation: Mapping[str, Any], npc_id: str) -> Work | None:
    """Someone's work: what, where, which hours, whom for and with whom; ``None`` when they have none."""
    work = _raw(simulation, npc_id)
    if work is None:
        return None
    employer = _for(simulation, work)
    work = Work(work.npc_id, work.what, work.place, work.hours, employer, (), work.guessed, work.source)
    if work.guessed or not employer:
        return work
    return Work(work.npc_id, work.what, work.place, work.hours, employer, tuple(workmates(simulation, npc_id, work)),
                work.guessed, work.source)


def workmates(simulation: Mapping[str, Any], npc_id: str, work: Work | None = None) -> list[str]:
    """Others whose work is at the same place and for the same one, whatever their shifts. Two who both work for
    nobody aren't workmates, and a guess makes no one a workmate."""
    work = work or work_of(simulation, npc_id)
    if work is None or work.guessed or not work.for_ or not work.place:
        return []
    found = []
    for other in _perhaps_at(simulation, work.place):
        if other == npc_id:
            continue
        theirs = _raw(simulation, str(other))
        if theirs is None or theirs.guessed or theirs.place != work.place:
            continue
        if _for(simulation, theirs) == work.for_:
            found.append(str(other))
    return found


def _perhaps_at(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    """Everyone whose work could be at a place, in id order: whoever's written day, job, counter or broker's floor
    names it. ``_raw`` says whose is; nobody left out here has work there."""
    world = _world(simulation)
    people = _d(world.get("npcs"))
    found = {_s(_d(row).get("npc_id")) for row in _l(world.get("routines"))
             if any(_s(_d(step).get("location_id")) == place_id for step in _l(_d(row).get("schedule")))}
    found |= {npc for npc, row in jobs_of(simulation).items() if _s(row.get("where")) == place_id}
    for row in broker_world.brokers(simulation):
        found |= {_s(npc) for npc in broker_state.workers(simulation, _s(row.get("id")))}
    return sorted(npc for npc in found if npc in people)


def role_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What someone's work is (undertakings.md, section 3): a new job's name, else the world's ``role``. The rules that
    ask about someone's **work** (who keeps a forge, who deals in stolen goods, who lends) read this; those that ask
    who someone **is** (looks, how they fight, callings, age) keep ``role``."""
    row = job_of(simulation, npc_id)
    if row:
        return JOB_NAMES.get(_s(row.get("what")), "")
    person = _d(_d(_world(simulation).get("npcs")).get(npc_id))
    return _s(person.get("role"))


def free_hours(simulation: Mapping[str, Any], npc_id: str) -> list[int]:
    """The waking hours left once work and duty are taken out, as whole hours of the day. A day with none is given
    the evening (six to nine), as a whole-day step is; services and reservations are the planner's to take out."""
    schedule = routines.person_day(simulation, npc_id)
    work = work_of(simulation, npc_id)
    asleep = {hour for hour in range(24) for step in map(_d, schedule)
              if _s(step.get("state")) == "asleep" and _covers((step.get("from_hour") or 0, step.get("to_hour") or 24),
                                                               hour + 0.5)}
    if work is not None and work.guessed and WHOLE_DAY_WORK in work.hours:
        return list(range(*WHOLE_DAY_FREE))  # a whole-day step: free from six to nine, asleep from ten to six
    free = [hour for hour in range(24) if hour not in asleep and not (work and work.covers(hour + 0.5))]
    if not free:
        free = [hour for hour in range(*FREE_EVENING)]
    return free


def awake_at(simulation: Mapping[str, Any], npc_id: str, hour: float) -> bool:
    """Whether someone's day has them awake at an hour."""
    schedule = routines.person_day(simulation, npc_id)
    return not any(_s(_d(step).get("state")) == "asleep"
                   and _covers((_d(step).get("from_hour") or 0, _d(step).get("to_hour") or 24), hour)
                   for step in schedule)


NEEDED = {"mending": re.compile(r"\b(smith|tinker|mender|repair|cobbler|wright)", re.I),
          "officiating": re.compile(r"\b(priest|priestess|officiant|cleric|celebrant|chaplain)", re.I)}


def needed_work(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """What someone's work gives a settlement that it can't do without: mending, officiating, healing."""
    from app.apps.rpg.rules.health.healers import is_healer

    role = role_of(simulation, npc_id)
    found = {need for need, words in NEEDED.items() if words.search(role)}
    if is_healer(simulation, npc_id):
        found.add("healing")
    return found


__all__ = ["FREE_EVENING", "HANDED", "JOBS_CAP", "JOB_NAMES", "KINDS", "LEFT_KEPT", "NEEDED", "NONE", "WORKING",
           "Work", "awake_at", "free_hours", "guessed_step", "handed", "handed_from", "job_hours", "job_of",
           "jobs_of", "keepers_at", "marked", "needed_work", "role_of", "traders_at", "trades_from", "work_of", "workmates",
           "workplace_of", "written_for"]
