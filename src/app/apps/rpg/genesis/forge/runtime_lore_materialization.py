"""Materialize missing scene canon before turn-time narrative retrieval."""
from __future__ import annotations

import logging

import json
import re
from copy import deepcopy
from dataclasses import dataclass, replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.model_records import model_call
from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
from app.apps.rpg.rules.contracts import for_the_model, secrets_held

from .campaign_lore_location import SCENE_LORE_SOURCE, _mapping, _rows, current_location_identity
from .world_forge_dossiers import (
    dossier_prompt_contract,
    project_entity_dossier,
    validate_entity_dossier,
)
from app.prompts import prompt_template
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.safe_values import clean_text

_PROMPT_1 = prompt_template('rpg.session_genesis_runtime_lore_materialization.prompt', "1", (
    "Return one JSON object that materializes durable, player-safe RPG canon "
        "for the target. Existing world lore is binding. Never contradict it or "
        "invent quest solutions, hidden secrets, mechanical stats, or facts the "
        "player could not know. For a location, include a rich location dossier, "
        "two to four local NPC dossiers, overview and history documents, public "
        "facts, and explicit relationships. For an NPC, creature, or monster, "
        "include one consistent dossier and lore document. Every entity must include "
        "short_summary and a dossier matching the supplied dossier contract. NPC "
        "entities must additionally include "
        "description, appearance, personality, backstory, speech_style, goals, motives, "
        "relationships, known_facts, and current_situation. Required top-level "
        "arrays: entities, documents, facts, relationships. Return JSON only."
))

logger = logging.getLogger(__name__)

_VISIBLE = {"public", "player_known", "learned", "partially_known", "disputed"}
_KIND_PREFIXES = {
    "npc": "npc",
    "character": "npc",
    "actor": "npc",
    "creature": "creature",
    "monster": "monster",
    "beast": "creature",
    "location": "location",
    "place": "location",
    "point_of_interest": "point_of_interest",
    "poi": "point_of_interest",
    "settlement": "location",
    "town": "location",
    "city": "location",
    "region": "region",
    "faction": "faction",
    "organization": "faction",
    "organisation": "faction",
    "institution": "faction",
    "item": "item",
    "equipment": "item",
    "weapon": "item",
    "vehicle": "vehicle",
    "technology": "technology",
    "augmentation": "technology",
    "network": "network",
    "ai": "network",
    "quest": "quest",
    "job": "quest",
    "contract": "quest",
    "creed": "creed",
    "culture": "culture",
    "subculture": "culture",
    "role": "role",
    "archetype": "role",
    "threat": "threat",
}
_TOPIC_BY_KIND = {
    "npc": "actors",
    "location": "places",
    "point_of_interest": "points_of_interest",
    "region": "regions",
    "faction": "groups",
    "item": "equipment_vehicles",
    "vehicle": "equipment_vehicles",
    "technology": "technology_augmentations",
    "network": "networks",
    "quest": "quests",
    "creed": "creeds",
    "culture": "cultures",
    "role": "roles_archetypes",
    "monster": "threats",
    "creature": "threats",
    "threat": "threats",
}
_SCENE_LIST_KEYS = (
    "present_npcs",
    "nearby_npcs",
    "npcs",
    "present_creatures",
    "nearby_creatures",
    "creatures",
    "present_monsters",
    "nearby_monsters",
    "monsters",
    "entities",
    "actors",
    "items",
    "equipment",
    "weapons",
    "vehicles",
    "locations",
    "places",
    "points_of_interest",
    "regions",
    "factions",
    "organizations",
    "organisations",
    "institutions",
    "quests",
    "jobs",
    "contracts",
    "cultures",
    "technologies",
    "augmentations",
    "networks",
    "introduced_entities",
    "discovered_entities",
    "created_entities",
    "revealed_entities",
    "new_entities",
    "lore_additions",
)
_SCENE_ID_KEYS = (
    "present_npc_ids",
    "nearby_npc_ids",
    "present_creature_ids",
    "nearby_creature_ids",
    "present_monster_ids",
    "nearby_monster_ids",
    "entity_ids",
    "actor_ids",
    "item_ids",
    "equipment_ids",
    "weapon_ids",
    "vehicle_ids",
    "location_ids",
    "place_ids",
    "point_of_interest_ids",
    "region_ids",
    "faction_ids",
    "organization_ids",
    "institution_ids",
    "quest_ids",
    "job_ids",
    "contract_ids",
    "culture_ids",
    "technology_ids",
    "augmentation_ids",
    "network_ids",
    "introduced_entity_ids",
    "discovered_entity_ids",
    "created_entity_ids",
    "revealed_entity_ids",
    "new_entity_ids",
)


