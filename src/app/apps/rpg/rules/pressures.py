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
from typing import Any, Callable, Mapping, Sequence

from app.apps.rpg.rules.economy import currency as _currency
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import FactSet, PressuresMoved, QuestOffered, QuestStatusChanged, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.quest.progress import victories
from app.apps.rpg.foundation.state import access as _sections

# The causal runtime's pull: (the runtime, each pressure's pull) -> (the runtime as it leaves it, its event or None).
Pull = Callable[[Mapping[str, Any], Mapping[str, float]], tuple[dict[str, Any], Any]]
PRESSURE_QUEST_SEVERITY = 60.0
PRESSURE_QUEST_REWARD = 100  # a pressure quest pays this, in internal units (10 silver where coins are medieval)
PRESSURE_QUEST_EVERY = 24 * 60  # the world's troubles raise a new side quest a day after the last ended, at most
HUNT_EASES = 20.0  # a pressure quest's hunt pushes its pressure back by at least this much
_UNIQUE = {"boss", "legendary", "mythic", "extreme", "deadly"}  # a world's boss is no side quest's quarry
_FITTING = re.compile(r"\b(guard|guards|captain|watch|warden|guild|registrar|elder|mayor|sheriff|ranger|marshal)\b")
_OPEN = {"available", "active", "inactive", "awaiting_chapter"}  # a quest set aside is still open
ENCOUNTER_FLOOR = 40.0  # above this severity a region's roads hold danger: the chance is the severity above it, in %
# The region dimensions a pressure bears on (the causal runtime's), and how hard a trouble presses when a world starts,
# in the words World Forge chooses from: simmering stays below the danger floor, pressing and boiling are above it.
REGION_DIMENSIONS: tuple[str, ...] = ("political_stability", "trade_access", "resource_access", "population_index")
INTENSITIES: dict[str, float] = {"simmering": 30.0, "pressing": 50.0, "boiling": 65.0}


def _runtime(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(simulation.get("causal_world_runtime"))


def _pressures(runtime: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(runtime.get("pressure_plan")).get("pressures")) if _s(_d(row).get("pressure_id"))]


def _severity(runtime: Mapping[str, Any], pressure_id: str) -> float:
    cell = _d(_d(_d(runtime.get("state")).get("cells")).get(pressure_id))
    return float(_d(cell.get("values")).get("pressure_severity") or 0)


def _amount(lever: Mapping[str, Any]) -> float:
    return float(lever.get("amount") or 0) * (1 if _s(lever.get("effect")) == "raise" else -1)


def lever_pulls(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, pull: Pull
                ) -> tuple[list[StateChange], list[str]]:
    """The pressures this turn's deeds moved, and how to say it: creatures felled push back the pressure of the region
    they fell in (a wolf killed in one march does not make another's roads safe), a quest completed its own.
    ``pull(runtime, pulls)`` moves them in the causal runtime (``world.causal_runtime.pull_levers``, the turn's to
    give: the rules read the world's state, they do not run it)."""
    runtime = _runtime(simulation)
    pressures = _pressures(runtime)
    if not pressures:
        return [], []
    world_model = _d(_sections.world_model_of(simulation))
    here = _region(world_model, routines.hero_location(simulation))
    felled = victories(applied)
    completed = {change.quest_id for change in applied
                 if isinstance(change, QuestStatusChanged) and change.status == "completed"}
    # A fact a decision wrote (rules/consequences.py, EV-1): "fact:<id>" pulls on any value, "fact:<id>=<value>" on one.
    written = {(change.fact_id, str(change.value)) for change in applied if isinstance(change, FactSet)}
    pulls: dict[str, float] = {}
    for pressure in pressures:
        for lever in map(_d, _l(pressure.get("levers"))):
            kind, _, subject = _s(lever.get("action")).partition(":")
            local = _pressure_region(world_model, pressure) in {here, ""}
            fact, _, value = subject.partition("=")
            times = (felled.get(subject, 0) if kind == "defeat" and local
                     else int(subject in completed) if kind == "quest"
                     else int(any(row[0] == fact and (not value or row[1] == value) for row in written))
                     if kind == "fact" else 0)
            if times:
                key = _s(pressure["pressure_id"])
                pulls[key] = pulls.get(key, 0.0) + _amount(lever) * times
    moved, event = pull(runtime, pulls)
    if event is None:
        return [], []
    names = {_s(row["pressure_id"]): _s(row.get("name")) or _s(row["pressure_id"]) for row in pressures}
    thresholds = {_s(row["pressure_id"]): float(row.get("resolution_threshold") or 15) for row in pressures}
    moves, lines = [], []
    for pressure_id, delta in sorted(pulls.items()):
        before, after = _severity(runtime, pressure_id), _severity(moved, pressure_id)
        moves.append({"pressure_id": pressure_id, "severity_before": before, "severity_after": after})
        name = names[pressure_id]
        lines.append(f"{name}: it is nearly over." if after <= thresholds[pressure_id] and delta < 0
                     else f"{name}: it eases." if delta < 0 else f"{name}: it grows worse.")
    return [PressuresMoved(moves=moves, runtime=moved, cause=event.event_id)], lines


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


