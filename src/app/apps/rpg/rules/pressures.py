"""The world's pressures, and what the hero does to them (RQ-5.4; docs/rpg/design/quests.md).

A pressure (the causal runtime's: danger on the roads, a failing ward) rises by itself each tick. Its ``levers`` say
what pushes it back: ``defeat:<creature id>`` for each such creature felled, ``quest:<quest id>`` when that quest is
completed; each moves the severity by its amount (``lower`` or ``raise``). When a pressure runs high (at least
``PRESSURE_QUEST_SEVERITY``), a person whose work fits (a guard, a captain, a guild's) who is with the hero offers a
quest against it, one at a time (the hero's own region's first): defeat its creatures, then report back. And a
dangerous road is dangerous: a journey to a place where no one lives, in a region whose pressure has creatures, may
meet one of them (``road_encounter``; encounters.md). Pure: it returns the changes.
"""
from __future__ import annotations

import math
import re
from typing import Any, Callable, Iterable, Mapping, Sequence

from app.apps.rpg.rules import broker_world as brokers_world, currency as _currency
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    FactSet, PressuresMoved, PushApplied, QuestOffered, QuestStatusChanged, StateChange,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.consequences import fact_effects
from app.apps.rpg.rules.ecology import compose_encounter, lives_at
from app.apps.rpg.rules.later import changed_by
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.quest.progress import victories
from app.apps.rpg.rules.ranks import one_named
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.foundation.state import access as _sections, broker_record as brokers_state
from app.apps.rpg.foundation.state.reads import region_of as _region
from app.apps.rpg.foundation.state.broker_record import live_of, open_rows_of

# The causal runtime's pull: (the runtime, each pressure's pull) -> (the runtime as it leaves it, its event or None).
Pull = Callable[[Mapping[str, Any], Mapping[str, float]], tuple[dict[str, Any], Any]]
# The same with its cause: the hero's deeds ("hero"), or others who took a broker's hunt ("others").
CausedPull = Callable[[Mapping[str, Any], Mapping[str, float], str], tuple[dict[str, Any], Any]]
PRESSURE_QUEST_SEVERITY = 60.0
PRESSURE_QUEST_REWARD = 100  # a pressure quest pays this, in internal units (10 silver where coins are medieval)
PRESSURE_QUEST_EVERY = 24 * 60  # the world's troubles raise a new side quest a day after the last ended, at most
HUNT_EASES = 20.0  # a pressure quest's hunt pushes its pressure back by at least this much
UNIQUE = {"boss", "legendary", "mythic", "extreme", "deadly"}  # a world's boss is no side quest's quarry
_FITTING = re.compile(r"\b(guard|guards|captain|watch|warden|guild|registrar|elder|mayor|sheriff|ranger|marshal)\b")
_OPEN = {"available", "active", "inactive", "awaiting_chapter"}  # a quest set aside is still open
ENCOUNTER_FLOOR = 40.0  # above this severity a region's roads hold danger: the chance is the severity above it, in %
# The region dimensions a pressure bears on (the causal runtime's), and how hard a trouble presses when a world starts,
# in the words World Forge chooses from: simmering stays below the danger floor, pressing and boiling are above it.
REGION_DIMENSIONS: tuple[str, ...] = ("political_stability", "trade_access", "resource_access", "population_index")
INTENSITIES: dict[str, float] = {"simmering": 30.0, "pressing": 50.0, "boiling": 65.0}


def causal_runtime(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(simulation.get("causal_world_runtime"))


def planned_pressures(runtime: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(runtime.get("pressure_plan")).get("pressures")) if _s(_d(row).get("pressure_id"))]


def severity_of(runtime: Mapping[str, Any], pressure_id: str) -> float:
    cell = _d(_d(_d(runtime.get("state")).get("cells")).get(pressure_id))
    return float(_d(cell.get("values")).get("pressure_severity") or 0)


def _amount(lever: Mapping[str, Any]) -> float:
    return float(lever.get("amount") or 0) * (1 if _s(lever.get("effect")) == "raise" else -1)