@dataclass(frozen=True)
class SceneLoreTarget:
    entity_id: str
    kind: str
    name: str
    location_id: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "entity_id": self.entity_id,
            "kind": self.kind,
            "name": self.name,
            "location_id": self.location_id,
        }


DETERMINISTIC_GENERATOR = "deterministic_fallback"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "unknown"


def _name_from_id(entity_id: str) -> str:
    words = entity_id.split(":", 1)[-1].replace("_", " ").replace("-", " ").split()
    if len(words) > 1 and words[0].casefold() in {"loc", "location", "npc"}:
        words = words[1:]  # loc_tavern reads as "Tavern", not "Loc Tavern"
    return " ".join(words).title() or "Unknown Entity"


def _kind(entity_id: str, value: Mapping[str, Any] | None = None) -> str:
    raw = clean_text((value or {}).get("kind") or (value or {}).get("type")).casefold()
    if raw in _KIND_PREFIXES:
        return _KIND_PREFIXES[raw]
    prefix = entity_id.split(":", 1)[0].casefold() if ":" in entity_id else ""
    return _KIND_PREFIXES.get(prefix, "entity")


def canonical_lore_topic_id(kind: str) -> str:
    normalized = _KIND_PREFIXES.get(clean_text(kind).casefold(), clean_text(kind).casefold())
    return _TOPIC_BY_KIND.get(normalized, f"{normalized or 'entity'}s")


def _kind_hint(key: str) -> str:
    singular = key.removesuffix("_ids").removesuffix("s")
    for token in (
        "point_of_interest",
        "organization",
        "organisation",
        "institution",
        "augmentation",
        "technology",
        "equipment",
        "weapon",
        "vehicle",
        "location",
        "place",
        "region",
        "faction",
        "quest",
        "contract",
        "culture",
        "network",
        "item",
        "npc",
        "creature",
        "monster",
        "threat",
    ):
        if token in singular:
            return _KIND_PREFIXES[token]
    return ""


def _target(
    value: Any,
    *,
    location_id: str = "",
    kind_hint: str = "",
) -> SceneLoreTarget | None:
    if isinstance(value, Mapping):
        entity_id = clean_text(
            value.get("entity_id")
            or value.get("npc_id")
            or value.get("creature_id")
            or value.get("monster_id")
            or value.get("speaker_id")
            or value.get("actor_id")
            or value.get("location_id")
            or value.get("item_id")
            or value.get("equipment_id")
            or value.get("weapon_id")
            or value.get("vehicle_id")
            or value.get("place_id")
            or value.get("point_of_interest_id")
            or value.get("region_id")
            or value.get("faction_id")
            or value.get("organization_id")
            or value.get("institution_id")
            or value.get("quest_id")
            or value.get("job_id")
            or value.get("contract_id")
            or value.get("culture_id")
            or value.get("technology_id")
            or value.get("augmentation_id")
            or value.get("network_id")
            or value.get("id")
        )
        name = clean_text(
            value.get("name")
            or value.get("title")
            or value.get("label")
            or value.get("location_name")
            or value.get("speaker")
        )
        resolved_kind = _kind(entity_id, value)
    else:
        entity_id = clean_text(value)
        name = ""
        resolved_kind = _kind(entity_id)
    if not entity_id or entity_id == "player" or entity_id.startswith("player:"):
        return None
    if ":" not in entity_id and kind_hint:
        entity_id = f"{kind_hint}:{_slug(entity_id)}"
    resolved_kind = kind_hint or resolved_kind
    return SceneLoreTarget(
        entity_id=entity_id,
        kind=resolved_kind,
        name=name or _name_from_id(entity_id),
        location_id=location_id,
    )


