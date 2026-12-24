"""What the hero can do about what they found out (docs/rpg/design/deep-quests.md, sections 2, 4 and 6). Pure.

A matter is one act on a deep quest: an ending taken (``settle|quest|layer|ending``), a question let lie
(``lie|quest|layer``), or a loose end looked into (``follow|quest|layer``). ``choices`` lists them for the reading of a
typed line, those the hero lacks something for included, so that trying one in words is told what is missing;
A fourth, ``take|quest|layer``, is the coin somebody who minds the question offers for leaving it alone (minding.py).
``act`` does one, whichever way it was asked for. An ending that can't be undone, or that closes what was left
unsettled above it, is asked first when it wasn't said on its button.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest.deeper import kept_short
from app.apps.rpg.rules.quest.minding import offer_label, offers, take
from app.apps.rpg.rules.quest.settling import MINUTES, Settled, let_lie, settle, take_up

MOVES = ("settle", "lie", "follow", "take")
IN_THE_LOG = frozenset({*L.RUNNING, "completed"})


def matter_id(move: str, quest_id: str, layer_id: str, ending_id: str = "") -> str:
    return "|".join((move, quest_id, layer_id, *([ending_id] if ending_id else [])))


def named(target_id: str) -> tuple[str, str, str, str] | None:
    """The move, quest, layer and ending an id names; None for any other id."""
    parts = target_id.split("|")
    if parts[0] not in MOVES or len(parts) != (4 if parts[0] == "settle" else 3) or not all(parts):
        return None
    return parts[0], parts[1], parts[2], parts[3] if len(parts) == 4 else ""


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Every matter the hero could mean by a line: its id, and what it is."""
    out: list[tuple[str, str]] = []
    for quest in L.layered_quests(simulation):
        quest_id, title = L.quest_id_of(quest), _s(quest.get("title"))
        if _s(quest.get("status")) not in IN_THE_LOG:
            continue
        for layer in L.layers_of(quest):
            layer_id = _s(layer.get("id"))
            if L.settleable(quest, layer):
                out += [(matter_id("settle", quest_id, layer_id, _s(ending.get("id"))),
                         f"settle {title}: {_s(ending.get('label'))}") for ending in L.endings_of(layer)
                        if L.missing_for(simulation, quest, layer, ending) != "never"]
            if L.can_let_lie(simulation, quest, layer):
                out.append((matter_id("lie", quest_id, layer_id), f"let it lie: {_s(layer.get('question'))}"))
            out += [(matter_id("take", quest_id, layer_id), offer_label(simulation, layer, move))
                    for move in offers(simulation, quest, layer)]
        if not kept_short(simulation):
            out += [(matter_id("follow", quest_id, _s(layer.get("id"))), f"look into it: {_s(_d(layer.get('loose_end')).get('line'))}")
                    for layer in L.loose_ends(quest)]
    return out


def warning(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
            ending: Mapping[str, Any]) -> str:
    """What an ending's button says first: that it can't be undone, what it pays when that is nothing, and that
    taking it closes what is still unsettled above it ("" when there is nothing to say)."""
    said = []
    if ending.get("irreversible") is True:
        said.append("This can't be undone.")
    if _s(ending.get("pays")) == "none" and not quest.get("paid"):
        said.append("It pays nothing.")
    above = []
    for other in L.layers_of(quest):
        if _s(other.get("id")) == _s(layer.get("id")):
            break
        if _s(other.get("state")) in L.STANDING:
            above.append(_s(other.get("question")))
    if above:
        said.append(f"It closes for good: {' '.join(above)}")
    return " ".join(said)


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, confirmed: bool = False) -> Settled:
    """The matter done, or why it can't be."""
    asked = named(target_id)
    if asked is None:
        return Settled(lines=["There is nothing like that in your log."], refused=True)
    move, quest_id, layer_id, ending_id = asked
    if move == "lie":
        return let_lie(simulation, quest_id, layer_id)
    if move == "follow":
        return take_up(simulation, quest_id, layer_id)
    quest = L.quest_named(simulation, quest_id)
    layer = L.layer_named(quest, layer_id)
    if move == "take":
        changes, lines = take(simulation, quest, layer)
        return Settled(changes, lines, minutes=MINUTES) if changes else Settled(
            lines=["Nobody here is offering you anything."], refused=True)
    ending = next((row for row in L.endings_of(layer) if _s(row.get("id")) == ending_id), {})
    said = warning(simulation, quest, layer, ending) if ending else ""
    if said and not confirmed and not L.missing_for(simulation, quest, layer, ending):
        return Settled(lines=[f"{_s(ending.get('label'))}? {said}"], refused=True, asks=_s(ending.get("label")))
    return settle(simulation, quest_id, layer_id, ending_id, turn_key=turn_key)


def out_of_reach(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether an id names an ending that can't be taken now: the player is never told that there is one."""
    asked = named(target_id)
    if asked is None or asked[0] != "settle":
        return False
    quest = L.quest_named(simulation, asked[1])
    layer = L.layer_named(quest, asked[2])
    ending = next((row for row in L.endings_of(layer) if _s(row.get("id")) == asked[3]), {})
    return not ending or not L.settleable(quest, layer) or bool(L.missing_for(simulation, quest, layer, ending))


__all__ = ["MOVES", "act", "choices", "matter_id", "named", "out_of_reach", "warning"]
