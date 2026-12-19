"""The hero's whole turn in a fight: one command, then the turn ended (docs/rpg/design/action-points.md), for tests about
what a turn does rather than about what a point buys."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules.combat.fight import FightTurn, fight


def whole_turn(document: dict[str, Any], *, turn_key: str, **asked: Any) -> tuple[dict[str, Any], FightTurn, FightTurn]:
    """The command, then "end my turn" if the turn is still the hero's: the document after both, the command's own
    ``FightTurn`` and the last one (the same one when the command ended the turn). A refused command changes nothing."""
    done = fight(document["simulation_state"], turn_key=turn_key, **asked)
    assert done is not None
    if done.refused:
        return document, done, done
    document, _ = reduce(document, done.changes)
    if not done.open:
        return document, done, done
    last = fight(document["simulation_state"], action="end_turn", turn_key=f"{turn_key}:end")
    assert last is not None and not last.refused, last
    document, _ = reduce(document, last.changes)
    return document, done, last


__all__ = ["whole_turn"]
