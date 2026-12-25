"""The lore of the place the hero is in: which place it is, and the document written for it."""
from __future__ import annotations

import logging
import re
from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.foundation.model_records import model_call
from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
from app.prompts import prompt_template
from app.apps.rpg.foundation.safe_values import copy_state, clean_text
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.genesis.worlds.published_canon_projection import with_what_was_found

_PROMPT_2 = prompt_template('rpg.session_genesis_campaign_lore_store.prompt_2', "1", (
    "Write a player-safe Campaign Bible entry for the current RPG location. "
            "Use 110 to 190 words in three short paragraphs. Describe the place's visible layout, atmosphere, ordinary occupants, local function, and relationship to the surrounding world. "
            "Ground the entry in the supplied campaign context. Do not invent hidden secrets, quest solutions, unique magical powers, undiscovered enemies, or game mechanics. Return prose only."
))

logger = logging.getLogger(__name__)

_PLAYER_VISIBLE_VISIBILITY = {
    "public",
    "player_known",
    "learned",
    "partially_known",
    "disputed",
}
_PROJECTION_KEYS = (
    "documents",
    "entities",
    "facts",
    "retrieval_cards",
    "relationships",
    "knowledge_rules",
    "story_threads",
    "indexes",
    "discovery_state",
    "mechanics_catalog",
)


SCENE_LORE_SOURCE = "runtime_scene_materialization_v1"  # the provenance of a dossier a turn wrote for a newcomer


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _rows(value: Any) -> list[dict[str, Any]]:
    return [dict(row) for row in value or () if isinstance(row, Mapping)]


