"""Reductions of a deep quest: its questions and clues, what its spots hold, and how a quest's row is kept."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_str as _s
from . import quest_layers as _quest_layers
from .changes import (
    ClueFound, KnowledgeForgotten, PushedBack, QUEST_ENDED, QuestStatusChanged, SightSeen, SpotAdded, SpotSearched,
    StateChange,
)
from .reduce_table import writes
from .reduce_writer import (
    _ground, _items, _key, _PLAYER, _put, _WORLD, _world_place, _write_items, _Writer, ChangeRejected,
)

_DEEP_QUEST_CHANGES = (*_quest_layers.LAYER_CHANGES, SpotAdded, SpotSearched, SightSeen, KnowledgeForgotten)


def _quest_rows(writer: _Writer, quest_id: str) -> tuple[list[dict[str, Any]], int]:
    quests = writer.get(("simulation_state", "quest_state", "quests"))
    rows = [dict(row) for row in quests] if isinstance(quests, list) else []
    for index, row in enumerate(rows):
        if quest_id in (row.get("quest_id"), row.get("id")):
            return rows, index
    raise ChangeRejected(f"no quest {quest_id}")


def _minute(writer: _Writer) -> int:
    environment = writer.get(("simulation_state", "environment"))
    return int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)


def _write_quests(writer: _Writer, rows: list[dict[str, Any]]) -> None:
    writer.set(("simulation_state", "quest_state", "quests"), rows)
    writer.set(("state", "quests"), copy_state(rows))  # the play screen's projection


def _clue_thing_gone(writer: _Writer, key: str, act: str, name: str, by_hero: bool = True) -> None:
    """A thing a quest's clue is in left the hero for good, by whatever rule, or was put away by whoever minds the
    question: kept on every layer that names it (deep-quests.md, section 8)."""
    quests = writer.get(("simulation_state", "quest_state", "quests"))
    rows = [dict(row) for row in quests if isinstance(row, dict)] if isinstance(quests, list) else []
    if any(row.get("layers") for row in rows):
        _write_quests(writer, [_quest_layers.thing_gone(row, key, act, by_hero, _minute(writer), name) if row.get("layers")
                               else row for row in rows])


def _taken_away(writer: _Writer, takes: str) -> None:
    """A spot taken down with whatever clue lies in it, or a thing gone from where it lies: what whoever minds a
    question did to it (deep-quests.md, section 2). Never anything the hero holds; anything else that lay in the spot
    is left on the ground."""
    if any(_s(item.get("clue")) == takes for item in _items(writer)):
        raise ChangeRejected(f"the hero holds {takes}")
    places = writer.get(_WORLD + ("locations",))
    for place_id, place in list((places if isinstance(places, dict) else {}).items()):
        if not isinstance(place, dict):
            continue
        spots = [dict(spot) for spot in place.get("spots") or () if isinstance(spot, dict)]
        down = any(spot.get("id") == takes for spot in spots)
        if down:
            writer.set(_WORLD + ("locations", place_id), {**place, "spots": [
                {**spot, "gone": True} if spot.get("id") == takes else spot for spot in spots]})
        ground = _ground(writer, place_id)
        lost = [item for item in ground if _s(item.get("clue")) and (item.get("spot") if down else item["clue"]) == takes]
        if lost or (down and any(item.get("spot") == takes for item in ground)):
            writer.set(("simulation_state", "world_items", "by_location", place_id),
                       [{key: value for key, value in item.items() if key != "spot"} if down and item.get("spot") == takes
                        else item for item in ground if item not in lost])
        for item in lost:
            _clue_thing_gone(writer, _s(item["clue"]), "destroyed", str(item.get("name") or ""), by_hero=False)
        if down:
            return
    _clue_thing_gone(writer, takes, "destroyed", "", by_hero=False)  # one never found too: nobody will find it now


def _layered_status(row: dict[str, Any], change: QuestStatusChanged) -> dict[str, Any]:
    """The quest's row with its new status. A layered one is finished once in its life, and is neither failed nor
    given up after (deep-quests.md, section 2)."""
    after = {**row, "status": change.status}
    if not _quest_layers.layered(row):
        return after
    if change.status in QUEST_ENDED and row.get("finished") is True:
        raise ChangeRejected(f"{change.quest_id} has finished: it can't end again")
    if change.status == "completed":
        return {**after, "finished": True}
    return _quest_layers.closed_down(after) if change.status in QUEST_ENDED else after


@writes(*_DEEP_QUEST_CHANGES)
def _deep_quest(writer: _Writer, change: StateChange) -> None:
    """A layered quest's own changes, a spot searched, a thing looked at closely, a memory taken out of somebody
    (deep-quests.md, section 8)."""
    if isinstance(change, SpotSearched):
        place = _world_place(writer, change.location_id)
        spots = [dict(spot) for spot in place.get("spots") or () if isinstance(spot, dict)]
        if not any(spot.get("id") == change.spot_id for spot in spots):
            raise ChangeRejected(f"{change.location_id} has no spot {change.spot_id}")
        writer.set(_WORLD + ("locations", change.location_id), {**place, "spots": [
            {**spot, "searched": True} if spot.get("id") == change.spot_id else spot for spot in spots]})
        return
    if isinstance(change, SpotAdded):
        place = _world_place(writer, change.location_id)
        spots = [dict(spot) for spot in place.get("spots") or () if isinstance(spot, dict)]
        if not change.spot.get("id") or any(spot.get("id") == change.spot["id"] for spot in spots):
            raise ChangeRejected(f"{change.location_id} needs a new spot with an id of its own")
        writer.set(_WORLD + ("locations", change.location_id), {**place, "spots": [*spots, dict(change.spot)]})
        return
    if isinstance(change, SightSeen):
        items = _items(writer)
        if any(_key(item) == change.item_id for item in items):
            _write_items(writer, [{**item, "looked": True} if _key(item) == change.item_id else item for item in items])
            return
        here = str(writer.get(_PLAYER + ("location_id",)) or "")
        ground = _ground(writer, here)
        if not any(_key(item) == change.item_id for item in ground):
            raise ChangeRejected(f"nothing called {change.item_id} is here to look at")
        writer.set(("simulation_state", "world_items", "by_location", here),
                   [{**item, "looked": True} if _key(item) == change.item_id else item for item in ground])
        return
    if isinstance(change, KnowledgeForgotten):
        known = [dict(row) for row in writer.get(_WORLD + ("knowledge",)) or () if isinstance(row, dict)]
        writer.set(_WORLD + ("knowledge",), [
            {**row, "facts": [fact for fact in row.get("facts") or ()
                              if str(fact.get("fact_id") or "") not in change.fact_ids]}
            if row.get("npc_id") == change.npc_id else row for row in known])
        return
    assert isinstance(change, _quest_layers.LAYER_CHANGES)
    rows, index = _quest_rows(writer, change.quest_id)
    try:
        rows[index] = _quest_layers.apply(rows[index], change, minute=_minute(writer),
                                          turn=int(writer.get(("state", "played_turns")) or 0))
    except _quest_layers.LayerRefused as error:
        raise ChangeRejected(str(error)) from error
    _write_quests(writer, rows)
    if isinstance(change, PushedBack) and change.takes:
        _taken_away(writer, change.takes)
    if isinstance(change, ClueFound) and change.gives:  # what was hidden is a thing from now on
        stack = {"qty": 1, **change.gives}
        if change.at:
            ground = _ground(writer, change.at)
            _put(ground, stack)
            writer.set(("simulation_state", "world_items", "by_location", change.at), ground)
        else:
            items = _items(writer)
            _put(items, stack)
            _write_items(writer, items)
