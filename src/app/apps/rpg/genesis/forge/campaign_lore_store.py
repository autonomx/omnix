"""PostgreSQL-backed Campaign Bible access and on-demand location lore."""
from __future__ import annotations


import logging
import re
from copy import deepcopy
from typing import TYPE_CHECKING, Any, Mapping

from app.apps.rpg.foundation.model_records import model_call
from app.persistence.database import default_database
from app.security.tenant_context import current_tenant
from app.apps.rpg.foundation.persistence.rpg_campaign_bible_repository import campaign_bible_hash
from app.persistence.unit_of_work import unit_of_work
from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
from app.apps.rpg.genesis.forge.campaign_lore_api import campaign_lore_document_payload
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon, with_what_was_found
from app.prompts import prompt_template
from app.apps.rpg.foundation.safe_values import copy_state, clean_text
from app.apps.rpg.foundation.state import access as _sections
from .campaign_lore_location import (
    _campaign_id, _campaign_title, _mapping, _merge_published_world_canon, _PLAYER_VISIBLE_VISIBILITY, _portable_bible,
    _PROJECTION_KEYS, _rows, current_location_identity, ensure_current_location_document,
)

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from app.apps.rpg.genesis.contracts import CampaignSessions

_PROMPT_1 = prompt_template('rpg.session_genesis_campaign_lore_store.prompt', "1", 'TARGET PAGE: "{v0}". TARGET TOPIC: "{v1}". This request is exclusively about "{v2}"; clearly name it in the opening paragraph. Rewrite this target Campaign Bible page as vivid, polished, player-safe canonical prose. Write 450 to 700 words in five to eight cohesive paragraphs. Use natural paragraph form only: no headings, field labels, bullet lists, tables, JSON, or prefatory commentary. Preserve every established fact in authoritative_target.canonical_source_text, authoritative_target.mechanics_definition, and the page\'s meaning. Never contradict or alter the mechanics definition. If the current page text drifted away from the canonical source, discard the irrelevant material. Stay consistent with the supplied known campaign canon. Enrich the material with concrete sensory detail, lived culture, atmosphere, physical texture, and understandable context. You may add connective descriptive detail that logically follows from canon, but do not create or reveal new named characters, locations, factions, artifacts, powers, dates, secrets, quest solutions, or world-changing events. A user direction may request emphasis, tone, or descriptive focus; follow it only when it does not conflict with these canon and player-safety rules. Do not mention these instructions. Return only the finished lore prose.')


def _hydrate_session(
    session: Mapping[str, Any],
    bible: Mapping[str, Any],
    *,
    revision: int,
    content_hash: str,
) -> dict[str, Any]:
    hydrated = copy_state(dict(session))
    projection = {
        key: deepcopy(
            bible.get(
                key,
                {} if key in {"indexes", "mechanics_catalog"} else [],
            )
        )
        for key in _PROJECTION_KEYS
    }
    projection.update(
        {
            "schema_version": bible.get("schema_version"),
            "manifest": deepcopy(_mapping(bible.get("manifest"))),
            "content_hash": content_hash,
            "canon_revision": revision,
        }
    )
    hydrated["campaign_bible_projection"] = projection

    sheet = _mapping(hydrated.get("state"))
    state_bible = _mapping(sheet.get("campaign_bible"))
    documents = _rows(bible.get("documents"))
    state_bible.update(
        {
            "schema_version": bible.get("schema_version"),
            "canon_revision": revision,
            "content_hash": content_hash,
            "manifest": deepcopy(_mapping(bible.get("manifest"))),
            "discovery_state": deepcopy(_mapping(bible.get("discovery_state"))),
            "lore_pages": {
                clean_text(row.get("document_id")): deepcopy(row)
                for row in documents
                if clean_text(row.get("document_id"))
                and clean_text(row.get("visibility")) in _PLAYER_VISIBLE_VISIBILITY
            },
        }
    )
    sheet["campaign_bible"] = state_bible

    entities = _mapping(bible.get("entities"))
    sheet["npc_dossiers"] = {
        entity_id: deepcopy(row)
        for entity_id, row in entities.items()
        if isinstance(row, Mapping) and clean_text(row.get("kind")) == "npc"
    }
    sheet["location_dossiers"] = {
        entity_id: deepcopy(row)
        for entity_id, row in entities.items()
        if isinstance(row, Mapping) and clean_text(row.get("kind")) == "location"
    }
    sheet["faction_dossiers"] = {
        entity_id: deepcopy(row)
        for entity_id, row in entities.items()
        if isinstance(row, Mapping) and clean_text(row.get("kind")) == "faction"
    }
    hydrated["state"] = sheet

    hydrated_runtime = _mapping(_sections.runtime_state_of(hydrated))
    hydrated_runtime["campaign_bible_revision"] = revision
    hydrated_runtime["campaign_bible_content_hash"] = content_hash
    hydrated["runtime_state"] = hydrated_runtime
    mechanics_catalog = deepcopy(_mapping(bible.get("mechanics_catalog")))
    if mechanics_catalog:
        sheet = _mapping(hydrated.get("state"))
        sheet["campaign_mechanics"] = mechanics_catalog
        hydrated["state"] = sheet
        hydrated_simulation = _mapping(_sections.simulation_state_of(hydrated))
        hydrated_simulation["campaign_mechanics"] = mechanics_catalog
        hydrated["simulation_state"] = hydrated_simulation
    manifest = _mapping(hydrated.get("manifest"))
    manifest["campaign_bible_revision"] = revision
    manifest["campaign_bible_content_hash"] = content_hash
    hydrated["manifest"] = manifest
    return hydrated