def lever_pulls(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, pull: CausedPull
                ) -> tuple[list[StateChange], list[str]]:
    """The pressures this turn's deeds moved, and how to say it: creatures felled push back the pressure of the region
    they fell in (a wolf killed in one march does not make another's roads safe), a quest completed its own.
    ``pull(runtime, pulls, cause)`` moves them in the causal runtime (``world.causal_runtime.pull_levers``, the
    turn's to give: the rules read the world's state, they do not run it). First, the hunts others took from a
    broker's board push their pressures back, with their own cause (guilds-and-fixers.md, 7): each pending push is
    marked applied whether or not it moved anything, so none is tried twice; the hero's pull builds on theirs."""
    runtime = causal_runtime(simulation)
    pressures = planned_pressures(runtime)
    names = {_s(row["pressure_id"]): _s(row.get("name")) or _s(row["pressure_id"]) for row in pressures}
    changes, lines, runtime = _others_pushes(simulation, runtime, names, pull)
    if not pressures:
        return changes, lines
    world_model = _d(_sections.world_model_of(simulation))
    here = _region(world_model, routines.hero_location(simulation))
    felled = victories(applied)
    completed = {change.quest_id for change in applied
                 if isinstance(change, QuestStatusChanged) and change.status == "completed"}
    pulls: dict[str, float] = {}
    for pressure in pressures:
        for lever in map(_d, _l(pressure.get("levers"))):
            kind, _, subject = _s(lever.get("action")).partition(":")
            local = pressure_region(world_model, pressure) in {here, ""}
            times = (felled.get(subject, 0) if kind == "defeat" and local
                     else int(subject in completed) if kind == "quest" else 0)  # "fact:" levers: ``fact_pulls``
            if times:
                key = _s(pressure["pressure_id"])
                pulls[key] = pulls.get(key, 0.0) + _amount(lever) * times
    moved, event = pull(runtime, pulls, "hero")
    if event is None:
        return changes, lines
    return ([*changes, PressuresMoved(moves=_moves(runtime, moved, pulls), runtime=moved, cause=event.event_id)],
            [*lines, *_hero_lines(pressures, moved, pulls)])


def _moves(runtime: Mapping[str, Any], moved: Mapping[str, Any], pulls: Mapping[str, float]) -> list[dict[str, Any]]:
    return [{"pressure_id": key, "severity_before": severity_of(runtime, key), "severity_after": severity_of(moved, key)}
            for key in sorted(pulls)]


class PressureLine(str):
    """A line saying which way a deed or a fact moved a pressure ("Danger on the roads: it eases."), with the pressure
    and by how much, so a turn that moves one several times says it once (``said_once``)."""

    pressure_id: str
    name: str
    delta: float
    over: bool

    def __new__(cls, pressure_id: str, name: str, delta: float, over: bool = False) -> "PressureLine":
        said = "it grows worse" if delta > 0 else "it is nearly over" if over else "it eases"
        line = super().__new__(cls, f"{name}: {said}.")
        line.pressure_id, line.name, line.delta, line.over = pressure_id, name, delta, over
        return line

    def __getnewargs__(self) -> tuple[Any, ...]:  # a copy is made as the line was, not from its text
        return self.pressure_id, self.name, self.delta, self.over


def said_once(lines: Sequence[str]) -> list[str]:
    """A turn's lines with each pressure's moves told as the one they come to, where the first of them stood: a quest's
    end and the facts it leaves can both pull on the same pressure, and "it grows worse" beside "it eases" is no news.
    Moves that cancel out are not told."""
    of: dict[str, list[PressureLine]] = {}
    for line in lines:
        if isinstance(line, PressureLine):
            of.setdefault(line.pressure_id, []).append(line)
    told: list[str] = []
    for line in lines:
        if not isinstance(line, PressureLine):
            told.append(line)
        elif rows := of.pop(line.pressure_id, []):
            delta = sum(row.delta for row in rows)
            if delta:
                told.append(PressureLine(line.pressure_id, line.name, delta, over=delta < 0 and rows[-1].over))
    return told


def _hero_lines(pressures: Sequence[Mapping[str, Any]], moved: Mapping[str, Any], pulls: Mapping[str, float]
                ) -> list[str]:
    """How the hero is told of what their deeds did to the pressures."""
    rows = {_s(row["pressure_id"]): row for row in pressures}
    lines: list[str] = []
    for key, delta in sorted(pulls.items()):
        name, over = _s(rows[key].get("name")) or key, float(rows[key].get("resolution_threshold") or 15)
        lines.append(PressureLine(key, name, delta, over=severity_of(moved, key) <= over and delta < 0))
    return lines


