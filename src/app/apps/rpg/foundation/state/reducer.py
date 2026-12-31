"""The reducer: the one place campaign state changes (RQ-1.2, roadmap §4.1).

``reduce(document, changes)`` applies a turn's changes to a copy of the document and returns it with the JSON
Patch (RFC 6902) of exactly what it wrote. The patch is built from the writes, not by diffing documents, and
``apply_state_delta(document, patch)`` gives the same document (the property test checks it). The reducer
writes the paths the sections own (``sections.SECTION_PATHS``), in today's (v6) layout: the simulation's
stores, and the play screen's projections of them (the sheet's purse and pack, ``state.quests``) until RQ-2
retires the projections.

The reducer decides nothing: a change the document cannot take (removing an item the pack does not hold, a
quest it does not know) raises ``ChangeRejected``; resolvers check before they propose.

The writes themselves are in the ``reduce_*.py`` files beside this one, one per subject. Each function there says which
changes it writes (``@writes``, ``reduce_table.py``), and a change goes straight to its own. They are parts of the
reducer, called from here only. Whom a change harms, and whether it binds its actor, stand on the change's own class.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, cast, get_args

from app.apps.rpg.foundation.safe_values import copy_state
from . import kinship as _kinship
from . import (  # noqa: F401 - each registers the functions that write its changes
    reduce_animals, reduce_crafts, reduce_days, reduce_economy, reduce_encounters, reduce_finds, reduce_health, reduce_hero,
    reduce_intrigue, reduce_law, reduce_layers, reduce_leisure, reduce_nature, reduce_party, reduce_people,
    reduce_places, reduce_politics, reduce_records, reduce_story, reduce_unfinished,
    reduce_world,
)
from .changes import ItemDropped, ItemRemoved, StateChange
from .reduce_records import HEARD_KEPT as HEARD_KEPT, RECENT_KEPT as RECENT_KEPT, talk_record as talk_record
from .reduce_shown import _unequip_gone, member_need_words as member_need_words
from .reduce_story import LEADS_KEPT as LEADS_KEPT
from .reduce_table import HANDLERS
from .reduce_writer import (
    _Writer, ChangeRejected, JsonPatch, WATERSKIN_HOLDS as WATERSKIN_HOLDS, WATERSKIN_ITEM as WATERSKIN_ITEM,
)

_CHANGES = get_args(get_args(StateChange)[0])
if set(HANDLERS) != set(_CHANGES):  # a change without a function would be refused in the middle of somebody's turn
    raise RuntimeError(f"changes nobody writes: {sorted(kind.__name__ for kind in set(_CHANGES) ^ set(HANDLERS))}")


def _refuse_harm(writer: _Writer, change: StateChange) -> None:
    """No change acts against a child or a youth, whatever path reached the reducer (family.md, 4, Q-387)."""
    if not change.harms:
        return
    simulation = writer.get(("simulation_state",)) or {}
    minors = [person for person in change.harmed() if _kinship.is_minor(simulation, person)]
    if minors:
        raise ChangeRejected(f"no rule harms a child: {', '.join(minors)}")


def _refuse_minor_actor(writer: _Writer, change: StateChange) -> None:
    """No minor is the actor of a creed taken, a rite, a penance, a pilgrimage or sanctuary (belief-and-culture.md,
    section 12, Q-482)."""
    if change.binds_actor:
        actor = str(getattr(change, "actor", "") or "")
        if actor and _kinship.is_minor(writer.get(("simulation_state",)) or {}, actor):
            raise ChangeRejected(f"no rite binds a child: {actor}")


def _handed_over(change: StateChange) -> StateChange:
    """The change as its function gets it: its dicts and lists are copies, which the document may keep. The change
    itself is the turn's record, and a later write to the document must not reach it."""
    held = {name: copy_state(value) for name in type(change).model_fields
            if isinstance(value := getattr(change, name), (dict, list, tuple))}
    return change.model_copy(update=held) if held else change


def _apply(writer: _Writer, change: StateChange) -> None:
    _refuse_harm(writer, change)
    _refuse_minor_actor(writer, change)
    HANDLERS[type(change)](writer, _handed_over(change))


_CANON = "campaign_bible_projection"


def copy_campaign(document: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of the whole campaign for a turn to change, sharing only the world's own canon with ``document``: no change
    writes it (a test asks every one), and in a long campaign it is three quarters of what there is to copy."""
    copied = copy_state({key: value if key != _CANON else None for key, value in document.items()})
    if _CANON in copied:
        copied[_CANON] = document[_CANON]
    return copied


def reduce(document: Mapping[str, Any], changes: Sequence[StateChange], *,
           owned: bool = False) -> tuple[dict[str, Any], JsonPatch]:
    """The document with ``changes`` applied, and the patch of the writes. It is a copy, ``document`` unchanged;
    a caller that owns ``document`` (a copy made for the turn, the commit's own) passes ``owned`` and it is changed
    in place, saving the copy (RQ-6.4)."""
    writer = _Writer(cast(dict[str, Any], document) if owned else copy_campaign(document))
    for change in changes:
        _apply(writer, change)
        if isinstance(change, (ItemRemoved, ItemDropped)):
            _unequip_gone(writer)
    return writer.document, writer.patch()