def save_portable_projection(session: dict[str, Any], *, sessions: CampaignSessions) -> dict[str, Any] | None:
    """The session as the store kept it, or ``None`` when it could not be saved. The bible's own table is the
    authority, so a lost copy stops nothing; it is logged, and no caller may call it kept."""
    try:
        return sessions.save(session, compact=True)
    except Exception:
        logger.warning("rpg_portable_lore_projection_not_saved campaign=%s",
                       _mapping(session.get("manifest")).get("session_id"), exc_info=True)
        return None


def _save_portable_projection(session: dict[str, Any], *, sessions: CampaignSessions) -> dict[str, Any]:
    """The session as the store kept it, or as it was given when the store could not."""
    kept = save_portable_projection(session, sessions=sessions)
    return session if kept is None else kept


def load_campaign_lore(
    session_id: str,
    session: Mapping[str, Any],
    *,
    sessions: CampaignSessions,
    ensure_current_location: bool = True,
    database: Any | None = None,
    llm_gateway: Any | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load authoritative lore from PostgreSQL and generate missing current-location lore."""

    campaign_id = _campaign_id(session_id, session)
    portable = _portable_bible(session)
    location = current_location_identity(session)
    try:
        db = database or default_database()
        context = current_tenant()
        with unit_of_work(db) as work:
            campaign = work.rpg.get_campaign(context, campaign_id, for_update=True)
            if campaign is None:
                manifest = _mapping(session.get("manifest"))
                setup = _mapping(session.get("setup_payload"))
                work.rpg.create_campaign(
                    context,
                    campaign_id=campaign_id,
                    title=_campaign_title(session, campaign_id),
                    state=deepcopy(_mapping(session.get("state"))),
                    engine_version="rpg-campaign-lore-v1",
                    schema_version=clean_text(manifest.get("schema_version")) or "rpg-session-v1",
                    seed=clean_text(manifest.get("seed") or setup.get("seed")) or "0",
                    metadata={"source": "campaign_lore_api", "portable_backfill": True},
                )
            stored = work.campaign_bibles.get(context, campaign_id, for_update=True)
            bible = deepcopy(stored["document"] if stored is not None else portable)
            binding = work.world_scenarios.get_campaign_binding(context, campaign_id)
            world_canon: dict[str, Any] = {}
            if binding is not None:
                world_revision = work.world_scenarios.get_world_revision(
                    context,
                    clean_text(binding.get("world_id")),
                    int(binding.get("world_revision") or 0),
                    for_play=True,
                )
                revision_document = (
                    _mapping(world_revision.get("document"))
                    if world_revision is not None
                    else {}
                )
                world_canon = _mapping(revision_document.get("canon"))
                if world_canon:
                    world_canon = project_published_canon(
                        world_canon,
                        campaign_id=campaign_id,
                        canon_revision=int(binding.get("world_revision") or 1),
                        topology=_mapping(revision_document.get("topology")),
                    )
            if world_canon := with_what_was_found(world_canon, session):
                bible = _merge_published_world_canon(
                    world_canon,
                    bible,
                    campaign_id=campaign_id,
                )
            generated_document_id: str | None = None
            generated = False
            if ensure_current_location:
                bible, generated_document_id, generated = ensure_current_location_document(
                    bible,
                    session,
                    canon_revision=(int(stored["revision"]) + 1 if stored is not None else 1),
                    llm_gateway=llm_gateway,
                )
            should_write = stored is None or campaign_bible_hash(bible) != str(stored["content_hash"])
            if should_write:
                next_revision = int(stored["revision"]) + 1 if stored is not None else 1
                bible["canon_revision"] = max(int(bible.get("canon_revision") or 0), next_revision)
                stored = work.campaign_bibles.put(
                    context,
                    campaign_id=campaign_id,
                    document=bible,
                    expected_revision=(int(stored["revision"]) if stored is not None else 0),
                    provenance={
                        **(_mapping(stored.get("provenance")) if stored is not None else {}),
                        "last_source": "campaign_lore_api",
                        "generated_current_location": generated,
                        "current_location_id": location.get("id") if location else None,
                    },
                    consistency_report=(
                        _mapping(stored.get("consistency_report")) if stored is not None else {}
                    ),
                    completeness=(
                        _mapping(stored.get("completeness")) if stored is not None else {}
                    ),
                )
            work.commit()

        assert stored is not None
        hydrated = _hydrate_session(
            session,
            stored["document"],
            revision=int(stored["revision"]),
            content_hash=str(stored["content_hash"]),
        )
        existing_hash = clean_text(
            _mapping(session.get("campaign_bible_projection")).get("content_hash")
        )
        if generated or existing_hash != str(stored["content_hash"]):
            hydrated = _save_portable_projection(hydrated, sessions=sessions)
        return hydrated, {
            "mode": "postgresql_authority",
            "persisted": True,
            "campaign_id": campaign_id,
            "revision": int(stored["revision"]),
            "content_hash": str(stored["content_hash"]),
            "current_location": location,
            "generated_current_location": generated,
            "generated_document_id": generated_document_id,
        }
    except Exception as exc:
        logger.warning("rpg_campaign_lore_load_fell_back campaign=%s", campaign_id, exc_info=True)
        generated_document_id = None
        generated = False
        bible = portable
        if ensure_current_location:
            bible, generated_document_id, generated = ensure_current_location_document(
                bible,
                session,
                llm_gateway=llm_gateway,
            )
        digest = campaign_bible_hash(bible)
        fallback = _hydrate_session(
            session,
            bible,
            revision=int(bible.get("canon_revision") or 0),
            content_hash=digest,
        )
        if generated:
            fallback = _save_portable_projection(fallback, sessions=sessions)
        return fallback, {
            "mode": "portable_projection_fallback",
            "persisted": False,
            "campaign_id": campaign_id,
            "content_hash": digest,
            "current_location": location,
            "generated_current_location": generated,
            "generated_document_id": generated_document_id,
            "error": type(exc).__name__,
        }


def persist_campaign_lore(
    session_id: str,
    session: Mapping[str, Any],
    *,
    sessions: CampaignSessions,
    database: Any | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Persist a changed lore projection, including discovery state, to PostgreSQL."""

    campaign_id = _campaign_id(session_id, session)
    portable = _portable_bible(session)
    try:
        db = database or default_database()
        context = current_tenant()
        with unit_of_work(db) as work:
            campaign = work.rpg.get_campaign(context, campaign_id, for_update=True)
            if campaign is None:
                manifest = _mapping(session.get("manifest"))
                work.rpg.create_campaign(
                    context,
                    campaign_id=campaign_id,
                    title=_campaign_title(session, campaign_id),
                    state=deepcopy(_mapping(session.get("state"))),
                    engine_version="rpg-campaign-lore-v1",
                    schema_version=clean_text(manifest.get("schema_version")) or "rpg-session-v1",
                    seed=clean_text(manifest.get("seed")) or "0",
                    metadata={"source": "campaign_lore_discovery"},
                )
            current = work.campaign_bibles.get(context, campaign_id, for_update=True)
            bible = deepcopy(current["document"] if current is not None else portable)
            for key in _PROJECTION_KEYS:
                if key in portable:
                    bible[key] = deepcopy(portable[key])
            next_revision = int(current["revision"]) + 1 if current is not None else 1
            bible["canon_revision"] = max(int(bible.get("canon_revision") or 0), next_revision)
            stored = work.campaign_bibles.put(
                context,
                campaign_id=campaign_id,
                document=bible,
                expected_revision=(int(current["revision"]) if current is not None else 0),
                provenance={
                    **(_mapping(current.get("provenance")) if current is not None else {}),
                    "last_source": "campaign_lore_discovery",
                },
                consistency_report=(
                    _mapping(current.get("consistency_report")) if current is not None else {}
                ),
                completeness=(
                    _mapping(current.get("completeness")) if current is not None else {}
                ),
            )
            work.commit()
        hydrated = _hydrate_session(
            session,
            stored["document"],
            revision=int(stored["revision"]),
            content_hash=str(stored["content_hash"]),
        )
        hydrated = _save_portable_projection(hydrated, sessions=sessions)
        return hydrated, {
            "mode": "postgresql_authority",
            "persisted": True,
            "campaign_id": campaign_id,
            "revision": int(stored["revision"]),
            "content_hash": str(stored["content_hash"]),
        }
    except Exception as exc:
        logger.warning("rpg_campaign_lore_not_persisted campaign=%s", campaign_id, exc_info=True)
        fallback = _save_portable_projection(dict(session), sessions=sessions)
        return fallback, {
            "mode": "portable_projection_fallback",
            "persisted": False,
            "campaign_id": campaign_id,
            "error": type(exc).__name__,
        }


class LoreRegenerationUnavailable(RuntimeError):
    """Raised when a lore page cannot be safely regenerated and persisted."""


def _regeneration_context(
    session: Mapping[str, Any],
    bible: Mapping[str, Any],
    target: Mapping[str, Any],
    canonical_source: Mapping[str, Any],
) -> dict[str, Any]:
    known_pages = []
    target_id = clean_text(target.get("document_id"))
    target_terms = {
        word
        for word in re.findall(
            r"[a-z0-9]+",
            (
                clean_text(canonical_source.get("title"))
                + " "
                + " ".join(str(value) for value in canonical_source.get("keywords") or ())
            ).casefold(),
        )
        if len(word) >= 4
    }
    discovery = _mapping(bible.get("discovery_state"))
    page_statuses = _mapping(discovery.get("pages"))
    for document in _rows(bible.get("documents")):
        document_id = clean_text(document.get("document_id"))
        visibility = clean_text(document.get("visibility"))
        status = clean_text(page_statuses.get(document_id))
        if document_id == target_id or visibility not in _PLAYER_VISIBLE_VISIBILITY:
            continue
        if status and status not in {
            "public_at_campaign_start",
            "learned",
            "partially_known",
            "disputed",
        }:
            continue
        document_terms = {
            word
            for word in re.findall(
                r"[a-z0-9]+",
                (
                    clean_text(document.get("title"))
                    + " "
                    + " ".join(str(value) for value in document.get("keywords") or ())
                ).casefold(),
            )
            if len(word) >= 4
        }
        foundational = clean_text(document.get("topic_id")) in {
            "realm",
            "cosmology",
            "magic_technology",
            "history",
        }
        if not foundational and not target_terms.intersection(document_terms):
            continue
        summary = clean_text(document.get("summary_500") or document.get("summary_120"))
        if summary:
            known_pages.append(
                {
                    "document_id": document_id,
                    "title": clean_text(document.get("title")),
                    "topic_id": clean_text(document.get("topic_id")),
                    "summary": summary,
                }
            )
        if len(known_pages) >= 12:
            break
    location = current_location_identity(session)
    mechanics = _mapping(bible.get("mechanics_catalog"))
    mechanic_group = _mapping(
        mechanics.get(
            "creatures"
            if clean_text(target.get("topic_id")) == "monsters"
            else "locations"
        )
    )
    mechanics_definition: dict[str, Any] = {}
    for entity_ref in target.get("entity_refs") or ():
        mechanics_definition = deepcopy(
            _mapping(mechanic_group.get(clean_text(entity_ref)))
        )
        if mechanics_definition:
            break
    return {
        "campaign": {
            "title": _campaign_title(session, "campaign"),
            "current_location": location,
        },
        "authoritative_target": {
            "document_id": target_id,
            "title": clean_text(target.get("title")),
            "topic_id": clean_text(target.get("topic_id")),
            "canonical_source_text": clean_text(canonical_source.get("full_text")),
            "current_page_text": clean_text(target.get("full_text")),
            "keywords": list(target.get("keywords") or ()),
            "mechanics_definition": mechanics_definition,
        },
        "known_campaign_canon": known_pages,
    }


def _generated_lore_text(value: Any, *, target: Mapping[str, Any]) -> str:
    text = clean_text(value)
    if text.startswith("```") and text.endswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1]).strip()
    word_count = len(text.split())
    paragraphs = [row.strip() for row in re.split(r"\n\s*\n", text) if row.strip()]
    if word_count < 220 or len(paragraphs) < 3:
        raise LoreRegenerationUnavailable(
            "The lore provider returned prose that was too short; the existing canon was left unchanged."
        )
    topic_id = clean_text(target.get("topic_id"))
    title = clean_text(target.get("title"))
    if topic_id in {
        "regions",
        "factions",
        "locations",
        "monsters",
        "items",
        "spells",
        "quests",
        "npcs",
    } and title.casefold() not in text[:1200].casefold():
        raise LoreRegenerationUnavailable(
            f'The lore provider did not stay focused on "{title}"; the existing canon was left unchanged.'
        )
    return text