OTHERS_CAUSE = "others"  # a hunt others took from a broker's board (guilds-and-fixers.md, 7)


def _others_pushes(simulation: Mapping[str, Any], runtime: dict[str, Any], names: Mapping[str, str],
                   pull: CausedPull) -> tuple[list[StateChange], list[str], dict[str, Any]]:
    """The pending pushes of hunts others took: one pull for them all, with their own cause, and ``PushApplied`` for
    every one read; the runtime after their pull, for the hero's to build on."""
    pending = [(opportunity_id, _d(row.get("push"))) for opportunity_id, row
               in sorted(brokers_state.opportunities(simulation).items()) if _d(row.get("push")).get("pending") is True]
    if not pending:
        return [], [], runtime
    changes: list[StateChange] = [PushApplied(opportunity_id=opportunity_id) for opportunity_id, _ in pending]
    pulls: dict[str, float] = {}
    for _, push in pending:
        key = _s(push.get("pressure_id"))
        if key in names:
            pulls[key] = pulls.get(key, 0.0) - float(push.get("amount") or 0)
    moved, event = pull(runtime, pulls, OTHERS_CAUSE) if pulls else (runtime, None)
    if event is None:
        return changes, [], runtime
    moves = _moves(runtime, moved, pulls)
    lines = [f"{names[key]}: others have been at it; it eases." for key in sorted(pulls)]
    return [*changes, PressuresMoved(moves=moves, runtime=moved, cause=OTHERS_CAUSE)], lines, moved


FACT_EFFECT_CAUSE = "fact_effect"  # a pressure moved by a fact effect (main-story.md, State section)


def effect_cause(source: Mapping[str, Any]) -> str:
    """A ``pressure`` fact effect's cause, with its provenance: ``fact_effect`` for a world's own effect,
    ``fact_effect|<quest id>|<thread id>`` for one a package (an act's: with its thread) wrote."""
    quest_id, thread_id = _s(_d(source).get("quest_id")), _s(_d(source).get("thread_id"))
    return "|".join(part for part in (FACT_EFFECT_CAUSE, quest_id, thread_id) if part) if quest_id else FACT_EFFECT_CAUSE


def cause_source(cause: str) -> dict[str, str]:
    """What :func:`effect_cause` wrote: the quest and thread a fact effect's move came from ({} for none)."""
    parts = _s(cause).split("|")
    if parts[0] != FACT_EFFECT_CAUSE or len(parts) < 2:
        return {}
    return {"quest_id": parts[1], **({"thread_id": parts[2]} if len(parts) > 2 and parts[2] else {})}


