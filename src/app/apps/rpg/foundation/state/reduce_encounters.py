"""Reductions of encounters on the road and in the wild, and of the fight itself."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from .changes import (
    CombatantHpChanged, CombatStarted, CombatEnded, EncounterSpotted, WaysideCardAdded, EncounterOpened,
    EcologyAdvanced, EncounterAdvanced, EncounterEnded, StateChange, GuardSet, PhaseEntered, CombatAdvanced,
)

from .reduce_writer import _PLAYER, _WORLD, _Writer, ChangeRejected


def apply_encounters(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """Encounters on the road and in the wild, and the fight itself. ``False`` for a change that is not of these."""
    if isinstance(change, EncounterSpotted):
        party = dict(writer.get(_PLAYER + ("party_state",)) or {})
        if change.place:
            party["spotted"] = {"place": change.place, "foe": change.foe, "card_id": change.card_id,
                                "what": change.what, "minutes": change.minutes, "at": change.at,
                                "came_from": change.came_from}
        else:
            party.pop("spotted", None)
        writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, WaysideCardAdded):
        _add_wayside_card(writer, change)
    elif isinstance(change, EncounterOpened):
        _open_encounter(writer, change)
    elif isinstance(change, EncounterAdvanced):
        held = writer.get(_WAYSIDE + ("encounter",))
        if not isinstance(held, dict) or held.get("encounter_id") != change.encounter.get("encounter_id"):
            raise ChangeRejected("no such wayside encounter under way")
        writer.set(_WAYSIDE + ("encounter",), dict(change.encounter))
    elif isinstance(change, EncounterEnded):
        _end_encounter(writer, change)
    elif isinstance(change, EcologyAdvanced):
        _advance_ecology(writer, change)
    elif isinstance(change, CombatStarted):
        combat = writer.get(("simulation_state", "combat_state"))
        if isinstance(combat, dict) and combat.get("active"):
            raise ChangeRejected("a fight is already on")
        writer.set(("simulation_state", "combat_state"), {
            "active": True, "combat_id": change.combat_id, "round": 1, "current_actor_id": "player",
            "participants": {actor: {"hp": hp, "max_hp": hp} for actor, hp in sorted(change.participants.items())},
        })
    elif isinstance(change, CombatantHpChanged):
        participant = writer.get(("simulation_state", "combat_state", "participants", change.actor_id))
        if not isinstance(participant, dict):
            raise ChangeRejected(f"{change.actor_id} is not in the fight")
        maximum = int(participant.get("max_hp") or participant.get("hp") or 0)
        left = max(0, min(maximum, int(participant.get("hp") or 0) + change.delta))
        writer.set(("simulation_state", "combat_state", "participants", change.actor_id), {**participant, "hp": left})
    elif isinstance(change, CombatEnded):
        combat = writer.get(("simulation_state", "combat_state"))
        if not isinstance(combat, dict) or not combat.get("active"):
            raise ChangeRejected("there is no fight to end")
        # what lay on its ground goes with the fight (fight-tactics.md, 12)
        over = {name: value for name, value in combat.items() if name != "ground"}
        writer.set(("simulation_state", "combat_state"), {**over, "active": False, "outcome": change.outcome})
    elif isinstance(change, CombatAdvanced):
        writer.set(("simulation_state", "combat_state"), copy_state(change.combat_state))
    elif isinstance(change, (PhaseEntered, GuardSet)):
        actor = change.actor_id if isinstance(change, PhaseEntered) else change.guard_id
        row = writer.get(("simulation_state", "combat_state", "participants", actor))
        if not isinstance(row, dict):
            raise ChangeRejected(f"{actor} is not in the fight")
        update = ({"phase": change.phase} if isinstance(change, PhaseEntered) else {"guards": change.guarded_id})
        if any(row.get(key) != value for key, value in update.items()):
            writer.set(("simulation_state", "combat_state", "participants", actor), {**row, **update})
    else:
        return False
    return True


_WAYSIDE = ("simulation_state", "wayside")
_ECOLOGY = ("simulation_state", "ecology")


def _advance_ecology(writer: Any, change: EcologyAdvanced) -> None:
    """The last champion met, and a champion's name used, never twice for one creature (enemies.md, 8)."""
    if change.last_champion:
        writer.set(_ECOLOGY + ("last_champion",), dict(change.last_champion))
    if change.name_used and change.definition_id:
        used = writer.get(_ECOLOGY + ("names_used", change.definition_id))
        used = [str(name) for name in used] if isinstance(used, list) else []
        if change.name_used not in used:
            writer.set(_ECOLOGY + ("names_used", change.definition_id), [*used, change.name_used])
    region = str(change.calm.get("region") or "")
    if region:
        writer.set(_ECOLOGY + ("calm", region), dict(change.calm))
    for definition_id, note in sorted(change.bestiary.items()):
        held = writer.get(_ECOLOGY + ("bestiary", definition_id))
        writer.set(_ECOLOGY + ("bestiary", definition_id), _noted(held if isinstance(held, dict) else {}, note))