def _slug(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return normalized or "unknown-location"


def _campaign_id(session_id: str, session: Mapping[str, Any]) -> str:
    manifest = _mapping(session.get("manifest"))
    return clean_text(session_id or manifest.get("session_id") or manifest.get("id"))


def _campaign_title(session: Mapping[str, Any], campaign_id: str) -> str:
    state = _mapping(session.get("state"))
    metadata = _mapping(state.get("metadata"))
    manifest = _mapping(session.get("manifest"))
    return clean_text(
        state.get("title")
        or metadata.get("campaign_name")
        or metadata.get("title")
        or manifest.get("title")
        or manifest.get("name")
        or campaign_id
    )


def _location_from_value(value: Any) -> tuple[str, str] | None:
    if isinstance(value, Mapping):
        location_id = clean_text(
            value.get("id")
            or value.get("location_id")
            or value.get("node_id")
            or value.get("area_id")
        )
        name = clean_text(
            value.get("name")
            or value.get("title")
            or value.get("label")
            or value.get("location_name")
        )
        if location_id or name:
            return location_id, name
        return None
    text = clean_text(value)
    if not text:
        return None
    if text.casefold().startswith("location:"):
        return text, ""
    return "", text


def current_location_identity(session: Mapping[str, Any]) -> dict[str, str] | None:
    """Resolve the current location across legacy and current session shapes."""

    state = _mapping(session.get("state"))
    player = _mapping(state.get("player"))
    world = _mapping(state.get("world"))
    simulation = _mapping(_sections.simulation_state_of(session))
    runtime = _mapping(_sections.runtime_state_of(session))
    map_state = _mapping(state.get("map") or session.get("map_state"))

    explicit_id = clean_text(
        state.get("current_location_id")
        or player.get("current_location_id")
        or world.get("current_location_id")
        or simulation.get("current_location_id")
        or runtime.get("current_location_id")
        or map_state.get("current_location_id")
    )
    explicit_name = clean_text(
        state.get("current_location_name")
        or player.get("current_location_name")
        or world.get("current_location_name")
        or simulation.get("current_location_name")
        or runtime.get("current_location_name")
    )

    location_id = explicit_id
    name = explicit_name
    candidates = (
        state.get("current_location"),
        state.get("location"),
        player.get("current_location"),
        player.get("location"),
        world.get("current_location"),
        world.get("location"),
        simulation.get("current_location"),
        simulation.get("location"),
        runtime.get("current_location"),
        map_state.get("current_location"),
    )
    for candidate in candidates:
        resolved = _location_from_value(candidate)
        if resolved is None:
            continue
        candidate_id, candidate_name = resolved
        location_id = location_id or candidate_id
        name = name or candidate_name
        if location_id and name:
            break

    if not location_id and not name:
        return None
    if not name:
        name = location_id.split(":", 1)[-1].replace("_", " ").replace("-", " ").title()
    if not location_id:
        location_id = f"location:{_slug(name)}"
    elif not location_id.casefold().startswith("location:"):
        location_id = f"location:{_slug(location_id)}"
    return {"id": location_id, "name": name}


def _portable_bible(session: Mapping[str, Any]) -> dict[str, Any]:
    # Each part the bible takes from the session is copied once, as it is taken (the projection itself is only read).
    projection = _mapping(session.get("campaign_bible_projection"))
    state = _mapping(session.get("state"))
    state_bible = _mapping(state.get("campaign_bible"))
    manifest = _mapping(session.get("manifest"))

    documents = copy_state(_rows(projection.get("documents")))
    if not documents:
        documents = copy_state(_rows(_mapping(state_bible.get("lore_pages")).values()))
    entities = copy_state(_mapping(projection.get("entities")))
    if not entities:
        for key, kind in (
            ("npc_dossiers", "npc"),
            ("location_dossiers", "location"),
            ("faction_dossiers", "faction"),
        ):
            for entity_id, row in _mapping(state.get(key)).items():
                if isinstance(row, Mapping):
                    entities[str(entity_id)] = {"kind": kind, **dict(row)}

    discovery = copy_state(
        _mapping(projection.get("discovery_state"))
        or _mapping(state_bible.get("discovery_state"))
    )
    discovery.setdefault("pages", {})
    discovery.setdefault("entities", {})
    discovery.setdefault("discoveries", [])

    bible: dict[str, Any] = {
        "schema_version": clean_text(
            projection.get("schema_version")
            or state_bible.get("schema_version")
            or manifest.get("schema_version")
            or "campaign-bible-v1"
        ),
        "canon_revision": int(
            projection.get("canon_revision")
            or state_bible.get("canon_revision")
            or 0
        ),
        "manifest": copy_state(_mapping(projection.get("manifest") or state_bible.get("manifest"))),
        "documents": documents,
        "entities": entities,
        "discovery_state": discovery,
    }
    for key in _PROJECTION_KEYS:
        if key in {"documents", "entities", "discovery_state"}:
            continue
        value = projection.get(key)
        if value is not None:
            bible[key] = copy_state(value)
        elif key not in bible:
            bible[key] = {} if key in {"indexes", "mechanics_catalog"} else []
    # Without a database this is all the lore there is: what was found is added here too.
    found = with_what_was_found({}, session)
    return _merge_published_world_canon(found, bible, campaign_id=_campaign_id("", session)) if found else bible


def _document_matches_location(document: Mapping[str, Any], location: Mapping[str, str]) -> bool:
    document_id = clean_text(document.get("document_id")).casefold()
    title = clean_text(document.get("title")).casefold()
    location_id = clean_text(location.get("id")).casefold()
    location_name = clean_text(location.get("name")).casefold()
    refs = {clean_text(value).casefold() for value in document.get("entity_refs") or ()}
    keywords = {clean_text(value).casefold() for value in document.get("keywords") or ()}
    return bool(
        document_id == f"lore:location:{_slug(location_name)}"
        or location_id in refs
        or location_id in keywords
        or (
            clean_text(document.get("topic_id")).casefold() in {"location", "locations"}
            and title == location_name
        )
    )


def _public_world_context(bible: Mapping[str, Any]) -> list[str]:
    context: list[str] = []
    for document in _rows(bible.get("documents")):
        if clean_text(document.get("visibility")) not in _PLAYER_VISIBLE_VISIBILITY:
            continue
        summary = clean_text(document.get("summary_500") or document.get("summary_120"))
        if summary:
            context.append(summary)
        if len(context) >= 12:
            break
    return context


def _without_stand_ins(bible: dict[str, Any], world_entities: Mapping[str, Any]) -> dict[str, Any]:
    """A campaign's canon without the dossiers a turn wrote over an entity the published world's author wrote: the
    author's entry is the canon, and the stand-in's pages, invented townsfolk and facts go with it."""
    authored = {
        str(key).casefold()
        for entity_id, entity in world_entities.items()
        if clean_text(_mapping(entity).get("canon_source"))
        for key in (entity_id, clean_text(_mapping(entity).get("name")))
        if key
    }

    def stands_in(row: Any) -> bool:
        provenance = _mapping(_mapping(row).get("provenance"))
        return (
            clean_text(provenance.get("source_target_id")).casefold() in authored
            and (provenance.get("provisional") is True or clean_text(provenance.get("source")) == SCENE_LORE_SOURCE)
        )

    dropped = {clean_text(row.get("document_id")) for row in _rows(bible.get("documents")) if stands_in(row)}
    if isinstance(bible.get("entities"), Mapping):
        bible["entities"] = {key: entity for key, entity in bible["entities"].items() if not stands_in(entity)}
    for key in ("documents", "facts", "relationships"):
        if isinstance(bible.get(key), list):
            bible[key] = [row for row in bible[key] if not stands_in(row)]
    discovery = _mapping(bible.get("discovery_state"))
    if dropped and isinstance(discovery.get("pages"), Mapping):
        pages = {page: status for page, status in discovery["pages"].items() if page not in dropped}
        bible["discovery_state"] = {**discovery, "pages": pages}
    return bible


def _merge_published_world_canon(
    world_canon: Mapping[str, Any],
    campaign_bible: Mapping[str, Any],
    *,
    campaign_id: str,
) -> dict[str, Any]:
    """Backfill pinned world canon without losing campaign-owned discoveries."""

    merged = deepcopy(dict(world_canon))
    current = _without_stand_ins(deepcopy(dict(campaign_bible)), _mapping(world_canon.get("entities")))
    merged.update(
        {
            key: value
            for key, value in current.items()
            if key not in {"documents", "entities", "discovery_state"}
        }
    )

    documents: dict[str, dict[str, Any]] = {}
    for row in [*_rows(world_canon.get("documents")), *_rows(current.get("documents"))]:
        document_id = clean_text(row.get("document_id") or row.get("id"))
        if document_id:
            documents[document_id] = row
    merged["documents"] = list(documents.values())

    entities = deepcopy(_mapping(world_canon.get("entities")))
    entities.update(deepcopy(_mapping(current.get("entities"))))
    # Who wrote an entity is a fact of the world: a campaign's own copy of it stays authored.
    for entity_id, world_entity in _mapping(world_canon.get("entities")).items():
        source = _mapping(world_entity).get("canon_source")
        if source and isinstance(entities.get(entity_id), Mapping):
            entities[entity_id] = {**entities[entity_id], "canon_source": source}
    merged["entities"] = entities

    discovery = deepcopy(_mapping(world_canon.get("discovery_state")))
    current_discovery = _mapping(current.get("discovery_state"))
    for key in ("pages", "entities"):
        statuses = deepcopy(_mapping(discovery.get(key)))
        statuses.update(deepcopy(_mapping(current_discovery.get(key))))
        discovery[key] = statuses
    discovery["discoveries"] = deepcopy(
        list(current_discovery.get("discoveries") or discovery.get("discoveries") or ())
    )
    merged["discovery_state"] = discovery
    merged["campaign_id"] = campaign_id
    return merged


def _fallback_location_text(name: str) -> str:
    lowered = name.casefold()
    if "tavern" in lowered or "inn" in lowered:
        return (
            f"{name} is a well-used gathering place where travelers, workers, and local regulars exchange news over food and drink. "
            "Its common room bears the practical marks of constant traffic: smoke-darkened beams, repaired furniture, a working hearth, and corners claimed by familiar patrons. "
            "The establishment serves as both shelter and information crossroads, so changes in the surrounding community are often heard here before they become public knowledge elsewhere."
        )
    return (
        f"{name} is a known location within the campaign's lived-in world, shaped by the people who use it and the routes that connect it to nearby settlements. "
        "Its visible layout, materials, sounds, and daily activity reflect the wider region without revealing hidden threats or undiscovered secrets. "
        "The place can support travel, conversation, investigation, trade, or conflict as the campaign develops."
    )


@model_call("lore_location")
def _generate_location_text(
    bible: Mapping[str, Any],
    session: Mapping[str, Any],
    location: Mapping[str, str],
    *,
    llm_gateway: Any | None = None,
) -> str:
    gateway = llm_gateway or build_app_llm_gateway()
    if gateway is not None:
        state = _mapping(session.get("state"))
        metadata = _mapping(state.get("metadata"))
        prompt = (
            _PROMPT_2.text
        )
        try:
            generated = clean_text(
                gateway.generate(
                    prompt,
                    context={
                        "location": dict(location),
                        "campaign": {
                            "title": _campaign_title(session, "campaign"),
                            "genre": clean_text(metadata.get("genre") or metadata.get("campaign_template")),
                            "tone": clean_text(metadata.get("tone")),
                        },
                        "known_world_lore": _public_world_context(bible),
                    },
                    timeout_s=20.0,
                )
            )
            if generated:
                return generated
        except Exception:
            logger.debug("suppressed error in %s", "_generate_location_text", exc_info=True)
    return _fallback_location_text(clean_text(location.get("name")) or "Current Location")


def ensure_current_location_document(
    bible: Mapping[str, Any],
    session: Mapping[str, Any],
    *,
    canon_revision: int | None = None,
    llm_gateway: Any | None = None,
) -> tuple[dict[str, Any], str | None, bool]:
    """Add a public location page when the current location lacks one."""

    location = current_location_identity(session)
    candidate = deepcopy(dict(bible))
    documents = _rows(candidate.get("documents"))
    candidate["documents"] = documents
    if location is None:
        return candidate, None, False
    for document in documents:
        if _document_matches_location(document, location):
            return candidate, clean_text(document.get("document_id")) or None, False

    full_text = _generate_location_text(
        candidate,
        session,
        location,
        llm_gateway=llm_gateway,
    )
    revision = int(
        canon_revision
        if canon_revision is not None
        else int(candidate.get("canon_revision") or 0) + 1
    )
    document_id = f"lore:location:{_slug(location['name'])}"
    summary_500 = full_text[:500].rstrip()
    summary_120 = full_text[:120].rstrip()
    document = {
        "document_id": document_id,
        "topic_id": "locations",
        "title": location["name"],
        "full_text": full_text,
        "summary_500": summary_500,
        "summary_120": summary_120,
        "keywords": [location["id"], location["name"], "current location"],
        "entity_refs": [location["id"]],
        "visibility": "public",
        "canon_revision": revision,
        "provenance": {
            "source": "on_demand_current_location_lore",
            "generator": "llm_with_deterministic_fallback",
        },
    }
    documents.append(document)

    entities = deepcopy(_mapping(candidate.get("entities")))
    entity = deepcopy(_mapping(entities.get(location["id"])))
    entity.update(
        {
            "kind": "location",
            "name": location["name"],
            "visibility": clean_text(entity.get("visibility")) or "public",
            "description": clean_text(entity.get("description")) or summary_500,
        }
    )
    entities[location["id"]] = entity
    candidate["entities"] = entities

    discovery = deepcopy(_mapping(candidate.get("discovery_state")))
    pages = deepcopy(_mapping(discovery.get("pages")))
    entity_statuses = deepcopy(_mapping(discovery.get("entities")))
    pages[document_id] = "public_at_campaign_start"
    entity_statuses[location["id"]] = "public_at_campaign_start"
    discovery["pages"] = pages
    discovery["entities"] = entity_statuses
    discovery.setdefault("discoveries", [])
    candidate["discovery_state"] = discovery
    candidate["canon_revision"] = revision
    return candidate, document_id, True
