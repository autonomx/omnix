"""The turn of telling somebody what became of an old story (docs/rpg/design/finds-and-old-stories.md, section 5.1): by
the button on their menu, or by a line read as telling them. The rule is ``rules/finds.tell``."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import finds
from app.apps.rpg.rules.crime import visiting
from app.apps.rpg.session.turn.dialogue import speaker_for
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import done_in, MINUTES_PER_TICK, refuse, Resolution


def tell_story(session: Mapping[str, Any], planned: PlannedAction) -> Resolution:
    """Ten minutes with them, and no roll. A prisoner is told when the guard allows the talk."""
    simulation = _d(_sections.simulation_state_of(session))
    npc_id = speaker_for(simulation, _d(_sections.runtime_state_of(session)), planned.target_id)
    kept = visiting.refusal(simulation, npc_id) if npc_id else ""
    changes, lines = ([], []) if kept else finds.tell(simulation, npc_id, planned.second_target_id)
    if not changes:
        return refuse(session, [kept or "There is nobody here to tell that to now."])
    return done_in(session, MINUTES_PER_TICK, changes, lines, needs="standard_turn", paced=True)


__all__ = ["tell_story"]
