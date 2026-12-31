"""Reductions of stealth and intrigue: looks, hiding, hearings and captives, and what of a person's opinion is a look's."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import intrigue_book as _intrigue_book
from .changes import (
    CaptiveFreed, CaptiveLed, CaptiveTaken, CaptiveTold, CaptorsGone, GuiseDropped, GuiseLooked, GuiseMade, GuiseTied,
    GuiseWorn, HearingClosed, HearingMoved, HearingSet, HelpAsked, HelpBrought, HelpSpent, HeroFound, HeroHid,
    LieFound, Overheard, RegardChanged, StateChange, TakenFor,
)
from .parting import LAST_SEEN, noted
from .reduce_encounters import _leave_world
from .reduce_shown import _show_party
from .reduce_table import writes
from .reduce_writer import _INTRIGUE, _PLAYER, _WORLD, _Writer, ChangeRejected

INTRIGUE_CHANGES = (
    GuiseMade, GuiseWorn, GuiseDropped, GuiseTied, GuiseLooked, TakenFor, HeroHid, HeroFound, Overheard, HearingSet,
    HearingMoved, HearingClosed, LieFound, CaptiveTaken, CaptiveTold, CaptiveFreed, CaptiveLed, CaptorsGone, HelpAsked,
    HelpBrought, HelpSpent,
)


@writes(*INTRIGUE_CHANGES)
def _intrigue(writer: _Writer, change: StateChange) -> None:
    """What the hero hides (stealth-and-intrigue.md, section 16): the ``intrigue`` part's, by its own arithmetic."""
    try:
        writer.set(_INTRIGUE, _intrigue_book.apply(writer.get(_INTRIGUE) or {}, change))
    except _intrigue_book.IntrigueRefused as error:
        raise ChangeRejected(str(error)) from error
    if isinstance(change, GuiseTied):  # an arrest by that law under way is the hero's own now (section 8.1)
        combat = _d(writer.get(("simulation_state", "combat_state")))
        if combat.get("guise") and combat.get("guise") == change.look and combat.get("law") == change.to:
            writer.set(("simulation_state", "combat_state"), {key: value for key, value in combat.items() if key != "guise"})
    elif isinstance(change, (CaptiveTaken, CaptiveTold, CaptiveFreed, CaptorsGone)):
        _captives(writer, change)


def _captives(writer: _Writer, change: CaptiveTaken | CaptiveTold | CaptiveFreed | CaptorsGone) -> None:
    """Somebody held or free, in the party and the world (stealth-and-intrigue.md, section 15): a member held has a
    place and isn't with the hero, one freed comes back while there is room, those taken off are present no longer, and
    the road's captors leave the world when they go."""
    if isinstance(change, CaptorsGone):
        _leave_world(writer, change.gone)
        return
    if isinstance(change, CaptiveTaken):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("dead") is True:
            raise ChangeRejected(f"{change.npc_id} is no living person of the world")
        presence = _d(writer.get(("simulation_state", "present_npc_state")))
        gone = {change.npc_id, *((change.by, *change.others) if change.others is not None else ())}
        present = [npc for npc in presence.get("present_npc_ids") or ()]
        if presence.get("location_id") != change.place_id and gone & set(present):
            writer.set(("simulation_state", "present_npc_state"),
                       {**presence, "present_npc_ids": [npc for npc in present if npc not in gone]})
            writer.set(("runtime_state", "current_scene", "present_npc_ids"), [npc for npc in present if npc not in gone])
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
    if row is None:
        return
    here = str(writer.get(_PLAYER + ("location_id",)) or "")
    if isinstance(change, CaptiveTaken):
        if row.get("waiting_at", here) == here:  # taken from the hero's side; one who waited elsewhere was seen before
            row.update(noted(row, int(_d(writer.get(("simulation_state", "environment"))).get("absolute_minutes") or 0)))
        row.update(waiting_at=change.place_id, waiting_since=change.since)
    elif isinstance(change, CaptiveFreed):
        for key in ("waiting_at", "waiting_since"):
            row.pop(key, None)
        room = sum(1 for other in companions if other is not row and not other.get("waiting_at")) < change.limit
        row.update({"orders": "follow", "stance": "follow"} if change.rejoin and room else
                   {"orders": "stay here", "stance": "stay", "waiting_at": change.place_id, "waiting_since": change.since})
        if row.get("waiting_at", here) == here:
            row.pop(LAST_SEEN, None)
    if not isinstance(change, CaptiveTold):
        writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    _show_party(writer)


def _went(row: dict[str, Any], look: Mapping[str, str]) -> None:
    """How the hero went to a quest's giver, on its row: ``hero`` is their bare face under their own name, and leaves
    none (stealth-and-intrigue.md, section 16)."""
    if look.get("look") == "hero":
        row.pop("look", None)
    elif look:
        row["look"] = dict(look)


def _regard_of_a_guise(writer: _Writer, change: RegardChanged) -> None:
    """A person's opinion of whom they take the hero for, or what they keep back of the hero (section 7)."""
    day = int(_d(writer.get(("simulation_state", "environment"))).get("absolute_minutes") or 0) // (24 * 60)
    end = change.reason.split(":", 1)[0] in ("completed", "failed", "abandoned", "withdrawn")
    try:
        part, _ = _intrigue_book.regarded(writer.get(_INTRIGUE) or {}, change.npc_id, change.delta,
                                          look=str(change.guise.get("look") or ""), day=day, held=change.held,
                                          name=str(change.guise.get("name") or ""), end=end)
    except _intrigue_book.IntrigueRefused as error:
        raise ChangeRejected(str(error)) from error
    writer.set(_INTRIGUE, part)


def _held_is_out(writer: _Writer, npc_id: str) -> None:
    part = _d(writer.get(_INTRIGUE))
    held = {who: number for who, number in _d(part.get("held")).items() if who != npc_id}
    if len(held) != len(_d(part.get("held"))):
        part = {key: value for key, value in part.items() if key != "held"}
        writer.set(_INTRIGUE, {**part, "held": held} if held else part)
