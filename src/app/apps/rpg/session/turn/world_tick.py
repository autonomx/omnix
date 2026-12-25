"""Step 6: the world moves on for the time the turn took (roadmap §4.1, §4.5), as changes.

The one clock, the simulation's environment, advances by the turn's minutes (the regions' skies checkpointed
there, weather-and-seasons.md 2.2); the world's people go where their day takes them at the new hour, and who is
present where the hero stands follows; on each day
the clock crosses, people take the beats of their goals (``rules/routines.py``, EV-4); and the world's causal runtime
ticks (its pressures and the subsystems they push on). The hero's needs are the turn's body step's
(``session/turn/body.py``, needs.md), not the world's.
Events join here as their mechanics move onto the pipeline (RQ-4.3, RQ-4.4).
"""
from __future__ import annotations

from typing import Any, Collection, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.safe_values import copy_state
from app.apps.rpg.foundation.state.changes import (
    DayBegan,
    PersonWhereabouts,
    PresenceChanged,
    StateChange,
    WhereaboutsChanged,
    WorldTicked,
)
from app.apps.rpg.rules import routines, weather
from app.apps.rpg.rules.arc.clock import arc_day
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.economy import carrying
from app.apps.rpg.rules.economy.world import economy_day
from app.apps.rpg.rules.later import FactPass, landings
from app.apps.rpg.rules.nature import animals, day as nature
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.rules.places.aftermath import aftermath
from app.apps.rpg.session.causal_turn_runtime import causal_tick
from app.apps.rpg.world.environment_time import advance_environment_time
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce

DEFAULT_START_MINUTE = routines.START_MINUTE


def _environment(document: Mapping[str, Any]) -> dict[str, Any]:
    """The clock: the simulation's environment, or the play screen's copy a campaign started with."""
    simulation = _d(_sections.simulation_state_of(document))
    return dict(_d(simulation.get("environment")) or _d(_d(_d(document.get("state")).get("world")).get("environment"))
                or {"absolute_minutes": DEFAULT_START_MINUTE})


def clock_minute(document: Mapping[str, Any]) -> int:
    """The campaign clock's absolute minutes now."""
    return int(_environment(document).get("absolute_minutes") or 0)


def _people(document: Mapping[str, Any], environment: Mapping[str, Any]
            ) -> tuple[list[StateChange], dict[str, Any]]:
    """Where the world's people are at the clock's new time, and who is present where the hero stands; with who moved
    (for what the hero sees of the comings and goings, once the turn is done)."""
    simulation = _d(_sections.simulation_state_of(document))
    minute, since = int(environment.get("absolute_minutes") or 0), clock_minute(document)
    moved = routines.moves(simulation, minute, since=since)
    changes: list[StateChange] = []
    if moved:
        changes.append(WhereaboutsChanged(people=tuple(
            PersonWhereabouts(npc_id=npc_id, location_id=where.location_id, activity=where.activity, lent=where.lent)
            for npc_id, where in moved.items())))
    here = routines.hero_location(simulation)
    last_at, before = routines.present_now(simulation)
    after = routines.present_at(simulation, here, minute, since=since) if here else []
    if here and not (last_at == here and after == before):
        changes.append(PresenceChanged(location_id=here, present_npc_ids=tuple(after)))
    return changes, dict(moved)


# The hours of each day the causal runtime ticks (politics.md section 10, Q-375), at the world activity setting: every
# hour, today's pace for an ordinary turn (the plan's first value of 4 starved the pressures' side quests: the starter
# world's reasonable player completed 2 quests in 500 turns, not 9). A long turn is no longer capped at 12 ticks; a
# 30-day jump ticks 720 times (about 3.6 s for the whole world tick on Aurelia). The fallback, if the latency gate
# fails, is fewer hours a day for every turn length alike.
CAUSAL_TICKS_PER_DAY = 24
SURFACED_PER_TURN = 2  # how many of the world's turns of fortune reach the hero in one turn (living world, RQ-4.4)
_WORD = {"pressure_escalated": "grows worse", "pressure_contained": "is held in check",
         "pressure_resolved": "is at an end", "pressure_reactivated": "stirs again"}
EASED_HOURS = 24  # a pressure someone eased is not said to stir again this soon after
WORD_HOURS = 24  # word of one pressure comes round once in this many hours; its end is told whenever it comes


