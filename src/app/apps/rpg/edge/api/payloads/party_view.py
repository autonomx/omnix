"""The party as its player may see it (docs/rpg/design/after-hollowmere-plan.md, section 8): each member's row with their
look, their own sheet, what they can learn and how they are armed; and of one who is away, nothing the hero can't know.
The stored rows are left as they are."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_mapping as _mapping
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.rules.combat.companion_arms import arming
from app.apps.rpg.rules.interactions.gear_cards import card
from app.apps.rpg.rules.party.member_powers import open_to
from app.apps.rpg.rules.combat.member_sheet import away, is_away, sheet
from app.apps.rpg.rules.party.paths import offered
from app.apps.rpg.world.looks import item_look

# What a member's row on the sheet says of today: left out for one who is away.
_OF_TODAY = frozenset({"hp", "max_hp", "level", "body", "path", "powers", "learn", "choose_own", "gear", "conditions",
                       "arming", "can_pick", "can_learn"})
# What the party's rows in the simulation's view keep: who they are and where they stand with the hero. What they own is
# never sent (Q-1143): their sheet has what may be told of it.
_ROW = ("npc_id", "name", "role", "kind", "status", "orders", "stance", "wage", "joined_for", "joined_at", "location_id")
_ROW_BESIDE = ("hp", "max_hp", "level", "conditions", "needs", "waiting_at", "waiting_since")


def with_powers_to_learn(state: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The sheet, each member with something to learn with the numbers picks open to them (party.md, 5) and the powers
    they could take for it (powers.md, 8)."""
    party, tree = state.get("party"), _mapping(state.get("ability_tree"))
    if not isinstance(party, list) or not any(isinstance(row, Mapping) and row.get("learn") for row in party):
        return dict(state)
    from app.apps.rpg.rules.powers.contract import told

    def open_now(row: Mapping[str, Any]) -> dict[str, Any]:
        theirs = member(simulation, str(row.get("npc_id") or "")) or {}
        if not theirs:
            return {"can_learn": []}
        return {"can_pick": list(offered(theirs)), "can_learn": [
                {"ability_id": str(ability.get("ability_id")), "name": str(ability.get("name") or ability.get("ability_id")),
                 "description": str(ability.get("description") or ""), "told": told(tree, ability)}
                for ability in open_to(simulation, theirs, tree)]}

    return {**state, "party": [{**row, **open_now(row)} if isinstance(row, Mapping) and row.get("learn") else row
                               for row in party]}


def with_arms(state: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The sheet, each member with what is to be said of how they are armed and what in the pack would serve them better
    (party.md, 5); nothing for one well armed. The stored card is left as it is."""
    party = state.get("party")
    if not isinstance(party, list) or not party:
        return dict(state)
    said = {id(row): arming(simulation, str(row.get("npc_id") or "")) for row in party if isinstance(row, Mapping)}
    return {**state, "party": [{**row, "arming": said[id(row)]} if said.get(id(row)) else row for row in party]}


def with_companions(state: Mapping[str, Any], simulation: Mapping[str, Any], style: str) -> dict[str, Any]:
    """The sheet, each member with their own (``companion``), and one who is away with only what the hero can know."""
    party = state.get("party")
    if not isinstance(party, list) or not party:
        return dict(state)

    def shown(row: Any) -> Any:
        theirs = member(simulation, str(row.get("npc_id") or "")) if isinstance(row, Mapping) else None
        if not theirs:
            return row
        if is_away(simulation, theirs):
            return {**{key: value for key, value in row.items() if key not in _OF_TODAY},
                    "companion": away(simulation, theirs, _where(row))}
        found = sheet(simulation, str(row["npc_id"]))
        level = found["level"]
        return {**row, "companion": {**found, **{part: [_thing(simulation, one, level, style) for one in found[part]]
                                                for part in ("places", "spare", "from_pack")}}}

    return {**state, "party": [shown(row) for row in party]}


def _where(row: Mapping[str, Any]) -> str:
    """Where one who is away is, as their row already has it: only as far as the hero knows."""
    if row.get("held"):
        return f"Held: {row['held_at']}." if row.get("held_at") else "Held, and you don't know where."
    return f"Waiting at {row['waiting']}." if row.get("waiting") else ""


def _thing(simulation: Mapping[str, Any], row: Mapping[str, Any], level: int, style: str) -> dict[str, Any]:
    """A thing on a companion's sheet with its card at their level and its picture; an empty place as it is."""
    item = row.get("item")
    if not isinstance(item, Mapping):
        return dict(row)
    item_id = str(item.get("item_id") or item.get("id") or "")
    return {**{key: value for key, value in row.items() if key != "item"}, "item_id": item_id,
            "name": str(item.get("name") or item_id), "card": card(simulation, item, level=level),
            "look": item_look(item, key=str(item_id or item.get("name")), style=style)}


def without_what_is_theirs(player: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's row in the simulation's view, its party cut to who they are: nothing of what they own, and of one who
    is away neither how they are nor, of one held, where (stealth-and-intrigue.md, section 15)."""
    party = player.get("party_state")
    if not isinstance(party, Mapping):
        return dict(player)
    rows = []
    for row in party.get("companions") or ():
        if isinstance(row, Mapping):
            keys = _ROW if is_away(simulation, row) else (*_ROW, *_ROW_BESIDE)
            rows.append({key: row[key] for key in keys if key in row})
    return {**player, "party_state": {**party, "companions": rows}}


__all__ = ["with_arms", "with_companions", "with_powers_to_learn", "without_what_is_theirs"]
