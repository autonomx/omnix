"""Independent image-target planning, generation, and review for authored worlds."""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping, Sequence, cast

from app.jobs import default_job_store
from app.security.tenant_context import current_tenant
from app.persistence.unit_of_work import unit_of_work

from .generation_jobs import canonical_hash
from .library_service import read_world_detail
from .lifecycle_service import require_world_writable
from .world_image_bindings import WORLD_OWN_TARGETS
from app.apps.rpg.foundation.safe_values import stripped_text
from .world_image_prompts import (
    _entity_rows, _IMAGE_PROMPT_VERSION, _location_landmark, _map_canon_direction, _map_locations,
    _MAP_NO_TEXT_CONSTRAINT, _prompt, _record,
)

_ROLE_BY_TOPIC: Mapping[str, str] = {
    "realm": "landscape",
    "regions": "landscape",
    "locations": "scene",
    "points_of_interest": "scene",
    "npcs": "portrait",
    "races": "illustration",
    "classes": "illustration",
    "factions": "emblem",
    "monsters": "portrait",
    "items": "icon",
    "spells": "illustration",
    "feats": "illustration",
    "quests": "cover",
    "encounter_seeds": "scene",
    "one_shots": "cover",
    "opening_scenarios": "cover",
}


def _status(value: Any) -> str:
    raw = getattr(value, "value", value)
    return str(raw or "").strip().lower()


def _target_row(row: Any) -> dict[str, Any]:
    return {
        "world_id": str(row[0]),
        "target_id": str(row[1]),
        "target_type": str(row[2]),
        "entity_id": str(row[3]),
        "role": str(row[4]),
        "source_content_hash": str(row[5]),
        "status": str(row[6]),
        "review_state": str(row[7]),
        "suggested_prompt": str(row[8]),
        "active_asset_id": str(row[9]) if row[9] is not None else None,
        "latest_job_id": str(row[10]) if row[10] is not None else None,
        "metadata": dict(row[11]),
        "created_at": row[12].isoformat(),
        "updated_at": row[13].isoformat(),
    }


# A target's column: why its latest job failed, or an empty object ("Failed" alone tells the owner nothing to do).
LATEST_ERROR = (
    "COALESCE((SELECT attempt.error_jsonb FROM omnix_rpg_world_image_attempts AS attempt "
    "WHERE attempt.workspace_id = omnix_rpg_world_image_targets.workspace_id "
    "AND attempt.job_id = omnix_rpg_world_image_targets.latest_job_id LIMIT 1), '{}'::jsonb)"
)


def _attempt_row(row: Any) -> dict[str, Any]:
    return {
        "job_id": str(row[0]),
        "prompt": str(row[1]),
        "source_content_hash": str(row[2]),
        "status": str(row[3]),
        "asset_id": str(row[4]) if row[4] is not None else None,
        "error": dict(row[5]),
        "created_at": row[6].isoformat(),
        "updated_at": row[7].isoformat(),
    }


