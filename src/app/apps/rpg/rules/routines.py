"""Where the world's people are through the day (RQ-2.7, roadmap §4.5).

A world authors each named person's day (``canon.routines``: from which hour to which, where, doing what), and the
launch compiles it into the world model. The day moves people on the campaign's one clock. Away from the hero, a
person is where their day puts them at the hour. Someone in the scene with the hero stays until their day turns to
its next part (the clock crosses into another step of it, or a whole day goes by), and the hero sees them go; so
an opening, a conversation or a story keeps the people in it. A person with no routine stays where they are (the
``npcs`` section's index, or where the world put them), and the hero's companions are wherever the hero is. Who is
present at a place is who is there. Pure: the world tick records the whereabouts as changes.

People act on their goals (evolution roadmap EV-4). A goal the routines author may hold **beats**, steps toward it
taken in order: each, once its condition holds (facts, a place the hero has been, the campaign's day), is reached
with its chance on each day the clock crosses, at most ``BEATS_PER_DAY`` a day, by a roll seeded by the campaign, the
day and the beat (``daily_beats``); the game master may bring one forward (``fold_beat``). A beat reached is
``BeatAdvanced``: the facts it sets (not yet known to the hero), the place it takes its person to (they keep to it
from then on, or are gone), and the word that goes about (``rules/word``, news-and-reputation.md), heard at once when the hero is there.
A beat never takes a protected person away (a companion, the giver of an open quest, anyone its steps need): it waits.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Mapping, Sequence

from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.reads import clock, hero_location
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, law_book as _law
from app.apps.rpg.foundation.state.changes import (
    BeatAdvanced, FactClaimed, FactLearned, FactSet, PersonWhereabouts, StateChange, WhereaboutsChanged,
    WordHeard,
)
from app.apps.rpg.foundation.state.places_book import BUILT_PREFIX
from app.apps.rpg.rules import later
from app.apps.rpg.rules.belief import days as _days
from app.apps.rpg.rules.consequences import moved_people, world_facts
from app.apps.rpg.rules.direction import allows, counted
from app.apps.rpg.rules.health import sick as _sick
from app.apps.rpg.rules.health.sick import ILL_IN_BED, bed_of
from app.apps.rpg.rules.homes import living, moved_to
from app.apps.rpg.rules.wording import seen_doing
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.place_condition import any_hurt, out_of_use
from app.apps.rpg.foundation.state.party_book import active_members, all_members, waiting_members

MINUTES_PER_DAY = 24 * 60
HOME = "home"  # a made person's step at home (rules/population.py)
BEATS_PER_DAY = 3
OBSERVANCE = "observance"  # the activity of a believer at their creed's place on its day (belief-and-culture.md, 8)
GAME_MASTER_GOAL = "game-master"  # where a person the game master moves is kept, as a beat's move is
GAME_MASTER_MOVE_MINUTES = 7 * MINUTES_PER_DAY  # how long such a move holds them (life-stories.md, Q-994)


SLEEP_WORDS = re.compile(r"\b(sleeps?|sleeping|asleep|in bed|abed|slumber(s|ing)?)\b", re.I)


def sleep_state(activity: str) -> str:
    """A routine step's state (crime-and-law.md, 6), as the world's derivation reads an authored activity: ``asleep``
    for sleep ("sleeps", "asleep", "in bed"), else ``awake``. Read once, at launch and at the upgrade; after that
    only the field is read."""
    return "asleep" if SLEEP_WORDS.search(activity or "") else "awake"


@dataclass(frozen=True)
class Whereabouts:
    location_id: str
    activity: str = ""
    lent: bool = False  # something holds them there: when it ends, it is no place to stay in


def _covers(step: Mapping[str, Any], hour: float) -> bool:
    start, end = float(step.get("from_hour") or 0), float(step.get("to_hour") or 24)
    return start <= hour < end if start < end else hour >= start or hour < end  # a step past midnight wraps


def step_index_at(schedule: list[Any], minute: int) -> int | None:
    """The part of the day a schedule is in at ``minute``."""
    hour = (int(minute) % MINUTES_PER_DAY) / 60
    return next((index for index, step in enumerate(schedule) if _covers(_d(step), hour)), None)


def step_at(schedule: list[Any], minute: int) -> dict[str, Any]:
    """The step a day is in at ``minute`` of any day; {} for none."""
    now = step_index_at(schedule, minute)
    return _d(schedule[now]) if now is not None else {}


def next_out(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int] | None:
    """Someone at home now, by their day: the next place it takes them to and the hour; None when they are elsewhere
    than their day says (held, hiding, called away), out, or never out."""
    minute = clock(simulation)
    schedule, where = person_day(simulation, npc_id), whereabouts(simulation, minute).get(npc_id)
    now = step_at(schedule, minute)
    if where is None or where.location_id or _s(now.get("location_id")) != HOME or where.activity != _s(now.get("activity")):
        return None
    out = sorted((int(_d(step).get("from_hour") or 0) * 60 - minute) % MINUTES_PER_DAY for step in schedule
                 if _s(_d(step).get("location_id")) not in ("", HOME))
    if not out:
        return None
    at = minute + out[0]
    return _s(step_at(schedule, at).get("location_id")), at // 60 % 24


def _over_places(world_model: Mapping[str, Any], routine: Mapping[str, Any]) -> list[Any]:
    """A written day's steps at the world's places and at home."""
    places = _d(world_model.get("locations"))
    # A made person's step at home keeps them in their town, in no place (population.md, 3: home is abstract).
    return [step for step in _l(routine.get("schedule"))
            if _s(_d(step).get("location_id")) in places or _s(_d(step).get("location_id")) == HOME]


def written_days(world_model: Mapping[str, Any]) -> dict[str, list[Any]]:
    """Each person's day as the world wrote it, over its places and home (no work taken since, no broker's floor)."""
    return {_s(_d(routine).get("npc_id")): _over_places(world_model, _d(routine))
            for routine in _l(world_model.get("routines")) if _s(_d(routine).get("npc_id"))}


def written_day(world_model: Mapping[str, Any], npc_id: str) -> list[Any]:
    """One person's day of ``written_days``, without making everybody else's; [] for none."""
    # the last row for somebody is theirs, as in ``written_days``
    row = next((routine for routine in reversed(_l(world_model.get("routines")))
                if npc_id and _s(_d(routine).get("npc_id")) == npc_id), None)
    return _over_places(world_model, _d(row)) if row is not None else []


JOB_ACTIVITY = {"stall": "keeping a stall", "hand": "at work"}  # what the presence line says of a new job's hours


def _hourly(schedule: Sequence[Any]) -> list[dict[str, Any] | None]:
    slots: list[dict[str, Any] | None] = [None] * 24
    for step in map(_d, schedule):
        start, end = int(float(step.get("from_hour") or 0)), int(float(step.get("to_hour") or 24))
        for hour in (range(start, end) if start < end else [*range(start, 24), *range(0, end)]):
            slots[hour % 24] = step
    return slots


def steps_from_hours(slots: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Hour slots as steps again: adjoining hours alike are one step, and one past midnight wraps."""
    rows: list[dict[str, Any]] = []
    for hour, slot in enumerate(slots):
        body = {key: value for key, value in slot.items() if key not in ("from_hour", "to_hour")}
        if rows and rows[-1]["to_hour"] == hour and {key: value for key, value in rows[-1].items()
                                                     if key not in ("from_hour", "to_hour")} == body:
            rows[-1]["to_hour"] = hour + 1
        else:
            rows.append({"from_hour": hour, "to_hour": hour + 1, **body})
    if len(rows) > 1 and rows[-1]["to_hour"] == 24 and {k: v for k, v in rows[0].items() if k not in ("from_hour", "to_hour")} \
            == {k: v for k, v in rows[-1].items() if k not in ("from_hour", "to_hour")}:
        rows[0]["from_hour"] = rows.pop()["from_hour"]
    return rows


