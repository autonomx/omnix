"""What the narrator is told of a deep quest (docs/rpg/design/deep-quests.md, section 6). Pure.

``odd`` is what is strange here as far as the hero can see it: what they have found, and what never added up. Those are
the only things it may tell as unexplained. ``plain`` is what lies in sight where they stand, a clue's first sight
among the other ordinary things with nothing to say which is which. The narrator is never told a clue nobody has found,
an answer, who minds, a loose end that isn't in the log, or that there is more to find.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.quest_layers import COLD, SHOWN, TAKEN
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules import spots

MOST = 12  # lines of each: a long quest's early clues are left out before its late ones


def _found_lines(quest: Mapping[str, Any]) -> list[str]:
    rows = [clue for layer in L.layers_of(quest) for clue in L.clues_of(layer) if L.found(clue)]
    rows.sort(key=lambda clue: int(clue.get("found") or 0))
    return [_s(clue.get("log")) or _s(clue.get("line")) for clue in rows]


def odd(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero has found, and the loose ends in their log, of every quest under way or not yet forgotten."""
    lines: list[str] = []
    for quest in L.layered_quests(simulation):
        if _s(quest.get("status")) not in {"active", "completed"} or quest.get("archived") is True:
            continue
        lines += _found_lines(quest)
        lines += [_s(_d(layer.get("loose_end")).get("line")) for layer in L.layers_of(quest)
                  if L.loose_state(layer) in {SHOWN, TAKEN, COLD}]
    return list(dict.fromkeys(filter(None, lines)))[-MOST:]


def questions(simulation: Mapping[str, Any]) -> list[str]:
    """The questions the hero is on, as the log asks them."""
    from app.apps.rpg.rules.quest.log import objective

    return [f"{_s(quest.get('title'))}: {objective(quest)}" for quest in L.layered_quests(simulation)
            if _s(quest.get("status")) == "active"]


def plain(simulation: Mapping[str, Any]) -> list[str]:
    """What can be seen where the hero stands without looking for it: what lies in the open, and in the parts of the
    place they have been through, each as it looks to somebody who doesn't know. Every thing there is listed, so the
    list itself points at none."""
    lines: list[str] = []
    for spot in spots.spots_here(simulation):
        if spot.get("searched") is True and _s(spot.get("first_sight")):
            lines.append(_s(spot.get("first_sight")))
    clues = {(_s(source.get("id"))): _s(clue.get("first_sight"))
             for quest in L.quests(simulation) for layer in L.layers_of(quest) for clue in L.clues_of(layer)
             for source in map(_d, _l(clue.get("sources")))
             if _s(source.get("kind")) == "spot" and not L.found(clue) and _s(clue.get("first_sight"))}
    lines += [clues[_s(spot.get("id"))] for spot in spots.spots_here(simulation)
              if spot.get("searched") is True and _s(spot.get("id")) in clues]
    for _, row in spots.within_reach(simulation):
        name, about = _s(row.get("name")), _s(row.get("description"))
        lines.append(_s(row.get("first_sight")) or (f"{name}: {about}" if name and about else name))
    return sorted(dict.fromkeys(filter(None, lines)))[:MOST]


def for_narrator(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The scene's odd things, plain things and questions; {} in a place without spots while no such quest is on."""
    from app.apps.rpg.rules import routines

    strange, asked = odd(simulation), questions(simulation)
    watched = strange or asked or spots.keeps_spots(simulation, routines.hero_location(simulation))
    if not watched:
        return {}
    seen = plain(simulation)
    return {"odd": strange, **({"questions": asked} if asked else {}), **({"in_sight": seen} if seen else {})}


# The changes that close a question: the scene that tells it is the quest's, though no question is on after it.
_CLOSES = frozenset({"layer_settled", "question_let_lie", "question_lost", "quest_bottom_reached"})


def read_before_shown(simulation: Mapping[str, Any], changed: Iterable[str] = ()) -> bool:
    """Whether a scene told here is one of a deep quest's, read once more before it is shown (Q-848): the hero is on
    one of its questions, or closed one with this turn (``changed``: the types of its changes), or stands where things
    are looked for with its clues in hand."""
    from app.apps.rpg.rules import routines

    return bool(questions(simulation)) or not _CLOSES.isdisjoint(changed) or (
        spots.keeps_spots(simulation, routines.hero_location(simulation)) and bool(odd(simulation)))


__all__ = ["MOST", "for_narrator", "odd", "plain", "questions", "read_before_shown"]
