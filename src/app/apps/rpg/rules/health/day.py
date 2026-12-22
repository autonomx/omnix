"""Health over time (disease-and-medicine.md, sections 3, 4 and 10). Pure.

``segment`` runs in each segment of the world's tick and handles what falls due in the order of the minutes: stages and
immunity, wounds that turn, a waiting companion's nights, injuries mended, deaths, a day in a sick town; and the world's
people who are well again (``outbreaks``). ``tell`` is the turn's last step: it
gives the fixed line that a grave stage has come, and stores that the player was told, without which no death roll is
ever made (Q-747). ``next_roll_at`` is where time away stops short (Q-743)."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    CampaignEnded,
    CompanionDied,
    CompanionOrdered,
    ConditionsChanged,
    StateChange,
)
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import injuries as I
from app.apps.rpg.rules.health import kits, outbreaks, words
from app.apps.rpg.rules.health.effects import HERO, rows_of
from app.apps.rpg.rules.health.kits import DAY

DIED_OF_ILLNESS = "illness"  # the campaign's end, when a Hardcore hero dies of one


@dataclass
class Segment:
    """What a segment did: its changes, the lines the turn tells, the fixed lines no narrator may drop, and the first
    minute a grave stage began for one the turn should stop for."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    grave_from: int | None = None


@dataclass
class _Body:
    actor: str
    name: str
    rows: list[dict[str, Any]]
    waiting: bool
    gone: bool = False
    waits_at: str = ""

    @property
    def hero(self) -> bool:
        return self.actor == HERO

    def says(self, hero: str, other: str) -> str:
        return hero if self.hero else f"{self.name} {other}"


def _bodies(simulation: Mapping[str, Any]) -> list[_Body]:
    from app.apps.rpg.rules.party.members import all_members

    return [_Body(HERO, "", rows_of(simulation), False),
            *(_Body(_s(row.get("npc_id")), _s(row.get("name")) or _s(row.get("npc_id")),
                    [_d(held) for held in row.get("conditions") or ()], bool(_s(row.get("waiting_at"))),
                    waits_at=_s(row.get("waiting_at")))
              for row in all_members(simulation))]


def can_die(simulation: Mapping[str, Any], actor_id: str) -> bool:
    """Whether an illness may kill them (Q-489): a Hardcore hero, or a companion where companions can die; never with
    Sickness off."""
    from app.apps.rpg.rules.combat.stakes import campaign_ended, is_hardcore
    from app.apps.rpg.rules.settings import companions_can_die

    if I.strength(simulation) <= 0:
        return False
    if actor_id == HERO:
        return is_hardcore(dict(simulation)) and not campaign_ended(dict(simulation))
    return companions_can_die(simulation)


def _over_at(row: Mapping[str, Any]) -> int | None:
    """When something that leaves the body's rows, or changes them, is next due; it stays due until it is done."""
    kind = row.get("kind")
    if kind == C.ILLNESS:
        return int(row.get("ends") or 0)
    if kind == C.IMMUNE:
        return int(row.get("until") or 0)
    if kind == I.WOUNDED:
        due = [at for at in (I.festers_at(row), row.get("closed")) if isinstance(at, int)]
        return min(due) if due else None
    return int(row.get("mends") or 0) if kind in I.INJURIES else None


def _passing(simulation: Mapping[str, Any], body: _Body) -> list[int]:
    """The minutes at which something happens once, and is not made up for: stages, deaths, a waiting one's nights."""
    found: list[int] = []
    for course in C.courses(body.rows):
        found += C.boundaries(course)
        if can_die(simulation, body.actor):
            found += [minute for minute, _, _ in C.death_rolls(course)]
    return found