def _apply_regenerated_lore(
    bible: Mapping[str, Any],
    *,
    document_id: str,
    full_text: str,
    canon_revision: int,
) -> dict[str, Any]:
    candidate = deepcopy(dict(bible))
    documents = _rows(candidate.get("documents"))
    replaced = False
    for index, document in enumerate(documents):
        if clean_text(document.get("document_id")) != document_id:
            continue
        provenance = deepcopy(_mapping(document.get("provenance")))
        provenance["last_regeneration"] = {
            "source": "user_requested_consistent_lore_enrichment",
            "canon_revision": canon_revision,
        }
        documents[index] = {
            **document,
            "full_text": full_text,
            "summary_500": full_text[:500].rstrip(),
            "summary_120": full_text[:120].rstrip(),
            "canon_revision": canon_revision,
            "provenance": provenance,
        }
        replaced = True
        break
    if not replaced:
        raise KeyError(document_id)
    candidate["documents"] = documents

    cards = _rows(candidate.get("retrieval_cards"))
    target = next(row for row in documents if clean_text(row.get("document_id")) == document_id)
    for card in cards:
        if clean_text(card.get("document_id")) != document_id:
            continue
        size = clean_text(card.get("summary_size"))
        card["content"] = (
            clean_text(target.get("summary_120"))
            if size == "short"
            else clean_text(target.get("summary_500"))
        )
        card["title"] = clean_text(target.get("title"))
        card["canon_revision"] = canon_revision
    candidate["retrieval_cards"] = cards
    candidate["canon_revision"] = canon_revision
    manifest = deepcopy(_mapping(candidate.get("manifest")))
    manifest["lore_regeneration_count"] = int(manifest.get("lore_regeneration_count") or 0) + 1
    candidate["manifest"] = manifest
    return candidate


