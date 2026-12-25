"""A painted picture of a campaign's scene, when the player asks for one (docs/rpg/design/opening-screen.md, 2.6).

The drawing is the picture; a painting is an extra that somebody asked for. It belongs to a **key**: the place, its
ground, light and season and the world's art style, never the weather, which is drawn over it. When the story has moved
on the key is another and the drawing is back, and the painting returns with its place, light and season.

Kept as an image target of the campaign's world, of the type ``scene``: nothing in the campaign, so a painting is looked
up beside the cards and is on none of them. ``paint`` is the only function that asks for a job. The model is always the
one that can follow a drawing, and the job loads it and frees it again.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.session.title.service import campaign_card, reach
from app.persistence.database import PostgresDatabase
from app.persistence.tenant import TenantContext
from app.persistence.unit_of_work import unit_of_work
from app.prompts import prompt_template
from app.runtime.config import is_cloud_profile

PAINTER = "image:flux_klein"  # the only local model that can follow a drawing (Q-1099)
WIDTH, HEIGHT = 1344, 768
NONE, WAITING, PAINTING, READY, FAILED = "none", "queued", "painting", "ready", "failed"

_PROMPT = prompt_template(
    "rpg.title_scene.picture", "1",
    "Wide landscape painting of {ground}, {light}{season}. Keep the layout, horizon and large shapes of the reference "
    "drawing exactly where they are, and paint them with real depth, texture and light. {style} An empty place: no "
    "people, no animals, no text, letters, signs, logos, watermarks, borders or user interface.")
_STYLE = {
    "": "Painterly fantasy concept art, rich colour, soft atmospheric depth.",
    "cyber": "Cinematic cyberpunk concept art, wet reflections, neon rim light in magenta and cyan.",
}
_GROUNDS = {
    "room": "the inside of a timber room with a hearth", "street": "a street of old timber houses with a glowing inn",
    "road": "a country road winding over open land", "fields": "farmed fields with hedges and a distant farm",
    "forest": "a clearing in a deep forest", "jungle": "a clearing in a dense jungle",
    "hills": "rolling green hills", "mountain": "a high mountain pass between bare peaks",
    "snow": "a snowfield below white mountains", "volcanic": "black volcanic land with glowing cracks of lava",
    "swamp": "a misty swamp with still pools and dead trees", "desert": "a desert of dunes and wind-cut rock",
    "coast": "a rocky coast with the sea beyond", "water": "open water with a far shore",
    "underground": "a cavern of worked stone deep under the ground", "ruin": "the ruins of old stone buildings",
}
_CITY_GROUNDS = {
    "room": "a small high-tech room with a window over a neon city", "street": "a rain-dark neon city street between towers",
    "underground": "a concrete service tunnel with pipes and strip lights", "ruin": "abandoned city blocks, broken and dark",
    "coast": "a harbour below a skyline of lit towers", "water": "dark water below a skyline of lit towers",
}
_LIGHTS = {"dawn": "at dawn, low pale light", "day": "by day, clear light", "dusk": "at dusk, low golden light",
           "night": "at night, moonlight and a few warm lights", "lamplight": "in warm lamplight"}
_SEASONS = {"early_spring": "in early spring, first buds", "spring": "in spring, trees in blossom",
            "summer": "in summer, everything green", "early_autumn": "in early autumn, leaves turning",
            "late_autumn": "in late autumn, bare branches and fallen leaves", "winter": "in winter, snow on the ground"}
_REASONS = {
    "image_model_not_downloaded": "The image model isn't downloaded.",
    "image_service_unreachable": "The image service isn't running.",
    "image_generation_disabled": "Image generation is off.",
    "image_memory_short": "There isn't enough free memory for the image model.",
}
_NO_REASON = "The picture couldn't be painted."


class PaintingRefused(ValueError):
    """Why no job was made: ``scene_changed`` (the story isn't in the scene that was drawn) or ``cannot_paint`` (a
    cloud server, a campaign without a world, or an archived world)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _style(style: Any) -> str:
    return "cyber" if style == "cyber" else ""


