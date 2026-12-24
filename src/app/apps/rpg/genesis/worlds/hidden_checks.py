"""Whether a hidden place of a world's author can be found, and is given away by nothing before that
(docs/rpg/design/finds-and-old-stories.md, sections 4.4 and 10). Pure: it reads a revision's rows and names what is
wrong with them, nothing of what is right.

A campaign keeps such a place apart from its places until it is found, so whatever names it earlier would send the
player, a person or a model to somewhere there isn't. What may name it: its own row, the roads of a place behind it, an
old story, a letter, what a person knows, and the key that opens it.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.finds import quests_opened
from app.apps.rpg.rules.secrets import SECRET_FIELDS, public_canon, secrets_held, without_secrets

from .hidden_lore import _ABOUT, without_places
from .lore_sections import _PLACE_KINDS, _of_kind, lore_entities, lore_location_rows, lore_rows
from .published_finds import is_hidden, own_roads, without_hidden, world_secrets

INSIDE = ":interior"
HARDEST = 20  # searching is a d20 with the hero's skill, which may be nothing: beyond it a beginner could never find the place
# A town by its author's own words (world/map_atlas.py reads them so): never a room somebody finds.
TOWN = frozenset({"settlement", "town", "village", "city", "hamlet", "outpost"})
# What may name a hidden place: found by the player, or told by a person who knows of it.
_MAY_NAME = frozenset({"old_stories", "place_finds", "texts", "knowledge"})
_MAY_HOLD_ITS_ID = _MAY_NAME | frozenset(_ABOUT) | {"indexes", "manifest", "discovery_state", "opens", "left_by", "atlas"}
_NO_WORDS = SECRET_FIELDS | _MAY_NAME | {"gm_guide", "indexes", "manifest", "visibility"}
KEPT_FROM_PLAYERS = frozenset({"hidden_from_player", "gm_only"})
_NAMED_AT_MOST = 3


def hidden_findings(canon: Mapping[str, Any], topology: Mapping[str, Any], places: Iterable[Mapping[str, Any]], *,
                    blueprints: Iterable[Mapping[str, Any]] = ()) -> list[str]:
    """What is wrong with the world's hidden places. ``places``: the world's, as a launch reads them; ``blueprints``:
    the revision's map requirements, each with the level of a place's map."""
    rows = {clean_text(row.get("id")): dict(row) for row in places if clean_text(row.get("id"))}
    hidden = {place_id: row for place_id, row in rows.items() if is_hidden(row)}
    found = [(place_id.removesuffix(INSIDE), f"its inside {place_id} isn't marked as hidden") for place_id, row in rows.items()
             if place_id.endswith(INSIDE) and place_id.removesuffix(INSIDE) in hidden and place_id not in hidden]
    if hidden:
        found += [(place_id, problem) for place_id, row in hidden.items() for problem in (
            *_says(place_id, canon, topology), *_reached(place_id, row, rows), *_town(place_id, row, canon, blueprints))]
        found += _told_of(hidden, canon)
        found += _given_away(hidden, canon, topology)
    return [f"play_section_bad_hidden_place:locations:{place_id}: {problem}" for place_id, problem in dict.fromkeys(found)]


def starts_hidden(topology: Mapping[str, Any], canon: Mapping[str, Any], start: str) -> bool:
    """Whether an opening would begin in a place that has to be found, or inside one."""
    return any(clean_text(row.get("id")) in (start, start.removesuffix(INSIDE)) and is_hidden(row)
               for row in lore_location_rows(canon, topology))


# -- the place itself --------------------------------------------------------------------------------------------------


def _says(place_id: str, canon: Mapping[str, Any], topology: Mapping[str, Any]) -> list[str]:
    row = next((row for row in lore_location_rows(canon, topology) if clean_text(row.get("id")) == place_id), {})
    secrets, name = world_secrets(canon, topology), clean_text(row.get("name"))
    found = [] if name else ["it has no name"]
    hard = row.get("difficulty")
    if hard is not None and (not isinstance(hard, int) or isinstance(hard, bool) or not 1 <= hard <= HARDEST):
        found.append(f"its difficulty is {hard}: a whole number from 1 to {HARDEST}, which is what a die alone can reach")
    if name and without_secrets(name, secrets) != name:
        found.append("its name tells a secret")
    if not without_secrets(clean_text(row.get("description")), secrets):
        found.append("nothing says what it looks like, once the secrets are out of its description")
    return found


def _reached(place_id: str, row: Mapping[str, Any], rows: Mapping[str, Mapping[str, Any]]) -> list[str]:
    roads = [road["to"] for road in own_roads(row)]
    if not roads:
        return ["it has no roads: nobody could find it"]
    found = [f"its road leads to {to}, which isn't there" for to in roads if to not in rows or to == place_id]
    behind = [to for to in roads if is_hidden(_d(rows.get(to)))]
    if behind and len(roads) > 1:
        found.append(f"it lies behind {behind[0]}, which is hidden itself: that must be its only road")
    at, seen = place_id, set()
    while at in rows and is_hidden(_d(rows[at])) and at not in seen:
        seen.add(at)
        at = next((road["to"] for road in own_roads(_d(rows[at]))), "")
    if at in seen:
        found.append("its roads lead only from one hidden place to another")
    region = _region(place_id, rows)
    if not any(_region(other, rows) == region for other, one in rows.items() if not is_hidden(one)):
        found.append("its region has no place that anybody can enter")
    return found


def _region(place_id: str, rows: Mapping[str, Mapping[str, Any]]) -> str:
    whole = _d(rows.get(place_id.removesuffix(INSIDE)))
    return clean_text(_d(rows.get(place_id)).get("region_id")) or clean_text(whole.get("region_id"))


def _town(place_id: str, row: Mapping[str, Any], canon: Mapping[str, Any], blueprints: Iterable[Mapping[str, Any]]) -> list[str]:
    own = [row, *(entity for entity in lore_entities(canon) if clean_text(entity.get("id")) == place_id)]
    tags = {clean_text(tag).casefold() for one in own for tag in _l(one.get("tags"))}
    kinds = {clean_text(one.get("kind")).casefold() for one in own}
    levels = {clean_text(_d(need).get("level")).casefold() for need in blueprints if clean_text(_d(need).get("location_id")) == place_id}
    capital = any(clean_text(_d(region).get("capital")) == place_id for region in _l(canon.get("regions")))
    if any(_l(one.get("services")) for one in own) or TOWN & (tags | kinds | levels) or capital:
        return ["it is a town or offers services: a hidden place has neither"]
    return []


# -- who gives it away -------------------------------------------------------------------------------------------------


def _told_of(hidden: Mapping[str, Mapping[str, Any]], canon: Mapping[str, Any]) -> Iterable[tuple[str, str]]:
    """The stories that make a place known which lies behind another hidden one (section 4.4)."""
    for story in map(_d, _l(canon.get("old_stories"))):
        for row in map(_d, _l(story.get("comes_of_it"))):
            place_id = clean_text(row.get("entry"))
            if clean_text(row.get("kind")) == "knows" and place_id in hidden and any(
                    road["to"] in hidden for road in own_roads(hidden[place_id])):
                yield place_id, f"{clean_text(story.get('id'))} makes it known, and it lies behind another hidden place"


def _given_away(hidden: Mapping[str, Mapping[str, Any]], canon: Mapping[str, Any], topology: Mapping[str, Any]) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for road in map(_d, _l(topology.get("routes"))):
        ends = {clean_text(road.get("from")), clean_text(road.get("to"))}
        found += [(place_id, "the world has a road to it: only its own `roads` may lead there") for place_id in hidden if place_id in ends]
    world = {**canon, "locations": lore_location_rows(canon, topology),
             "topology": {key: value for key, value in topology.items() if key not in ("locations", "routes")}}
    own = {**{place_id: place_id for place_id in hidden},  # a quest that asks for what lies there asks for the place
           **{clean_text(_d(spot).get("id")): place_id for place_id, row in hidden.items() for spot in _l(row.get("spots"))}}
    named = _ids_pattern(own)
    for place_id, where in _ids(world, named, own, hidden, ""):
        found.append((place_id, f"{where} names it"))
    # Its words: of what anybody may read from the first day, its own entries aside.
    shown = without_places(public_canon(canon, secrets_held(topology)), hidden)
    shown["locations"] = without_hidden(lore_location_rows(canon, topology))
    for place_id, row in hidden.items():
        name = re.sub(r"^the\s+", "", clean_text(row.get("name")), flags=re.IGNORECASE)
        if name:
            pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
            places = list(dict.fromkeys(_words(shown, pattern, hidden, "")))
            found += [(place_id, f"{where} says its name: give it one that nothing else in the world has")
                      for where in places[:_NAMED_AT_MOST]]
    return found


def told_early_findings(canon: Mapping[str, Any], topology: Mapping[str, Any]) -> list[str]:
    """The pages and facts of the lore that say, in its own words, what a quest asks for which only an old story opens
    (section 8). A row about nothing but that quest isn't shown before it opens; one about others too is, and is refused.
    A title of one word may be any word, and is not looked for."""
    if not _l(canon.get("old_stories")):
        return []
    quests = {clean_text(row.get("quest_id") or row.get("id")): row for row in lore_rows(canon, "quests")}
    opened = quests_opened(_l(canon.get("old_stories")), _l(canon.get("fact_effects")), quests.values())
    shown = without_places(public_canon(canon, secrets_held(topology)), opened)
    lore = {key: shown.get(key) for key in _ABOUT}
    found: list[str] = []
    for quest_id in sorted(opened & set(quests)):
        words = [text.rstrip(". ") for key in ("title", "objective") if " " in (text := clean_text(quests[quest_id].get(key)))]
        if words:
            pattern = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, words))})(?!\w)", re.IGNORECASE)
            found += [f"play_section_told_early:quests:{quest_id}: {where} tells it, and only an old story opens it"
                      for where in list(dict.fromkeys(_words(lore, pattern, {}, "")))[:_NAMED_AT_MOST]]
    return found


def _ids_pattern(ids: Iterable[str]) -> re.Pattern[str]:
    any_of = "|".join(re.escape(one) for one in sorted(filter(None, ids), key=len, reverse=True))
    return re.compile(rf"(?:^|(?<=[\s,;(\[=@])|(?<=reach:)|(?<=visited:))({any_of})(?=$|[\s,;)\]=@])")


def _ids(value: Any, named: re.Pattern[str], own: Mapping[str, str], hidden: Mapping[str, Any], path: str) -> Iterable[tuple[str, str]]:
    """Each place that a row names by its id, with where."""
    if isinstance(value, str):
        for one in named.findall(value):
            yield own[one], path
    elif isinstance(value, Mapping):
        if _is_place_of(value, hidden):
            return
        for key, child in value.items():
            if str(key) in _MAY_HOLD_ITS_ID or (path == "entities" and str(key) in hidden):
                continue
            for one in named.findall(str(key)):
                yield own[one], path
            yield from _ids(child, named, own, hidden, _step(path, str(key)))
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _ids(child, named, own, hidden, _step(path, clean_text(_d(child).get("id") or _d(child).get("npc_id"))))


def _words(value: Any, name: re.Pattern[str], hidden: Mapping[str, Any], path: str) -> Iterable[str]:
    if isinstance(value, str):
        if name.search(value):
            yield path
    elif isinstance(value, Mapping):
        if _is_place_of(value, hidden) or clean_text(value.get("visibility")) in KEPT_FROM_PLAYERS:
            return
        for key, child in value.items():
            if str(key) not in _NO_WORDS:
                yield from _words(child, name, hidden, _step(path, str(key)))
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _words(child, name, hidden, _step(path, clean_text(_d(child).get("id") or _d(child).get("npc_id"))))


def _is_place_of(row: Mapping[str, Any], hidden: Mapping[str, Any]) -> bool:
    """A hidden place's own row, wherever the world keeps it."""
    kind = clean_text(row.get("kind"))
    return clean_text(row.get("id")) in hidden and (not kind or _of_kind(kind, _PLACE_KINDS))


def _step(path: str, one: str) -> str:
    return path if not one else f"{path}.{one}" if path else one


__all__ = ["hidden_findings", "starts_hidden", "told_early_findings"]