def _desired_targets(detail: Mapping[str, Any]) -> list[dict[str, Any]]:
    world = _record(detail.get("world"))
    map_blueprints = [
        {
            "map_id": stripped_text(blueprint.get("map_id")),
            "revision": blueprint.get("blueprint_revision"),
            "document": _record(blueprint.get("document")),
        }
        for blueprint in (_record(row) for row in detail.get("map_blueprints") or ())
    ]
    map_locations = _map_locations(detail)
    map_landmarks = [_location_landmark(entity, genre=world.get("genre")) for entity in map_locations][:12]
    map_context = {"landmarks": map_landmarks, "blueprints": map_blueprints}
    canon_direction = _map_canon_direction(world=world, blueprints=map_blueprints)
    landmark_directions = "; ".join(
        f"{landmark['name']}: show {landmark['visual']}"
        + (f"; canonical cues: {landmark['details']}" if landmark["details"] else "")
        for landmark in map_landmarks
    )
    map_subject = {
        "name": f"{stripped_text(world.get('title'), 'Fantasy World')} world map",
        "description": (
            "A coherent regional atlas. Depict every listed canonical location as "
            "a distinct visible landmark at map scale. " + _MAP_NO_TEXT_CONSTRAINT + " "
            + canon_direction + " " + landmark_directions
            if landmark_directions
            else "A coherent regional atlas showing the world’s major areas. " + canon_direction
        ),
    }
    targets = [
        {
            "target_id": "world:cover",
            "target_type": "world",
            "entity_id": str(world.get("id") or ""),
            "role": "cover",
            "source_content_hash": canonical_hash(
                {
                    "title": world.get("title"),
                    "description": world.get("description"),
                    "genre": world.get("genre"),
                    "tone": world.get("tone"),
                    "role": "cover",
                    "image_prompt_version": _IMAGE_PROMPT_VERSION,
                }
            ),
            "suggested_prompt": _prompt(
                world=world,
                target_type="world",
                role="cover",
            ),
            "metadata": {"topic_id": "overview", "aspect": "portrait"},
        },
        {
            "target_id": "world:banner",
            "target_type": "world",
            "entity_id": str(world.get("id") or ""),
            "role": "banner",
            "source_content_hash": canonical_hash(
                {
                    "title": world.get("title"),
                    "description": world.get("description"),
                    "genre": world.get("genre"),
                    "tone": world.get("tone"),
                    "role": "banner",
                    "image_prompt_version": _IMAGE_PROMPT_VERSION,
                }
            ),
            "suggested_prompt": _prompt(
                world=world,
                target_type="world",
                role="banner",
            ),
            "metadata": {"topic_id": "overview", "aspect": "landscape"},
        },
        {
            "target_id": "world:map",
            "target_type": "map",
            "entity_id": str(world.get("id") or ""),
            "role": "map",
            "source_content_hash": canonical_hash(
                {
                    "world": {
                        "title": world.get("title"),
                        "description": world.get("description"),
                        "genre": world.get("genre"),
                        "tone": world.get("tone"),
                    },
                    "map": map_context,
                    "image_prompt_version": _IMAGE_PROMPT_VERSION,
                }
            ),
            "suggested_prompt": _prompt(
                world=world,
                target_type="map",
                role="map",
                entity=map_subject,
            ),
            "metadata": {"topic_id": "map", "aspect": "landscape", "entity_name": "World map"},
        },
    ]
    blueprints_by_location = {
        stripped_text(cast(Any, blueprint["document"]).get("location_id")): blueprint
        for blueprint in map_blueprints
        if stripped_text(cast(Any, blueprint["document"]).get("location_id"))
    }
    for location in map_locations:
        location_id = stripped_text(location.get("id") or location.get("entity_id"))
        if not location_id:
            continue
        landmark = _location_landmark(location, genre=world.get("genre"))
        blueprint = blueprints_by_location.get(location_id, {})
        location_canon_direction = _map_canon_direction(
            world=world,
            blueprints=[blueprint] if blueprint else (),
        )
        local_map_direction = (
            "Create a detailed, navigable interior cutaway and floor-plan map of this single vertical structure. "
            "Keep the named building as the full subject: show distinct floors or decks, elevator shafts, stairs, "
            "corridors, rooms, service ducts, access control points, and one clear vertical circulation route. "
            "Do not substitute a citywide aerial map or an unrelated surrounding district."
            if landmark["map_scope"] == "vertical_interior"
            else "Create a detailed, navigable local district map centered on this single canonical location. "
            "Show its approaches, roads or paths, boundaries, and the immediate surrounding landmarks at local scale."
        )
        local_map_subject = {
            "name": f"{landmark['name']} local map",
            "description": (
                local_map_direction + " "
                f"Show {landmark['visual']} as the central place. "
                "Follow the canonical cues exactly. " + _MAP_NO_TEXT_CONSTRAINT + " "
                + location_canon_direction + " "
                + (f"Canonical cues: {landmark['details']}" if landmark["details"] else "")
            ),
        }
        targets.append(
            {
                "target_id": f"entity:{location_id}:map",
                "target_type": "map",
                "entity_id": location_id,
                "role": "map",
                "source_content_hash": canonical_hash(
                    {
                        "location": location,
                        "blueprint": blueprint,
                        "role": "location_map",
                        "image_prompt_version": _IMAGE_PROMPT_VERSION,
                    }
                ),
                "suggested_prompt": _prompt(
                    world=world,
                    target_type="location map",
                    role="map",
                    entity=local_map_subject,
                ),
                "metadata": {
                    "topic_id": "map",
                    "map_level": "location",
                    "parent_target_id": "world:map",
                    "entity_name": landmark["name"],
                },
            }
        )
    for topic in detail.get("topics") or []:
        topic = _record(topic)
        topic_id = stripped_text(topic.get("topic_id"))
        role = _ROLE_BY_TOPIC.get(topic_id)
        if not role:
            continue
        for entity in _entity_rows(_record(topic.get("content"))):
            entity_id = stripped_text(entity.get("id") or entity.get("entity_id"))
            if not entity_id:
                continue
            entity_type = stripped_text(entity.get("kind"), topic_id.rstrip("s"))
            targets.append(
                {
                    "target_id": f"entity:{entity_id}:{role}",
                    "target_type": entity_type,
                    "entity_id": entity_id,
                    "role": role,
                    "source_content_hash": canonical_hash(
                        {"entity": entity, "image_prompt_version": _IMAGE_PROMPT_VERSION}
                    ),
                    "suggested_prompt": _prompt(
                        world=world,
                        target_type=entity_type,
                        role=role,
                        entity=entity,
                    ),
                    "metadata": {
                        "topic_id": topic_id,
                        "entity_name": stripped_text(
                            entity.get("name") or entity.get("title"),
                            entity_id,
                        ),
                    },
                }
            )
    return targets