def picture_key(card: Mapping[str, Any]) -> str:
    """Which painting a card's scene has, as the web works it out too (``sceneView.ts``); "" for a plain card."""
    scene = card["scene"]
    place = str(card.get("place_id") or "")
    return "|".join((place, scene["ground"], scene["light"], scene["season"], _style(card.get("style")))) if place else ""


def picture_prompt(scene: Mapping[str, str], style: str) -> str:
    """From the scene's closed words alone: no name and no word of the world's text."""
    look = _style(style)
    ground = (_CITY_GROUNDS if look else {}).get(scene["ground"]) or _GROUNDS.get(scene["ground"]) or _GROUNDS["road"]
    season = _SEASONS.get(scene["season"])
    return _PROMPT.format(ground=ground, light=_LIGHTS.get(scene["light"], _LIGHTS["day"]),
                          season=f", {season}" if season else "", style=_STYLE[look])


def with_pictures(cards: Iterable[Mapping[str, Any]], *,
                  database: PostgresDatabase | None = None) -> dict[str, dict[str, Any]]:
    """The cards by their campaign, each with the painting of its scene (``picture``, its asset; "" while there is
    none), whether one can be asked for (``can_paint``) and whether one is on its way (``painting``). Only a scene that
    was still being painted when last heard of has its job looked at."""
    cards = list(cards)
    database, context = reach(database)
    keys = {str(card["id"]): key for card in cards if (key := picture_key(card))}
    found = _found(database, context, keys)
    answers = {}
    for card in cards:
        row = found.get(card["id"])
        answers[str(card["id"])] = {**card, "picture": row["asset_id"] if row else "", "can_paint": _can_paint(row),
                                    "painting": bool(row) and row["status"] in ("queued", "generating")}
    return answers


