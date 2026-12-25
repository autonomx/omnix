"""How the people who saw it take what the hero did, by their creed and their culture (belief-and-culture.md, 7.2):
a consequence rule, run between people's memory's ``witnessed`` and party's ``party_deeds`` (``session/turn/run.py``).

It reads only the turn's memories, never a list of its own: a ``profaned`` memory (a taboo broken in sight) and a
``saw_deed`` memory (a deed the witness's creed's tenets alone give a sign). A witness who is not of the party is
moved once a turn by the strongest of what they saw, by the table below in their devotion's column (a culture's
violation in the ``observant`` column, whatever their creed); members are party's, which reads the same table
(``profaned_move``). Strict reads one column to the right; Light moves nobody.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import MemoryNoted, RegardChanged, StateChange, TabooBroken

from . import creeds as C
from . import cultures as U
from . import world as W
from app.apps.rpg.foundation.state.party_book import person

COLUMNS = ("lax", "observant", "devout", "zealous")
TABLE = {  # what was seen: a move by column (integers, no rounding)
    "favoured": (0, 1, 2, 3),
    "opposed": (0, -1, -2, -3),
    "taboo": (0, -3, -5, -8),
    "sacred": (-1, -5, -8, -10),  # a killing or a theft in a sacred place
}
SACRED_ROW = frozenset({W.SACRED_PLACE_TABOOS[0], W.SACRED_PLACE_TABOOS[2]})  # kill_ and theft_from_sacred_place
REASON = "creed"


def column(devotion: str, *, strict: bool) -> int | None:
    """The table's column for a devotion (None for no devotion), one to the right under Strict."""
    if devotion not in COLUMNS:
        return None
    at = COLUMNS.index(devotion)
    return min(len(COLUMNS) - 1, at + 1) if strict else at


def _cell(row: str, devotion: str, *, strict: bool) -> int:
    at = column(devotion, strict=strict)
    return 0 if at is None else TABLE[row][at]


def _strongest(moves: Sequence[int]) -> int:
    """The strongest move (a loss over a gain of the same size), never the sum."""
    return min(moves, key=lambda move: (-abs(move), move), default=0)


def profaned_move(simulation: Mapping[str, Any], npc_id: str, change: TabooBroken, *, strict: bool) -> int:
    """How one act moves a witness: each violation whose holder is their creed (their devotion's column) or their own
    culture (the ``observant`` column); the strongest."""
    creed_id, devotion = C.belief_of(simulation, npc_id)
    culture_id = U.culture_of(simulation, npc_id)
    moves: list[int] = []
    for entry in change.holders:
        entry = _d(entry)
        kind, holder = _s(entry.get("kind")), _s(entry.get("id"))
        for taboo in entry.get("taboos") or ():
            row = "sacred" if _s(taboo) in SACRED_ROW else "taboo"
            if kind == "creed" and holder and holder == creed_id:
                moves.append(_cell(row, devotion, strict=strict))
            elif kind == "culture" and holder and holder == culture_id:
                moves.append(_cell(row, "observant", strict=strict))
    return _strongest(moves)


def deed_move(simulation: Mapping[str, Any], npc_id: str, deed: str, *, strict: bool) -> int:
    """A deed as a witness's creed's tenets alone judge it (its sign), in their devotion's column."""
    from app.apps.rpg.rules.party.deeds import judged

    creed_id, devotion = C.belief_of(simulation, npc_id)
    if not creed_id:
        return 0
    move, _leaning = judged(W.tenets(simulation, creed_id), deed)
    if not move:
        return 0
    return _cell("favoured" if move > 0 else "opposed", devotion, strict=strict)


def seen_moves(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, strict: bool) -> dict[str, int]:
    """Each witness's strongest move from the turn's ``profaned`` and ``saw_deed`` memories, by person."""
    from app.apps.rpg.rules.party.deeds import deed_of
    from app.apps.rpg.rules.people_memory import SAW_DEED, SAW_PROFANED

    acts = {change.act: change for change in changes if isinstance(change, TabooBroken)}
    moves: dict[str, list[int]] = {}
    for change in changes:
        if not isinstance(change, MemoryNoted) or change.kind != "saw":
            continue
        if change.event == SAW_PROFANED and change.subject in acts:
            moves.setdefault(change.npc_id, []).append(
                profaned_move(simulation, change.npc_id, acts[change.subject], strict=strict))
        elif change.event == SAW_DEED:
            moves.setdefault(change.npc_id, []).append(
                deed_move(simulation, change.npc_id, deed_of(change.subject), strict=strict))
    return {npc_id: _strongest(found) for npc_id, found in moves.items()}


def judging(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """One ``RegardChanged`` (reason ``creed``) a witness not of the party a turn: the strongest move; none in Light
    or in a world with no creed and no culture."""
    from app.apps.rpg.rules import routines

    if not W.any_belief(simulation) or not W.judging_on(simulation):
        return [], []
    party = set(routines.companions(simulation)) | set(routines.with_hero(simulation))
    strict = W.mode(simulation) == "strict"

    made: list[StateChange] = []
    for npc_id, move in sorted(seen_moves(simulation, changes, strict=strict).items()):
        if move and npc_id not in party:
            made.append(RegardChanged(npc_id=npc_id, name=_s(person(simulation, npc_id).get("name")), delta=move,
                                      reason=REASON))
    return made, []


__all__ = ["COLUMNS", "REASON", "TABLE", "column", "deed_move", "judging", "profaned_move", "seen_moves"]