def with_job(schedule: Sequence[Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A day as a row of ``jobs`` changes it (undertakings.md, section 3): every written step marked ``work`` is taken
    out (with no marks, the step the row says a guess took for work; a one-step day whole), the new hours are put in
    at the new place, winning over everything but sleep, and hours left empty are at home, which is no place."""
    from app.apps.rpg.rules.occupation import NONE, marked

    slots = _hourly(schedule)
    replaces = _l(row.get("replaces"))
    taken = ((int(replaces[0]), int(replaces[1])) if len(replaces) == 2 else None)
    is_marked = marked(schedule)
    home = {"location_id": HOME, "activity": "at home", "state": "awake", "kind": "home"}
    for hour, slot in enumerate(slots):
        if slot is None:
            slots[hour] = dict(home)
        elif _s(slot.get("state")) == "asleep":
            continue
        elif is_marked and _s(slot.get("kind")) == "work":
            slots[hour] = dict(home)
        elif not is_marked and (len(_l(schedule)) == 1 or (taken is not None and (
                int(float(slot.get("from_hour") or 0)), int(float(slot.get("to_hour") or 24))) == taken)):
            slots[hour] = dict(home)
    span = _l(row.get("hours"))
    if _s(row.get("what")) != NONE and len(span) == 2 and _s(row.get("where")):
        start, end = int(span[0]), int(span[1])
        step = {"location_id": _s(row.get("where")), "activity": JOB_ACTIVITY.get(_s(row.get("what")), "at work"),
                "state": "awake", "kind": "work"}
        for hour in (range(start, end) if start < end else [*range(start, 24), *range(0, end)]):
            if _s(_d(slots[hour % 24]).get("state")) != "asleep":
                slots[hour % 24] = dict(step)
    return steps_from_hours([_d(slot) for slot in slots])


def _job_town(world: Mapping[str, Any], place: str) -> str:
    return settlement_of(world, place)


def days_of(simulation: Mapping[str, Any]) -> dict[str, list[Any]]:
    """Everyone's day as changed (undertakings.md, section 3): their usual one, with the last hours at the counter gone
    for a keeper who has long been short of coin (``economy/early``). ``whereabouts`` reads it, and so does every rule
    that would otherwise read the written schedule, so a witness keeps the new hours and a companion who leaves goes home
    to the new work."""
    from app.apps.rpg.rules.economy import early

    schedules = usual_days(simulation)
    for npc_id, row in early.closing(simulation, schedules).items():
        if npc_id in schedules:
            schedules[npc_id] = early.shortened(schedules[npc_id], row["place"])
    return schedules


def person_day(simulation: Mapping[str, Any], npc_id: str) -> list[Any]:
    """One person's day of ``days_of``, without making everybody else's; [] for none."""
    from app.apps.rpg.rules.economy import early

    schedule = _usual_day(simulation, npc_id) if npc_id else []
    row = early.closing(simulation, {npc_id: schedule}, npc_id).get(npc_id) if schedule else None
    return early.shortened(schedule, row["place"]) if row else schedule


AT_HOME = {"location_id": HOME, "activity": "at home", "state": "awake", "kind": "home", "from_hour": 0, "to_hour": 24}


def usual_days(simulation: Mapping[str, Any]) -> dict[str, list[Any]]:
    """The world's days, then the work taken since (``jobs``), then a broker's floor (guilds-and-fixers.md, 11)."""
    from app.apps.rpg.rules.brokers.floor import floor_schedules
    from app.apps.rpg.rules.occupation import jobs_of

    world = _d(_sections.world_model_of(simulation))
    schedules = written_days(world)
    people = _d(world.get("npcs"))
    moved = living(simulation)  # who moved lives at home in their new town (lives-that-change.md, section 3)
    for npc_id in moved:
        if npc_id in people:
            schedules[npc_id] = [dict(AT_HOME)]
    for npc_id, row in jobs_of(simulation).items():
        if npc_id in moved and _job_town(world, _s(row.get("where"))) != _s(moved[npc_id].get("settlement")):
            continue  # the work they left behind
        if npc_id in people:
            schedules[npc_id] = with_job(schedules.get(npc_id) or [], row)
    schedules.update(floor_schedules(simulation, schedules))  # a broker's workers on its floor (guilds-and-fixers.md, 11)
    return schedules


def _usual_day(simulation: Mapping[str, Any], npc_id: str) -> list[Any]:
    """One person's day of ``usual_days``, by the same steps in the same order."""
    from app.apps.rpg.rules.brokers.floor import floor_schedules
    from app.apps.rpg.rules.occupation import job_of

    world = _d(_sections.world_model_of(simulation))
    schedule = written_day(world, npc_id)
    if npc_id not in _d(world.get("npcs")):
        return schedule
    home, job = moved_to(simulation, npc_id), job_of(simulation, npc_id)
    if home:
        schedule = [dict(AT_HOME)]
    if job and not (home and _job_town(world, _s(job.get("where"))) != home):
        schedule = with_job(schedule, job)
    return floor_schedules(simulation, {npc_id: schedule}, npc_id).get(npc_id, schedule)


def companions(simulation: Mapping[str, Any]) -> list[str]:
    """Every member of the party, those told to wait included (party.md, 3): talk, protection and the party's own
    rules read these. Who is with the hero now is ``with_hero``."""
    return [npc for npc in (_s(row.get("npc_id")) for row in all_members(simulation)) if npc]


def with_hero(simulation: Mapping[str, Any]) -> list[str]:
    """The members travelling with the hero (``rules/party/members.active_members``): one told to wait stays where
    they were left (party.md, 3)."""
    return [npc for npc in (_s(row.get("npc_id")) for row in active_members(simulation)) if npc]


def waiting(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The members told to wait, and where each waits."""
    return {_s(row.get("npc_id")): _s(row.get("waiting_at")) for row in waiting_members(simulation)
            if _s(row.get("npc_id"))}


def visited(simulation: Mapping[str, Any]) -> list[str]:
    """The places the hero has been."""
    return [_s(place) for place in _l(simulation.get("visited_locations")) if _s(place)]


def is_wild(simulation: Mapping[str, Any], location_id: str = "") -> bool:
    """Whether no one lives at the place (the hero's, by default): where the world's creatures are met (encounters.md).
    A stranger met on the road, or one kept who roams there (Q-86), lives nowhere. A building put up in play stands
    in its settlement, whoever lives in it."""
    here = location_id or hero_location(simulation)
    if here.startswith(BUILT_PREFIX):
        return False
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return bool(here) and not any(_s(_d(person).get("location_id")) == here and not _d(person).get("stranger")
                                  and _d(person).get("roams") is not True for person in people.values())


START_MINUTE = 9 * 60  # a campaign's clock before its first world tick sets the environment (9:00 on day one)


def _lent() -> frozenset[str]:
    from app.apps.rpg.rules.crime.others import HELD, HIDING
    from app.apps.rpg.rules.aspirations.lessons import LEARNING, TEACHING
    from app.apps.rpg.rules.contests import ACTIVITY as AT_THE_CONTEST
    from app.apps.rpg.rules.places.condition import DISPLACED
    from app.apps.rpg.rules.social.meetings import SEEN
    from app.apps.rpg.rules.undertakings.steps import INNOCENT, ON_THE_ROAD

    return frozenset({OBSERVANCE, HELD, HIDING, ON_THE_ROAD, TEACHING, LEARNING, ILL_IN_BED, DISPLACED, AT_THE_CONTEST,
                      *INNOCENT, *SEEN.values()})


def _met_over(activity: str) -> bool:
    """Whether what somebody was last seen at is a meeting's own, to be asked once no meeting holds them: people with
    no day of their own kept on "having a drink" from one evening to the next (the Hollowmere playtest)."""
    from app.apps.rpg.rules.social.meetings import SEEN

    return activity in SEEN.values()


AT_THEIR_DOOR = "at their own door"


def _never_out(schedule: Sequence[Any]) -> bool:
    """Whether a day has somebody at home the whole of it (the Hollowmere playtest: an old woman a companion's story
    had the hero press for an answer, whom no hour of any day put anywhere)."""
    return all(_s(_d(step).get("location_id")) == HOME for step in schedule)


def whereabouts(simulation: Mapping[str, Any], minute: int, *, since: int | None = None,
                hero_at: str = "") -> dict[str, Whereabouts]:
    """Where each of the world's people is at ``minute``, the clock having moved there from ``since`` (by default it
    has not moved), with the hero at ``hero_at`` (by default where they stand). Empty for a campaign whose world
    names no one.

    Away from the hero, a person is where their day puts them. Someone in the scene with the hero (the presence
    recorded where the hero is) stays there until their day turns to its next part, and then goes. The hero's
    companions are with the hero, but those told to wait, who are where they were left.
    """
    world = _d(_sections.world_model_of(simulation))
    people, index = _d(world.get("npcs")), _d(_sections.npc_index_of(simulation))
    if not people:
        return {}
    since = int(minute) if since is None else int(since)
    schedules = days_of(simulation)  # the world's days, with work taken since and a broker's floor
    listed = {_s(_d(npc).get("id")): place_id for place_id, place in _d(world.get("locations")).items()
              for npc in _l(_d(place).get("present_npcs")) if _s(_d(npc).get("id"))}  # where the world put them
    party = set(with_hero(simulation))
    left = waiting(simulation)
    moved = {**moved_people(simulation, minute),  # a day the world's facts replaced (rules/consequences.py, EV-1)
             **beat_moves(simulation, minute)}  # and one a beat of their goals did (EV-4)
    over = beat_moves(simulation, since).keys() - moved.keys()  # a game master's move ends as a meeting does
    here = hero_at or hero_location(simulation)
    scene_at, scene = present_now(simulation)
    in_scene = set(scene) if scene_at and scene_at == here else set()

    law = _d(_sections.law_of(simulation))
    escorted = _s(_d(law.get(_law.ESCORT)).get("npc_id"))  # a wanted person taken in follows (crime-and-law.md, 14)
    delivered = {npc: _d(row) for npc, row in _d(law.get(_law.DELIVERED)).items()}

    # A creed's day sends its observant believers to its place within its service hours (belief-and-culture.md, 8):
    # a day override read here, never a stored beat; nothing in a world with no creeds.
    services, services_since = _days.services_now(simulation, minute), _days.services_now(simulation, since)
    from app.apps.rpg.rules.undertakings.steps import reserved_at

    # An undertaking's step holds them (undertakings.md, section 3): below the scene, above a service and the day.
    reserved, reserved_since = reserved_at(simulation, minute), reserved_at(simulation, since)
    from app.apps.rpg.rules.social.meetings import held_at

    # A meeting holds them (social-life.md, section 4): below an undertaking's step and a service, above the day.
    met, met_since = held_at(simulation, minute), held_at(simulation, since)
    from app.apps.rpg.rules.aspirations.lessons import held_at as lesson_at

    # A lesson holds teacher and pupil (npc-lives.md, section 4): below a step and a service, above a meeting.
    taught, taught_since = lesson_at(simulation, minute), lesson_at(simulation, since)
    from app.apps.rpg.rules.contests import held_at as contest_at

    # A festival's contest holds those who take part, from noon (leisure.md, 2.6): below all of these, above the day.
    playing, playing_since = contest_at(simulation, minute), contest_at(simulation, since)
    from app.apps.rpg.rules.crime import others as _others

    # Other people's acts (section 7): the cells hold someone for their days; someone sought keeps out of sight.
    cells, hiding = _others.held_now(simulation, minute // MINUTES_PER_DAY), _others.sought_now(simulation)
    from app.apps.rpg.rules.crime import court as _court
    from app.apps.rpg.rules.crime import others_court as _others_court

    court = {**_others_court.attending(simulation, minute), **_court.attending(simulation)}
    from app.apps.rpg.rules.intrigue import captives as _captives

    # Those held by people who are no law, and the road's captors who stand by them (stealth-and-intrigue.md, 15).
    captive, freed = _captives.places(simulation), _captives.led(simulation)

    # The sick keep to their beds from the day's start (disease-and-medicine.md, 7): above a step, a service, a day.
    abed = _sick.off_work(simulation, minute // MINUTES_PER_DAY)
    abed_since = (abed if since // MINUTES_PER_DAY == minute // MINUTES_PER_DAY
                  else _sick.off_work(simulation, since // MINUTES_PER_DAY))
    from app.apps.rpg.rules.politics.effective import quarantined

    shut = quarantined(simulation, minute // MINUTES_PER_DAY)  # no one's day takes them through its gates
    from app.apps.rpg.rules.places import condition as _places

    # Places that can't be used (building-and-places.md, 3.2): whoever's day, service, lesson or meeting is there, or
    # who was last put there, is at a stand-in; who is in such a scene leaves it.
    # A seller whose stall their creed shuts today keeps the day beside it (they were told as selling, and sold nothing).
    today = minute // MINUTES_PER_DAY
    sellers = _d(world.get("providers")) if _days.any_rest(simulation, today) else {}
    hurt = any_hurt(simulation)
    leave = hurt and out_of_use(simulation, here)
    from app.apps.rpg.rules.quest.progress import asked_for

    called_on: set[str] | None = None  # whom the hero's quests ask for: read only for somebody who is never out
    found: dict[str, Whereabouts] = {}
    for npc_id, person in people.items():
        kept = _d(index.get(npc_id))
        if npc_id in captive:  # before the party: a companion held is where they are held
            found[npc_id] = Whereabouts(*captive[npc_id])
            continue
        if npc_id == freed:  # walking out with the hero
            found[npc_id] = Whereabouts(here)
            continue
        if npc_id in party or (npc_id == escorted and _d(person).get("dead") is not True):  # the dead follow no one
            found[npc_id] = Whereabouts(here)
            continue
        if delivered.get(npc_id, {}).get("alive") is True:  # in the law's cells from then on
            found[npc_id] = Whereabouts(_s(delivered[npc_id].get("place_id")), "held")
            continue
        if npc_id in cells and npc_id not in court:  # for another person's act, until their days are served
            found[npc_id] = Whereabouts(cells[npc_id], _others.HELD)
            continue
        if npc_id in hiding:
            found[npc_id] = Whereabouts(hiding[npc_id], _others.HIDING)
            continue
        if npc_id in left:  # told to wait (party.md, 3): where they were left, whatever their day says
            found[npc_id] = Whereabouts(left[npc_id], "waiting")
            continue
        if _d(person).get("dead") is True:  # finished by the hero (Q-182): nowhere
            found[npc_id] = Whereabouts("")
            continue
        if npc_id in court:  # before the court that hears the hero (stealth-and-intrigue.md, section 13)
            found[npc_id] = Whereabouts(court[npc_id], "at the hearing")
            continue
        if npc_id in moved:  # where the world's facts put them; gone, nowhere
            found[npc_id] = Whereabouts(*moved[npc_id], lent=True)
            continue
        if npc_id in abed:  # where they sleep, which may be no place of the world's (a made person's home)
            bed = _sick.bed_of(simulation, npc_id, schedules.get(npc_id) or [])
            found[npc_id] = Whereabouts(_places.stand_in(simulation, bed, asleep=True) if hurt else bed,
                                        _sick.ILL_IN_BED)
            continue
        schedule = schedules.get(npc_id) or []
        now = step_index_at(schedule, minute)
        step = _d(schedule[now]) if now is not None else {}
        if npc_id in sellers and step.get("kind") == "work" and (rest := _days.rest_named(simulation, npc_id, today)):
            step = {**step, "activity": f"keeping {rest}"}
        turned = now is not None and (minute - since >= MINUTES_PER_DAY or now != step_index_at(schedule, since))
        service = _days.at_service(simulation, npc_id, services) if services else ""
        if services or services_since:  # going to the service, or coming from it, turns their day too
            turned = turned or service != (_days.at_service(simulation, npc_id, services_since) if services_since
                                           else "")
        hold = reserved.get(npc_id)
        if hold != reserved_since.get(npc_id):  # a reservation's start turns their day, and so does its end
            turned = True
        meeting = met.get(npc_id)
        if meeting != met_since.get(npc_id):  # so does a meeting's
            turned = True
        lesson = taught.get(npc_id)
        if lesson != taught_since.get(npc_id):  # and a lesson's
            turned = True
        contest = playing.get(npc_id)
        if contest != playing_since.get(npc_id):  # and a contest's
            turned = True
        if npc_id in abed_since or npc_id in over:  # up again, or let go: their day has them back
            turned = True
        if leave:  # the scene's own place was shut or ruined
            turned = True
        if npc_id in in_scene and not turned:
            # In the scene with the hero: they stay, doing what their day says if this is where it has them.
            activity = _s(step.get("activity")) if _s(step.get("location_id")) == here else _s(kept.get("activity"))
            if activity and meeting is None and hold is None and _met_over(activity):  # no drink lasts for ever
                activity = ""
            found[npc_id] = Whereabouts(here, activity, lent=_was_lent(simulation, npc_id, kept, minute))
        elif hold is not None:
            found[npc_id] = Whereabouts(hold.location_id, hold.activity)
        elif service:
            found[npc_id] = Whereabouts(service, OBSERVANCE)
        elif lesson is not None:
            found[npc_id] = Whereabouts(lesson.location_id, lesson.activity)
        elif meeting is not None:
            found[npc_id] = Whereabouts(meeting.location_id, meeting.activity)
        elif contest is not None:
            found[npc_id] = Whereabouts(contest.location_id, contest.activity)
        elif step:
            place = _s(step.get("location_id"))
            # A made person's home is no place, unless the world has a place by that id: there, it is that place.
            at_home = place == HOME and HOME not in _d(world.get("locations"))
            found[npc_id] = Whereabouts("" if at_home else place, _s(step.get("activity")))
            if at_home and _s(step.get("state")) != "asleep" and _never_out(schedule):
                called_on = asked_for(simulation) if called_on is None else called_on
                if npc_id in called_on:  # nobody could ever be met who is never out: they are, at their own door
                    found[npc_id] = Whereabouts(_s(_d(person).get("location_id")), AT_THEIR_DOOR)
        else:
            # No step: where they were last put, unless that place was only lent (a service now over, the cells, a
            # hiding place, an undertaking's step), which is no home to stay in (undertakings.md, section 7).
            kept = {} if _was_lent(simulation, npc_id, kept, minute) or _s(kept.get("activity")) in _lent() else kept
            found[npc_id] = Whereabouts(_s(kept.get("location_id")) or _s(_d(person).get("location_id"))
                                        or listed.get(npc_id, ""), _s(kept.get("activity")))
        if hurt and hold is None and out_of_use(simulation, found[npc_id].location_id):
            asleep = _s(step.get("state")) == "asleep" and not (service or lesson or meeting or contest)
            found[npc_id] = Whereabouts(_places.stand_in(simulation, found[npc_id].location_id, asleep=asleep),
                                        _places.DISPLACED)
        if shut and (turned or npc_id not in in_scene):
            found[npc_id] = _within_gates(simulation, shut, npc_id, schedule, found[npc_id], minute)
    return found


def _was_lent(simulation: Mapping[str, Any], npc_id: str, kept: Mapping[str, Any], minute: int) -> bool:
    """Whether the place somebody was last put was only lent to them by a move, a cell or a hiding place. A save from
    before the mark has none: a last place that is an ended game master's move's own is taken for lent."""
    if kept.get("lent") is True:
        return True
    ended = _d(_d(_d(_sections.goal_state_of(simulation)).get(npc_id)).get(GAME_MASTER_GOAL))
    return bool(_s(ended.get("location_id"))) and _s(ended.get("location_id")) == _s(kept.get("location_id")) \
        and npc_id not in beat_moves(simulation, minute)


def _within_gates(simulation: Mapping[str, Any], shut: frozenset[str], npc_id: str, schedule: Sequence[Any],
                  going: Whereabouts, minute: int) -> Whereabouts:
    """``going``, or where they were last put when a quarantine's gates stand between the two (disease-and-medicine.md,
    section 7): someone away stays away, and no one comes in."""
    world = _d(_sections.world_model_of(simulation))
    kept = _d(_d(_sections.npc_index_of(simulation)).get(npc_id))
    last = _s(kept.get("location_id"))
    home = bed_of(simulation, npc_id, schedule) if not last or not going.location_id else ""
    one, other = settlement_of(world, last or home), settlement_of(world, going.location_id or home)
    if one == other or not {one, other} & shut:
        return going
    held = _s(kept.get("activity")) in _lent()
    # Still lent while the gates keep them there: once they open, it is no place to stay in.
    lent = held or _was_lent(simulation, npc_id, kept, minute)
    return Whereabouts(last, "" if held else _s(kept.get("activity")), lent=lent)


def _shut_out(simulation: Mapping[str, Any], npc_id: str, place: str, day: int) -> bool:
    """Whether a quarantine stands between where someone is and ``place`` ("": away from the world's places)."""
    from app.apps.rpg.rules.politics.effective import quarantined, shut_between

    return bool(quarantined(simulation, day)) and bool(shut_between(simulation, _home(simulation, npc_id), place, day))


def fold_move(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A person the game master moves (EV-0): one of the world's, to one of its places; never a protected person (a
    companion, the giver of an open quest, anyone an open quest's step needs), within the day's limit."""
    from app.apps.rpg.foundation.state.proposals import refused
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules import story_moves as moves

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    npc_id, place = _s(payload.get("npc_id")), _s(payload.get("location_id"))
    if npc_id not in _d(world.get("npcs")) or place not in _d(world.get("locations")):
        return refused("no such person or place in this world")
    if npc_id in protected(simulation):
        return refused("a protected person moves only with the hero")
    if why := moves.refused(simulation, npc_id, "game_master"):
        return refused(why)
    limit = allows(simulation, "move", answering=_s(payload.get("direction")))
    if limit:
        return refused(limit)
    if _shut_out(simulation, npc_id, place, clock(simulation) // MINUTES_PER_DAY):
        return refused("a quarantine stands between them and that place")
    # Kept as a beat's move is (``beat_moves``), so the person's day does not take them back at the next hour.
    from app.apps.rpg.rules.word.brought import moved as brought_by

    now = clock(simulation)
    return Folded([WhereaboutsChanged(people=(PersonWhereabouts(npc_id=npc_id, location_id=place,
                                                                activity=_s(payload.get("activity")),
                                                                lent=True),)),
                   BeatAdvanced(person_id=npc_id, goal_id=GAME_MASTER_GOAL, beat=f"moved:{now}", location_id=place,
                                activity=_s(payload.get("activity")), source="game_master", at_minute=now),
                   *brought_by(simulation, npc_id, place, day=now // MINUTES_PER_DAY),  # its word (Q-447)
                   counted(simulation, "move", answering=_s(payload.get("direction")))])


def goals(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Each person's goals with beats, as the routines author them: (person, goal), in the routines' order."""
    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    return [(_s(_d(routine).get("npc_id")), _d(goal)) for routine in _l(world.get("routines"))
            if _s(_d(routine).get("npc_id")) in people
            for goal in _l(_d(routine).get("goals")) if _s(_d(goal).get("goal_id")) and _l(_d(goal).get("beats"))]


def beat_address(npc_id: str, goal_id: str, beat_id: str) -> str:
    return f"beat:{npc_id}:{goal_id}:{beat_id}"


def beat_by_address(simulation: Mapping[str, Any], address: str) -> dict[str, Any]:
    """The authored beat an address names ({} when none does)."""
    for npc_id, goal in goals(simulation):
        for beat in map(_d, _l(goal.get("beats"))):
            if beat_address(npc_id, _s(goal.get("goal_id")), _s(beat.get("id"))) == address:
                return beat
    return {}


def reached(simulation: Mapping[str, Any], npc_id: str, goal_id: str) -> list[str]:
    """The beats of a person's goal reached so far, in order."""
    held = _d(_d(_d(_sections.goal_state_of(simulation)).get(npc_id)).get(goal_id))
    return [_s(beat) for beat in _l(held.get("beats")) if _s(beat)]


def _moved_at(held: Mapping[str, Any]) -> int:
    """The minute of a goal's last move; before it was kept, the date of the goal's last step."""
    at = next((held[key] for key in ("moved_at", "at") if held.get(key) is not None), None)
    return int(at) if at is not None else int(held.get("day") or 0) * MINUTES_PER_DAY


def beat_moves(simulation: Mapping[str, Any], minute: int | None = None) -> dict[str, tuple[str, str]]:
    """Where beats (and the game master) keep people at ``minute`` (now), the latest by when: (place, activity); gone,
    ("", ""). A game master's own move ends after seven days (life-stories.md, Q-994), and doesn't hold somebody whom
    a quest the hero is on has them find elsewhere."""
    from app.apps.rpg.rules.quest.progress import asked_at

    now = clock(simulation) if minute is None else int(minute)
    asked = asked_at(simulation)
    found: dict[str, tuple[int, str, str]] = {}
    for npc_id, row in _d(_sections.goal_state_of(simulation)).items():
        for goal_id, held in ((str(goal_id), _d(held)) for goal_id, held in _d(row).items()):
            if _s(held.get("location_id")) or held.get("gone") is True:
                at = _moved_at(held)
                wanted = asked.get(str(npc_id))
                if goal_id == GAME_MASTER_GOAL and (now - at >= GAME_MASTER_MOVE_MINUTES
                                                    or wanted and _s(held.get("location_id")) not in wanted):
                    continue
                if str(npc_id) not in found or at >= found[str(npc_id)][0]:
                    found[str(npc_id)] = (at, _s(held.get("location_id")), _s(held.get("activity")))
    return {npc_id: (place, activity) for npc_id, (_, place, activity) in found.items()}


def next_beat(simulation: Mapping[str, Any], npc_id: str, goal: Mapping[str, Any]) -> dict[str, Any]:
    """The beat a person's goal comes to next ({} when all are reached)."""
    done = set(reached(simulation, npc_id, _s(goal.get("goal_id"))))
    return next((_d(beat) for beat in _l(goal.get("beats")) if _s(_d(beat).get("id")) not in done), {})


def _ready(simulation: Mapping[str, Any], npc_id: str, beat: Mapping[str, Any], day: int) -> bool:
    """Whether a beat's condition holds on ``day``."""
    from app.apps.rpg.rules.direction import protected

    facts = world_facts(simulation)
    if day < int(beat.get("after_day") or 0):
        return False
    if any(fact not in facts or facts[fact].get("value") != value for fact, value in _d(beat.get("when")).items()):
        return False
    if _s(beat.get("visited")) and _s(beat.get("visited")) not in visited(simulation):
        return False
    if _s(beat.get("quest_open")) and not _quest_open(simulation, _s(beat["quest_open"])):
        return False  # a story's opposition acts only while the hero has the quest (dynamic-quests.md, 5)
    move = beat.get("move")
    if not isinstance(move, Mapping):
        return True
    # A beat that would take them through a quarantine's gates waits for them to open.
    return npc_id not in protected(simulation) and not _shut_out(simulation, npc_id, _s(move.get("location")), day)


def _quest_open(simulation: Mapping[str, Any], quest_id: str) -> bool:
    return any(_s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id
               and _s(_d(row).get("status")) in {"active", "inactive", "awaiting_chapter"}
               for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")))


def _home(simulation: Mapping[str, Any], npc_id: str) -> str:
    where = whereabouts(simulation, clock(simulation)).get(npc_id)
    return where.location_id if where else ""


def advance(simulation: Mapping[str, Any], npc_id: str, goal: Mapping[str, Any], beat: Mapping[str, Any], *,
            source: str, at_minute: int | None = None, hero_at: str | None = None
            ) -> tuple[list[StateChange], list[str]]:
    """A person reaches ``beat``: its changes, and what the hero sees of it when they are where it is told (the word
    heard, and the facts it set known). A beat that moves the person to another settlement brings that settlement
    word from the one they were in (living-world.md, section 3, Q-446). ``hero_at``: where the hero counts as being
    (``""``: on the road, nowhere)."""
    from app.apps.rpg.rules.word.records import told

    goal_id, beat_id = _s(goal.get("goal_id")), _s(beat.get("id"))
    move = _d(beat.get("move")) if isinstance(beat.get("move"), Mapping) else None
    places = [_s(place) for place in _l(beat.get("told_at"))] or [_home(simulation, npc_id), _s(goal.get("location_id"))]
    moved: dict[str, Any] = {"location_id": _s(move.get("location")), "activity": _s(move.get("activity")),
                             "gone": not _s(move.get("location"))} if move is not None else {}
    changes: list[StateChange] = [BeatAdvanced(
        person_id=npc_id, goal_id=goal_id, beat=beat_id, source=source, at_minute=at_minute, **moved)]
    if moved.get("location_id"):
        from app.apps.rpg.rules.word.brought import moved as brought_by

        day = clock(simulation) // MINUTES_PER_DAY if at_minute is None else at_minute // MINUTES_PER_DAY
        changes += brought_by(simulation, npc_id, moved["location_id"], day=day)
    address = beat_address(npc_id, goal_id, beat_id)
    # Now, a claim, or left for its day (delayed-consequences.md, 3): what a beat's word tells is what it set now.
    facts, _ = later.sort_rows(simulation, map(_d, _l(beat.get("sets"))), source=source, address=address, known=False,
                               day=None if at_minute is None else at_minute // MINUTES_PER_DAY)
    changes += facts
    if not _s(beat.get("rumour")):
        return changes, []
    # The beat's word (news-and-reputation.md, section 10): at its places, travelling by its ``reach`` (default 2);
    # each fact it set carries to its ``told_to`` band (``near`` by default). The hero there hears it at once.
    reach = beat.get("reach")
    weight = reach if isinstance(reach, int) and not isinstance(reach, bool) and 1 <= reach <= 5 else 2
    facts_told = [{"fact": _s(raw.get("fact")), "to": _s(raw.get("told_to")) or "near"}
                  for raw in map(_d, _l(beat.get("sets"))) if _s(raw.get("fact")) and not later.is_later(raw)]
    word, lines = told(simulation, address, _s(beat.get("rumour")), places, source=source or "beat", text_id=address,
                       weight=weight, facts=facts_told, minute=at_minute,
                       day=None if at_minute is None else at_minute // MINUTES_PER_DAY, hero_at=hero_at)
    changes += word
    if not any(isinstance(change, WordHeard) for change in word):
        return changes, []
    # The hero is there when it happens: they know what it set (the word's own facts are made known by its hearing).
    learned = {change.fact_id for change in word if isinstance(change, FactLearned)}
    seen = [fact.fact_id for fact in facts if isinstance(fact, (FactSet, FactClaimed)) and fact.fact_id not in learned]
    changes += [FactLearned(fact_id=fact_id, source="seen") for fact_id in dict.fromkeys(seen)]
    return changes, lines


def daily_beats(look: Callable[[], Mapping[str, Any]], day: int, *, hero_at: str | None = None
                ) -> Iterator[tuple[list[StateChange], list[str]]]:
    """The beats people reach as ``day`` begins, at most ``BEATS_PER_DAY`` (the day scheduler calls it a day at a time,
    politics.md section 10): each goal's next beat that is ready, by its chance, rolled once a day by a stream seeded by
    the campaign, the day and the beat. One beat at a time (delayed-consequences.md, 3): the caller folds each, with
    what its facts led to, before asking for the next, which is judged by the world ``look`` then gives. ``hero_at``:
    as :func:`advance` takes it."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.quest.story import STORY_BEATS_PER_DAY, STORY_BEATS_PER_STORY

    seed = int(_sections.rng_seed_of(look()) or 0) % 2**64
    taken = 0
    # A story's opposition has its own allowance: not starved by the world's beats, nor starving them (section 5).
    stories: dict[str, int] = {}
    done: set[tuple[str, str]] = set()
    for npc_id, listed in goals(look()):
        story, key = _s(listed.get("quest_id")), (npc_id, _s(listed.get("goal_id")))
        if story and (sum(stories.values()) >= STORY_BEATS_PER_DAY or stories.get(story, 0) >= STORY_BEATS_PER_STORY):
            continue
        if not story and taken >= BEATS_PER_DAY or key in done:  # one beat of a goal a day
            continue
        simulation = look()
        goal = next((row for person, row in goals(simulation) if (person, _s(row.get("goal_id"))) == key), None)
        beat = next_beat(simulation, npc_id, goal) if goal is not None else {}
        if goal is None or not beat or not _ready(simulation, npc_id, beat, day):
            continue
        address = beat_address(npc_id, key[1], _s(beat.get("id")))
        chance = float(beat["chance"]) if beat.get("chance") is not None else 0.5
        if rng_for(seed, day, "goal_beat", stable_sub_index(address)).random() >= chance:
            continue
        done.add(key)
        if story:
            stories[story] = stories.get(story, 0) + 1
        else:
            taken += 1
        yield advance(simulation, npc_id, goal, beat, source=f"day:{day}", at_minute=day * MINUTES_PER_DAY,
                      hero_at=hero_at)


def fold_beat(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A beat the game master brings forward (EV-0, EV-4): the next of a person's goal, when it is ready (its chance
    is the game master's choice); never one that takes a protected person away; within the day's limit."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    npc_id, goal_id = _s(payload.get("npc_id")), _s(payload.get("goal_id"))
    goal = next((row for person, row in goals(simulation) if person == npc_id and _s(row.get("goal_id")) == goal_id
                 and row.get("hidden") is not True), None)  # a story's opposition keeps its own pace
    if goal is None:
        return refused("no such goal with beats")
    beat = next_beat(simulation, npc_id, goal)
    if not beat:
        return refused("every beat of that goal is reached")
    if not _ready(simulation, npc_id, beat, clock(simulation) // MINUTES_PER_DAY):
        return refused(f"{_s(beat.get('id'))} is not ready (its condition, or a protected person)")
    limit = allows(simulation, "beat", answering=_s(payload.get("direction")))
    if limit:
        return refused(limit)
    made, seen = advance(simulation, npc_id, goal, beat, source="game_master")
    return Folded([*made, counted(simulation, "beat", answering=_s(payload.get("direction")))], told=seen)


def present_at(simulation: Mapping[str, Any], location_id: str, minute: int, *, since: int | None = None) -> list[str]:
    """Who is at a place at ``minute`` when the hero is there: the people there, then the hero's companions."""
    found = whereabouts(simulation, minute, since=since, hero_at=location_id)
    party = with_hero(simulation)
    there = [npc_id for npc_id, where in found.items() if where.location_id == location_id and npc_id not in party]
    return there + [npc_id for npc_id in party if npc_id in found]


def described(simulation: Mapping[str, Any], npc_ids: list[str], minute: int, *, since: int | None = None,
              hero_at: str = "") -> list[str]:
    """The people named as the hero sees them: "the innkeeper (keeping the inn)"."""
    people = {**_d(_sections.npc_index_of(simulation)), **_d(_d(_sections.world_model_of(simulation)).get("npcs"))}
    found = whereabouts(simulation, minute, since=since, hero_at=hero_at)
    seen = []
    for npc_id in npc_ids:
        name = _s(_d(people.get(npc_id)).get("name"))
        activity = seen_doing(name, found[npc_id].activity) if npc_id in found else ""
        if name:
            seen.append(f"{name} ({activity})" if activity else name)
    return seen


ALIKE_NAMED = 3  # how many light people at the same thing are still told by name
LIGHT_NAMED = 8  # and how many light people in all


def who_is_here(simulation: Mapping[str, Any], npc_ids: list[str], minute: int, *, since: int | None = None,
                hero_at: str = "", said: str = "Here") -> list[str]:
    """Who is here, as lines: the place's people, and the companions who came with the hero apart from them (told in one
    list, the party arrived as "also among those present"). More than ``ALIKE_NAMED`` light people at one thing are a
    number, last (a service's congregation was a roll-call of 25 "(observance)"), and so are the light people after
    the first ``LIGHT_NAMED`` (a street at noon named 75 people, each at a trade of their own)."""
    beside = set(with_hero(simulation))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    found = whereabouts(simulation, minute, since=since, hero_at=hero_at)
    alike: dict[str, list[str]] = {}
    for npc_id in npc_ids:
        if npc_id not in beside and _d(people.get(npc_id)).get("light") is True and npc_id in found:
            alike.setdefault(found[npc_id].activity, []).append(npc_id)
    crowds = {activity: ids for activity, ids in alike.items() if activity and len(ids) > ALIKE_NAMED}
    counted = {npc_id for ids in crowds.values() for npc_id in ids}
    npc_ids = [npc_id for npc_id in npc_ids if npc_id not in counted]
    light = [npc_id for npc_id in npc_ids if npc_id not in beside and _d(people.get(npc_id)).get("light") is True]
    more = set(light[LIGHT_NAMED:])
    npc_ids = [npc_id for npc_id in npc_ids if npc_id not in more]
    lines = []
    for word, ids in ((said, [npc for npc in npc_ids if npc not in beside]), ("With you", [npc for npc in npc_ids if npc in beside])):
        seen = described(simulation, ids, minute, since=since, hero_at=hero_at)
        if word == said:
            seen += [f"{len(alike_ids)} {'others' if seen else 'people'} ({activity})" for activity, alike_ids in crowds.items()]
            seen += [f"{len(more)} more at their own business"] if more else []
        lines += [f"{word}: {', '.join(seen)}."] if seen else []
    return lines


def moves(simulation: Mapping[str, Any], minute: int, *, since: int) -> dict[str, Whereabouts]:
    """The people whose whereabouts at ``minute`` differ from what the index last recorded; and those held where they
    were already, once, so that the index says the place is only lent."""
    index = _d(_sections.npc_index_of(simulation))
    return {npc_id: where for npc_id, where in whereabouts(simulation, minute, since=since).items()
            if where.location_id and ((where.location_id, where.activity)
            != (_s(_d(index.get(npc_id)).get("location_id")), _s(_d(index.get(npc_id)).get("activity")))
            or where.lent and _d(index.get(npc_id)).get("lent") is not True)}


def present_now(simulation: Mapping[str, Any]) -> tuple[str, list[str]]:
    """Where the presence last recorded is (an older campaign's names no place: the hero's), and who it names."""
    presence = _d(_sections.present_npc_state_of(simulation))
    return (_s(presence.get("location_id")) or hero_location(simulation),
            [_s(npc) for npc in _l(presence.get("present_npc_ids")) if _s(npc)])


def paths_from(world_model: Mapping[str, Any], location_id: str) -> list[str]:
    """The places the paths from here lead to, by name."""
    places = _d(world_model.get("locations"))
    named = [_s(_d(places.get(_s(place_id))).get("name"))
             for place_id in _d(_d(places.get(location_id)).get("exits")).values()]
    return [place for place in dict.fromkeys(named) if place]


TRADERS_NAMED = 2  # how many made traders come or go at once and are still told by name


class Movement(str):
    """A line that says who came or left. Of a whole day it says nothing: days that pass leave it out."""


def comings_and_goings(world_model: Mapping[str, Any], before: list[str], after: list[str],
                       moved_to: Mapping[str, Whereabouts], unknown: frozenset[str] = frozenset()) -> list[str]:
    """What the hero sees of the people around them as time passes: who leaves (and for where), who arrives. A town's
    made traders are told by name while they are few; past ``TRADERS_NAMED`` they are a number, as a market fills or
    empties (a street of six carts at once read as a roll-call). Nothing of those the hero must not know to be held
    somewhere (``unknown``: ``captives.unknown_place``)."""
    people, places = _d(world_model.get("npcs")), _d(world_model.get("locations"))

    def name(npc_id: str) -> str:
        return _s(_d(people.get(npc_id)).get("name")) or npc_id

    lines = []
    # A light made person who trades nothing comes and goes untold (population.md, 7: names on screen); so does a child
    # no one has named yet, who goes nowhere alone ("your child arrives." stood beside the word of the birth).
    quiet = {npc_id for npc_id, row in people.items() if _d(row).get("unnamed") is True or _d(row).get("light") is True
             and npc_id not in _d(world_model.get("providers"))} | set(unknown)
    before, after = [npc for npc in before if npc not in quiet], [npc for npc in after if npc not in quiet]

    def crowd(moving: list[str]) -> set[str]:
        traders = [npc for npc in moving if _d(people.get(npc)).get("light") is True]
        return set(traders) if len(traders) > TRADERS_NAMED else set()

    packing = crowd([npc for npc in before if npc not in after])
    opening = crowd([npc for npc in after if npc not in before])
    for npc_id in before:
        if npc_id not in after and npc_id not in packing:
            where = moved_to.get(npc_id)
            place = _s(_d(places.get(where.location_id)).get("name")) if where else ""
            # The day's end sends them home: a bare "leaves" right after the hero spoke was told as walking out on it.
            home = where is not None and where.activity == "at home"
            lines.append(f"{name(npc_id)} leaves for {place}." if place
                         else f"{name(npc_id)} goes home." if home else f"{name(npc_id)} leaves.")
    for npc_id in after:
        if npc_id not in before and npc_id not in opening:
            activity = seen_doing(name(npc_id), moved_to[npc_id].activity) if npc_id in moved_to else ""
            lines.append(f"{name(npc_id)} arrives, {activity}." if activity else f"{name(npc_id)} arrives.")
    if packing:
        lines.append(f"{len(packing)} of the traders here pack up and leave.")
    if opening:
        lines.append(f"{len(opening)} traders come and set up here.")
    return [Movement(line) for line in lines]


def gone(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the person is gone from the world: no longer among its people, dead (finished by the hero, Q-182), or
    taken nowhere by the latest move of a beat or the game master (``beat_moves``)."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    if npc_id not in people or _d(people.get(npc_id)).get("dead") is True:
        return True
    moved = beat_moves(simulation).get(npc_id)
    return moved is not None and moved == ("", "")


__all__ = ["BEATS_PER_DAY", "MINUTES_PER_DAY", "START_MINUTE", "advance", "beat_address", "beat_by_address",
           "beat_moves", "clock", "comings_and_goings", "companions", "daily_beats", "days_of", "described",
           "fold_beat", "fold_move", "goals", "gone", "hero_location", "is_wild", "moves", "next_beat",
           "next_out", "person_day", "present_at", "present_now", "reached", "step_at", "waiting", "whereabouts",
           "Whereabouts", "who_is_here", "with_hero", "with_job", "written_day", "written_days"]