def _noted(entry: dict[str, Any], note: dict[str, Any]) -> dict[str, Any]:
    """A bestiary entry with a note added (enemies.md, 13b): counts summed, places, ranks, drops and resistances
    gathered once each, a learned weakness kept, and how the kind fights (fight-tactics.md, 15)."""
    out = {"met": int(entry.get("met") or 0) + int(note.get("met") or 0),
           "beaten": int(entry.get("beaten") or 0) + int(note.get("beaten") or 0)}
    for key, single in (("ranks", "rank"), ("regions", "region"), ("terrains", "terrain"), ("drops", "drops"),
                        ("resisted", "resisted")):
        kept = [str(value) for value in entry.get(key) or () if str(value)]
        added = note.get(single)
        for value in (added if isinstance(added, list) else [added] if added else []):
            if str(value) and str(value) not in kept:
                kept.append(str(value))
        out[key] = kept
    for key in ("learned", "habit"):
        out[key] = str(note.get(key) or entry.get(key) or "")
    return out


WAYSIDE_MET_KEPT = 20  # the last encounters ended, kept for the record


def _add_wayside_card(writer: _Writer, change: WaysideCardAdded) -> None:
    """A card the game master cast, at the end of its region's deck, the cards it names as dropped gone from it; a
    card already dealt or drawn is refused."""
    card_id = str(change.card.get("card_id") or "")
    deck = [dict(row) for row in writer.get(_WAYSIDE + ("deck", change.region_id)) or () if isinstance(row, dict)]
    met = writer.get(_WAYSIDE + ("met",)) or ()
    held = writer.get(_WAYSIDE + ("encounter",))
    if not card_id or any(row.get("card_id") == card_id for row in deck) or any(
            isinstance(row, dict) and row.get("card_id") == card_id for row in met) or (
            isinstance(held, dict) and held.get("card_id") == card_id):
        raise ChangeRejected(f"the wayside card {card_id or '?'} is dealt already")
    deck = [row for row in deck if row.get("card_id") not in change.dropped]
    writer.set(_WAYSIDE + ("deck", change.region_id), [*deck, dict(change.card)])