def _eased_lately(runtime: Mapping[str, Any], pressure_id: str) -> bool:
    """Whether a deed eased this pressure within ``EASED_HOURS``: easing one the world held in check takes it below
    where it counts as stirring, and "stirs again" an hour after the hero ended a strike was no news (the playtest)."""
    since = int(runtime.get("last_tick") or 0) - EASED_HOURS
    return any(event.get("event_type") == "lever_pulled" and int(event.get("tick") or 0) > since
               and any(_d(delta).get("target_id") == pressure_id and _d(delta).get("operation") == "decrease"
                       for delta in event.get("deltas") or ())
               for event in map(_d, runtime.get("events") or ()))


def _word_is_due(pressure_id: str, hours: Collection[int]) -> bool:
    """Whether one of the turn's hours is the pressure's own hour for word of it. A rising pressure turns three times
    in ten hours, so ten of them told as they turned had "Word comes: ..." in nearly every turn: one trouble worse at
    five o'clock and held in check at six (the playtest)."""
    from app.apps.rpg.foundation.core.determinism import stable_sub_index

    return any((hour - stable_sub_index(pressure_id)) % WORD_HOURS == 0 for hour in hours)


def _word(event_ids: list[str], runtime: Mapping[str, Any], region: str) -> list[str]:
    """What reaches the hero of the world's pressures turning (escalated, contained, resolved, stirring again): word of
    it once in ``WORD_HOURS``, the hero's region first, at most ``SURFACED_PER_TURN``. A pressure that turned more than once in the turn's
    hours is told where it ended (the playtest: "grows worse" and "is held in check" in one night's word)."""
    plan: dict[Any, dict[str, Any]] = {_d(row).get("pressure_id"): _d(row) for row in _d(runtime.get("pressure_plan")).get("pressures") or ()}
    last: dict[str, str] = {}
    for event_id in event_ids:
        kind = event_id.rsplit(":", 1)[-1]
        for pressure_id in plan:
            if f":{pressure_id}:" in event_id and kind in _WORD:
                last[pressure_id] = kind
    hours = {int(part) for event_id in event_ids for part in event_id.split(":")[3:4] if part.isdecimal()}
    heard = []
    for pressure_id, kind in last.items():
        row = plan[pressure_id]
        if kind != "pressure_resolved" and not _word_is_due(pressure_id, hours):
            continue
        if kind == "pressure_reactivated" and _eased_lately(runtime, pressure_id):
            continue
        local = _d(row.get("next_tick_delta")).get("target_id") == region
        heard.append((not local, f"Word comes: {row.get('name') or pressure_id} {_WORD[kind]}."))
    return [line for _, line in sorted(heard, key=lambda item: item[0])][:SURFACED_PER_TURN]


def causal_hours(simulation: Mapping[str, Any], day: int) -> list[int]:
    """The hours of ``day`` the causal runtime ticks: ``CAUSAL_TICKS_PER_DAY`` at the world activity setting (a fraction
    left over a whole one on a seeded chance its size), chosen by a roll seeded by the campaign and the day."""
    from app.apps.rpg.foundation.core.determinism import rng_for
    from app.apps.rpg.rules.settings import amount

    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, day, "causal:hours")
    whole, rest = divmod(CAUSAL_TICKS_PER_DAY * amount(simulation, "world_activity"), 100)
    count = min(24, whole + (1 if rest and rng.randrange(100) < rest else 0))
    return sorted(rng.sample(range(24), count))


class _Working:
    """The scheduler's working copy of the turn's document (politics.md, section 10): each step's changes folded into
    it by the reducer, in place (AL019; nothing is saved until the turn commits), and kept in order to return."""

    def __init__(self, document: Mapping[str, Any], facts: FactPass | None = None) -> None:
        self.document = copy_state(dict(document))
        self.facts = facts or FactPass(self.simulation)
        self.changes: list[StateChange] = []
        self.lines: list[str] = []

    @property
    def simulation(self) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(self.document))

    def fold(self, changes: list[StateChange], lines: list[str] = ()) -> None:
        if changes:
            self.document, _ = reduce(self.document, list(changes), owned=True)
            self.changes.extend(changes)
            self.facts.note(changes)
        self.lines.extend(lines)

    def lead_on(self, hero_at: str | None = None) -> None:
        """What the facts changed since the last pass lead to, that day (delayed-consequences.md, 3)."""
        made, said = facts_lead_on(self.facts, self.simulation)
        self.fold(made, said)
        self.fold(*aftermath(self.simulation, made, routines.clock(self.simulation), hero_at=hero_at))


