"""A lie told to a court, once it comes out (docs/rpg/design/stealth-and-intrigue.md, section 13). Pure.

A hero who lied at a hearing and was believed keeps the offences it got off (``intrigue.sworn``) for
``intrigue_book.SWORN_DAYS``. The lie comes out when somebody reports the act after the hearing (``tick.due_reports``),
when what was stolen is known for what it is on the hero (``goods.recognized``), or when the hero tells the watch
(``dealings``). Then it is a ``perjury`` offence of its own; what the court found stays found.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import LieFound, StateChange
from app.apps.rpg.foundation.state.intrigue_book import SWORN_DAYS
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

SAID = "What you told the court was a lie, and now it is known: that is perjury."


def lies(simulation: Mapping[str, Any], law_id: str = "") -> list[str]:
    """The offences the hero lied about to a court (``law_id``'s, or any) that haven't come out and still
    can: the oldest are forgotten."""
    sworn, today = _d(_d(_sections.intrigue_of(simulation)).get("sworn")), L.today(simulation)
    return sorted(key for key, row in sworn.items() if int(_d(row).get("day") or 0) + SWORN_DAYS > today
                  and (not law_id or _s(_d(row).get("law_id")) == law_id))


def offence(simulation: Mapping[str, Any], law_id: str, about: str, *, how: str = "caught", place_id: str = ""
            ) -> list[StateChange]:
    """The ``perjury`` itself, about ``about`` (an incident, or another person's act)."""
    incident = f"inc:{law_id}:perjury:{about.removeprefix('inc:')}"
    return [R.known(law_id, incident, "perjury", place_id=place_id, day=L.today(simulation),
                    simulation=simulation),
            *R.identify(simulation, law_id=law_id, incident_id=incident, kind="perjury", how=how)]


def comes_out(simulation: Mapping[str, Any], incident_id: str, *, pending: Sequence[StateChange] = (),
              how: str = "caught") -> list[StateChange]:
    """The lie about ``incident_id`` found out, once; [] when there was none."""
    if incident_id not in lies(simulation) or any(
            isinstance(change, LieFound) and change.incident_id == incident_id for change in pending):
        return []
    law_id = _s(_d(_d(_d(_sections.intrigue_of(simulation)).get("sworn")).get(incident_id)).get("law_id"))
    return [LieFound(incident_id=incident_id), *offence(simulation, law_id, incident_id, how=how)]


__all__ = ["SAID", "comes_out", "lies", "offence"]