@model_call("lore_page")
def regenerate_campaign_lore_document(
    session_id: str,
    session: Mapping[str, Any],
    *,
    sessions: CampaignSessions,
    document_id: str,
    direction: str = "",
    database: Any | None = None,
    llm_gateway: Any | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Regenerate one known page as rich prose and commit a new canon revision."""

    hydrated, _storage = load_campaign_lore(
        session_id,
        session,
        ensure_current_location=False,
        database=database,
        sessions=sessions,
    )
    safe_document = campaign_lore_document_payload(hydrated, document_id)["document"]
    portable = _portable_bible(hydrated)
    target = next(
        (
            row
            for row in _rows(portable.get("documents"))
            if clean_text(row.get("document_id")) == document_id
        ),
        None,
    )
    if target is None:
        raise KeyError(document_id)
    campaign_id = _campaign_id(session_id, hydrated)
    db = database or default_database()
    context = current_tenant()
    with unit_of_work(db) as work:
        source_record = work.campaign_bibles.get(context, campaign_id)
        if source_record is None:
            raise LoreRegenerationUnavailable(
                "The authoritative Campaign Bible is unavailable; the existing page was left unchanged."
            )
        authoritative_bible = deepcopy(dict(source_record["document"]))
        authoritative_target = next(
            (
                row
                for row in _rows(authoritative_bible.get("documents"))
                if clean_text(row.get("document_id")) == document_id
            ),
            None,
        )
        if authoritative_target is None:
            raise KeyError(document_id)
        canonical_source = authoritative_target
        binding = work.world_scenarios.get_campaign_binding(context, campaign_id)
        if binding is not None:
            world_revision = work.world_scenarios.get_world_revision(
                context,
                clean_text(binding.get("world_id")),
                int(binding.get("world_revision") or 0),
                for_play=True,
            )
            revision_document = (
                _mapping(world_revision.get("document"))
                if world_revision is not None
                else {}
            )
            world_canon = _mapping(revision_document.get("canon"))
            if world_canon:
                published_bible = with_what_was_found(project_published_canon(
                    world_canon,
                    campaign_id=campaign_id,
                    canon_revision=int(binding.get("world_revision") or 1),
                    topology=_mapping(revision_document.get("topology")),
                ), hydrated)
                canonical_source = next(
                    (
                        row
                        for row in _rows(published_bible.get("documents"))
                        if clean_text(row.get("document_id")) == document_id
                    ),
                    authoritative_target,
                )
        work.rollback()
    gateway = llm_gateway or build_app_llm_gateway()
    if gateway is None:
        raise LoreRegenerationUnavailable(
            "No lore generation provider is configured; the existing canon was left unchanged."
        )
    normalized_direction = clean_text(direction)[:1000]
    target_title = clean_text(authoritative_target.get("title"))
    target_topic = clean_text(authoritative_target.get("topic_id"))
    prompt = (
        _PROMPT_1.format(v0=(target_title), v1=(target_topic), v2=(target_title))
    )
    generation_context = _regeneration_context(
        hydrated,
        authoritative_bible,
        authoritative_target,
        canonical_source,
    )
    generation_context["user_direction"] = normalized_direction
    generated = _generated_lore_text(
        gateway.generate(
            prompt,
            context=generation_context,
            timeout_s=60.0,
        ),
        target=authoritative_target,
    )

    with unit_of_work(db) as work:
        current = work.campaign_bibles.get(context, campaign_id, for_update=True)
        if current is None:
            raise LoreRegenerationUnavailable(
                "The authoritative Campaign Bible is unavailable; the existing page was left unchanged."
            )
        current_target = next(
            (
                row
                for row in _rows(current["document"].get("documents"))
                if clean_text(row.get("document_id")) == document_id
            ),
            None,
        )
        if current_target is None:
            raise KeyError(document_id)
        if clean_text(current_target.get("full_text")) != clean_text(authoritative_target.get("full_text")):
            raise LoreRegenerationUnavailable(
                "This lore page changed while it was being regenerated; please try again."
            )
        next_revision = int(current["revision"]) + 1
        candidate = _apply_regenerated_lore(
            current["document"],
            document_id=document_id,
            full_text=generated,
            canon_revision=next_revision,
        )
        stored = work.campaign_bibles.put(
            context,
            campaign_id=campaign_id,
            document=candidate,
            expected_revision=int(current["revision"]),
            provenance={
                **_mapping(current.get("provenance")),
                "last_source": "user_requested_lore_regeneration",
                "regenerated_document_id": document_id,
            },
            consistency_report=_mapping(current.get("consistency_report")),
            completeness=_mapping(current.get("completeness")),
        )
        work.commit()

    updated = _hydrate_session(
        hydrated,
        stored["document"],
        revision=int(stored["revision"]),
        content_hash=str(stored["content_hash"]),
    )
    updated = _save_portable_projection(updated, sessions=sessions)
    return updated, {
        "mode": "postgresql_authority",
        "persisted": True,
        "campaign_id": campaign_id,
        "revision": int(stored["revision"]),
        "content_hash": str(stored["content_hash"]),
        "regenerated_document_id": document_id,
        "previous_title": safe_document.get("title"),
    }