def _scene_containers(
    result: Mapping[str, Any],
    session: Mapping[str, Any],
) -> tuple[Mapping[str, Any], ...]:
    state = _mapping(session.get("state"))
    simulation = _mapping(_sections.simulation_state_of(session))
    runtime = _mapping(_sections.runtime_state_of(session))
    return (
        _mapping(result.get("scene")),
        _mapping(result.get("resolved_result") or result.get("result")),
        _mapping(state.get("scene")),
        _mapping(runtime.get("scene") or runtime.get("current_scene")),
        _mapping(simulation.get("scene")),
        _mapping(simulation.get("scene_population_state")),
    )


def _scene_location(
    result: Mapping[str, Any],
    session: Mapping[str, Any],
) -> SceneLoreTarget | None:
    for container in _scene_containers(result, session):
        nested = _mapping(container.get("location") or container.get("current_location"))
        candidate = {
            "location_id": container.get("location_id") or nested.get("id"),
            "location_name": (
                container.get("location_name")
                or nested.get("name")
                or nested.get("title")
            ),
        }
        target = _target(candidate, kind_hint="location")
        if target is not None:
            return target
    location = current_location_identity(session)
    return _target(location, kind_hint="location") if location else None


def scene_lore_targets(
    result: Mapping[str, Any],
    session: Mapping[str, Any],
    *,
    explicit_entity_ids: Sequence[str] = (),
) -> tuple[SceneLoreTarget, ...]:
    """Return current location and encountered scene entities in stable order."""

    values: dict[str, SceneLoreTarget] = {}
    location = _scene_location(result, session)
    location_id = location.entity_id if location else ""
    if location:
        values[location_id.casefold()] = location

    def add(candidate: SceneLoreTarget | None) -> None:
        if candidate is None:
            return
        key = candidate.entity_id.casefold()
        previous = values.get(key)
        if previous is None or previous.kind == "entity":
            values[key] = candidate

    for entity_id in explicit_entity_ids:
        add(_target(entity_id, location_id=location_id))
    for container in _scene_containers(result, session):
        for key in _SCENE_ID_KEYS:
            hint = _kind_hint(key)
            for entity_id in container.get(key) or ():
                add(_target(entity_id, location_id=location_id, kind_hint=hint))
        for key in _SCENE_LIST_KEYS:
            hint = _kind_hint(key)
            for row in container.get(key) or ():
                add(_target(row, location_id=location_id, kind_hint=hint))
    npc = _mapping(result.get("npc"))
    add(_target(npc, location_id=location_id, kind_hint="npc") if npc else None)
    named = [_named_by_the_campaign(target, session) for target in values.values()]
    # A scene that lists someone by id and by their bare name lists one person.
    known = {target.name.casefold() for target in named if ":" in target.entity_id}
    return tuple(target for target in named if ":" in target.entity_id or target.name.casefold() not in known)


def _named_by_the_campaign(target: SceneLoreTarget, session: Mapping[str, Any]) -> SceneLoreTarget:
    """The target under the name the campaign has for it, when the scene gave only an id ("person:hero_kin:1")."""
    if target.name != _name_from_id(target.entity_id):
        return target
    simulation = _mapping(_sections.simulation_state_of(session))
    world = _mapping(_sections.world_model_of(simulation))
    for rows in (_mapping(world.get("npcs")), _mapping(_sections.npc_index_of(simulation)), _mapping(world.get("locations"))):
        name = clean_text(_mapping(rows.get(target.entity_id)).get("name"))
        if name:
            return replace(target, name=name)
    return target


def _document_for_entity(
    documents: Sequence[Mapping[str, Any]],
    entity_id: str,
) -> bool:
    target = entity_id.casefold()
    return any(
        target
        in {
            clean_text(value).casefold()
            for value in (
                *list(row.get("entity_refs") or ()),
                *list(row.get("entities") or ()),
            )
        }
        for row in documents
    )


