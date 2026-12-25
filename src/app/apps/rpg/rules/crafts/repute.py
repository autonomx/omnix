"""Who knows what the hero can make (docs/rpg/design/professions.md, section 9). Pure.

Nobody guesses it from a stranger's face: somebody who saw them make a good piece, was given or sold one, or taught
them, keeps a memory of it (``witnessed``), and the word of a master's piece reaches the towns it is told in
(``rules/word/deeds``). Nothing in a pack says who made a thing, so one who is given or sold a piece learns that the
hero makes such things, which is true.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts import trades as T

EVENT = "craft:"  # a memory's event, with the trade after it


def _able(simulation: Mapping[str, Any], trade: str) -> bool:
    return bool(trade) and T.level(simulation, trade) in (C.ABLE, C.MASTER)


def _above_common(rarity: Any) -> bool:
    from app.apps.rpg.rules.interactions import gear

    return _s(rarity) in gear.RARITIES[1:]


def _a(name: str) -> str:
    return f"{'an' if name[:1].casefold() in 'aeiou' else 'a'} {name}"


def text_of(simulation: Mapping[str, Any], trade: str, how: str) -> str:
    return f"{how}; they know {T.word(simulation, trade)}."


def remembers(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    """Whether they keep a memory that whoever they take the hero for knows the trade."""
    from app.apps.rpg.rules.people_memory import memories_met

    return any(_s(row.get("event")) == EVENT + trade for row in memories_met(simulation, npc_id))


def told_here(simulation: Mapping[str, Any], trade: str) -> bool:
    """Whether the word that the hero made a master's piece of the trade has come to this settlement and names them."""
    from app.apps.rpg.rules.economy.market_trade import market_here
    from app.apps.rpg.rules.word import records
    from app.apps.rpg.foundation.state import word_book as S
    from app.apps.rpg.rules.word.telling import telling

    here = market_here(simulation)
    if not here:
        return False
    day = records.day_of(simulation)
    return any(_s(row.get("act")) == "mastered" and word_id.startswith(f"mastered:{trade}:") and not row.get("guise")
               and telling(row, here, day).get("named") is True
               for word_id, row in S.words(simulation).items())


def knows_craft(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    """Whether somebody here knows that the hero is able in a trade: by a memory, or by word that has come here."""
    from app.apps.rpg.rules.intrigue.quests import takes_for_another

    return remembers(simulation, npc_id, trade) or (
        told_here(simulation, trade) and not takes_for_another(simulation, npc_id))


def _name(simulation: Mapping[str, Any], definition_id: str) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition

    return _s(definition(simulation, definition_id).get("name")) or "piece"


def _good(simulation: Mapping[str, Any], definition_id: str) -> str:
    """The trade of a piece above common that the hero has made before; ``""`` for any other."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    if definition_id not in _d(T.part(simulation).get(C.MADE)):
        return ""
    row = definition(simulation, definition_id)
    return T.trade_of(simulation, definition_id, row) if _above_common(_d(row.get("gear")).get("rarity")) else ""


def _worked(simulation: Mapping[str, Any], changes: Sequence[Any]) -> list[tuple[str, str]]:
    """(the trade, what was seen) of the turn's work by the hero's own hands on a piece above common."""
    from app.apps.rpg.foundation.state.changes import HandsUsed, ItemAdded, ItemImproved, PieceMade
    from app.apps.rpg.rules.crafts import materials as M

    if not any(isinstance(change, HandsUsed) for change in changes):
        return []
    made = {change.definition_id for change in changes if isinstance(change, PieceMade)}
    found = [(change.definition_id, f"I saw the hero make {_a(_name(simulation, change.definition_id))}")
             for change in changes if isinstance(change, ItemAdded) and change.definition_id in made
             and _above_common(change.gear.get("rarity"))]
    for change in changes:
        if isinstance(change, ItemImproved) and _above_common(change.gear.get("rarity")):
            row = next((row for row in M.pack(simulation) if M.item_id(row) == change.new_item_id), {})
            if one := M.definition_of(row):
                found.append((one, f"I saw the hero better {_a(_name(simulation, one))} with their own hands"))
    return [(T.trade_of(simulation, one), text) for one, text in found]


def _keeper(simulation: Mapping[str, Any], provider_id: str) -> str:
    """Who stands at a counter now and saw what was sold there: whoever runs a stall kept for a child, whom the keeper
    who moved away handed it to, else its own keeper."""
    from app.apps.rpg.foundation.state import kinship
    from app.apps.rpg.rules.occupation import handed

    if (kept := kinship.kept_stall(simulation, provider_id)) is not None:
        return kept["runner"]
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    return handed(simulation, provider_id) or _s(_d(providers.get(provider_id)).get("npc_id")) or provider_id


def witnessed(simulation: Mapping[str, Any], changes: Sequence[Any], there: Sequence[str]) -> list[tuple[str, str, str]]:
    """(who, the trade, what they remember) of the turn's changes, for a hero who is able or better in the trade now;
    ``there``: who was there and awake. One who knows it already keeps the memory they have."""
    from app.apps.rpg.foundation.state.changes import ItemRemoved, PatternLearned, TradeChanged, TradeRemembered

    if not any(_able(simulation, trade) for trade in T.held(simulation)):
        return []
    found: list[tuple[str, str, str]] = [(npc_id, trade, text) for trade, text in _worked(simulation, changes)
                                         for npc_id in there]
    shops = [keeper for change in changes if isinstance(change, TradeRemembered) and change.deal == "sold"
             and (keeper := _keeper(simulation, change.provider_id))]
    for change in changes:
        if isinstance(change, ItemRemoved) and (change.to_npc or shops):
            one = change.definition_id
            if trade := _good(simulation, one):
                what = _a(_name(simulation, one))
                found += [(change.to_npc, trade, f"The hero gave me {what} such as they make")] if change.to_npc else [
                    (shop, trade, f"The hero sold me {what} such as they make") for shop in shops]
        elif isinstance(change, PatternLearned) and change.how in ("taught", "favour") and change.source:
            trade = T.trade_of(simulation, change.definition_id)
            found.append((change.source, trade, f"I taught the hero to make {_a(_name(simulation, change.definition_id))}"))
        elif isinstance(change, TradeChanged) and change.teacher:
            found.append((change.teacher, change.trade, "I gave the hero a lesson"))
    kept: dict[tuple[str, str], str] = {}
    for npc_id, trade, how in found:
        if npc_id and _able(simulation, trade) and (npc_id, trade) not in kept and not remembers(simulation, npc_id, trade):
            kept[npc_id, trade] = text_of(simulation, trade, how)
    return [(npc_id, trade, text) for (npc_id, trade), text in kept.items()]


__all__ = ["EVENT", "knows_craft", "remembers", "text_of", "told_here", "witnessed"]
