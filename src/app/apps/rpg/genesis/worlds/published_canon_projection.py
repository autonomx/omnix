"""Project structured published-world canon into player-safe Campaign Bible pages."""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.genesis.forge.world_forge_play_choices import CHOICE_ROLE
from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.published_world_setup import published_locations
from app.apps.rpg.rules.contracts import public_canon
from app.apps.rpg.rules.finds import come_across
from app.apps.rpg.rules.secrets import secrets_held
from app.apps.rpg.rules.unfound import was_found
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.foundation.state import access as _sections
from .hidden_lore import without_places
from .published_finds import found_in_play

from .world_play_sections import BESTIARY_PLAY
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping
from app.apps.rpg.foundation.safe_values import mapping_rows as _rows


# Entities the world's author wrote: runtime lore never generates over them.
AUTHORED_CANON = "published_world"
# A person's fields their public page leaves out: their secrets; who they are inside (the profile: temperament, never
# told by number, Q-134, and leanings, never told by name, party.md, 2), which the rules and the line writer read
# from the world (rules/dialogue/profiles.py); the party's own bookkeeping (party.md, 1 and 7); and whom
# they like and don't, whom they owe and what they are able in, which the hero learns in play (social-life.md, 9; npc-lives.md, 7).
# What a being can do and what hurts it, whom a power is learned from (powers.md, 9): also learned in play, by asking.
_OF_POWERS = frozenset({"power_user", "powers", "harm", "teaches_powers", "wards"})
# What somebody could show the hero the making of: learned by asking them (professions.md, 11).
_OF_TRADES = frozenset({"teaches_patterns"})
# Who is held, by whom and where is learned in play too (stealth-and-intrigue.md, 17).
# These in no part of the bible at all, whose places' entities go to the model whole (runtime_lore_materialization.py):
# a ward's row says what it holds, and from whom it may be had (powers.md, 10).
_LEARNED_IN_PLAY = frozenset({"power_user", "teaches_powers", "teaches_patterns", "wards", "captive",
                               # what can be read and what happened long ago: rules/finds.py alone says any of it
                               # (finds-and-old-stories.md, 8)
                               "reads", "inscriptions", "left_by", "old_stories", "place_finds"})
_LEARNED_BY_ASKING = frozenset({"guise", "freed"})  # a quest's conditions (stealth-and-intrigue.md, 7 and 15)
_NOT_ON_THE_PAGE = frozenset({"secrets", "profile", "recruitable", "personal_story", "ties", "trades", "captive", "owes",
                              "roams", "moves"}) | _OF_POWERS | _OF_TRADES
# How a creature fights is learned by fighting it (fight-tactics.md, 15): what its author gives it for play, and the words
# World Forge gave it that say the same.
_OF_FIGHTS = frozenset({"moves", "tactics", "size", "reach", "pace", "fights_by", "fights_from", "build", "pace_word",
                        "creature_archetype", "creature_behaviour", "creature_kind", "creature_company"})
# Where a creature goes with the year is learned by meeting it (living-nature.md, 3.5).
_OF_NATURE = frozenset({"grounds", "follows", "away_season", "away_terrain", "tame", "diet", "large", "price_meals", "bred"})


# The same of a person in a compiled canon, whose entities are shown whole.
_OF_A_PERSON = frozenset({"recruitable", "personal_story", "ties", "trades", "owes", "moves"})
_COMPILED = frozenset({"documents", "entities", "facts", "relationships", "retrieval_cards", "indexes",
                       "generation_provenance"})


def _without_powers(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _without_powers(row) for key, row in value.items() if key not in _LEARNED_IN_PLAY}
    return [_without_powers(row) for row in value] if isinstance(value, (list, tuple)) else value