def scene_lore_entity_is_rich(entity: Mapping[str, Any]) -> bool:
    """Require a full character dossier, not merely an encountered-NPC stub."""

    if not clean_text(entity.get("name") or entity.get("title")):
        return False
    # A published world's own people and places are written by its author; generating a dossier over them
    # costs a model call per newcomer and can contradict the canon.
    if clean_text(entity.get("canon_source")) == "published_world":
        return True
    kind = clean_text(entity.get("kind")).casefold()
    if kind == "npc":
        dossier = _mapping(entity.get("dossier"))
        sections = dossier.get("sections")
        valid_dossier = (
            not validate_entity_dossier(dossier)
            and isinstance(sections, list)
            and len(sections) >= 4
        )
        rich_fields = all(
            bool(clean_text(entity.get(field)))
            for field in (
                "description",
                "appearance",
                "personality",
                "backstory",
                "speech_style",
            )
        ) and bool(entity.get("goals")) and bool(entity.get("motives"))
        return valid_dossier or rich_fields
    return bool(
        clean_text(
            entity.get("description")
            or entity.get("public_bio")
            or entity.get("sensory_profile")
            or entity.get("appearance")
            or entity.get("behavior")
        )
    )


def _rich_entity(entity: Mapping[str, Any]) -> bool:
    return scene_lore_entity_is_rich(entity)


def scene_lore_is_told(entity: Mapping[str, Any], documents: Sequence[Mapping[str, Any]], entity_id: str) -> bool:
    """Whether a scene may use the entity as it is: written in full with a page, or its world's author's own, whose
    entry is its page."""
    if not _rich_entity(entity):
        return False
    return clean_text(entity.get("canon_source")) == "published_world" or _document_for_entity(documents, entity_id)


def _context(bible: Mapping[str, Any], target: SceneLoreTarget) -> dict[str, Any]:
    visible_documents = []
    for row in _rows(bible.get("documents")):
        if clean_text(row.get("visibility")).casefold() not in _VISIBLE:
            continue
        summary = clean_text(
            row.get("summary_500")
            or row.get("summary_120")
            or row.get("full_text")
        )
        if summary:
            visible_documents.append(
                {"title": clean_text(row.get("title")), "summary": summary[:600]}
            )
        if len(visible_documents) >= 10:
            break
    entities = _mapping(bible.get("entities"))
    # What the model reads of the world: no secret field, and no sentence telling one of the canon's secrets (the
    # twelfth review: the place went whole, its hidden truth with it).
    return for_the_model({
        "target": target.as_dict(),
        "location": _mapping(entities.get(target.location_id)),
        "known_world_lore": visible_documents,
    }, secrets_held(bible))


def _parse_json(value: str) -> dict[str, Any]:
    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        str(value or "").strip(),
        flags=re.IGNORECASE,
    ).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            return {}
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return {}
    return dict(parsed) if isinstance(parsed, Mapping) else {}


@model_call("lore_bundle")
def _generate_bundle(
    bible: Mapping[str, Any],
    campaign_id: str,
    target: SceneLoreTarget,
    *,
    llm_gateway: Any | None,
) -> dict[str, Any]:
    from .runtime_lore_fallback import fallback_entity_bundle, fallback_location_bundle

    gateway = llm_gateway if llm_gateway is not None else build_app_llm_gateway()
    fallback = (
        fallback_location_bundle(campaign_id, target)
        if target.kind == "location"
        else fallback_entity_bundle(
            target,
            location_name=clean_text(_mapping(_mapping(bible.get("entities")).get(target.location_id)).get("name")),
        )
    )
    fallback["generator"] = DETERMINISTIC_GENERATOR
    if gateway is None or gateway is False:
        return fallback
    prompt = (
        _PROMPT_1.text
    )
    try:
        raw = gateway.generate(
            prompt,
            context={
                **_context(bible, target),
                "entity_dossier_contract": dossier_prompt_contract(
                    canonical_lore_topic_id(target.kind)
                ),
            },
            timeout_s=30.0,
            provider_options={
                "temperature": 0.35,
                "chat_template_kwargs": {"enable_thinking": False},
                "response_format": {"type": "json_object"},
            },
        )
        parsed = _parse_json(raw)
        if all(
            isinstance(parsed.get(key), list)
            for key in ("entities", "documents", "facts", "relationships")
        ):
            return parsed
    except Exception:
        logger.warning("rpg_scene_lore_bundle_not_written", exc_info=True)
    return fallback