def _upsert_targets(
    work: Any,
    context: Any,
    world_id: str,
    desired: Sequence[Mapping[str, Any]],
) -> None:
    for target in desired:
        work.connection.execute(
            """
            INSERT INTO omnix_rpg_world_image_targets (
                workspace_id, world_id, target_id, target_type, entity_id, role,
                source_content_hash, status, review_state, suggested_prompt,
                metadata_jsonb
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'missing', 'pending', %s,
                      %s::jsonb)
            ON CONFLICT (workspace_id, world_id, target_id) DO UPDATE
               SET target_type = EXCLUDED.target_type,
                   entity_id = EXCLUDED.entity_id,
                   role = EXCLUDED.role,
                   status = CASE
                       WHEN omnix_rpg_world_image_targets.source_content_hash
                            = EXCLUDED.source_content_hash
                       THEN omnix_rpg_world_image_targets.status
                       WHEN omnix_rpg_world_image_targets.active_asset_id IS NOT NULL
                       THEN 'stale'
                       ELSE 'missing'
                   END,
                   review_state = CASE
                       WHEN omnix_rpg_world_image_targets.source_content_hash
                            = EXCLUDED.source_content_hash
                       THEN omnix_rpg_world_image_targets.review_state
                       ELSE 'pending'
                   END,
                   source_content_hash = EXCLUDED.source_content_hash,
                   suggested_prompt = EXCLUDED.suggested_prompt,
                   metadata_jsonb = EXCLUDED.metadata_jsonb,
                   updated_at = CURRENT_TIMESTAMP
            """,
            (
                context.workspace_id,
                world_id,
                str(target["target_id"]),
                str(target["target_type"]),
                str(target["entity_id"]),
                str(target["role"]),
                str(target["source_content_hash"]),
                str(target["suggested_prompt"]),
                json.dumps(dict(target.get("metadata") or {}), sort_keys=True),
            ),
        )


# Other kinds of the world's targets (its maps' paint, maps.md "Painted maps") are kept the same way.
upsert_world_image_targets = _upsert_targets


def job_asset_id(job: Any) -> str | None:
    for ref in getattr(job, "output_refs", ()) or ():
        if not isinstance(ref, Mapping):
            continue
        asset_id = stripped_text(ref.get("asset_id"))
        if asset_id:
            return asset_id
    return None