def fact_pulls(simulation: Mapping[str, Any], since: Sequence[StateChange], *, before: Mapping[str, Mapping[str, Any]],
               after: Mapping[str, Mapping[str, Any]], known: Callable[[Iterable[str]], bool], pull: CausedPull
               ) -> tuple[list[StateChange], list[str]]:
    """What the facts changed in one moment of a pass do to the pressures (delayed-consequences.md, 3; ``FactPass``): the
    ``fact:`` levers first ("fact:<id>" pulls on any new value, "fact:<id>=<value>" on one), then the ``pressure``
    fact effects whose condition came to hold (main-story.md, State section), each with the cause ``fact_effect`` and
    its package's source. ``since``: that moment's changes; ``before`` and ``after``: the facts as it found and left
    them, so a value written again moves nothing. A line is said only to a hero who knew the facts that moved it as
    they were (``known``)."""
    runtime = causal_runtime(simulation)
    pressures = planned_pressures(runtime)
    if not pressures:
        return [], []
    names = {_s(row["pressure_id"]): _s(row.get("name")) or _s(row["pressure_id"]) for row in pressures}
    changes: list[StateChange] = []
    lines: list[str] = []
    picture = {str(fact): {"value": _d(row).get("value")} for fact, row in before.items()}
    written = [(change.fact_id, str(change.value)) for change in since
               if isinstance(change, FactSet) and changed_by(change, picture)]
    pulls: dict[str, float] = {}
    told: dict[str, bool] = {}
    for pressure in pressures:
        for lever in map(_d, _l(pressure.get("levers"))):
            kind, _, subject = _s(lever.get("action")).partition(":")
            fact, _, value = subject.partition("=")
            if kind == "fact" and any(row[0] == fact and (not value or row[1] == value) for row in written):
                key = _s(pressure["pressure_id"])
                pulls[key] = pulls.get(key, 0.0) + _amount(lever)
                told[key] = told.get(key, True) and known([fact])
    moved, event = pull(runtime, pulls, "hero")
    if event is not None:
        changes.append(PressuresMoved(moves=_moves(runtime, moved, pulls), runtime=moved, cause=event.event_id))
        lines += _hero_lines(pressures, moved, {key: delta for key, delta in pulls.items() if told[key]})
        runtime = moved
    by_cause: dict[str, dict[str, float]] = {}
    unknown: set[tuple[str, str]] = set()
    for row in fact_effects(simulation):
        effect, when = _d(row.get("pressure")), _d(row.get("when"))
        holds = all(fact in after and _d(after[fact]).get("value") == value for fact, value in when.items())
        held = all(fact in before and _d(before[fact]).get("value") == value for fact, value in when.items())
        if not effect or not when or not holds or held or _s(effect.get("id")) not in names:
            continue
        cause = effect_cause(_d(row.get("source")))
        moves = by_cause.setdefault(cause, {})
        moves[_s(effect["id"])] = moves.get(_s(effect["id"]), 0.0) + float(effect.get("delta") or 0)
        if not known(when):
            unknown.add((cause, _s(effect["id"])))
    for cause, moves in sorted(by_cause.items()):
        moved, event = pull(runtime, moves, cause)
        if event is None:
            continue
        changes.append(PressuresMoved(moves=_moves(runtime, moved, moves), runtime=moved, cause=cause))
        lines += [PressureLine(key, names[key], delta) for key, delta in sorted(moves.items())
                  if (cause, key) not in unknown]
        runtime = moved
    return changes, lines


def escalated(simulation: Mapping[str, Any], pressure_id: str) -> bool:
    """Whether a pressure has escalated: its severity at or above its escalation threshold, or the world says so."""
    runtime = causal_runtime(simulation)
    row = next((row for row in planned_pressures(runtime) if _s(row["pressure_id"]) == pressure_id), None)
    if row is None:
        return False
    status = _s(_d(runtime.get("pressure_statuses")).get(pressure_id))
    threshold = float(row["escalation_threshold"]) if row.get("escalation_threshold") is not None else 101.0
    return status == "escalated" or severity_of(runtime, pressure_id) >= threshold


