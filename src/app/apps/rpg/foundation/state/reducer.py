"""The reducer: the one place campaign state changes (RQ-1.2, roadmap §4.1).

``reduce(document, changes)`` applies a turn's changes to a copy of the document and returns it with the JSON
Patch (RFC 6902) of exactly what it wrote. The patch is built from the writes, not by diffing documents, and
``apply_state_delta(document, patch)`` gives the same document (the property test checks it). The reducer
writes the paths the sections own (``sections.SECTION_PATHS``), in today's (v6) layout: the simulation's
stores, and the play screen's projections of them (the sheet's purse and pack, ``state.quests``) until RQ-2
retires the projections.

The reducer decides nothing: a change the document cannot take (removing an item the pack does not hold, a
quest it does not know) raises ``ChangeRejected``; resolvers check before they propose.

The writes themselves are in the ``reduce_*.py`` files beside this one, one per subject, each with an ``apply_*``
function that takes its subject's changes; they are parts of the reducer, called from here only.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from . import belief_book as _belief_book
from . import kinship as _kinship

from .changes import (
    BrokerKeeperSet, GroupMemberAdded, CombatantHpChanged, CombatStarted, ItemDropped, ItemRemoved, WarMoved,
    StateChange, CombatAdvanced,
)
from .reduce_animals import apply_animals
from .reduce_economy import apply_economy
from .reduce_encounters import apply_encounters
from .reduce_health import apply_health
from .reduce_nature import apply_nature
from .reduce_places import apply_places
from .reduce_hero import apply_hero, apply_pack, apply_powers
from .reduce_law import _BROKER_CHANGES, _brokers, _group_member, _law, _LAW_CHANGES
from .reduce_party import apply_bonds, apply_companions
from .reduce_people import apply_people
from .reduce_politics import apply_politics
from .reduce_records import (
    _ambient_talk, _TALK_CHANGES, apply_records, HEARD_KEPT as HEARD_KEPT, RECENT_KEPT as RECENT_KEPT,
    talk_record as talk_record,
)
from .reduce_shown import _unequip_gone, member_need_words as member_need_words
from .reduce_story import _arc, _ARC_CHANGES, _word, _WORD_CHANGES, apply_quests, apply_told, LEADS_KEPT as LEADS_KEPT
from .reduce_world import _travel, _TRAVEL_CHANGES, apply_world
from .reduce_writer import (
    _Writer, ChangeRejected, JsonPatch, WATERSKIN_HOLDS as WATERSKIN_HOLDS, WATERSKIN_ITEM as WATERSKIN_ITEM,
)


# Every change type that acts against a person, and where the people are named in it (family.md, section 4, Q-387).
HARMS = ("combat_advanced", "combat_started", "combatant_hp_changed", "person_finished", "person_delivered",
         "threat_answered", "pocket_tried", "war_moved",
         # and what no child is drawn into: the party and its wounds and deaths, and romance (section 4)
         "companion_joined", "companion_hp_changed", "companion_died", "romance_stage_changed", "romance_scene",
         "feud_sworn",  # no child swears a feud: an avenger meets the hero in a fight
         "escort_changed",  # and no child is walked to the law as a wanted person (crime-and-law.md, 14)
         "captive_taken",  # nor carried off in play (stealth-and-intrigue.md, 15)
         "person_died",  # nor dies of age (living-world.md, 4)
         # nothing of the world's people's crimes has a child as doer or victim (undertakings.md, section 7), and no
         # child is in anyone's undertaking (section 4)
         "other_act_committed", "other_doer_moved", "member_changed")
_NAMED_BY_ID = ("person_finished", "person_delivered", "threat_answered", "pocket_tried", "companion_joined",
                "companion_hp_changed", "companion_died", "romance_stage_changed", "romance_scene", "escort_changed",
                "captive_taken", "person_died", "other_doer_moved", "member_changed")


def harmed(change: StateChange) -> list[str]:
    """The people a ``HARMS`` change acts against, nested values included: a fight's person rows, the cells, a
    threat, a pocket, war's captives."""
    if isinstance(change, CombatAdvanced):
        participants = change.combat_state.get("participants") if isinstance(change.combat_state, dict) else None
        return sorted({str(row.get("npc_id")) for row in (participants or {}).values()
                       if isinstance(row, dict) and row.get("npc_id") and row.get("kind") in ("person", None)})
    if isinstance(change, CombatStarted):
        return sorted(str(actor) for actor in change.participants)
    if isinstance(change, CombatantHpChanged):
        return [change.actor_id]
    if change.type in _NAMED_BY_ID:
        return [str(getattr(change, "npc_id", "") or "")]
    if change.type == "feud_sworn":
        return [str(getattr(change, "feud", {}).get("avenger") or "")]
    if change.type == "other_act_committed":
        act = getattr(change, "act", {}) or {}
        doers = act.get("doers") or ()
        return sorted({*(str(npc) for npc in doers), *([str(act["victim"])] if act.get("victim") else [])})
    if isinstance(change, WarMoved):
        return sorted(str(person) for person, row in change.captives.items() if row is not None)
    return []