def fact_effect_pulls(simulation: Mapping[str, Any], applied: Sequence[StateChange], *,
                      pull: Callable[[Mapping[str, Any], Mapping[str, float], str], tuple[dict[str, Any], Any]],
                      held_before: Mapping[str, Any] | None = None) -> tuple[list[StateChange], list[str]]:
    """The ``pressure`` fact effects whose condition came to hold this turn (main-story.md, State section): each
    moves its pressure once, with the cause ``fact_effect`` and the package's source when a package wrote it.
    ``pull(runtime, pulls, cause)`` moves them (``world.causal_runtime.pull_levers``). ``held_before`` is the
    facts that held before the turn's steps, so a fact written again with the value it had (a repeated failure's
    ``on_failure``) moves nothing; without it, every fact written this turn counts as new."""
    from app.apps.rpg.rules.consequences import fact_effects, world_facts

    written = {change.fact_id for change in applied if isinstance(change, FactSet)}
    if not written:
        return [], []
    runtime = _runtime(simulation)
    names = {_s(row["pressure_id"]): _s(row.get("name")) or _s(row["pressure_id"]) for row in _pressures(runtime)}
    now = world_facts(simulation)
    before = {str(fact): _d(row) for fact, row in held_before.items()} if held_before is not None else {
        fact: row for fact, row in now.items() if fact not in written}
    by_cause: dict[str, dict[str, float]] = {}
    for row in fact_effects(simulation):
        effect, when = _d(row.get("pressure")), _d(row.get("when"))
        holds = all(fact in now and now[fact].get("value") == value for fact, value in when.items())
        held = all(fact in before and before[fact].get("value") == value for fact, value in when.items())
        if not effect or not when or not holds or held or _s(effect.get("id")) not in names:
            continue
        cause = effect_cause(_d(row.get("source")))
        pulls = by_cause.setdefault(cause, {})
        pulls[_s(effect["id"])] = pulls.get(_s(effect["id"]), 0.0) + float(effect.get("delta") or 0)
    changes: list[StateChange] = []
    lines: list[str] = []
    for cause, pulls in sorted(by_cause.items()):
        moved, event = pull(runtime, pulls, cause)
        if event is None:
            continue
        moves = [{"pressure_id": key, "severity_before": _severity(runtime, key), "severity_after": _severity(moved, key)}
                 for key in sorted(pulls)]
        changes.append(PressuresMoved(moves=moves, runtime=moved, cause=cause))
        lines += [f"{names[key]}: it {'grows worse' if delta > 0 else 'eases'}." for key, delta in sorted(pulls.items())]
        runtime = moved
    return changes, lines


def escalated(simulation: Mapping[str, Any], pressure_id: str) -> bool:
    """Whether a pressure has escalated: its severity at or above its escalation threshold, or the world says so."""
    runtime = _runtime(simulation)
    row = next((row for row in _pressures(runtime) if _s(row["pressure_id"]) == pressure_id), None)
    if row is None:
        return False
    status = _s(_d(runtime.get("pressure_statuses")).get(pressure_id))
    threshold = float(row["escalation_threshold"]) if row.get("escalation_threshold") is not None else 101.0
    return status == "escalated" or _severity(runtime, pressure_id) >= threshold


