"""How a turn is told of: the act's kind, its cause, the chronicle's row, and what was last returned."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged, EconomyAdvanced, JournalWritten, PressuresMoved, StateChange, WorldTicked,
)
from app.apps.rpg.rules.later import Cause
from app.apps.rpg.session.turn.world_tick import clock_minute
from app.apps.rpg.foundation.state import access as _sections

# Each mechanic as the turn's outcome names it: its action type and family.
_ACTION_TYPE = {"look": "observe", "wait": "ambient_wait", "clarify": "clarification", "travel": "travel",
                "trade": "trade", "use_item": "use_item", "drop": "drop_item", "give": "give_item", "take": "pick_up_item",
                "rest": "rest",
                "quest": "quest_accept", "practice": "skill_practice", "status": "status_report", "party": "party",
                "order": "companion_order", "talk": "npc_interpretive_dialogue", "fight": "attack",
                "equip": "equip_item", "unequip": "unequip_item", "ability": "use_ability", "let_go": "let_go_of_ability", "hotbar": "hotbar_slot",
                "check": "skill_check",
                "grow": "growth", "growth_service": "growth_service", "learn_power": "learn_power", "rewind": "rewind", "act": "free_action", "note_preference": "preference",
                "explore": "explore", "settings": "settings", "provision": "provision", "story_arc": "story_arc",
                "wayside": "wayside_encounter", "romance": "romance", "work": "work",
                "craft": "craft", "lend": "lend", "own": "own", "steal": "steal", "law": "law", "ride": "ride",
                "broker": "broker", "politics": "politics", "kin": "kin", "word": "word", "rite": "rite",
                "undertaking": "undertaking", "spare": "spare", "treat": "treat",
                "settle": "quest_settle", "stealth": "stealth", "life_story": "life_story", "build": "build", "burn": "burn",
                "game": "game", "animal": "animal", "tell_story": "tell_story"}
_FAMILY = {"look": "observation", "wait": "ambient", "clarify": "clarification", "travel": "travel",
           "trade": "commerce", "use_item": "inventory", "drop": "inventory", "give": "inventory", "take": "inventory",
           "rest": "survival",
           "quest": "quest", "practice": "progression", "status": "status", "party": "party", "order": "party",
           "talk": "social", "fight": "combat", "equip": "inventory", "unequip": "inventory", "ability": "combat", "let_go": "combat",
           "hotbar": "loadout",
           "check": "check", "grow": "progression", "growth_service": "progression", "learn_power": "progression", "rewind": "meta", "act": "action", "note_preference": "meta",
           "explore": "exploration", "settings": "meta", "provision": "survival", "story_arc": "meta",
           "wayside": "encounter", "romance": "social", "work": "commerce",
           "craft": "commerce", "lend": "commerce", "own": "commerce", "steal": "crime", "law": "crime",
           "ride": "travel", "broker": "quest", "politics": "politics", "kin": "social", "word": "social",
           "rite": "faith", "undertaking": "social", "spare": "combat", "treat": "survival",
           "settle": "quest", "stealth": "stealth", "life_story": "meta", "build": "commerce", "burn": "crime",
           "game": "social", "animal": "survival", "tell_story": "social"}


_TOLD_IN_PART = (DialogueExchanged, WorldTicked, PressuresMoved, EconomyAdvanced, JournalWritten)


def _reported(changes: list[StateChange]) -> list[dict[str, Any]]:
    """As the outcome reports them: a world tick's summary, not the sections it replaced (the patch has those)."""
    return [(change.reported() if isinstance(change, _TOLD_IN_PART) else change).model_dump(mode="json")
            for change in changes]


def _told_cause(lines: Sequence[str]) -> dict[str, Any]:
    """The mark of a turn that told the hero why something came about, for its interaction: no one else is told it as
    it was told (delayed-consequences.md, 8). ``lines`` as they were made: joined, they no longer say which is one."""
    return {"told_cause": True} if any(isinstance(line, Cause) for line in lines) else {}


def _chronicled(session: Mapping[str, Any], document: Mapping[str, Any], applied: Sequence[StateChange], *,
                seen_taken: bool) -> dict[str, Any]:
    """The turn's chronicle rows from its whole applied list (living-world.md, section 5), for the commit to store
    outside the document: ``{"chronicle_rows": [...]}``, or nothing."""
    from app.apps.rpg.rules.chronicle import select

    rows = select(_d(_sections.simulation_state_of(session)), _d(_sections.simulation_state_of(document)),
                  list(applied), seen_taken=seen_taken)
    return {"chronicle_rows": rows} if rows else {}


def _your_character(session: Mapping[str, Any], document: Mapping[str, Any]) -> dict[str, Any]:
    """What the turn says of the hero's conduct (conduct-and-character.md, section 4): ``{"your_character": {"line",
    "page"}}``, a word gained or lost and, with the turn that ends the campaign, its last page; or nothing. A field of
    its own beside the result, for the player's screen alone: never among the lines, in ``resolved_result`` or in the
    visible response, all of which a model may read."""
    from app.apps.rpg.rules.conduct import telling
    from app.apps.rpg.session.chronicle_view import ended

    before, after = (_d(_sections.simulation_state_of(one)) for one in (session, document))
    said: dict[str, Any] = {}
    if line := telling.line(before, after):
        said["line"] = line
    if ended(after) and not ended(before) and (page := telling.page(after)):
        said["page"] = page
    return {"your_character": said} if said else {}


def _returned_last(session: Mapping[str, Any]) -> bool:
    """The campaign's last interaction was itself time passing (a world_tick turn): the hero has not acted since."""
    from app.apps.rpg.foundation.state.sections import InteractionsSection

    last = _d(InteractionsSection.from_document(session).extensions.get("last_interaction"))
    return _s(last.get("action_type")) == "world_tick"


def _still_waiting(session: Mapping[str, Any], document: Mapping[str, Any]) -> str:
    """Q-151: the hero's last turn was talk and the one they were talking with is still here once the time away has
    passed, so the recap tells that moment: "The innkeeper has gone back to keeping the inn, still waiting on your
    answer."
    "" otherwise (someone who left is told by the comings and goings)."""
    from app.apps.rpg.foundation.state.sections import InteractionsSection
    from app.apps.rpg.rules import routines
    from app.apps.rpg.session.turn.dialogue import under_way

    last = _d(InteractionsSection.from_document(session).extensions.get("last_interaction"))
    npc_id = under_way(document)
    if _s(last.get("action_type")) != _ACTION_TYPE["talk"] or not npc_id:
        return ""
    simulation = _d(_sections.simulation_state_of(document))
    people = {**_d(_sections.npc_index_of(simulation)), **_d(_d(_sections.world_model_of(simulation)).get("npcs"))}
    focus = _d(_d(_sections.runtime_state_of(document)).get("dialogue_focus"))
    name = _s(_d(people.get(npc_id)).get("name")) or _s(focus.get("target_name")) or npc_id
    found = routines.whereabouts(simulation, clock_minute(document)).get(npc_id)
    activity = found.activity if found else ""
    return (f"{name} has gone back to {activity}, still waiting on your answer." if activity
            else f"{name} is still here, waiting on your answer.")
