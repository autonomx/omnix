"""The hero's hearing as the play screen shows it (docs/rpg/design/stealth-and-intrigue.md, section 18). Pure.

Before it opens the card names who saw each offence, as the hero knows, and says that it can't be known whether they
will speak; never whom they took the hero for. Once it is open it gives what was read out and the points' own reasons.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s
from app.apps.rpg.rules.crime import court as C
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime.court_moves import MOST

STANDS = {0: "Nothing much stands against you.", 1: "Little stands against you.", 2: "It could go either way.",
          3: "It stands against you."}


def _when(simulation: Mapping[str, Any], minute: int) -> str:
    days = minute // L.MINUTES_PER_DAY - L.today(simulation)
    hour = f"{minute % L.MINUTES_PER_DAY // 60:02d}:{minute % 60:02d}"
    return f"today at {hour}" if days <= 0 else f"tomorrow at {hour}" if days == 1 else f"in {days} days, at {hour}"


def _charge(simulation: Mapping[str, Any], row: Mapping[str, Any], case: Mapping[str, Any]) -> dict[str, Any]:
    incident = _s(case.get("incident_id"))
    if C.is_open(row):
        said = [words for _, words in C.evidence(simulation, row).get(incident, [])]
        stands = "You pleaded guilty to it." if incident in C.pleaded(row) else \
            STANDS[min(3, C.points(simulation, row).get(incident, 0))]
    else:  # without who will come and say so: that isn't known before it opens
        ids = [_s(one.get("incident_id")) for one in C.charges(simulation, row)]
        said = [words for _, words in C.evidence(simulation, {**row, "incidents": ids, "witnesses": {}}
                                                 ).get(incident, [])]
        saw = [C.person(simulation, npc) for npc in C.known_witnesses(simulation).get(incident, [])]
        said += [f"{C.listed(saw)} saw it. Whether they will say so, you don't know."] if saw else []
        stands = ""
    return {"offence": C.offence_words(simulation, case), "evidence": said, **({"stands": stands} if stands else {})}


def hearing_card(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hearing set or going on; {} without one."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.intrigue.guise import group_name

    row = C.hearing(simulation)
    if not row:
        return {}
    opened, minute, bail = C.is_open(row), int(row.get("minute") or 0), int(row.get("bail") or 0)
    offered = C.can_bail(simulation)
    out: dict[str, Any] = {
        "law": group_name(simulation, _s(row.get("law_id"))), "place": C._place(simulation, _s(row.get("place_id"))),
        "when": "now" if opened else _when(simulation, minute), "open": opened,
        "charges": [_charge(simulation, row, case) for case in C.charges(simulation, row)]}
    if bail:
        out["bail"] = f"You are out on bail of {coins(bail, simulation)}: be there, or it is lost."
    elif offered:
        out["bail"] = f"Bail is {coins(offered, simulation)}."
    elif not opened and cells.held(simulation) and C.killing_among(C.charges(simulation, row)):
        out["bail"] = "There is no bail for a killing."
    if opened:
        out["moves_left"] = max(0, MOST - len(_l(row.get("moves"))))
    return out


__all__ = ["hearing_card"]