def sync_world_image_jobs(work: Any, context: Any, world_id: str) -> None:
    """Each of the world's targets (its own and its campaigns', but nothing a player asked for) brought up to
    its latest job's state."""
    _sync_jobs(work, context, world_id)


def _sync_jobs(work: Any, context: Any, world_id: str) -> None:
    store = default_job_store()
    rows = work.connection.execute(
        "SELECT target_id, source_content_hash, latest_job_id, active_asset_id "
        "FROM omnix_rpg_world_image_targets WHERE workspace_id = %s "
        "AND world_id = %s AND latest_job_id IS NOT NULL AND target_type NOT IN ('scene', 'hero')",
        (context.workspace_id, world_id),
    ).fetchall()
    for target_id, source_hash, job_id, active_asset_id in rows:
        job = store.get_job(str(job_id))
        if job is None:
            continue
        job_status = _status(job.status)
        asset_id = job_asset_id(job)
        mapped = {
            "queued": "queued",
            "running": "generating",
            "completed": "ready",
            "failed": "failed",
            "canceled": "failed",
            "stale": "failed",
        }.get(job_status, "generating")
        error = _record(getattr(job, "error", {}))
        work.connection.execute(
            "UPDATE omnix_rpg_world_image_attempts SET status = %s, asset_id = %s, "
            "error_jsonb = %s::jsonb, updated_at = CURRENT_TIMESTAMP "
            "WHERE workspace_id = %s AND job_id = %s",
            (
                job_status,
                asset_id,
                json.dumps(error, sort_keys=True),
                context.workspace_id,
                str(job_id),
            ),
        )
        if mapped == "ready" and asset_id and str(target_id) in {"world:cover", "world:banner"}:
            metadata_key = (
                "cover_image_asset_id"
                if str(target_id) == "world:cover"
                else "hero_image_asset_id"
            )
            work.connection.execute(
                "UPDATE omnix_rpg_worlds SET metadata_jsonb = "
                "COALESCE(metadata_jsonb, '{}'::jsonb) || %s::jsonb, "
                "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s AND id = %s "
                "AND EXISTS (SELECT 1 FROM omnix_rpg_world_image_targets "
                "WHERE workspace_id = %s AND world_id = %s AND target_id = %s "
                "AND review_state <> 'rejected')",
                (
                    json.dumps({metadata_key: asset_id}, sort_keys=True),
                    context.workspace_id,
                    world_id,
                    context.workspace_id,
                    world_id,
                    str(target_id),
                ),
            )
        if mapped == "ready" and not asset_id:
            mapped = "failed"
        work.connection.execute(
            "UPDATE omnix_rpg_world_image_targets SET status = %s, "
            "active_asset_id = CASE WHEN %s = 'ready' AND %s::text IS NOT NULL "
            "AND review_state <> 'rejected' THEN %s ELSE active_asset_id END, "
            "review_state = CASE WHEN %s = 'ready' AND %s::text IS NOT NULL "
            "AND review_state = 'pending' THEN 'approved' ELSE review_state END, "
            "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s "
            "AND world_id = %s AND target_id = %s",
            (
                mapped,
                mapped,
                asset_id,
                asset_id,
                mapped,
                asset_id,
                context.workspace_id,
                world_id,
                str(target_id),
            ),
        )


def _list_targets(work: Any, context: Any, world_id: str) -> list[dict[str, Any]]:
    rows = work.connection.execute(
        "SELECT world_id, target_id, target_type, entity_id, role, "
        "source_content_hash, status, review_state, suggested_prompt, "
        "active_asset_id, latest_job_id, metadata_jsonb, created_at, updated_at "
        "FROM omnix_rpg_world_image_targets WHERE workspace_id = %s "
        f"AND world_id = %s AND {WORLD_OWN_TARGETS} ORDER BY target_type, role, target_id",
        (context.workspace_id, world_id),
    ).fetchall()
    targets = [_target_row(row) for row in rows]
    for target in targets:
        attempts = work.connection.execute(
            "SELECT job_id, prompt, source_content_hash, status, asset_id, "
            "error_jsonb, created_at, updated_at FROM omnix_rpg_world_image_attempts "
            "WHERE workspace_id = %s AND world_id = %s AND target_id = %s "
            "ORDER BY created_at DESC LIMIT 20",
            (context.workspace_id, world_id, target["target_id"]),
        ).fetchall()
        target["attempts"] = [_attempt_row(row) for row in attempts]
    return targets


