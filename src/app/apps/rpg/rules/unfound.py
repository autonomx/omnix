"""The places of a world nobody has found yet (docs/rpg/design/finds-and-old-stories.md, 4.4).

A place its author hid is kept in a section of its own, ``world_model.unfound``, apart from the world's places: whatever
goes over the places to list, count, choose or draw them can't come upon it. The find (``SiteFound``) moves its row in
among them. A place the game master invented in play stands among the world's places from the start, marked ``hidden``;
whoever lists places for the player or a model asks ``still_hidden``, which answers for both. The rooms of an invented
site are places of their own from the start, and as hidden as the site they are in. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

UNFOUND = "unfound"  # the section's key on the world model


def _kept_back(places: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether nobody has found it, or the site it is a room of."""
    return row.get("hidden") is True or _d(places.get(_s(row.get("site_id")))).get("hidden") is True


def unfound(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The author's places still to be found, by id."""
    return {str(place_id): _d(row) for place_id, row in _d(_d(world_model).get(UNFOUND)).items()}


def with_unfound(world_model: Mapping[str, Any]) -> dict[str, Any]:
    """The world with them among its places, for what is settled once for the whole of it as a campaign begins, such as
    the band of a region or where a creature lives. Never for anything shown, told or sent."""
    model = dict(world_model)
    return {**model, "locations": {**_d(model.get("locations")), **unfound(model)}}


def hidden_places(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Every place that has to be found and wasn't yet, by id: the author's, then the invented ones. Not the
    rooms of a site: they are found with it."""
    invented = {str(place_id): _d(row) for place_id, row in _d(_d(world_model).get("locations")).items()
                if _d(row).get("hidden") is True}
    return {**unfound(world_model), **invented}


def is_hidden(world_model: Mapping[str, Any], place_id: str) -> bool:
    model = _d(world_model)
    places = _d(model.get("locations"))
    return place_id in _d(model.get(UNFOUND)) or _kept_back(places, _d(places.get(place_id)))


def still_hidden(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is hidden and nobody has found it: until then it is on no map, in no list and in no prompt."""
    return is_hidden(_d(_sections.world_model_of(simulation)), place_id)


HARDEST = 20  # searching is a d20 with the hero's skill, which may be nothing: beyond it a beginner could never find the place
USUAL = 12


def search_difficulty(said: Any) -> int:
    """What a search must reach to find a hidden place: its own number from 1 to ``HARDEST``, the usual one for anything
    else. The game master wrote percentages (30 to 60) and "moderate", and they were cut to 25: no search ever found
    the site (the Hollowmere playthrough)."""
    return said if isinstance(said, int) and not isinstance(said, bool) and 1 <= said <= HARDEST else USUAL


def comes_out_at(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    """Where a hidden place's roads come out: an invented one's from the lore layer, else its author's own."""
    entries = _d(_d(_sections.lore_layer_of(simulation)).get("entries"))
    place = hidden_places(_d(_sections.world_model_of(simulation))).get(place_id, {})
    return [_s(_d(road).get("to")) for road in _l(_d(_d(entries.get(place_id)).get("play")).get("roads")) or _l(place.get("roads"))]


def was_found(row: Mapping[str, Any]) -> bool:
    """Whether a place had to be found, and was: its town doesn't count on it, whatever its name says."""
    return row.get("found_after") is not None


def came_in_play(row: Mapping[str, Any]) -> bool:
    """Whether a place wasn't there for everybody from the start: raised since, or found (``found_after``, which the
    find writes). Nobody lives or works in it by the world's own hand, and it is none of what a town was made with."""
    return bool(row.get("built")) or was_found(row)


def open_places(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's places that anybody could know of, by id, in the world's order."""
    places = _d(_d(world_model).get("locations"))
    return {str(place_id): _d(row) for place_id, row in places.items() if not _kept_back(places, _d(row))}


__all__ = ["HARDEST", "UNFOUND", "came_in_play", "comes_out_at", "hidden_places", "is_hidden", "open_places", "search_difficulty",
           "still_hidden", "unfound", "was_found", "with_unfound"]