def _next(simulation: Mapping[str, Any], bodies: list[_Body], since: int, until: int) -> int | None:
    due: list[int] = []
    for body in bodies:
        due += [max(at, since) for row in body.rows if (at := _over_at(row)) is not None and at <= until]
        due += [at for at in _passing(simulation, body) if since < at <= until]
        if body.waiting and any(I.open_wound(row) for row in body.rows):
            night = (since // DAY + 1) * DAY
            due += [night] if night <= until else []
    return min(due) if due else None


def _named(simulation: Mapping[str, Any], course: Mapping[str, Any]) -> str:
    """An illness as a warning names it: by its name only once it is known."""
    kind = _s(course.get("illness"))
    return f" with {kits.label(simulation, kind)}" if course.get("known") is True else ""


def _stages(simulation: Mapping[str, Any], body: _Body, now: int, since: int, out: Segment) -> None:
    rows: list[dict[str, Any]] = []
    scars: list[str] = []
    for row in body.rows:
        if row.get("kind") == C.IMMUNE and int(row.get("until") or 0) <= now:
            continue
        if row.get("kind") != C.ILLNESS:
            rows.append(row)
            continue
        if C.stage(row, now) != C.OVER:
            rows.append(row)
            if now > since and not body.waiting:
                out.lines += _turned(simulation, body, row, now)
            continue
        rows.append(C.immunity(simulation, row))
        if row.get("illness") == kits.INFECTION:
            scars.append(kits.INFECTION)
        if row.get("grave") is not None and row.get("told") is None:  # it turned and passed inside one act (section 3)
            named = _named(simulation, row)
            out.notices.append(body.says(f"You were gravely ill{named}; it is over now, and you are well again.",
                                         f"was gravely ill{named}; it is over now, and they are well again."))
        elif not body.waiting:
            out.lines.append(body.says("You are well again.", "is well again."))
    for source in scars:
        rows = I.scarred(rows, source)
    body.rows = rows


def _turned(simulation: Mapping[str, Any], body: _Body, course: Mapping[str, Any], now: int) -> list[str]:
    """What is seen of an illness as it shows; that it turns grave is ``tell``'s to say, that it passes ``_mending``'s."""
    if now == int(course.get("shows") or 0) and C.stage(course, now) == C.SICK:
        how = words.illness(simulation, course, now)
        return [body.says(f"You have fallen ill: you are {how}.", f"has fallen ill: they are {how}.")]
    return []


def _mending(bodies: list[_Body], now: int, out: Segment) -> None:
    """The worst of an illness passing: said after the last death roll, which falls at the same minute; a grave stage
    not told of yet is said by ``tell``, its passing with it."""
    for body in bodies:
        if not body.waiting and any(now == int(course.get("recovers") or 0)
                                    and (course.get("grave") is None or course.get("told") is not None)
                                    for course in C.courses(body.rows)):
            out.lines.append(body.says("The worst of your illness is over; you are on the mend.",
                                       "is over the worst of their illness, and on the mend."))


def _wounds(simulation: Mapping[str, Any], body: _Body, now: int, out: Segment) -> None:
    for index, row in enumerate(body.rows):
        at = I.festers_at(row)
        if at is None or at > now:
            continue
        body.rows[index] = {**row, "infection_checked": True}
        if I.turns(simulation, body.actor, row) and C.can_catch(body.rows, kits.INFECTION, now):
            caught = C.catch(simulation, body.actor, kits.INFECTION, caught=now)
            if caught is not None:
                body.rows.append(caught)
                if not body.waiting:
                    out.lines += _turned(simulation, body, caught, now)


def _nights(body: _Body, now: int) -> None:
    if body.waiting and now % DAY == 0:
        body.rows = [row for held in body.rows if (row := I.a_rest_less(held, at=now)) is not None]
    body.rows = [row for row in body.rows
                 if not (isinstance(row.get("closed"), int) and row["closed"] <= now)]


def _mended(simulation: Mapping[str, Any], body: _Body, now: int, out: Segment) -> None:
    body.rows, closed = I.mended(simulation, body.rows, now)
    if not body.waiting:
        for kind, crooked in closed:
            what = I.INJURIES[kind]
            how = " crooked" if crooked else ""
            verb = "have" if kind == I.CRACKED_RIBS else "has"
            line = ("concussion has passed" if kind == I.CONCUSSION else f"{what.label.removeprefix('a ')} {verb} mended{how}")
            out.lines.append(f"Your {line}." if body.hero else f"{body.name}'s {line}.")


def _deaths(simulation: Mapping[str, Any], body: _Body, now: int, out: Segment) -> bool:
    """Whether they die of an illness now."""
    if not can_die(simulation, body.actor):
        return False
    for course in C.courses(body.rows):
        for minute, day, chance in C.death_rolls(course):
            if minute == now and C.dies(body.actor, course, day, chance):
                named = kits.label(simulation, _s(course.get("illness"))) if course.get("known") is True else "the illness"
                if body.hero:
                    out.notices.append(f"{named[0].upper()}{named[1:]} is too much for you; your story ends here.")
                else:
                    out.notices.append(f"{body.name} has died of {named}.")
                return True
    return False


def _stops_for(simulation: Mapping[str, Any], body: _Body) -> bool:
    """Whether a long act stops where their grave stage begins: the hero's, that of one with them, or that of one
    waiting elsewhere who can die (section 3)."""
    return not body.waiting or can_die(simulation, body.actor)


def _settlement(simulation: Mapping[str, Any], body: _Body) -> str:
    """The settlement a member is in: where they wait, else where the hero is."""
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    return settlement_of(world, body.waits_at if body.waiting else hero_location(simulation))


def _world(simulation: Mapping[str, Any], before: int, after: int, arrived: int | None) -> tuple[Mapping[str, Any],
                                                                                                  list[StateChange]]:
    """The world's own part of a segment: a town whose people have come recounted, whose illness is over well again,
    and what an ill hero brings to the town they arrive in; and the simulation with it."""
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.word.travel import settlement_of

    changes = outbreaks.recount(simulation, now=before)
    seen = outbreaks.after(simulation, changes)
    if arrived is not None:
        town = settlement_of(_d(_sections.world_model_of(simulation)), hero_location(simulation))
        brought = outbreaks.carried(seen, town, arrived)
        changes, seen = [*changes, *brought], outbreaks.after(seen, brought)
    well = outbreaks.recovered(seen, until=after)
    return outbreaks.after(seen, well), [*changes, *well]


def segment(simulation: Mapping[str, Any], *, before: int, after: int, road_until: int | None = None,
            away: bool = False) -> Segment:
    """What falls due in ``(before, after]``, a span within one day: for the world's people, then for the hero and their
    companions in the order of the minutes, and at one minute in section 10's: one ``ConditionsChanged`` for each whose
    rows changed. The hero is on the road, in no settlement, until ``road_until``; then those in a sick town are
    exposed to what it has, once a day (section 7), though never while the player is ``away`` (Q-743)."""
    from app.apps.rpg.rules.combat.stakes import campaign_ended

    out = Segment()
    road_until = before if road_until is None else road_until
    if after > before:
        simulation, world = _world(simulation, before, after, road_until if before < road_until <= after else None)
        out.changes += world
    if campaign_ended(dict(simulation)):
        return out
    bodies = [body for body in _bodies(simulation)]
    was = {body.actor: [dict(row) for row in body.rows] for body in bodies}
    graves: list[int] = []
    if after > before and not away:
        _exposures(simulation, [body for body in bodies if body.waiting], before, before // DAY, out)
    arrives = max(before, min(road_until, after))
    died = _run(simulation, bodies, before, arrives, (before, after), out, graves)
    if not died and arrives < after:
        if not away:
            _exposures(simulation, [body for body in bodies if not body.waiting], arrives, before // DAY, out)
        _run(simulation, bodies, arrives, after, (before, after), out, graves)
    for body in bodies:  # one that began and was caught in the last minutes looked at
        graves += [grave for course in C.courses(body.rows) if (grave := course.get("grave")) is not None
                   and before < grave <= after and _stops_for(simulation, body)]
    out.grave_from = min(graves) if graves else None
    out.changes = [*(ConditionsChanged(actor_id=body.actor, conditions=tuple(body.rows)) for body in bodies
                     if not (body.gone and not body.hero) and body.rows != was[body.actor]), *out.changes]
    return out


def _exposures(simulation: Mapping[str, Any], bodies: list[_Body], now: int, day: int, out: Segment) -> None:
    for body in (body for body in bodies if not body.gone):
        rolled, caught = outbreaks.exposed(simulation, body.actor, _settlement(simulation, body), body.rows, now=now, day=day)
        out.changes += rolled
        if caught is not None:
            body.rows = [*body.rows, caught]


def _run(simulation: Mapping[str, Any], bodies: list[_Body], begins: int, until: int, span: tuple[int, int], out: Segment,
         graves: list[int]) -> bool:
    """What falls due for them in ``(begins, until]``; whether the campaign ended by it."""
    before, after = span
    living = [body for body in bodies if body.rows and not body.gone]
    now, died = begins, False
    while living and not died and (due := _next(simulation, living, now, until)) is not None:
        since, now = now, due
        for body in living:
            graves += [grave for course in C.courses(body.rows) if (grave := course.get("grave")) is not None
                       and before < grave <= after and _stops_for(simulation, body)]
            _stages(simulation, body, now, since, out)
        for body in living:
            _wounds(simulation, body, now, out)
        for body in living:
            _nights(body, now)
            _mended(simulation, body, now, out)
        for body in living:
            if now > since and _deaths(simulation, body, now, out):
                body.gone = True
                if body.hero:
                    out.changes.append(CampaignEnded(reason=DIED_OF_ILLNESS))
                    died = True
                    break
                out.changes.append(CompanionDied(npc_id=body.actor, name=body.name))
        living = [body for body in living if not body.gone]
        if now > since and not died:
            _mending(living, now, out)
    return died


# -- the turn's last step ------------------------------------------------------------------------------------------------
def _warning(simulation: Mapping[str, Any], body: _Body, course: Mapping[str, Any], now: int) -> str:
    named = _named(simulation, course)
    if C.stage(course, now) != C.GRAVE:
        return body.says(f"You have been gravely ill{named}; the worst of it is over, and you are mending.",
                         f"has been gravely ill{named}; the worst of it is over, and they are mending.")
    mortal = " Without care this can kill." if can_die(simulation, body.actor) else ""
    return body.says(f"You are gravely ill{named}: you can do little but rest, eat and drink, and be cared for.",
                     f"is gravely ill{named}: they need rest and care.") + mortal


def tell(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The turn's last step, with minutes or without: every grave stage of the hero's or a companion's that has come,
    or come and passed, and wasn't told of, told in fixed words, and stored as told now; and a companion gravely ill in
    a settlement made to wait there (section 8), out of a fight."""
    from app.apps.rpg.rules.combat.stakes import campaign_ended
    from app.apps.rpg.rules.routines import clock

    if campaign_ended(dict(simulation)):
        return [], []
    now = clock(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    for body in _bodies(simulation):
        rows = list(body.rows)
        for index, row in enumerate(rows):
            grave = row.get("grave")
            if row.get("kind") == C.ILLNESS and grave is not None and grave <= now and row.get("told") is None \
                    and C.stage(row, now) != C.OVER:
                rows[index] = {**row, "told": now}
                lines.append(_warning(simulation, body, row, now))
        if rows != body.rows:
            changes.append(ConditionsChanged(actor_id=body.actor, conditions=tuple(rows)))
    waits, said = _made_to_wait(simulation, now)
    return [*changes, *waits], [*lines, *said]


def _made_to_wait(simulation: Mapping[str, Any], now: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.aspirations.back import settlement_here
    from app.apps.rpg.rules.health.effects import abed
    from app.apps.rpg.rules.party.members import active_members, limit
    from app.apps.rpg.rules.party.orders import ORDERS
    from app.apps.rpg.rules.routines import hero_location

    if _d(_sections.combat_state_of(simulation)).get("active") is True or not settlement_here(simulation):
        return [], []
    active = active_members(simulation)
    grave = [row for row in active if abed(simulation, _s(row.get("npc_id")), now)]
    over = len(active) - len(grave) - limit(simulation)
    # one who came along gravely ill and mended on the road waits again if the party is over its limit (section 8)
    mended = [row for row in reversed(active) if row not in grave
              and any(_d(held).get("kind") in {C.ILLNESS, C.IMMUNE} for held in row.get("conditions") or ())]
    changes: list[StateChange] = []
    lines: list[str] = []
    for row in [*grave, *mended[:max(0, over)]]:
        name = _s(row.get("name")) or _s(row.get("npc_id"))
        changes.append(CompanionOrdered(npc_id=_s(row.get("npc_id")), order=ORDERS["stay"], stance="stay",
                                        waiting_at=hero_location(simulation), since=now))
        lines.append(f"{name} stays here, too ill to go on." if row in grave
                     else f"{name} is on their feet again, and waits here: your party is full.")
    return changes, lines


def next_roll_at(simulation: Mapping[str, Any], now: int) -> int | None:
    """The next minute after ``now`` at which something is rolled for the hero or a companion (Q-743): a wound that may
    turn, a death that was warned of, or a day in a sick town."""
    found: list[int] = []
    for body in _bodies(simulation):
        for row in body.rows:
            at = I.festers_at(row)
            if at is not None and I.strength(simulation) > 0:
                found.append(max(at, now + 1))
        if can_die(simulation, body.actor):
            found += [minute for course in C.courses(body.rows) for minute, _, _ in C.death_rolls(course) if minute > now]
        exposure = outbreaks.next_exposure(simulation, body.actor, _settlement(simulation, body), body.rows, now)
        found += [exposure] if exposure is not None else []
    return min(found) if found else None


__all__ = ["DIED_OF_ILLNESS", "Segment", "can_die", "next_roll_at", "segment", "tell"]