def read_world_image_targets(
    world_id: str,
    *,
    database: Any | None = None,
) -> dict[str, Any]:
    detail = read_world_detail(world_id, newest_only=True, database=database)
    context = current_tenant()
    with unit_of_work(database) as work:
        require_world_writable(work, context, world_id)
        _upsert_targets(work, context, world_id, _desired_targets(detail))
        _sync_jobs(work, context, world_id)
        targets = _list_targets(work, context, world_id)
        work.commit()
    return {"ok": True, "world": detail["world"], "targets": targets}


def _selected_targets(
    all_targets: Sequence[Mapping[str, Any]],
    target_ids: Sequence[str],
) -> list[Mapping[str, Any]]:
    by_id = {str(target["target_id"]): target for target in all_targets}
    selected = [by_id[target_id] for target_id in target_ids if target_id in by_id]
    missing = sorted(set(target_ids) - set(by_id))
    if missing:
        raise KeyError("world_image_targets_not_found:" + ",".join(missing))
    if not selected:
        raise ValueError("world_image_generation_targets_required")
    return selected


def generate_world_images(
    world_id: str,
    *,
    target_ids: Sequence[str],
    prompts: Mapping[str, str] | None = None,
    provider_id: str = "",
    width: int = 768,
    height: int = 768,
    style: str = "",
    no_cache: bool = False,
    database: Any | None = None, target_reader: Callable[..., dict[str, Any]] = read_world_image_targets,
    references: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, Any]:
    """Queue an image job per target asked for. ``references`` gives a target the images it is painted from (a map
    backdrop's guide, maps.md "Painted maps"); a target whose metadata names a ``paint_size`` is painted at it."""
    from .world_image_jobs import create_world_image_job

    materialized = target_reader(world_id, database=database)
    selected = _selected_targets(materialized["targets"], target_ids)
    context = current_tenant()
    jobs: list[dict[str, Any]] = []
    with unit_of_work(database) as work:
        require_world_writable(work, context, world_id)
        for target in selected:
            prompt = stripped_text(
                (prompts or {}).get(str(target["target_id"])),
                str(target["suggested_prompt"]),
            )
            is_location_map = stripped_text(_record(target.get("metadata")).get("map_level")) == "location"
            # Flux Klein caps requests at 1,048,576 pixels. Keep local maps square
            # at the maximum supported resolution so they remain useful for deep zoom.
            paint_size = _record(target.get("metadata")).get("paint_size")
            if isinstance(paint_size, (list, tuple)) and len(paint_size) == 2:
                target_width, target_height = int(paint_size[0]), int(paint_size[1])
            elif is_location_map:
                target_width, target_height = 1024, 1024
            else:
                target_width = 1024 if target["role"] in {"banner", "map"} else width
                target_height = 576 if target["role"] == "banner" else 768 if target["role"] == "map" else height
            job = create_world_image_job(
                # Job ownership is a user foreign key.  The workspace ID scopes
                # the record separately in the PostgreSQL job store, but is not
                # itself a valid job owner.
                owner_id=str(context.user_id),
                payload={
                    "prompt": prompt,
                    "provider_id": provider_id,
                    "width": target_width,
                    "height": target_height,
                    "style": style,
                    "no_cache": no_cache,
                    # A world's pictures are painted as a batch: the profile's "unload after generation" would free
                    # the model after the first, and every picture behind it would fail.
                    "unload_after_generation": False,
                    **({"reference_asset_ids": list(references[str(target["target_id"])])}
                       if references and references.get(str(target["target_id"])) else {}),
                    "metadata": {
                        "world_id": world_id,
                        "target_id": target["target_id"],
                        "target_type": target["target_type"],
                        "entity_id": target["entity_id"],
                        "role": target["role"],
                        "source_content_hash": target["source_content_hash"],
                    },
                },
                job_store=default_job_store(),
            )
            work.connection.execute(
                "INSERT INTO omnix_rpg_world_image_attempts (workspace_id, "
                "world_id, target_id, job_id, prompt, source_content_hash, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, 'queued')",
                (
                    context.workspace_id,
                    world_id,
                    target["target_id"],
                    job.id,
                    prompt,
                    target["source_content_hash"],
                ),
            )
            work.connection.execute(
                "UPDATE omnix_rpg_world_image_targets SET latest_job_id = %s, "
                "suggested_prompt = %s, status = 'queued', review_state = 'pending', "
                "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s "
                "AND world_id = %s AND target_id = %s",
                (
                    job.id,
                    prompt,
                    context.workspace_id,
                    world_id,
                    target["target_id"],
                ),
            )
            jobs.append(
                {
                    "job_id": job.id,
                    "target_id": target["target_id"],
                    "status": _status(job.status),
                }
            )
        work.commit()
    return {"ok": True, "world_id": world_id, "jobs": jobs}


