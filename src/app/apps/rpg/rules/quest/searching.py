"""What searching a spot, looking closely at a thing and noticing find (docs/rpg/design/deep-quests.md, section 2).

Three acts, never mixed. Searching one spot shows what is in plain sight there whatever the roll, and marks it as
searched; a good roll also finds what is hidden in the spot itself. A close look at a thing finds what is in the thing,
with no roll. Noticing takes in the place as a whole. A clue is found only while its question is open: before that the
same act shows its first sight, and a search that finds nothing says so in one way, whether something waits or not.
The pieces of old stories (finds-and-old-stories.md, 4.2) are found by the same acts, after the clues and with no
question, and a close look at a thing that has a text reads it.
Pure: each returns the changes and the lines, and the roll is ``rules/checks.py``'s.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import QuestionOpened, SightSeen, SpotSearched, StateChange
from app.apps.rpg.rules import finds
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.layer_steps import clue_met

WON = frozenset({"strong", "success", "cost"})
Found = tuple[list[StateChange], list[str]]


def _sources(simulation: Mapping[str, Any], kind: str, source_id: str, way: str = "") -> Iterator[
        tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]]:
    """Every clue that something could give, once each: its quest, its layer, itself, and the source that names it
    (the first of them, by ``way`` when one is asked for)."""
    for quest in L.quests(simulation):
        for layer in L.layers_of(quest):
            for clue in L.clues_of(layer):
                if L.put_away(layer, clue):
                    continue
                named = next((source for source in map(_d, _l(clue.get("sources")))
                              if source_id and _s(source.get("kind")) == kind and _s(source.get("id")) == source_id
                              and way in {"", _s(source.get("way"))}), None)
                if named is not None:
                    yield quest, layer, clue, named


def _pointed_at(simulation: Mapping[str, Any], source_id: str) -> tuple[list[StateChange], set[str]]:
    """A loose end that points at what is being searched, followed by the search itself while its quest is under way:
    the next question opens first, and its clues can be found by this very search. The layers it opened, by id."""
    from app.apps.rpg.rules.quest.settling import take_up

    changes: list[StateChange] = []
    opened: set[str] = set()
    for quest in L.layered_quests(simulation):
        if _s(quest.get("status")) != "active":
            continue
        for layer in L.loose_ends(quest):
            if source_id not in map(_s, _l(_d(layer.get("loose_end")).get("at"))):
                continue
            below = L.later_layer(quest, layer)
            taken = take_up(simulation, L.quest_id_of(quest), _s(layer.get("id")))
            if taken.refused or not taken.changes:
                continue
            changes += taken.changes
            if below:
                changes.append(QuestionOpened(quest_id=L.quest_id_of(quest), layer_id=_s(below.get("id")),
                                              question=_s(below.get("question"))))
                opened.add(f"{L.quest_id_of(quest)}|{_s(below.get('id'))}")
    return changes, opened


def _open(quest: Mapping[str, Any], layer: Mapping[str, Any], opened: set[str]) -> bool:
    """Whether a layer's clues can be found: its question was asked, and the hero has or had the quest."""
    return bool(_s(layer.get("state"))) or f"{L.quest_id_of(quest)}|{_s(layer.get('id'))}" in opened


def _questions(simulation: Mapping[str, Any], changes: list[StateChange]) -> list[str]:
    return [f"{_s(L.quest_named(simulation, change.quest_id).get('title'))}: {change.question}" for change in changes
            if isinstance(change, QuestionOpened)]


def _names(rows: list[dict[str, Any]]) -> str:
    return ", ".join(name for row in rows if (name := _s(row.get("name"))))


def search_spot(simulation: Mapping[str, Any], spot_id: str, band: str) -> Found:
    """One spot gone through: what is in plain sight there, and with a good roll what is hidden in it."""
    place, spot = spots.spot_named(simulation, spot_id)
    changes: list[StateChange] = []
    if spot.get("searched") is not True:
        changes.append(SpotSearched(location_id=place, spot_id=spot_id, name=_s(spot.get("name"))))
    followed, opened = _pointed_at(simulation, spot_id)
    changes += followed
    lines = _questions(simulation, followed)
    seen: list[str] = [_s(spot.get("first_sight"))] if _s(spot.get("first_sight")) else []
    for quest, layer, clue, source in _sources(simulation, "spot", spot_id):
        if L.found(clue):
            seen.append(_s(clue.get("log")) or _s(clue.get("line")))
        elif band in WON and _open(quest, layer, opened):
            met, line = clue_met(quest, layer, clue, from_id=spot_id, at=place, shown=True)
            if met.gives:
                met = met.model_copy(update={"gives": {**met.gives, "spot": spot_id}})
            changes.append(met)
            seen.append(_s(source.get("line")) or _s(clue.get("line")))
            lines.append(line)
        elif _s(clue.get("first_sight")):
            seen.append(_s(clue.get("first_sight")))
    pieces, told = finds.pieces_at(simulation, "spot", spot_id, place, shown=band in WON)
    changes += pieces
    seen += told
    lying = _names(spots.in_spot(simulation, spot_id))
    if lying:
        seen.append(f"In {_s(spot.get('name')) or 'it'}: {lying}.")
    return changes, [*dict.fromkeys(seen), *lines] or [spots.NOTHING]