def facts_lead_on(facts: FactPass, simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A pass over the turn's facts, with the causal runtime to pull the pressures they move, and the reducer to show
    it the world between two changes of one fact (a copy: the caller folds what the pass returns)."""
    from app.apps.rpg.world.causal_runtime import pull_levers

    def fold(world: Mapping[str, Any], changes: list[StateChange]) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(reduce({"simulation_state": dict(world)}, changes)[0]))

    return facts.run(simulation, fold=fold,
                     pull=lambda runtime, pulls, cause: pull_levers(runtime, pulls, cause=cause))


def _public_lots(work: _Working, made: list[StateChange]) -> None:
    """A lot of the town's map for each public work a council has just opened (building-and-places.md, 10.1)."""
    from app.apps.rpg.session.turn.plots import public_lots

    work.fold(public_lots(work.document, made))


def _turn_over(work: _Working, day: int, *, ahead: Ahead, hero_at: str | None = None) -> None:
    """The day's turn-over (politics.md section 10, steps 4 to 7), once, on the working copy: the floods and wildfires
    that begin (living-nature.md, 4.2); the facts left for this day, what they lead to, then people's goals a beat at a time, each with what it led to (delayed-consequences.md, 3;
    ``hero_at``: ``""`` while the hero is on the road, at no place); the story
    threads' clocks, the party's wages, every market's day with its inputs as they stand today, what became of the
    world's buildings (building-and-places.md, 6.5), the brokers' boards
    (guilds-and-fixers.md, 7), then the animals; last, the day's word (news-and-reputation.md, section 13)."""
    before, after = (day - 1) * routines.MINUTES_PER_DAY, day * routines.MINUTES_PER_DAY
    work.fold(*nature.daily(work.simulation, day=day, ahead=ahead))
    for made, said in landings(lambda: work.simulation, day, hero_at=hero_at):
        work.fold(made, said)
    work.lead_on(hero_at)
    for made, said in routines.daily_beats(lambda: work.simulation, day, hero_at=hero_at):
        work.fold(made, said)
        work.lead_on(hero_at)
    revision = int(_sections.state_revision_of(_sections.runtime_state_of(work.document)) or 0)
    work.fold(*arc_day(work.simulation, before=before, after=after, revision=revision))
    work.fold(*party_upkeep(work.simulation, before=before, after=after))
    from app.apps.rpg.rules.intrigue.captives_day import captives_day

    work.fold(*captives_day(work.simulation, day, hero_at=hero_at))  # who is held, and until when (stealth, 15)
    market_days, told = economy_day(work.simulation, before=before, after=after)
    work.fold(market_days, told)
    from app.apps.rpg.rules.places.works import places_day

    made, said = places_day(work.simulation, day, hero_at=hero_at)  # building-and-places.md, 6.5
    work.fold(made, said)
    _public_lots(work, made)
    work.fold(*aftermath(work.simulation, made, day * routines.MINUTES_PER_DAY, hero_at=hero_at))
    _undertakings_day(work, day)
    from app.apps.rpg.rules.brokers.board import brokers_day

    work.fold(*brokers_day(work.simulation, before=before, after=after))
    from app.apps.rpg.rules.family.news import family_day

    work.fold(*family_day(work.simulation, before=before, after=after))  # kin's news on its day (family.md, 5)
    if market_days:
        work.fold(*carrying.daily(work.simulation, from_day=int(getattr(market_days[0], "from_day", day)), to_day=day))
    from app.apps.rpg.rules.nature.news import daily as nature_news
    from app.apps.rpg.rules.word.day import daily as word_daily

    work.fold(*nature_news(work.simulation, day=day))  # word of a flood or a fire at its height, or past it (4.3)
    work.fold(*word_daily(work.simulation, day=day))  # releases due, lies exposed, old word dropped (news, 13)
    from app.apps.rpg.rules.health.outbreaks import daily as health_daily

    work.fold(*health_daily(work.simulation, day=day))  # the sick towns' day (disease-and-medicine.md, 10)
    work.lead_on(hero_at)


def _undertakings_day(work: _Working, day: int) -> None:
    """What the world's people are up to, after the economy's day (undertakings.md, section 14): the watch's day with
    other people's acts, troubles, sums raised, what opens or ends, the stalls' look, who begins something,
    and what members hold against the hero, told on and acted on (section 10)."""
    from app.apps.rpg.rules.economy.ventures import look
    from app.apps.rpg.rules.social import day as social
    from app.apps.rpg.rules.undertakings import day as undertakings

    work.fold(social.ended(work.simulation, day))  # what came of the day that ends (social-life.md, section 11)
    from app.apps.rpg.rules.aspirations import day as aspirations

    work.fold(undertakings.begun_day(work.simulation, day))  # first, plans a settled life leaves no place for
    work.fold(aspirations.lessons_day(work.simulation, day))  # then lessons and levels (npc-lives.md, section 10)
    work.fold(aspirations.lives_day(work.simulation, day))  # what is reached, ended or settled by time
    work.fold(undertakings.law_day(work.simulation, day))
    work.fold(undertakings.troubles_day(work.simulation, day))
    work.fold(undertakings.raise_day(work.simulation, day))
    work.fold(undertakings.settle_day(work.simulation, day))
    work.fold(look(work.simulation, day))
    work.fold(undertakings.left_day(work.simulation, day))  # after what ended today, before anybody chooses
    from app.apps.rpg.rules.aspirations.further import steps_day

    work.fold(steps_day(work.simulation, day))  # wishes nobody at home answers (life-stories-next.md, section 3)
    from app.apps.rpg.rules.undertakings import peace

    work.fold(*peace.day_of(work.simulation, day))  # the hero between two people at odds (the same, section 4)
    work.fold(undertakings.choose_day(work.simulation, day))
    work.fold(undertakings.doubts_told(work.simulation, day))
    work.fold(undertakings.doubts_acted(work.simulation, day))
    work.fold(social.begun(work.simulation, day))  # the new day's meetings, in the hours left (social-life.md, 11)
    from app.apps.rpg.rules.character.day import character_day

    # last, who has become a little other than they were (conduct-and-character.md, 6)
    work.fold(character_day(work.simulation, day))


def _peace_hours(work: _Working, start: int, end: int, road_until: int = 0) -> None:
    """The hours the hero named for two people at odds that end in ``(start, end]``, each rolled at its end; before
    ``road_until`` the hero is on the road, so not there."""
    from app.apps.rpg.rules.undertakings import peace

    for name in peace.due(work.simulation, start, end):
        minute = int(peace.rows(work.simulation)[name]["try"]["meeting"]["to"])
        work.fold(*peace.settle(work.simulation, name, since=start, on_road=minute <= road_until))


def _windows(work: _Working, start: int, end: int, road_until: int = 0) -> None:
    """Each window in the piece at its own minute, one at a time on the world as the one before left it
    (undertakings.md, section 11). A window waited on, or put off, moves; one settled leaves the list. Before
    ``road_until`` the hero is on the road, at no place, whatever the turn has recorded as where they arrive."""
    from app.apps.rpg.rules.undertakings import day as undertakings
    from app.apps.rpg.rules.undertakings.window import settle

    seen: set[tuple[int, str]] = set()
    while (found := undertakings.window_due(work.simulation, before=start, after=end)) is not None:
        if found in seen:  # nothing moved it: never settle the same window twice
            break
        seen.add(found)
        minute, undertaking_id = found
        work.fold(settle(work.simulation, undertaking_id, minute, since=start, on_road=minute < road_until))


def _causal(work: _Working, start: int, end: int) -> tuple[dict[str, Any], list[str]]:
    """The causal runtime's ticks at the calendar's hours inside the segment ``(start, end]``, each keyed by its hour,
    folded as one ``WorldTicked``; its last receipt and the events raised."""
    minute_of = routines.MINUTES_PER_DAY
    ticks = sorted(day * minute_of + hour * 60 for day in range(start // minute_of, end // minute_of + 1)
                   for hour in causal_hours(work.simulation, day) if start < day * minute_of + hour * 60 <= end)
    sections: dict[str, Any] = {}
    runtime: dict[str, Any] = {}
    events: list[str] = []
    receipt: dict[str, Any] = {}
    for minute in ticks:
        ticking = {**work.document, "runtime_state": {**_d(_sections.runtime_state_of(work.document)), **runtime},
                   "simulation_state": {**work.simulation, **sections}}
        hour = minute // 60
        receipt = causal_tick(ticking, turn_key=f"causal:{hour // 24}:{hour % 24}", turn=0, hour=hour) or {}
        if not receipt.get("applied"):
            break
        sections.update(receipt.pop("simulation"))
        runtime.update(receipt.pop("runtime"))
        events += [str(event) for event in receipt.get("event_ids") or ()]
    if sections or runtime:
        work.fold([WorldTicked(simulation=sections, runtime=runtime, summary={
            "minutes": end - start, "tick": receipt.get("tick"), "event_ids": events})])
    return receipt, events


def world_tick(
    document: Mapping[str, Any],
    *,
    minutes: int,
    turn_key: str,
    on_road: int = 0,
    away: bool = False,
    facts: FactPass | None = None,
    ahead: Ahead | None = None,
) -> tuple[list[StateChange], dict[str, Any], list[str]]:
    """The world's changes for this turn, the causal runtime's receipt ({} for a world without one), and what the
    hero sees of it (people coming and going, and word of the world's pressures turning).

    The day scheduler (politics.md, section 10): the turn's interval ``(before, after]`` is cut at each midnight it
    crosses, and the world runs one segment at a time against a working copy, never the turn-start document. For each
    segment, its minutes: the clock, the world's people and who is present (one ``WorldTicked``), the law's tick and
    stale trips, then the causal runtime at the calendar's hours (a second ``WorldTicked``). At each midnight crossed
    above ``day_turned``, the political close of the day ending there (``politics/day.close``: legitimacy, announcements,
    sittings), then ``DayBegan`` and the day's turn-over: goals, the story's clocks, wages, the economy, animals.
    So a long turn gives the world that the same days lived one at a time would. ``on_road``: how many of the turn's
    first minutes were a journey's, when the hero is on the road and not yet where the turn has them arrive (read by
    other people's windows, undertakings.md, section 11). ``facts``: the turn's pass over its facts, holding them as the
    turn found them and its changes so far; each day's passes are run on it, and the turn's last one after. ``ahead``: the turn's
    look at the floods and wildfires to come (living-nature.md, 4.2), made from the campaign as the turn found it.
    """
    if minutes <= 0:
        return [], {}, []
    work = _Working(document, facts)
    ahead = ahead or Ahead(document)
    start = work.simulation
    before = clock_minute(document)
    after = before + minutes
    here_at_start = routines.hero_location(start)
    last_at, present_at_start = routines.present_now(start)
    mark = _sections.day_turned_of(_sections.runtime_state_of(document))
    turned = mark if isinstance(mark, int) and not isinstance(mark, bool) else before // routines.MINUTES_PER_DAY
    per_day = routines.MINUTES_PER_DAY
    cuts = [before, *(day * per_day for day in range(before // per_day + 1, after // per_day + 1) if day * per_day < after),
            after]
    moved: dict[str, Any] = {}
    receipt: dict[str, Any] = {}
    events: list[str] = []
    notices: list[str] = []  # health's fixed lines, kept apart from what a narrator retells
    grave_from: int | None = None  # the first minute a grave stage began for one the turn may stop for
    for segment_start, segment_end in zip(cuts, cuts[1:]):
        # the segment's end: the clock (the regions' skies checkpointed there, Q-298), people, who is present
        environment = advance_environment_time(_environment(work.document), elapsed_minutes=segment_end - segment_start,
                                               regions=weather.regions_to_keep(work.simulation))
        people, went = _people(work.document, environment)
        moved.update(went)
        work.fold([*people, WorldTicked(simulation={"environment": environment},
                                        summary={"minutes": segment_end - segment_start})])
        # the law carries out what its witnesses decided, and keeps its week (crime-and-law.md, 7, 8)
        from app.apps.rpg.rules.crime.tick import law_tick
        from app.apps.rpg.rules.intrigue import hiding, overhearing
        from app.apps.rpg.rules.passage import lapse

        work.fold(*law_tick(work.simulation, before=segment_start, after=segment_end,
                            turn=_sections.turn_count_of(document), road_until=before + max(0, on_road) if on_road else 0,
                            pending=people))
        # whoever came while the hero hid looks once (stealth-and-intrigue.md, 10)
        work.fold(*hiding.arrivals(work.simulation, before=segment_start, after=segment_end))
        from app.apps.rpg.rules.intrigue import captives_day as captivity

        work.fold(*captivity.let_go(work.simulation, after=segment_end))  # a helper out of a law's cells at eight (14)
        work.fold(overhearing.day_over(work.simulation, minute=segment_end))  # whom they listened to, for the day (12)
        from app.apps.rpg.rules.undertakings import day as undertakings

        work.fold(undertakings.wake(work.simulation, (segment_end - 1) // per_day))  # the hero's settlement (4)
        from app.apps.rpg.rules.undertakings.finding import noticed

        taken = undertakings.steps_due(work.simulation, before=segment_start, after=segment_end)  # (section 11)
        work.fold(taken, noticed(work.simulation, taken))  # what the hero saw of it is told (section 8)
        _windows(work, segment_start, segment_end, road_until=before + max(0, on_road))
        _peace_hours(work, segment_start, segment_end, road_until=before + max(0, on_road))
        work.fold(undertakings.others_due(work.simulation, before=segment_start, after=segment_end))  # others' law
        from app.apps.rpg.rules.belief.day import segment as belief_segment

        work.fold(*belief_segment(work.simulation, before=segment_start, after=segment_end))  # sanctuary, lapses (belief)
        from app.apps.rpg.rules.crime.curfew import out_after_curfew

        work.fold(out_after_curfew(work.simulation, minute=segment_end))  # out under a curfew (politics.md, 8)
        from app.apps.rpg.rules.word.day import segment as word_segment

        work.fold(*word_segment(work.simulation, before=segment_start, after=segment_end))  # held word (news, 13)
        work.fold(*lapse(work.simulation, after=segment_end))  # a stale trip closes (travel-modes.md, section 10)
        from app.apps.rpg.rules.health.day import segment as health_segment

        ill = health_segment(work.simulation, before=segment_start, after=segment_end,  # (disease-and-medicine.md, 10)
                             road_until=before + max(0, on_road), away=away)
        work.fold(ill.changes, ill.lines)
        notices += ill.notices
        grave_from = ill.grave_from if grave_from is None else grave_from
        from app.apps.rpg.rules.nature.staying import segment as staying_segment

        work.fold(*staying_segment(work.simulation, before=segment_start, after=segment_end,  # (living-nature.md, 4.4)
                                   road_until=before + max(0, on_road), away=away))
        ticked, raised = _causal(work, segment_start, segment_end)
        receipt = ticked or receipt  # the turn's last tick's receipt
        events += raised
        if segment_end % per_day == 0 and segment_end // per_day > turned:  # a midnight: the day turns over, once
            turned = segment_end // per_day
            # the close of the day that ends here, then the next day's turn-over: one guarded unit (section 10)
            from app.apps.rpg.rules.politics.day import close

            hero_at = "" if segment_end < before + max(0, on_road) else None
            sat, told = close(work.simulation, day=turned - 1, hero_at=hero_at)
            work.fold(sat, told)
            _public_lots(work, sat)
            from app.apps.rpg.rules.belief.day import prune as belief_prune

            work.fold(belief_prune(work.simulation, day=turned))  # the belief section's bounds (belief, 15)
            work.fold([DayBegan(day=turned)])
            _turn_over(work, turned, hero_at=hero_at, ahead=ahead)
            if not away:  # the hero's animal eats, mends and trusts; what they were winning moves on (living-nature.md, 5)
                work.fold(*animals.day(work.simulation, turned, hero_at=hero_at))
            from app.apps.rpg.rules.places.known import learned

            work.fold(learned(start, work.simulation, work.changes, hero_at))  # (building-and-places.md, 3.5)
    work.fold(*animals.comes_along(work.simulation))  # where the hero's animal is, now the turn's moves are made (5.3)
    seen: list[str] = []
    final = work.simulation
    at, present = routines.present_now(final)
    if here_at_start and at == here_at_start == last_at and present != present_at_start:
        from app.apps.rpg.rules.intrigue.captives import unknown_place

        world = _d(_sections.world_model_of(final))
        if any(_d(_d(world.get("npcs")).get(npc)).get("light") is True for npc in present if npc not in present_at_start):
            # Made people written while the hero stood here were here already: they are found, and never arrive
            # ("24 traders come and set up here", in the middle of a fight).
            stood = routines.whereabouts(start, before)
            present_at_start = [*present_at_start, *(npc for npc in present if npc not in present_at_start
                                                     and npc in stood and stood[npc].location_id == at)]
        seen = routines.comings_and_goings(world, present_at_start, present, moved, unknown_place(final))
    seen = [*seen, *work.lines]
    if events:
        place = _d(_d(_d(_sections.world_model_of(final)).get("locations")).get(routines.hero_location(final)))
        seen = [*seen, *_word(events, _d(final.get("causal_world_runtime")), str(place.get("region_id") or ""))]
    receipt.pop("simulation", None)
    receipt.pop("runtime", None)
    if receipt:
        receipt["event_ids"] = events
    if notices or grave_from is not None:  # handed to the turn, which takes it out of the receipt
        receipt["health"] = {"notices": notices, "grave_from": grave_from}
    return work.changes, receipt, seen


__all__ = ["CAUSAL_TICKS_PER_DAY", "causal_hours", "clock_minute", "world_tick"]