def update_world_image_target(
    world_id: str,
    target_id: str,
    *,
    review_state: str | None = None,
    active_asset_id: str | None = None,
    suggested_prompt: str | None = None,
    database: Any | None = None, target_reader: Callable[..., dict[str, Any]] = read_world_image_targets,
) -> dict[str, Any]:
    if review_state is not None and review_state not in {"pending", "approved", "rejected"}:
        raise ValueError(f"invalid_image_review_state:{review_state}")
    context = current_tenant()
    with unit_of_work(database) as work:
        world = require_world_writable(work, context, world_id)
        row = work.connection.execute(
            "SELECT latest_job_id, active_asset_id, role, metadata_jsonb "
            "FROM omnix_rpg_world_image_targets WHERE workspace_id = %s "
            "AND world_id = %s AND target_id = %s FOR UPDATE",
            (context.workspace_id, world_id, target_id),
        ).fetchone()
        if row is None:
            raise KeyError(f"world_image_target_not_found:{world_id}:{target_id}")
        latest_asset = active_asset_id
        if review_state == "approved" and not latest_asset and row[0]:
            job = default_job_store().get_job(str(row[0]))
            latest_asset = job_asset_id(job) if job is not None else None
            if not latest_asset:
                raise ValueError(f"world_image_target_has_no_completed_asset:{target_id}")
        status = "rejected" if review_state == "rejected" else "ready" if latest_asset else None
        work.connection.execute(
            "UPDATE omnix_rpg_world_image_targets SET review_state = COALESCE(%s, "
            "review_state), active_asset_id = COALESCE(%s, active_asset_id), "
            "suggested_prompt = COALESCE(%s, suggested_prompt), status = COALESCE(%s, "
            "status), updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s "
            "AND world_id = %s AND target_id = %s",
            (
                review_state,
                latest_asset,
                suggested_prompt,
                status,
                context.workspace_id,
                world_id,
                target_id,
            ),
        )
        if review_state == "approved" and latest_asset and target_id == "world:cover":
            metadata = {
                **_record(world.get("metadata")),
                "cover_image_asset_id": latest_asset,
            }
            work.connection.execute(
                "UPDATE omnix_rpg_worlds SET metadata_jsonb = %s::jsonb, "
                "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s AND id = %s",
                (
                    json.dumps(metadata, sort_keys=True),
                    context.workspace_id,
                    world_id,
                ),
            )
        if review_state == "approved" and latest_asset and target_id == "world:banner":
            metadata = {
                **_record(world.get("metadata")),
                "hero_image_asset_id": latest_asset,
            }
            work.connection.execute(
                "UPDATE omnix_rpg_worlds SET metadata_jsonb = %s::jsonb, "
                "updated_at = CURRENT_TIMESTAMP WHERE workspace_id = %s AND id = %s",
                (
                    json.dumps(metadata, sort_keys=True),
                    context.workspace_id,
                    world_id,
                ),
            )
        work.commit()
    return target_reader(world_id, database=database)