def _without_choices(bible: dict[str, Any]) -> dict[str, Any]:
    """A compiled canon without what World Forge asked its entities for play's sake: the compiler makes a fact, a card
    and a link of every field, and whom somebody can't stand or owes would be there for anyone to look up."""
    gone = {str(row.get("id")) for row in _rows(bible.get("facts")) if row.get("semantic_role") == CHOICE_ROLE}
    gone |= {str(row.get("id")) for row in _rows(bible.get("relationships")) if row.get("kind") == CHOICE_ROLE}
    if not gone:
        return bible
    gone |= {str(row.get("id")) for row in _rows(bible.get("retrieval_cards")) if str(row.get("fact_id")) in gone}

    def kept(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {key: kept(row) for key, row in value.items()
                    if key not in gone and not (isinstance(row, str) and row in gone)}
        if isinstance(value, (list, tuple)):
            return [kept(row) for row in value
                    if str(row.get("id") if isinstance(row, Mapping) else row) not in gone]
        return value

    return {key: kept(value) if key in _COMPILED else value for key, value in bible.items()}


def _asks_who(way: Any) -> bool:
    """Whether a quest's way says what coat opens a door, or who is held (stealth-and-intrigue.md, 17)."""
    whole = isinstance(way, Mapping) and ("all_of" in way or "conditions" in way)
    rows = [*(way.get("all_of") or ()), *(way.get("conditions") or ())] if whole else way if isinstance(way, (list, tuple)) else [way]
    return any(isinstance(row, Mapping) and _LEARNED_BY_ASKING & set(row) for row in rows)


def _without_guised_ways(quest: dict[str, Any]) -> dict[str, Any]:
    """The quest's row for its page, without those ways; a step of one such way keeps its summary alone."""
    steps = []
    for step in _rows(quest.get("steps")):
        if step.get("any_of"):
            step["any_of"] = [way for way in step["any_of"] if not _asks_who(way)]
        elif _asks_who(step):
            step = {key: step[key] for key in ("id", "summary") if key in step}
        steps.append(step)
    return {**quest, "steps": steps} if steps else quest


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "entry"


def _label(value: str) -> str:
    return value.replace("_", " ").strip().title()


def _render_value(value: Any, *, depth: int = 0) -> str:
    if isinstance(value, Mapping):
        lines: list[str] = []
        for key, nested in value.items():
            rendered = _render_value(nested, depth=depth + 1)
            if not rendered:
                continue
            if "\n" in rendered:
                lines.append(f"{_label(str(key))}:\n{rendered}")
            else:
                lines.append(f"{_label(str(key))}: {rendered}")
        return "\n".join(lines)
    if isinstance(value, (list, tuple)):
        parts = [_render_value(item, depth=depth + 1) for item in value]
        parts = [item for item in parts if item]
        return "\n".join(f"• {item}" for item in parts)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return clean_text(value)


def _page(
    *,
    document_id: str,
    topic_id: str,
    title: str,
    value: Any,
    canon_revision: int,
) -> dict[str, Any] | None:
    full_text = _render_value(value)
    if not full_text:
        return None
    return {
        "document_id": document_id,
        "topic_id": topic_id,
        "title": title,
        "full_text": full_text,
        "summary_500": full_text[:500].rstrip(),
        "summary_120": full_text[:120].rstrip(),
        "keywords": [_slug(title), topic_id],
        "entity_refs": [],
        "visibility": "public",
        "canon_revision": canon_revision,
        "provenance": {"source": "published_structured_world_canon"},
    }


def _place_page(place: Mapping[str, Any], canon_revision: int) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """A place's page and its entry, as its author wrote them."""
    entity_id, name = clean_text(place.get("id")), clean_text(place.get("name"))
    page = _page(document_id=f"lore:published:{_slug(entity_id)}", topic_id="locations", title=name,
                 value={"region": clean_text(place.get("region_name")), "description": clean_text(place.get("description"))},
                 canon_revision=canon_revision)
    if page is not None:
        page["entity_refs"] = [entity_id]
    return page, {
        "kind": "location",
        "name": name,
        "description": clean_text(place.get("description")),
        "region_id": clean_text(place.get("region_id")),
        "visibility": "public",
        "canon_source": AUTHORED_CANON,
    }


def with_what_was_found(world_canon: Mapping[str, Any], session: Mapping[str, Any]) -> dict[str, Any]:
    """The projected world with the pages and entries of what its author kept back and this campaign has come to
    (finds-and-old-stories.md, 4.4 and 8): the hidden places it found, the quests its old stories opened and the things
    there are to read, from the campaign's own rows of them, which are clean of every secret. A copy: the
    projection is shared by the revision's campaigns. Put on the world's side, so a page the player had written anew
    wins over it."""
    simulation = _sections.simulation_state_of(session) or {}
    rows = _mapping(_mapping(_sections.world_model_of(simulation)).get("locations"))
    invented = _mapping(_mapping(_sections.lore_layer_of(simulation)).get("entries"))
    found = [{**_mapping(rows[place]), "id": place}
             for place in map(str, _mapping(_sections.exploration_of(simulation)).get("found") or ())
             if place in rows and place not in invented and was_found(_mapping(rows[place]))]
    quests, things = come_across(simulation)
    if not found and not quests and not things:
        return dict(world_canon)
    documents, entities = _rows(world_canon.get("documents")), _mapping(world_canon.get("entities"))
    discovery = _mapping(world_canon.get("discovery_state"))
    pages, known = _mapping(discovery.get("pages")), _mapping(discovery.get("entities"))
    for place in found:
        page, entity = _place_page(place, int(world_canon.get("canon_revision") or 1))
        if page is not None:
            documents = [*(row for row in documents if row.get("document_id") != page["document_id"]), page]
            pages[page["document_id"]] = "learned"
        entities[place["id"]] = entity
        known[place["id"]] = "learned"
    for kind, row in (*(("quest", row) for row in quests), *(("item", row) for row in things)):
        entity_id = clean_text(row.get("quest_id") or row.get("item_id") or row.get("id"))
        if not entity_id or entity_id in entities:
            continue
        title = clean_text(row.get("title") or row.get("name")) or _label(entity_id.split(":")[-1])
        about = clean_text(row.get("objective") or row.get("effect") or row.get("description"))
        entities[entity_id] = {"kind": kind, "name": title, "description": about or title, "visibility": "public",
                               "canon_source": AUTHORED_CANON}
        if kind == "quest" and (page := _page(  # by what the log says: the campaign's row holds its answers too
                document_id=f"lore:published:{_slug(entity_id)}", topic_id="quests", title=title,
                value={key: clean_text(row.get(key)) for key in ("title", "objective", "description")},
                canon_revision=int(world_canon.get("canon_revision") or 1))):
            page["entity_refs"] = [entity_id]
            documents = [*(one for one in documents if one.get("document_id") != page["document_id"]), page]
            pages[page["document_id"]] = "learned"
        known[entity_id] = "learned"
    return {**world_canon, "documents": documents, "entities": entities,
            "discovery_state": {**discovery, "pages": pages, "entities": known}}


def project_published_canon(
    canon: Mapping[str, Any],
    *,
    campaign_id: str,
    canon_revision: int,
    topology: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a Campaign Bible, compiling legacy structured canon when needed.

    ``topology`` (the world revision's) names the world's places, which the canon itself may not list. Nothing of a
    place that has to be found is in it (finds-and-old-stories.md, 4.4), nor of a quest or a thing that only an old
    story leads to (section 8).
    """
    places = published_locations(canon, _mapping(topology))
    hidden = {row["id"] for row in places if row.get("hidden") is True} | {
        str(entity_id) for entity_id, row in _mapping(canon.get("entities")).items() if _mapping(row).get("hidden") is True}
    hidden |= found_in_play(lore_rows(canon, "quests"), lore_rows(canon, "items"), places, canon)

    def public(bible: Mapping[str, Any]) -> dict[str, Any]:
        """Clean of every secret of the world, then without those rows: the other way round, theirs would be told."""
        return without_places(public_canon(bible, secrets_held(topology)), hidden)

    bible = _without_powers(deepcopy(dict(canon)))
    bible.pop("texts", None)  # the words themselves (finds-and-old-stories.md, 3.1)
    bible.pop("generation_provenance", None)  # how each topic was drafted: a third of a big canon, and nothing in play
    bible["campaign_id"] = campaign_id
    bible["canon_revision"] = int(bible.get("canon_revision") or canon_revision or 1)
    existing_documents = _rows(bible.get("documents"))
    if existing_documents:
        # Without a sentence of any secret outside the secrets' own fields (rules/secrets.py; the review: a world
        # compiled from lore kept each hidden truth in its facts and descriptions, and the lore panel showed them).
        # Its people, places and things are the author's as a structured canon's are: without the mark, each newcomer
        # got a built-in dossier over their own entry, and a place added after the lore a settlement's history.
        bible["entities"] = {
            entity_id: {**{key: value for key, value in entity.items() if key not in _OF_A_PERSON},
                        "canon_source": AUTHORED_CANON} if isinstance(entity, Mapping) else entity
            for entity_id, entity in _mapping(bible.get("entities")).items()
        }
        return public(_without_choices(bible))

    revision = int(bible["canon_revision"])
    pages: list[dict[str, Any]] = []

    def add(document: dict[str, Any] | None) -> None:
        if document is not None:
            pages.append(document)

    summary = clean_text(bible.get("summary"))
    themes = [clean_text(item) for item in bible.get("themes") or () if clean_text(item)]
    overview = summary
    if themes:
        overview += ("\n\nThemes:\n" if overview else "Themes:\n") + "\n".join(
            f"• {theme}" for theme in themes
        )
    add(
        _page(
            document_id="lore:published:world-overview",
            topic_id="realm",
            title="World Overview",
            value=overview,
            canon_revision=revision,
        )
    )
    for key, topic_id, title in (
        ("isekai_premise", "realm", "Earthborn and the Meridian Gates"),
        ("cosmology", "cosmology", "Cosmology"),
        ("magic", "magic_technology", clean_text(_mapping(bible.get("magic")).get("name")) or "Magic"),
        ("economy", "economy", "Economy and Trade"),
    ):
        add(
            _page(
                document_id=f"lore:published:{_slug(key)}",
                topic_id=topic_id,
                title=title,
                value=bible.get(key),
                canon_revision=revision,
            )
        )

    history = _rows(bible.get("history"))
    add(
        _page(
            document_id="lore:published:history",
            topic_id="history",
            title="History of the World",
            value=history,
            canon_revision=revision,
        )
    )

    entities = deepcopy(_mapping(bible.get("entities")))
    for key, topic_id, kind, title_field in (
        ("regions", "regions", "region", "name"),
        ("factions", "factions", "faction", "name"),
        ("bestiary", "monsters", "monster", "name"),
    ):
        for index, row in enumerate(_rows(bible.get(key)), start=1):
            entry_id = clean_text(row.get("id")) or f"{kind}:{index}"
            title = clean_text(row.get(title_field)) or _label(entry_id.split(":")[-1])
            unsaid = {"secrets", *_OF_POWERS, *((*_OF_FIGHTS, *_OF_NATURE, *BESTIARY_PLAY) if kind == "monster" else ())}
            safe_row = {field: value for field, value in row.items() if field not in unsaid}
            add(
                _page(
                    document_id=f"lore:published:{_slug(entry_id)}",
                    topic_id=topic_id,
                    title=title,
                    value=safe_row,
                    canon_revision=revision,
                )
            )
            if kind == "faction":
                entities[entry_id] = {
                    "kind": "faction",
                    "name": title,
                    "public_goal": clean_text(row.get("agenda")),
                    "description": clean_text(row.get("stance_to_earthborn")),
                    "visibility": "public",
                }

    # The world's people, places, quests and items, so narration and lore read the published entries instead
    # of inventing new ones for them.
    for row in _rows(bible.get("characters")):
        entity_id = clean_text(row.get("id"))
        if not entity_id:
            continue
        title = clean_text(row.get("name")) or _label(entity_id.split(":")[-1])
        safe_row = {field: value for field, value in row.items() if field not in _NOT_ON_THE_PAGE}
        page = _page(document_id=f"lore:published:{_slug(entity_id)}", topic_id="characters", title=title,
                     value=safe_row, canon_revision=revision)
        if page is not None:
            page["entity_refs"] = [entity_id]
        add(page)
        personality = row.get("personality")
        entities[entity_id] = {
            "kind": "npc",
            "name": title,
            "role": clean_text(row.get("role")),
            "description": clean_text(row.get("biography") or row.get("description")),
            "backstory": clean_text(row.get("biography")),
            "personality": ", ".join(clean_text(item) for item in personality) if isinstance(personality, list) else clean_text(personality),
            "goals": [clean_text(goal) for goal in row.get("goals") or () if clean_text(goal)],
            "motives": [clean_text(goal) for goal in row.get("goals") or () if clean_text(goal)],
            "speech_style": clean_text(row.get("speech_style")),
            "visibility": "public",
            "canon_source": AUTHORED_CANON,
        }
    for place in published_locations(bible, _mapping(topology)):
        page, entities[place["id"]] = _place_page(place, revision)
        add(page)
    for key, kind, topic_id in (("quests", "quest", "quests"), ("items", "item", "items")):
        for row in _rows(bible.get(key)):
            entity_id = clean_text(row.get("id"))
            if not entity_id:
                continue
            title = clean_text(row.get("title") or row.get("name")) or _label(entity_id.split(":")[-1])
            entities[entity_id] = {
                "kind": kind,
                "name": title,
                "description": clean_text(row.get("objective") or row.get("effect") or row.get("description")),
                "visibility": "public",
            }
            if kind == "quest":
                row = _without_guised_ways(row)
                page = _page(document_id=f"lore:published:{_slug(entity_id)}", topic_id=topic_id, title=title,
                             value=row, canon_revision=revision)
                if page is not None:
                    page["entity_refs"] = [entity_id]
                add(page)

    discovery = deepcopy(_mapping(bible.get("discovery_state")))
    page_status = deepcopy(_mapping(discovery.get("pages")))
    for document in pages:
        page_status[str(document["document_id"])] = "public_at_campaign_start"
    entity_status = deepcopy(_mapping(discovery.get("entities")))
    for entity_id, entity in entities.items():
        if clean_text(_mapping(entity).get("visibility")) == "public":
            entity_status[str(entity_id)] = "public_at_campaign_start"
    discovery.update(
        {
            "pages": page_status,
            "entities": entity_status,
            "discoveries": list(discovery.get("discoveries") or ()),
        }
    )
    bible.update(
        {
            "schema_version": clean_text(bible.get("schema_version")) or "rpg_campaign_bible_v2",
            "documents": pages,
            "entities": entities,
            "discovery_state": discovery,
        }
    )
    return public(bible)
