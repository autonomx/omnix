"""A turn's own changes as those they are about saw them, and the turn's one reading of whom each person took the hero
for (stealth-and-intrigue.md, section 7): of the campaign as the action leaves it, before the world's time runs."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    GuiseLooked,
    GuiseMade,
    GuiseWorn,
    NatureEventKnown,
    StateChange,
    TakenFor,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.aspirations.back import moved
from app.apps.rpg.rules.intrigue.as_seen import as_seen, read
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.nature.course import events_of
from app.apps.rpg.rules.nature.known import seen
from app.apps.rpg.rules.nature.signs import on_arriving


def first_seen(session: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange] | None, Reading]:
    """``changes`` marked (None where nobody was ever deceived, and they stand), and the turn's reading. The reading is
    of the campaign with the changes in it, so they are tried on a copy first: a look put on this turn, a person met."""
    before = _d(_sections.simulation_state_of(session))
    if not _sections.intrigue_of(before) and not any(
            isinstance(change, (GuiseMade, GuiseWorn, GuiseLooked, TakenFor)) for change in changes):
        return None, Reading()
    tried, _ = reduce(session, changes)
    left = _d(_sections.simulation_state_of(tried))
    reading = read(left)
    return as_seen(before, changes, reading, left=left), reading


def before_the_fooled(simulation: Mapping[str, Any], whom: Reading) -> bool:
    """Whether somebody there hadn't shown that they know the hero while a look or a false name was in use: the turn's
    account is written for the player, who knows, and is told to no such person (section 16)."""
    return whom.disguised and any(not whom.of(simulation, npc_id).openly for npc_id in whom.present)


def not_yet_written(session: Mapping[str, Any], resolution: Any) -> tuple[Any, list[StateChange]]:
    """``resolution`` without what the hero learned on the way of a flood or a fire that began on this turn's own days,
    and that: the tick writes the event's record, and only then can the hero know of it (living-nature.md, 4.3)."""
    kept = {event["id"] for event in events_of(_d(_sections.simulation_state_of(session)))}
    early: list[StateChange] = [
        change for change in resolution.changes
        if isinstance(change, NatureEventKnown) and change.event_id not in kept]
    if not early:
        return resolution, []
    return replace(resolution, changes=[change for change in resolution.changes if change not in early]), early


def came_and_went(session: Mapping[str, Any], document: Mapping[str, Any], learned: Sequence[StateChange] = ()
                  ) -> tuple[list[StateChange], list[str]]:
    """What a hero who came somewhere this turn is shown there: what had changed among the people they met
    (npc-lives.md, 8), a flood or a wildfire (living-nature.md, 4.4), and creatures on the move (the same, 3.6). ``learned``: what they
    learned on the way of an event written only now."""
    before, after = _d(_sections.simulation_state_of(session)), _d(_sections.simulation_state_of(document))
    back, lines = moved(before, after)
    written = {event["id"] for event in events_of(after)}
    learned = [change for change in learned if isinstance(change, NatureEventKnown) and change.event_id in written]
    if learned:
        after = _d(_sections.simulation_state_of(reduce(dict(document), learned)[0]))
    found, events = seen(before, after)
    shown, signs = on_arriving(before, after)
    return [*learned, *back, *found, *shown], [*lines, *events, *signs]


__all__ = ["before_the_fooled", "came_and_went", "first_seen", "not_yet_written"]