def escalated_in_region(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether a pressure of ``region_id`` has escalated (a person there is worried: real-people.md, 2)."""
    world_model = _d(_sections.world_model_of(simulation))
    return bool(region_id) and any(_pressure_region(world_model, pressure) == region_id
                                   and escalated(simulation, _s(pressure["pressure_id"]))
                                   for pressure in _pressures(_runtime(simulation)))


def last_move_source(simulation: Mapping[str, Any], pressure_id: str) -> dict[str, str]:
    """The source of the last event that moved a pressure (main-story.md, 7): a fact effect a package wrote gives its
    quest and thread; the world's own tick, the hero's levers or a world's effect give none."""
    events = [_d(event) for event in _l(_runtime(simulation).get("events"))]
    for event in reversed(events):
        # An event moved this turn still holds its deltas as a tuple (``pull_levers``); a saved one, as a list.
        deltas = event.get("deltas")
        if any(_s(_d(delta).get("target_id")) == pressure_id for delta in (deltas if isinstance(deltas, (list, tuple)) else ())):
            return cause_source(_s(_d(event.get("payload")).get("cause"))) if _s(event.get("event_type")) == "lever_pulled" else {}
    return {}


def _plural(name: str) -> str:
    if name.endswith("f"):
        return name[:-1] + "ves"
    return name + ("es" if name.endswith(("s", "x", "ch", "sh")) else "s")


def _region(world_model: Mapping[str, Any], location_id: str) -> str:
    return _s(_d(_d(world_model.get("locations")).get(location_id)).get("region_id"))


def _pressure_region(world_model: Mapping[str, Any], pressure: Mapping[str, Any]) -> str:
    authored = {_s(_d(row).get("pressure_id")): _s(_d(row).get("region_id")) for row in _l(world_model.get("pressures"))}
    return authored.get(_s(pressure.get("pressure_id"))) or _s(_d(pressure.get("next_tick_delta")).get("target_id"))


def creature_regions(simulation: Mapping[str, Any]) -> dict[str, frozenset[str]]:
    """The regions the world's pressures send each creature into: those whose pressure has a lever asking for it to be
    defeated (enemies.md 16: such a creature lives there, whatever its kind)."""
    world_model = _d(_sections.world_model_of(simulation))
    sent: dict[str, set[str]] = {}
    for pressure in _pressures(_runtime(simulation)):
        region = _pressure_region(world_model, pressure)
        for lever in map(_d, _l(pressure.get("levers"))):
            kind, _, subject = _s(lever.get("action")).partition(":")
            creature = campaign_creature_definition(simulation, subject) if kind == "defeat" and subject else None
            if region and creature:
                sent.setdefault(_s(creature.get("definition_id")) or subject, set()).add(region)
    return {key: frozenset(regions) for key, regions in sorted(sent.items())}


def pressure_offers(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A side quest a high pressure raises: offered by a fitting person who is with the hero, one from the world's
    pressures open at a time and at most one a day, the pressure of the hero's region first, else the most severe
    elsewhere."""
    from app.apps.rpg.rules.economy.livelihood import bounty_payer

    runtime = _runtime(simulation)
    world_model = _d(_sections.world_model_of(simulation))
    location = routines.hero_location(simulation)
    here = _region(world_model, location)
    if not here or not _pressures(runtime):
        return [], []
    quests = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    statuses = _d(runtime.get("pressure_statuses"))
    people = _d(world_model.get("npcs"))
    companions = set(routines.companions(simulation))
    present = sorted(set(routines.present_at(simulation, location, routines.clock(simulation))) - companions)
    fitting = [npc_id for npc_id in present if _FITTING.search(_s(_d(people.get(npc_id)).get("role")).casefold())]
    if not fitting or any(_s(quest.get("pressure_id")) and _s(quest.get("status")) in _OPEN for quest in quests):
        return [], []
    now = routines.clock(simulation)
    # A day from when the last one ended (the playtest: the captain, paying for one, asked for the next in a breath).
    last = max((int(quest.get("ended_at_minute") or quest.get("offered_at_minute") or 0)
                for quest in quests if _s(quest.get("pressure_id"))), default=None)
    if last is not None and now - last < PRESSURE_QUEST_EVERY:
        return [], []
    ordered = sorted(_pressures(runtime), key=lambda row: (_pressure_region(world_model, row) != here,
                                                           -_severity(runtime, _s(row["pressure_id"]))))
    for pressure in ordered:
        pressure_id = _s(pressure["pressure_id"])
        if (_s(statuses.get(pressure_id)) or "active") == "resolved" or _severity(runtime, pressure_id) < PRESSURE_QUEST_SEVERITY:
            continue
        hunts: list[tuple[dict[str, Any], Any]] = [(lever, campaign_creature_definition(simulation, _s(lever.get("action")).partition(":")[2]))
                 for lever in map(_d, _l(pressure.get("levers")))
                 if _s(lever.get("action")).startswith("defeat:") and _amount(lever) < 0]
        # The hunt fits the hero: the strongest of its creatures below their level, else one of it (none: no offer
        # yet); never the world's boss; only one the hero can meet, that lives somewhere of the world (enemies.md, 2).
        from app.apps.rpg.rules.ecology import lives_at

        level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
        places = sorted(_d(world_model.get("locations")))
        hunts = sorted(((lever, creature) for lever, creature in hunts if creature
                        and _s(creature.get("threat")).casefold() not in _UNIQUE
                        and int(creature.get("level") or 1) <= level
                        and any(lives_at(simulation, creature, place) for place in places)),
                       key=lambda hunt: int(hunt[1].get("level") or 1))
        weaker = [hunt for hunt in hunts if int(hunt[1].get("level") or 1) < level]
        if not hunts:
            continue
        giver = fitting[0]
        # A bounty is paid by the treasury of the settlement offering it: one that can't pay offers none
        # (world-economy.md, 13).
        payer, can_pay = bounty_payer(simulation, giver, PRESSURE_QUEST_REWARD)
        if not can_pay:
            return [], []
        lever, creature = (weaker or hunts)[-1]
        creature_id = _s(lever["action"]).partition(":")[2]
        count = min(3, max(1, math.ceil(HUNT_EASES / abs(_amount(lever)))))
        creature_name = _s(creature.get("name")) or creature_id
        hunted = creature_name if count == 1 else f"{count} {_plural(creature_name)}"
        giver_name = _s(_d(people.get(giver)).get("name")) or giver
        title = _s(pressure.get("name")) or pressure_id
        number = 1 + sum(1 for quest in quests if _s(quest.get("pressure_id")) == pressure_id)
        quest_id = f"quest:pressure:{pressure_id.removeprefix('pressure:')}:{number}"
        steps = [{"id": "hunt", "summary": f"Defeat {hunted}", "all_of": [{"defeat": creature_id, "count": count}]},
                 {"id": "report", "summary": f"Tell {giver_name} it is done", "all_of": [{"talk": giver}]}]
        offer = QuestOffered(quest_id=quest_id, npc_id=giver, quest={
            "id": quest_id, "quest_id": quest_id, "title": title, "status": "available", "tier": "side",
            "objective": steps[0]["summary"], "hook": _s(pressure.get("summary")), "rewards": [_currency.say(_sections.world_model_of(simulation), PRESSURE_QUEST_REWARD)],
            "locations": [], "visited_locations": [], "steps": steps, "giver_id": giver, "pressure_id": pressure_id,
            "offered_at_minute": now, "source": "pressure", **({"payer": payer} if payer else {})})
        return [offer], [f'{giver_name} asks for your help: "{title}". {steps[0]["summary"]}.']
    return [], []


def dangerous(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether a pressure of ``region_id`` is above ``ENCOUNTER_FLOOR``: its roads hold danger (encounters.md)."""
    world_model, runtime = _d(_sections.world_model_of(simulation)), _runtime(simulation)
    return bool(region_id) and any(
        _pressure_region(world_model, pressure) == region_id
        and _severity(runtime, _s(pressure["pressure_id"])) > ENCOUNTER_FLOOR for pressure in _pressures(runtime))


def road_encounter(simulation: Mapping[str, Any], *, turn_key: str) -> dict[str, Any]:
    """The encounter that bars the hero's way where they have just arrived, or ``{}``: only where no one lives, in a
    region whose pressure is above ``ENCOUNTER_FLOOR``, on a seeded chance of the severity above it; composed
    (``ecology.compose_encounter``, enemies.md 15) from the pressure's creatures that live there, no stronger than a
    level above the hero, never the world's boss."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.ecology import compose_encounter
    from app.apps.rpg.rules.settings import amount

    world_model = _d(_sections.world_model_of(simulation))
    here = routines.hero_location(simulation)
    region = _region(world_model, here)
    if not region or not routines.is_wild(simulation, here):
        return {}
    runtime = _runtime(simulation)
    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
    for pressure in _pressures(runtime):
        pressure_id = _s(pressure["pressure_id"])
        severity = _severity(runtime, pressure_id)
        if _pressure_region(world_model, pressure) != region or severity <= ENCOUNTER_FLOOR:
            continue
        chance = (severity - ENCOUNTER_FLOOR) * amount(simulation, "road_encounters") // 100  # settings.md
        if deterministic_roll(f"encounter|{pressure_id}|{here}|{turn_key}", 1, 100) > chance:
            continue
        foes = sorted({_s(creature.get("definition_id")) or subject
                       for kind, _, subject in (_s(_d(lever).get("action")).partition(":")
                                                for lever in _l(pressure.get("levers")))
                       if kind == "defeat" and (creature := campaign_creature_definition(simulation, subject))
                       and _s(creature.get("threat")).casefold() not in _UNIQUE
                       and int(creature.get("level") or 1) <= level + 1})
        encounter = compose_encounter(simulation, place=here, purpose="road", seed_key=f"{pressure_id}|{turn_key}",
                                      among=foes) if foes else None
        if encounter:
            return encounter
    return {}


__all__ = ["ENCOUNTER_FLOOR", "HUNT_EASES", "PRESSURE_QUEST_REWARD", "PRESSURE_QUEST_SEVERITY", "creature_regions",
           "dangerous",
           "escalated", "escalated_in_region", "lever_pulls", "pressure_offers", "road_encounter"]