def _document_duplicate(
    documents: Sequence[Mapping[str, Any]],
    *,
    title: str,
    topic_id: str,
    refs: Sequence[str],
) -> bool:
    expected_refs = {value.casefold() for value in refs}
    return any(
        clean_text(row.get("title")).casefold() == title.casefold()
        and clean_text(row.get("topic_id")).casefold() == topic_id.casefold()
        and expected_refs.issubset(
            {
                clean_text(value).casefold()
                for value in row.get("entity_refs") or ()
            }
        )
        for row in documents
    )


def _model_row(raw: Mapping[str, Any]) -> dict[str, Any]:
    """A row of the model's bundle, a copy, with its confidence a number or none ("published_canon" was written as one,
    and nothing could be narrated after it) and each of its lists a list."""
    row = deepcopy(dict(raw))
    if isinstance(row.get("confidence"), bool) or not isinstance(row.get("confidence"), int | float):
        row.pop("confidence", None)
    for key in ("keywords", "entity_refs", "entity_ids", "known_by", "claim_refs"):
        if key in row and not isinstance(row[key], list):
            row[key] = [row[key]] if isinstance(row[key], str) and row[key].strip() else []
    return row


def _merge_bundle(
    bible: dict[str, Any],
    bundle: Mapping[str, Any],
    *,
    revision: int,
    source_target: SceneLoreTarget,
) -> tuple[list[str], list[str]]:
    entities = deepcopy(_mapping(bible.get("entities")))
    documents = _rows(bible.get("documents"))
    facts = _rows(bible.get("facts"))
    relationships = _rows(bible.get("relationships"))
    discovery = deepcopy(_mapping(bible.get("discovery_state")))
    page_status = deepcopy(_mapping(discovery.get("pages")))
    entity_status = deepcopy(_mapping(discovery.get("entities")))
    created_entities: list[str] = []
    created_documents: list[str] = []
    # A provisional bundle is the built-in dossier a turn used while the full one is written after it.
    marks = {"provisional": True} if bundle.get("provisional") else {}

    for index, raw in enumerate(bundle.get("entities") or (), start=1):
        if not isinstance(raw, Mapping):
            continue
        row = _model_row(raw)
        entity_id = clean_text(row.get("id") or row.get("entity_id")) or (
            f"{clean_text(row.get('kind')) or 'entity'}:"
            f"{_slug(clean_text(row.get('name')) or str(index))}"
        )
        row.update(
            {
                "id": entity_id,
                "kind": clean_text(row.get("kind")) or _kind(entity_id, row),
                "name": clean_text(row.get("name")) or _name_from_id(entity_id),
                "visibility": clean_text(row.get("visibility")) or "public",
                "canon_revision": revision,
                "provenance": {
                    **_mapping(row.get("provenance")),
                    "source": SCENE_LORE_SOURCE,
                    "source_target_id": source_target.entity_id,
                    **marks,
                },
            }
        )
        short_summary, dossier = project_entity_dossier(
            row,
            card_type=canonical_lore_topic_id(str(row["kind"])),
            content=bible,
            entity_id=entity_id,
        )
        row["short_summary"] = clean_text(row.get("short_summary")) or short_summary
        if validate_entity_dossier(row.get("dossier")):
            row["dossier"] = dossier
        existing = deepcopy(_mapping(entities.get(entity_id)))
        if not _rich_entity(existing):
            entities[entity_id] = {
                **row,
                **{
                    key: value
                    for key, value in existing.items()
                    if value not in (None, "", [], {})
                },
            }
            created_entities.append(entity_id)
        entity_status.setdefault(entity_id, "partially_known")

    occupied = {clean_text(row.get("document_id")) for row in documents}
    for index, raw in enumerate(bundle.get("documents") or (), start=1):
        if not isinstance(raw, Mapping):
            continue
        row = _model_row(raw)
        # Models name these fields differently (Claude: ``entity_id`` and ``body``).
        refs = [
            clean_text(value)
            for value in (*(row.get("entity_refs") or ()), *(row.get("entity_ids") or ()), row.get("entity_id"))
            if clean_text(value)
        ]
        title = clean_text(row.get("title")) or source_target.name
        topic_id = clean_text(row.get("topic_id")) or f"{source_target.kind}s"
        if _document_duplicate(documents, title=title, topic_id=topic_id, refs=refs):
            continue
        document_id = clean_text(row.get("document_id")) or (
            f"lore:{topic_id}:{_slug(title)}"
        )
        if document_id in occupied:
            document_id = f"{document_id}:{index}"
        full_text = clean_text(
            row.get("full_text") or row.get("content") or row.get("body") or row.get("text")
            or row.get("summary")
        )
        if not full_text:
            continue
        row.update(
            {
                "document_id": document_id,
                "topic_id": topic_id,
                "title": title,
                "full_text": full_text,
                "summary_500": clean_text(row.get("summary_500")) or full_text[:500],
                "summary_120": clean_text(row.get("summary_120")) or full_text[:120],
                "keywords": list(
                    dict.fromkeys([*list(row.get("keywords") or ()), *refs, title])
                ),
                "entity_refs": refs or [source_target.entity_id],
                "visibility": clean_text(row.get("visibility")) or "public",
                "canon_revision": revision,
                "provenance": {
                    **_mapping(row.get("provenance")),
                    "source": SCENE_LORE_SOURCE,
                    "source_target_id": source_target.entity_id,
                    **marks,
                },
            }
        )
        documents.append(row)
        occupied.add(document_id)
        page_status[document_id] = "partially_known"
        created_documents.append(document_id)

    fact_ids = {clean_text(row.get("id") or row.get("evidence_id")) for row in facts}
    for index, raw in enumerate(bundle.get("facts") or (), start=1):
        if not isinstance(raw, Mapping):
            continue
        row = _model_row(raw)
        fact_id = clean_text(row.get("id") or row.get("evidence_id")) or (
            f"fact:{_slug(source_target.entity_id)}:{index}"
        )
        content = clean_text(row.get("content") or row.get("statement") or row.get("text") or row.get("fact"))
        if fact_id in fact_ids or not content:
            continue
        row.update(
            {
                "id": fact_id,
                "content": content,
                "authority": "objective_canon",
                "approved_authority": "objective_canon",
                "visibility": clean_text(row.get("visibility")) or "public",
                "canon_revision": revision,
            }
        )
        if marks:
            row["provenance"] = {"source_target_id": source_target.entity_id, **marks}
        facts.append(row)
        fact_ids.add(fact_id)

    relationship_ids = {clean_text(row.get("id")) for row in relationships}
    for index, raw in enumerate(bundle.get("relationships") or (), start=1):
        if not isinstance(raw, Mapping):
            continue
        row = _model_row(raw)
        relationship_id = clean_text(row.get("id")) or (
            f"relationship:{_slug(source_target.entity_id)}:{index}"
        )
        if relationship_id in relationship_ids:
            continue
        row.update(
            {
                "id": relationship_id,
                "authority": "objective_canon",
                "approved_authority": "objective_canon",
                "visibility": clean_text(row.get("visibility")) or "public",
                "canon_revision": revision,
            }
        )
        if marks:
            row["provenance"] = {"source_target_id": source_target.entity_id, **marks}
        relationships.append(row)
        relationship_ids.add(relationship_id)

    bible.update(
        {
            "entities": entities,
            "documents": documents,
            "facts": facts,
            "relationships": relationships,
        }
    )
    discovery.update(
        {
            "pages": page_status,
            "entities": entity_status,
            "discoveries": list(discovery.get("discoveries") or ()),
        }
    )
    bible["discovery_state"] = discovery
    return created_entities, created_documents