def look_around(simulation: Mapping[str, Any], location_id: str, band: str, *, noticing: bool,
                people: str = "") -> Found:
    """A search that names no spot, or noticing, in a place that keeps spots: what lies about in the open, and for
    noticing whoever is here and the clues the place itself shows. Finding nothing says so in one way."""
    changes: list[StateChange] = []
    lines: list[str] = []
    seen: list[str] = []
    if band in WON:
        lying = _names(spots.in_the_open(simulation, location_id))
        seen += [f"Lying here: {lying}."] if lying else []
        seen += [f"You notice: {people}."] if noticing and people else []
        if noticing:
            followed, opened = _pointed_at(simulation, location_id)
            changes += followed
            lines += _questions(simulation, followed)
            for quest, layer, clue, source in _sources(simulation, "place", location_id, "notice"):
                if not L.found(clue) and _open(quest, layer, opened):
                    met, line = clue_met(quest, layer, clue, from_id=location_id, at=location_id, shown=True)
                    changes.append(met)
                    seen.append(_s(source.get("line")) or _s(clue.get("line")))
                    lines.append(line)
            pieces, told = finds.pieces_at(simulation, "place", location_id, location_id, way="notice")
            changes += pieces
            seen += told
    return changes, [*seen, *lines] or [spots.NOTHING]


def clue_thing(simulation: Mapping[str, Any], item_id: str) -> tuple[str, dict[str, Any]]:
    """The thing with a clue in it that ``item_id`` names, in the hero's hands or within reach: "carried" or the place
    whose ground holds it, and its row; ("", {}) for any other thing."""
    rows = [*(("carried", row) for row in spots.carried(simulation)), *spots.within_reach(simulation)]
    return next(((where, row) for where, row in rows if item_id and _s(row.get("clue"))
                 and item_id in {_s(row.get("item_id") or row.get("id")), _s(row.get("clue"))}), ("", {}))


def look_closely(simulation: Mapping[str, Any], item_id: str) -> Found | None:
    """A close look at a thing a quest's clue is in, or that can be read or is a piece of an old story; None for every
    other thing. Before its question is open a clue shows its first sight and no more, however often. The clue comes
    first, then the text: that it was read, and never its words (``finds.page``)."""
    where, row = clue_thing(simulation, item_id)
    if not row:
        return None
    key, stack_id = _s(row.get("clue")), _s(row.get("item_id") or row.get("id"))
    changes, opened = _pointed_at(simulation, key)
    lines = _questions(simulation, changes)
    seen: list[str] = []
    for quest, layer, clue, source in _sources(simulation, "thing", key):
        if L.found(clue):
            seen.append(_s(clue.get("log")) or _s(clue.get("line")))
        elif _open(quest, layer, opened):
            met, line = clue_met(quest, layer, clue, from_id=key, at="" if where == "carried" else where, shown=True)
            if met.gives and _s(row.get("spot")):
                met = met.model_copy(update={"gives": {**met.gives, "spot": _s(row.get("spot"))}})
            changes.append(met)
            seen.append(_s(source.get("line")) or _s(clue.get("line")))
            lines.append(line)
    from app.apps.rpg.rules import routines

    at = routines.hero_location(simulation) if where == "carried" else where
    text_id, name = _s(row.get("reads")), _s(row.get("name"))
    found, told = (finds.read(simulation, text_id, kind="thing", source_id=key, name=name, place_id=at) if text_id
                   else finds.pieces_at(simulation, "thing", key, at))
    if not seen:
        seen = [_s(row.get("first_sight")) or ("" if told else f"{name}, and nothing more to it.")]
        here = where == "carried" or not _s(spots.spot_named(simulation, _s(row.get("spot")))[1].get("with"))
        if row.get("looked") is not True and here:
            changes.append(SightSeen(item_id=stack_id))
    return [*changes, *found], [*(line for line in dict.fromkeys([*seen, *told]) if line), *lines]


__all__ = ["WON", "clue_thing", "look_around", "look_closely", "search_spot"]