def picture(campaign_id: str, key: str, *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """Where the painting of one scene of a campaign stands: ``state``, the picture shown meanwhile and, once it
    failed, why."""
    database, context = reach(database)
    return _answer(key, _found(database, context, {campaign_id: key}).get(campaign_id))


def paint(campaign_id: str, key: str, guide_asset_id: str, *,
          database: PostgresDatabase | None = None) -> dict[str, Any]:
    """Ask for a painting of the scene the campaign is in, from the drawing the page made of it. While one is waiting
    or being painted the same job is answered, to another tab too. KeyError for a campaign that isn't there."""
    from app.apps.rpg.genesis.worlds.generation_jobs import canonical_hash
    from app.apps.rpg.genesis.worlds.world_image_jobs import create_world_image_job
    from app.jobs import default_job_store

    database, context = reach(database)
    card = campaign_card(campaign_id, database=database)
    if key != picture_key(card):
        raise PaintingRefused("scene_changed")
    found = _found(database, context, {campaign_id: key}).get(campaign_id)
    if not _can_paint(found):
        raise PaintingRefused("cannot_paint")
    world_id, prompt = found["world_id"], picture_prompt(card["scene"], card["style"])
    content_hash = canonical_hash({"key": key, "prompt": prompt})
    with unit_of_work(database) as work:
        pictures = work.rpg_scene_pictures
        pictures.add(context, world_id, campaign_id, key, content_hash=content_hash)
        target = pictures.lock(context, campaign_id, key)
        if _job_state(target["job_id"])[0] not in (WAITING, PAINTING):
            job = create_world_image_job(str(context.user_id), {
                "prompt": prompt, "provider_id": PAINTER, "width": WIDTH, "height": HEIGHT, "style": "",
                "reference_asset_ids": [guide_asset_id], "load_if_needed": True, "unload_after_generation": False,
                "metadata": {"world_id": world_id, "target_id": f"campaign:{campaign_id}:scene:{key}",
                             "target_type": "scene", "entity_id": key, "role": "scene",
                             "source_content_hash": content_hash},
            }, job_store=default_job_store())
            pictures.queued(context, campaign_id, key, job_id=job.id, prompt=prompt)
        work.commit()
    return picture(campaign_id, key, database=database)


def remove(campaign_id: str, key: str, *, waiting_only: bool = False,
           database: PostgresDatabase | None = None) -> dict[str, Any]:
    """The drawing is back: the scene's target goes, with its painting, and a job that waits is cancelled. One that is
    being painted finishes, and its picture has nowhere to go. ``waiting_only``: only the job that waits is given up,
    as when the player enters the world; a painting made before stays."""
    from app.jobs import default_job_store
    from app.jobs.models import CancelJobRequest

    database, context = reach(database)
    found = _found(database, context, {campaign_id: key}).get(campaign_id)
    if not waiting_only and not _can_paint(found):
        raise PaintingRefused("cannot_paint")
    with unit_of_work(database) as work:
        target = work.rpg_scene_pictures.lock(context, campaign_id, key)
        if target and _job_state(target["job_id"])[0] == WAITING:
            default_job_store().request_cancel(target["job_id"], CancelJobRequest(reason="rpg_scene_picture"))
        if target and not waiting_only:
            work.rpg_scene_pictures.remove(context, campaign_id, key)
        work.commit()
    return picture(campaign_id, key, database=database)


def _can_paint(found: Mapping[str, Any] | None) -> bool:
    return found is not None and not found["archived"] and not is_cloud_profile()


def _answer(key: str, found: Mapping[str, Any] | None) -> dict[str, Any]:
    row = found or {"status": "", "asset_id": "", "reason": ""}
    state = {"queued": WAITING, "generating": PAINTING, "failed": FAILED}.get(
        row["status"], READY if row["asset_id"] else NONE)
    return {"key": key, "state": state, "picture": row["asset_id"], "can_paint": _can_paint(found),
            "reason": (row["reason"] or _NO_REASON) if state == FAILED else ""}


def _found(database: PostgresDatabase, context: TenantContext, keys: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """The scenes' targets, brought up to their jobs where a job was still under way."""
    if not keys:
        return {}
    with unit_of_work(database) as work:
        found = work.rpg_scene_pictures.of(context, keys)
        news = {}
        for campaign_id, row in found.items():
            if row["status"] in ("queued", "generating"):
                state, asset_id, reason = _job_state(row["job_id"])
                status = {WAITING: "queued", PAINTING: "generating", FAILED: "failed"}.get(
                    state, "ready" if asset_id or row["asset_id"] else "missing")
                if status != row["status"]:
                    news[campaign_id] = {"status": status, "asset_id": asset_id, "reason": reason}
        for campaign_id, heard in news.items():
            work.rpg_scene_pictures.heard(context, campaign_id, keys[campaign_id],
                                          job_id=found[campaign_id]["job_id"], **heard)
        if news:
            found = work.rpg_scene_pictures.of(context, keys)
        work.commit()
    return found


def _job_state(job_id: str) -> tuple[str, str, str]:
    """A job's state, its picture and why it failed. A cancelled job isn't a failed one: it is as if none was made."""
    from app.apps.rpg.genesis.worlds.world_images import job_asset_id
    from app.jobs import default_job_store

    job = default_job_store().get_job(job_id) if job_id else None
    if job is None:
        return NONE, "", ""
    status = str(getattr(job.status, "value", job.status))
    if status in ("queued", "retrying", "waiting", "paused"):
        return WAITING, "", ""
    if status == "canceled":
        return NONE, "", ""
    asset_id = job_asset_id(job) if status == "completed" else None
    if asset_id:
        return READY, asset_id, ""
    if status in ("completed", "failed", "stale"):
        return FAILED, "", _reason(job.error)
    return PAINTING, "", ""


def _reason(error: Any) -> str:
    """What the page may say of a failure: one of a short list, with the numbers the service gave for memory."""
    code, words = str(getattr(error, "code", "") or ""), str(getattr(error, "message", "") or "")
    if code not in _REASONS:
        return _NO_REASON
    return _REASONS[code] if not words or words == code else words


__all__ = ["FAILED", "HEIGHT", "NONE", "PAINTER", "PAINTING", "PaintingRefused", "READY", "WAITING", "WIDTH", "paint",
           "picture", "picture_key", "picture_prompt", "remove", "with_pictures"]