def _count_canon(bible: dict[str, Any], revision: int) -> None:
    bible["canon_revision"] = revision
    manifest = deepcopy(_mapping(bible.get("manifest")))
    manifest.update(
        {
            "document_count": len(_rows(bible.get("documents"))),
            "entity_count": len(_mapping(bible.get("entities"))),
            "fact_count": len(_rows(bible.get("facts"))),
            "relationship_count": len(_rows(bible.get("relationships"))),
        }
    )
    bible["manifest"] = manifest


def _provisional_for(row: Mapping[str, Any], target_id: str) -> bool:
    provenance = _mapping(row.get("provenance"))
    return provenance.get("provisional") is True and clean_text(provenance.get("source_target_id")) == target_id


def _drop_provisional(bible: dict[str, Any], target_id: str) -> None:
    """Remove the built-in dossier a turn merged for ``target_id``: its entities, pages, facts and relationships."""
    bible["entities"] = {
        entity_id: entity
        for entity_id, entity in _mapping(bible.get("entities")).items()
        if not _provisional_for(_mapping(entity), target_id)
    }
    dropped = {clean_text(row.get("document_id")) for row in _rows(bible.get("documents")) if _provisional_for(row, target_id)}
    for key in ("documents", "facts", "relationships"):
        bible[key] = [row for row in _rows(bible.get(key)) if not _provisional_for(row, target_id)]
    discovery = deepcopy(_mapping(bible.get("discovery_state")))
    pages = {page: status for page, status in _mapping(discovery.get("pages")).items() if page not in dropped}
    if discovery:
        discovery["pages"] = pages
        bible["discovery_state"] = discovery