def escalated_in_region(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether a pressure of ``region_id`` has escalated (a person there is worried: real-people.md, 2)."""
    world_model = _d(_sections.world_model_of(simulation))
    return bool(region_id) and any(pressure_region(world_model, pressure) == region_id
                                   and escalated(simulation, _s(pressure["pressure_id"]))
                                   for pressure in planned_pressures(causal_runtime(simulation)))


def last_move_source(simulation: Mapping[str, Any], pressure_id: str) -> dict[str, str]:
    """The source of the last event that moved a pressure (main-story.md, 7): a fact effect a package wrote gives its
    quest and thread; the world's own tick, the hero's levers or a world's effect give none."""
    events = [_d(event) for event in _l(causal_runtime(simulation).get("events"))]
    for event in reversed(events):
        # An event moved this turn still holds its deltas as a tuple (``pull_levers``); a saved one, as a list.
        deltas = event.get("deltas")
        if any(_s(_d(delta).get("target_id")) == pressure_id for delta in (deltas if isinstance(deltas, (list, tuple)) else ())):
            return cause_source(_s(_d(event.get("payload")).get("cause"))) if _s(event.get("event_type")) == "lever_pulled" else {}
    return {}


def plural(name: str) -> str:
    """More than one of a kind, as a count is followed by it: "3 Hushed Choirs" of "The Hushed Choir"."""
    name = name[4:] if name[:4].casefold() == "the " else name
    if one_named(name) != name:  # its lore names them all already ("Glass Wasps")
        return name
    kind, of, where = name.partition(" of ")  # "Boneworms of the Haulage Road"
    if kind.endswith("f"):
        return kind[:-1] + "ves" + of + where
    return kind + ("es" if kind.endswith(("s", "x", "ch", "sh")) else "s") + of + where


def pressure_region(world_model: Mapping[str, Any], pressure: Mapping[str, Any]) -> str:
    authored = {_s(_d(row).get("pressure_id")): _s(_d(row).get("region_id")) for row in _l(world_model.get("pressures"))}
    return authored.get(_s(pressure.get("pressure_id"))) or _s(_d(pressure.get("next_tick_delta")).get("target_id"))


def creature_regions(simulation: Mapping[str, Any]) -> dict[str, frozenset[str]]:
    """The regions the world's pressures send each creature into: those whose pressure has a lever asking for it to be
    defeated (enemies.md 16: such a creature lives there, whatever its kind)."""
    world_model = _d(_sections.world_model_of(simulation))
    sent: dict[str, set[str]] = {}
    for pressure in planned_pressures(causal_runtime(simulation)):
        region = pressure_region(world_model, pressure)
        for lever in map(_d, _l(pressure.get("levers"))):
            kind, _, subject = _s(lever.get("action")).partition(":")
            creature = campaign_creature_definition(simulation, subject) if kind == "defeat" and subject else None
            if region and creature:
                sent.setdefault(_s(creature.get("definition_id")) or subject, set()).add(region)
    return {key: frozenset(regions) for key, regions in sorted(sent.items())}


def _pressure_rows(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")) if _s(_d(row).get("pressure_id"))]


def _hunt_open(simulation: Mapping[str, Any]) -> bool:
    """Whether a pressure hunt is open anywhere in the world: a quest row, or an opportunity a broker listed or a hero
    holds (guilds-and-fixers.md, 7), each counted once."""

    return bool(live_of(simulation, "pressure")) or any(
        _s(row.get("status")) in _OPEN for row in open_rows_of(simulation, "pressure"))


def _last_ended(simulation: Mapping[str, Any]) -> int | None:
    """When the last pressure hunt ended (or was offered, for a row that never ended), by row or registry."""
    rows = [int(quest.get("ended_at_minute") or quest.get("offered_at_minute") or 0)
            for quest in _pressure_rows(simulation)]
    rows += [int(row.get("ended_minute") or int(row.get("ended_day") or 0) * routines.MINUTES_PER_DAY)
             for row in brokers_state.opportunities(simulation).values()
             if row.get("source") == "pressure" and row.get("state") in {"done", "gone"}]
    return max(rows, default=None)


def _hunt(simulation: Mapping[str, Any], pressure: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """A pressure's hunt that fits the hero: the strongest of its creatures below their level, else one of it (none:
    no hunt yet); never the world's boss; only one the hero can meet, that lives somewhere of the world (enemies.md,
    2)."""
    world_model = _d(_sections.world_model_of(simulation))
    hunts: list[tuple[dict[str, Any], Any]] = [
        (lever, campaign_creature_definition(simulation, _s(lever.get("action")).partition(":")[2]))
        for lever in map(_d, _l(pressure.get("levers")))
        if _s(lever.get("action")).startswith("defeat:") and _amount(lever) < 0]
    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
    places = sorted(open_places(world_model))
    hunts = sorted(((lever, creature) for lever, creature in hunts if creature
                    and _s(creature.get("threat")).casefold() not in UNIQUE
                    and int(creature.get("level") or 1) <= level
                    and any(lives_at(simulation, creature, place) for place in places)),
                   key=lambda hunt: int(hunt[1].get("level") or 1))
    weaker = [hunt for hunt in hunts if int(hunt[1].get("level") or 1) < level]
    return (weaker or hunts)[-1] if hunts else None


def open_hunts(simulation: Mapping[str, Any], day: int, *, now: int | None = None,
               region_first: str = "") -> list[dict[str, Any]]:
    """The pressure hunts that may open on ``day`` (guilds-and-fixers.md, 7): each high pressure not resolved, with
    its hunt; none while a hunt is open anywhere in the world (rows and registry), nor within a day of the last
    ending. ``region_first``'s pressure first, then the most severe."""
    runtime = causal_runtime(simulation)
    world_model = _d(_sections.world_model_of(simulation))
    if not planned_pressures(runtime) or _hunt_open(simulation):
        return []
    minute = day * routines.MINUTES_PER_DAY if now is None else now
    last = _last_ended(simulation)
    # A day from when the last one ended (the playtest: the captain, paying for one, asked for the next in a breath).
    if last is not None and minute - last < PRESSURE_QUEST_EVERY:
        return []
    statuses = _d(runtime.get("pressure_statuses"))
    rows = _pressure_rows(simulation)
    ordered = sorted(planned_pressures(runtime), key=lambda row: (pressure_region(world_model, row) != region_first,
                                                                  -severity_of(runtime, _s(row["pressure_id"]))))
    out = []
    for pressure in ordered:
        pressure_id = _s(pressure["pressure_id"])
        if (_s(statuses.get(pressure_id)) or "active") == "resolved" or severity_of(runtime, pressure_id) < PRESSURE_QUEST_SEVERITY:
            continue
        hunt = _hunt(simulation, pressure)
        if hunt is None:
            continue
        lever, creature = hunt
        creature_id = _s(lever["action"]).partition(":")[2]
        count = min(3, max(1, math.ceil(HUNT_EASES / abs(_amount(lever)))))
        creature_name = _s(creature.get("name")) or creature_id
        out.append({"pressure_id": pressure_id, "creature_id": creature_id, "count": count,
                    "level": int(creature.get("level") or 1), "region": pressure_region(world_model, pressure),
                    "title": _s(pressure.get("name")) or pressure_id, "summary": _s(pressure.get("summary")),
                    "hunted": creature_name if count == 1 else f"{count} {plural(creature_name)}",
                    "ease": abs(_amount(lever)) * count,
                    "number": 1 + sum(1 for quest in rows if _s(quest.get("pressure_id")) == pressure_id)})
    return out


def pressure_regions(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Each of the world's pressures with the region it presses on, by id."""
    world_model = _d(_sections.world_model_of(simulation))
    return sorted((_s(row["pressure_id"]), pressure_region(world_model, row)) for row in planned_pressures(causal_runtime(simulation)))


def pressure_holds(simulation: Mapping[str, Any], pressure_id: str) -> bool:
    """Whether a pressure still presses hard enough to raise a hunt: not resolved, at the hunt's severity."""
    runtime = causal_runtime(simulation)
    status = _s(_d(runtime.get("pressure_statuses")).get(pressure_id)) or "active"
    return status != "resolved" and severity_of(runtime, pressure_id) >= PRESSURE_QUEST_SEVERITY


def hunt_steps(hunt: Mapping[str, Any], last: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A hunt's steps: its creatures, then ``last`` (a talk with its giver, or a broker's report)."""
    return [{"id": "hunt", "summary": f"Defeat {hunt['hunted']}",
             "all_of": [{"defeat": hunt["creature_id"], "count": hunt["count"]}]}, dict(last)]


def pressure_offers(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A side quest a high pressure raises: offered by a fitting person who is with the hero, one from the world's
    pressures open at a time and at most one a day, the pressure of the hero's region first, else the most severe
    elsewhere. Where a broker serves the hero's region, its hunt is the broker's job instead (guilds-and-fixers.md,
    14)."""
    from app.apps.rpg.rules.economy.livelihood import bounty_payer

    runtime = causal_runtime(simulation)
    world_model = _d(_sections.world_model_of(simulation))
    location = routines.hero_location(simulation)
    here = _region(world_model, location)
    if not here or not planned_pressures(runtime):
        return [], []
    if any(brokers_world.kept(row) and brokers_world.lists_source(row, "pressure")
           and here in brokers_world.served_regions(simulation, row) for row in brokers_world.brokers(simulation)):
        return [], []
    people = _d(world_model.get("npcs"))
    companions = set(routines.companions(simulation))
    present = sorted(set(routines.present_at(simulation, location, routines.clock(simulation))) - companions)
    from app.apps.rpg.rules.occupation import role_of

    fitting = [npc_id for npc_id in present if npc_id in people and _FITTING.search(role_of(simulation, npc_id).casefold())]
    if not fitting:
        return [], []
    now = routines.clock(simulation)
    for hunt in open_hunts(simulation, now // routines.MINUTES_PER_DAY, now=now, region_first=here):
        giver = fitting[0]
        # A bounty is paid by the treasury of the settlement offering it: one that can't pay offers none
        # (world-economy.md, 13).
        payer, can_pay = bounty_payer(simulation, giver, PRESSURE_QUEST_REWARD)
        if not can_pay:
            return [], []
        pressure_id = hunt["pressure_id"]
        giver_name = _s(_d(people.get(giver)).get("name")) or giver
        quest_id = f"quest:pressure:{pressure_id.removeprefix('pressure:')}:{hunt['number']}"
        steps = hunt_steps(hunt, {"id": "report", "summary": f"Tell {giver_name} it is done", "all_of": [{"talk": giver}]})
        offer = QuestOffered(quest_id=quest_id, npc_id=giver, quest={
            "id": quest_id, "quest_id": quest_id, "title": hunt["title"], "status": "available", "tier": "side",
            "objective": steps[0]["summary"], "hook": hunt["summary"], "rewards": [_currency.say(_sections.world_model_of(simulation), PRESSURE_QUEST_REWARD)],
            "locations": [], "visited_locations": [], "steps": steps, "giver_id": giver, "pressure_id": pressure_id,
            "offered_at_minute": now, "source": "pressure", **({"payer": payer} if payer else {})})
        return [offer], [f'{giver_name} asks for your help: "{hunt["title"]}". {steps[0]["summary"]}.']
    return [], []


def dangerous(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether a pressure of ``region_id`` is above ``ENCOUNTER_FLOOR``: its roads hold danger (encounters.md)."""
    world_model, runtime = _d(_sections.world_model_of(simulation)), causal_runtime(simulation)
    return bool(region_id) and any(
        pressure_region(world_model, pressure) == region_id
        and severity_of(runtime, _s(pressure["pressure_id"])) > ENCOUNTER_FLOOR for pressure in planned_pressures(runtime))


def road_encounter(simulation: Mapping[str, Any], *, turn_key: str) -> dict[str, Any]:
    """The encounter that bars the hero's way where they have just arrived, or ``{}``: only where no one lives, in a
    region whose pressure is above ``ENCOUNTER_FLOOR``, on a seeded chance of the severity above it; composed
    (``ecology.compose_encounter``, enemies.md 15) from the pressure's creatures that live there, no stronger than a
    level above the hero, never the world's boss."""
    from app.apps.rpg.rules.fight_core import deterministic_roll
    from app.apps.rpg.rules.settings import amount

    world_model = _d(_sections.world_model_of(simulation))
    here = routines.hero_location(simulation)
    region = _region(world_model, here)
    if not region or not routines.is_wild(simulation, here):
        return {}
    runtime = causal_runtime(simulation)
    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
    for pressure in planned_pressures(runtime):
        pressure_id = _s(pressure["pressure_id"])
        severity = severity_of(runtime, pressure_id)
        if pressure_region(world_model, pressure) != region or severity <= ENCOUNTER_FLOOR:
            continue
        chance = (severity - ENCOUNTER_FLOOR) * amount(simulation, "road_encounters") // 100  # settings.md
        if deterministic_roll(f"encounter|{pressure_id}|{here}|{turn_key}", 1, 100) > chance:
            continue
        foes = sorted({_s(creature.get("definition_id")) or subject
                       for kind, _, subject in (_s(_d(lever).get("action")).partition(":")
                                                for lever in _l(pressure.get("levers")))
                       if kind == "defeat" and (creature := campaign_creature_definition(simulation, subject))
                       and _s(creature.get("threat")).casefold() not in UNIQUE
                       and int(creature.get("level") or 1) <= level + 1})
        encounter = compose_encounter(simulation, place=here, purpose="road", seed_key=f"{pressure_id}|{turn_key}",
                                      among=foes) if foes else None
        if encounter:
            return encounter
    return {}


__all__ = ["ENCOUNTER_FLOOR", "HUNT_EASES", "PRESSURE_QUEST_REWARD", "PRESSURE_QUEST_SEVERITY", "creature_regions",
           "dangerous",
           "escalated", "escalated_in_region", "lever_pulls", "plural", "pressure_offers", "road_encounter",
           "said_once"]
