"""A look at one thing here (docs/rpg/design/deep-quests.md, section 2; finds-and-old-stories.md, 3.2): a spot is
searched, a thing with a clue or a text in it is looked at closely, and what is written on the place is read. Reading is
no act of its own: "read the letter", "what does it say" and "look closely at the letter" are the same turn."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules import finds
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution_acts import MINUTES_PER_TICK, Resolution, timed_changes


def _looked(session: Mapping[str, Any], target_id: str, changes: list[StateChange], lines: list[str], *,
            text_id: str = "", name: str = "") -> Resolution:
    """Ten minutes, and no roll. The words of a text read go to the screen and the narrator beside the lines."""
    page = finds.page(_d(_sections.simulation_state_of(session)), text_id, name, changes) if text_id else {}
    return Resolution(timed_changes(session, changes, MINUTES_PER_TICK), lines, minutes=MINUTES_PER_TICK,
                      needs="standard_turn", paced=True,
                      action_result={"kind": "read" if page else "look", "target_id": target_id, **page})


def _to_be_read(simulation: Mapping[str, Any], target_id: str | None) -> bool:
    """Whether using a thing is reading it."""
    from app.apps.rpg.rules.quest import searching

    _, row = searching.clue_thing(simulation, target_id or "")
    return finds.readable(row)


def look_closer(planned: PlannedAction, session: Mapping[str, Any]) -> Resolution | None:
    """A look, a search or a use aimed at a spot here, at what is written on the place, or at a thing with a clue or a
    text in it: a look at a spot is a search of it, with its roll; the others are looked at closely, with none. None
    for every other look, check and use."""
    from app.apps.rpg.rules.quest import searching, spots

    if planned.mechanic == "check" and planned.reason not in {"search", "notice"}:
        return None
    simulation = _d(_sections.simulation_state_of(session))
    if planned.mechanic == "use_item" and (planned.reason == "in_fight" or planned.second_target_id
                                           or not _to_be_read(simulation, planned.target_id)):
        return None
    if spots.spot_here(simulation, planned.target_id):
        if planned.mechanic == "look" or planned.reason == "notice":
            from app.apps.rpg.session.turn.resolution import _resolve_turn

            return _resolve_turn(planned.model_copy(update={"mechanic": "check", "reason": "search", "ticks": 1}),
                                 session, "")
        return None
    written = finds.inscription_here(simulation, planned.target_id)
    if written:
        from app.apps.rpg.rules import routines

        text_id, name = _s(written.get("reads")), _s(written.get("name"))
        changes, lines = finds.read(simulation, text_id, kind="inscription", source_id=_s(written.get("id")),
                                    name=name, place_id=routines.hero_location(simulation))
        return _looked(session, planned.target_id or "", changes, lines, text_id=text_id, name=name)
    _, row = searching.clue_thing(simulation, planned.target_id or "")
    found = searching.look_closely(simulation, planned.target_id)
    if found is None:
        return None
    return _looked(session, planned.target_id or "", *found, text_id=_s(row.get("reads")), name=_s(row.get("name")))


__all__ = ["look_closer"]