def _open_encounter(writer: _Writer, change: EncounterOpened) -> None:
    """The encounter under way, its card taken from its region's deck, and its strangers among the world's people
    (a seller with their stall and wares)."""
    encounter = dict(change.encounter)
    held = writer.get(_WAYSIDE + ("encounter",))
    if isinstance(held, dict) and held:
        raise ChangeRejected("a wayside encounter is under way already")
    region, card_id = str(encounter.get("region_id") or ""), str(encounter.get("card_id") or "")
    # Hunters are the law's, a challenger the word's, and what a flood brings the land's: drawn from no deck
    # (crime-and-law.md, 11; news, 7; living-nature.md, 4.5).
    if encounter.get("kind") != "bounty_hunters" and encounter.get("challenger") is not True and not encounter.get("nature"):
        deck = [dict(row) for row in writer.get(_WAYSIDE + ("deck", region)) or () if isinstance(row, dict)]
        if not any(row.get("card_id") == card_id for row in deck):
            raise ChangeRejected(f"the wayside card {card_id or '?'} is not in {region or '?'}'s deck")
        writer.set(_WAYSIDE + ("deck", region), [row for row in deck if row.get("card_id") != card_id])
        writer.set(_WAYSIDE + ("drawn", region), int(writer.get(_WAYSIDE + ("drawn", region)) or 0) + 1)
    for made in change.people:
        npc = dict(made.get("npc") or {})
        npc_id = str(npc.get("id") or "")
        if not npc_id or writer.get(_WORLD + ("npcs", npc_id)) is not None:
            raise ChangeRejected(f"{npc_id or 'a stranger'} is already one of the world's people")
        writer.set(_WORLD + ("npcs", npc_id), npc)
        if isinstance(made.get("provider"), dict):
            writer.set(_WORLD + ("providers", npc_id), dict(made["provider"]))
            writer.set(_WORLD + ("offers", npc_id), [dict(row) for row in made.get("offers") or () if isinstance(row, dict)])
            if isinstance(made.get("item_definitions"), dict) and made["item_definitions"]:  # their goods' definitions
                held = dict(writer.get(_WORLD + ("item_definitions",)) or {})
                writer.set(_WORLD + ("item_definitions",), {**held, **made["item_definitions"]})
    writer.set(_WAYSIDE + ("encounter",), encounter)


def _end_encounter(writer: _Writer, change: EncounterEnded) -> None:
    """The encounter over: its strangers gone leave the world, and what the campaign kept of them (their regard,
    memories, place in the index and the sheet's relationships); those kept stay, people who roam where they were
    met."""
    held = writer.get(_WAYSIDE + ("encounter",))
    if not isinstance(held, dict) or held.get("encounter_id") != change.encounter_id:
        raise ChangeRejected(f"the wayside encounter {change.encounter_id} is not under way")
    _leave_world(writer, change.gone, change.kept)
    met = [dict(row) for row in writer.get(_WAYSIDE + ("met",)) or () if isinstance(row, dict)]
    met.append({"encounter_id": change.encounter_id, "card_id": str(held.get("card_id") or ""),
                "kind": str(held.get("kind") or ""), "outcome": change.outcome, "kept": list(change.kept)})
    writer.set(_WAYSIDE + ("met",), met[-WAYSIDE_MET_KEPT:])
    writer.set(_WAYSIDE + ("encounter",), {})


def _leave_world(writer: _Writer, gone: Sequence[str], kept: Sequence[str] = ()) -> None:
    """People met on the road gone from the world, with what the campaign kept of them; those ``kept`` roam."""
    people = writer.get(_WORLD + ("npcs",))
    people = dict(people) if isinstance(people, dict) else {}
    names = []
    for npc_id in gone:
        names.append(str((people.pop(npc_id, None) or {}).get("name") or ""))
    for npc_id in kept:
        if isinstance(people.get(npc_id), dict):
            people[npc_id] = {**{key: value for key, value in people[npc_id].items() if key != "stranger"},
                              "roams": True}
    writer.set(_WORLD + ("npcs",), people)
    for key in ("providers", "offers"):
        rows = writer.get(_WORLD + (key,))
        if isinstance(rows, dict) and any(npc_id in rows for npc_id in gone):
            writer.set(_WORLD + (key,), {npc_id: row for npc_id, row in rows.items() if npc_id not in gone})
    for key in ("relationship_state", "people_memory", "npc_index"):
        rows = writer.get(("simulation_state", key))
        if isinstance(rows, dict) and any(npc_id in rows for npc_id in gone):
            writer.set(("simulation_state", key), {npc_id: row for npc_id, row in rows.items() if npc_id not in gone})
    sheet = writer.get(("state", "relationships"))
    if isinstance(sheet, list) and any(isinstance(row, dict) and row.get("name") in names for row in sheet):
        writer.set(("state", "relationships"), [row for row in sheet
                                                if not (isinstance(row, dict) and _name_gone(row, names))])


def _name_gone(row: dict[str, Any], names: list[str]) -> bool:
    return bool(row.get("name")) and row.get("name") in names