def _refuse_harm(writer: _Writer, change: StateChange) -> None:
    """No change acts against a child or a youth, whatever path reached the reducer (family.md, 4, Q-387)."""
    if change.type not in HARMS:
        return
    simulation = writer.get(("simulation_state",)) or {}
    minors = [person for person in harmed(change) if _kinship.is_minor(simulation, person)]
    if minors:
        raise ChangeRejected(f"no rule harms a child: {', '.join(minors)}")


def _refuse_minor_actor(writer: _Writer, change: StateChange) -> None:
    """No minor is the actor of a creed taken, a rite, a penance, a pilgrimage or sanctuary (belief-and-culture.md,
    section 12, Q-482)."""
    if change.type in _belief_book.ACTED:
        actor = str(getattr(change, "actor", "") or "")
        if actor and _kinship.is_minor(writer.get(("simulation_state",)) or {}, actor):
            raise ChangeRejected(f"no rite binds a child: {actor}")


def apply_sections(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """The changes whose section has a function of its own. ``False`` for a change that is not of these."""
    if isinstance(change, _ARC_CHANGES):
        _arc(writer, change)
    elif isinstance(change, _LAW_CHANGES):
        _law(writer, change)
    elif isinstance(change, _WORD_CHANGES):
        _word(writer, change)
    elif isinstance(change, _TRAVEL_CHANGES):
        _travel(writer, change)
    elif isinstance(change, _TALK_CHANGES):
        _ambient_talk(writer, change)
    elif isinstance(change, _BROKER_CHANGES):
        _brokers(writer, change)
    elif isinstance(change, (GroupMemberAdded, BrokerKeeperSet)):
        _group_member(writer, change)
    else:
        return False
    return True


# Each takes the changes of one subject, and no change is in two of them.
_FAMILIES = (
    apply_pack, apply_hero, apply_powers, apply_companions, apply_bonds, apply_world, apply_records,
    apply_economy, apply_politics, apply_quests, apply_told, apply_encounters, apply_sections, apply_people, apply_health,
    apply_places, apply_nature, apply_animals,
)


def _apply(writer: _Writer, change: StateChange) -> None:
    _refuse_harm(writer, change)
    _refuse_minor_actor(writer, change)
    if not any(family(writer, change) for family in _FAMILIES):  # pragma: no cover - the vocabulary is closed
        raise ChangeRejected(f"unknown change {change!r}")


def reduce(document: dict[str, Any], changes: list[StateChange], *,
           owned: bool = False) -> tuple[dict[str, Any], JsonPatch]:
    """The document with ``changes`` applied, and the patch of the writes. It is a copy, ``document`` unchanged;
    a caller that owns ``document`` (a copy made for the turn, the commit's own) passes ``owned`` and it is changed
    in place, saving the copy (RQ-6.4)."""
    writer = _Writer(document if owned else copy_state(document))  # a deep copy, about 2.5x faster than deepcopy
    for change in changes:
        _apply(writer, change)
        if isinstance(change, (ItemRemoved, ItemDropped)):
            _unequip_gone(writer)
    return writer.document, writer.patch()