def _bound_to_target(bundle: Mapping[str, Any], target: SceneLoreTarget) -> dict[str, Any]:
    """The model's dossier for ``target`` under the target's own id: a same-named entity under another id would
    be a second copy of the same person, place or thing."""
    bound = deepcopy(dict(bundle))
    name = target.name.casefold()
    renamed: set[str] = set()
    for row in bound.get("entities") or ():
        if not isinstance(row, dict):
            continue
        entity_id = clean_text(row.get("id") or row.get("entity_id"))
        if entity_id != target.entity_id and clean_text(row.get("name")).casefold() == name:
            renamed.add(entity_id)
            row["id"] = target.entity_id
            row.pop("entity_id", None)
    for row in bound.get("documents") or ():
        if isinstance(row, dict) and renamed:
            for key in ("entity_refs", "entity_ids"):
                if isinstance(row.get(key), list):
                    row[key] = [target.entity_id if clean_text(ref) in renamed else ref for ref in row[key]]
            if clean_text(row.get("entity_id")) in renamed:
                row["entity_id"] = target.entity_id
    return bound


def enrich_provisional_scene_lore(
    bible: Mapping[str, Any],
    targets: Sequence[Mapping[str, Any]],
    *,
    campaign_id: str,
    canon_revision: int | None = None,
    llm_gateway: Any | None = None,
    pregenerated: Mapping[str, Mapping[str, Any]] | None = None,
    generated: dict[str, Mapping[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Replace the provisional dossiers a turn used with full, model-written ones.

    A target whose entity is no longer provisional (already enriched, or written
    in full meanwhile) is skipped, and so is one the model did not answer for:
    its built-in dossier stays. ``pregenerated``/``generated`` work as in
    ``materialize_scene_lore``.
    """

    candidate = deepcopy(dict(bible))
    revision = int(canon_revision or int(candidate.get("canon_revision") or 0) + 1)
    enriched: list[str] = []
    for raw in targets:
        target = SceneLoreTarget(**{field: clean_text(_mapping(raw).get(field)) for field in ("entity_id", "kind", "name", "location_id")})
        if not target.entity_id:
            continue
        has_provisional = any(
            _provisional_for(_mapping(entity), target.entity_id)
            for entity in _mapping(candidate.get("entities")).values()
        )
        if not has_provisional:
            continue
        bundle = (pregenerated or {}).get(target.entity_id)
        if bundle is None:
            bundle = _generate_bundle(candidate, campaign_id, target, llm_gateway=llm_gateway)
        if generated is not None:
            generated[target.entity_id] = bundle
        if bundle.get("generator") == DETERMINISTIC_GENERATOR:
            continue
        if ":" in target.entity_id:
            bundle = _bound_to_target(bundle, target)
        _drop_provisional(candidate, target.entity_id)
        entity_ids, _ = _merge_bundle(candidate, bundle, revision=revision, source_target=target)
        enriched.extend(entity_ids)
    if enriched:
        _count_canon(candidate, revision)
    return candidate, {
        "changed": bool(enriched),
        "enriched_entity_ids": list(dict.fromkeys(enriched)),
        "canon_revision": revision if enriched else int(candidate.get("canon_revision") or 0),
    }


def known_scene_entity(entities: Mapping[str, Any], target: SceneLoreTarget) -> tuple[str, dict[str, Any]]:
    """The canon entity a target names: by id, or, for a bare name ("Liora Fen"), the one entity of that name."""
    existing = _mapping(entities.get(target.entity_id))
    if existing or ":" in target.entity_id:
        return target.entity_id, existing
    wanted = (target.name or target.entity_id).casefold()
    named = [
        (str(entity_id), _mapping(entity))
        for entity_id, entity in entities.items()
        if clean_text(_mapping(entity).get("name") or _mapping(entity).get("title")).casefold() == wanted
    ]
    # Several of that name (a model-written copy beside the author's): the author's is the one meant.
    authored = [row for row in named if clean_text(row[1].get("canon_source")) == "published_world"]
    if len(authored) == 1:
        return authored[0]
    return named[0] if len(named) == 1 else (target.entity_id, existing)


def materialize_scene_lore(
    bible: Mapping[str, Any],
    session: Mapping[str, Any],
    result: Mapping[str, Any],
    *,
    campaign_id: str,
    explicit_entity_ids: Sequence[str] = (),
    canon_revision: int | None = None,
    llm_gateway: Any | None = None,
    pregenerated: Mapping[str, Mapping[str, Any]] | None = None,
    generated: dict[str, Mapping[str, Any]] | None = None,
    deferred: list[SceneLoreTarget] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Generate and merge missing current-scene canon once.

    ``generated`` collects each target's bundle; ``pregenerated`` supplies bundles
    produced earlier, so a caller can generate outside its row locks and merge
    under them (WP-8.6). With ``deferred``, a missing target gets the built-in
    dossier, marked provisional, and is listed there for
    ``enrich_provisional_scene_lore`` to write in full after the turn.
    """

    candidate = deepcopy(dict(bible))
    candidate.setdefault("documents", [])
    candidate.setdefault("entities", {})
    candidate.setdefault("facts", [])
    candidate.setdefault("relationships", [])
    revision = int(canon_revision or int(candidate.get("canon_revision") or 0) + 1)
    created_entities: list[str] = []
    created_documents: list[str] = []
    targets = scene_lore_targets(
        result,
        session,
        explicit_entity_ids=explicit_entity_ids,
    )
    for target in targets:
        entity_id, existing = known_scene_entity(_mapping(candidate.get("entities")), target)
        if scene_lore_is_told(existing, _rows(candidate.get("documents")), entity_id):
            continue
        bundle = (pregenerated or {}).get(target.entity_id)
        if bundle is None and deferred is not None:
            bundle = {**_generate_bundle(candidate, campaign_id, target, llm_gateway=False), "provisional": True}
            deferred.append(target)
        elif bundle is None:
            bundle = _generate_bundle(
                candidate,
                campaign_id,
                target,
                llm_gateway=llm_gateway,
            )
        if generated is not None:
            generated[target.entity_id] = bundle
        entity_ids, document_ids = _merge_bundle(
            candidate,
            bundle,
            revision=revision,
            source_target=target,
        )
        created_entities.extend(entity_ids)
        created_documents.extend(document_ids)
    changed = bool(created_entities or created_documents)
    if changed:
        _count_canon(candidate, revision)
    return candidate, {
        "changed": changed,
        "targets": [target.as_dict() for target in targets],
        "created_entity_ids": list(dict.fromkeys(created_entities)),
        "created_document_ids": list(dict.fromkeys(created_documents)),
        "canon_revision": (
            revision if changed else int(candidate.get("canon_revision") or 0)
        ),
        "generator": "llm_with_deterministic_fallback",
    }
