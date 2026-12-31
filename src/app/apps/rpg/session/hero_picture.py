"""The picture a player chooses for their own hero (docs/rpg/design/looks.md, "A picture of the player's own"; Q-1127).

The hero is drawn from their sheet, and in a painted world painted by World Forge. A player who wants another picture
has four ways, each at their own press: another drawing, a painting of the look that is drawn, a picture of their own,
and the drawing again. Kept beside the campaign, as one image target of its world: no turn, nothing in the campaign's
document, and nothing the story or the rules read. ``paint`` is the only function that asks for a job.

``shown`` is the player's choice: ``""`` until they make one (the world's painting, else the drawing), ``drawing`` or
``picture``. A picture that isn't shown is kept, so that it can be had back without painting it again.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.sections import MetaSection
from app.apps.rpg.genesis.worlds.campaign_images import hero_portrait
from app.apps.rpg.session.painting_jobs import (
    FAILED, NONE, NO_REASON, PAINTER, PAINTING, READY, WAITING, give_up, job_state,
)
from app.apps.rpg.session.title.service import reach
from app.apps.rpg.world.looks import face_of, with_face
from app.persistence.database import PostgresDatabase
from app.persistence.unit_of_work import unit_of_work
from app.runtime.config import is_cloud_profile

SIZE = 1024
DRAWING, PICTURE = "drawing", "picture"
_UNDER_WAY = ("queued", "generating")
_NOTHING = {"status": "missing", "job_id": "", "asset_id": "", "reason": "", "shown": "", "drawing": 0, "face": {}}
_DRAWINGS_TRIED = 12  # another drawing may come out as the one that is shown


class HeroPictureRefused(ValueError):
    """Why nothing was changed: ``no_world`` (a campaign without one has nowhere to keep a picture), ``no_hero``,
    ``cannot_paint`` (a cloud server or an archived world), ``no_picture`` or ``not_a_picture``."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def hero_picture(campaign_id: str, *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """What is shown of the campaign's hero, and where a painting that was asked for stands."""
    database, context = reach(database)
    with unit_of_work(database) as work:
        row = work.rpg_hero_pictures.of(context, [campaign_id]).get(campaign_id)
        work.rollback()
    if row and row["status"] in _UNDER_WAY and _brought_up(row) != row:
        with _held(database, campaign_id) as row:
            pass  # holding it brings it up to its job
    return _answer(row)


def another_drawing(document: Mapping[str, Any], *, first: bool = False,
                    database: PostgresDatabase | None = None) -> dict[str, Any]:
    """The hero drawn with another face, always another than the one that is drawn now; ``first``: with the one they
    came with. A painting that is on its way would be of the old face, and is given up."""
    with _held(database, _campaign_id(document)) as row:
        _give_up(row)
        row.update({"shown": DRAWING, "drawing": 0, "face": {}} if first else
                   {"shown": DRAWING, **_next_face(document, row)})
    return _answer(row)


def paint(document: Mapping[str, Any], *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """Ask for a painting of the hero as they are drawn now. While one is waiting or being painted, that one is
    answered, to another tab too."""
    from app.apps.rpg.genesis.worlds.world_image_jobs import create_world_image_job
    from app.jobs import default_job_store

    campaign_id = _campaign_id(document)
    database, context = reach(database)
    with _held(database, campaign_id) as row:
        if not _can_paint(row):
            raise HeroPictureRefused("cannot_paint")
        if row["status"] not in _UNDER_WAY:
            hero = _hero(document, genre=_genre(database, context, row["world_id"]), face=row["face"])
            job = create_world_image_job(str(context.user_id), {
                "prompt": hero["prompt"], "provider_id": PAINTER, "width": SIZE, "height": SIZE, "style": "",
                "load_if_needed": True, "unload_after_generation": False,
                "metadata": {"world_id": row["world_id"], "target_id": f"campaign:{campaign_id}:hero",
                             "target_type": "hero", "entity_id": "player", "role": "portrait",
                             "source_content_hash": ""},
            }, job_store=default_job_store())
            row.update({"status": "queued", "job_id": job.id, "reason": ""})
    return _answer(row)


def show(campaign_id: str, shown: str, *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """The drawing, the picture there is, or ("") what the world shows, as before the player chose. Anything but the
    picture gives up a painting that is on its way."""
    with _held(database, campaign_id) as row:
        if shown == PICTURE and not row["asset_id"]:
            raise HeroPictureRefused("no_picture")
        if shown != PICTURE:
            _give_up(row)
        row["shown"] = shown
    return _answer(row)


def use_uploaded(campaign_id: str, asset_id: str, *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """A picture of the player's own, which the page has uploaded as an image reference: nothing else is taken."""
    from app.assets import default_asset_store
    from app.platform.image.contracts import REFERENCE_ASSET_MODULE

    asset = default_asset_store().get_asset(asset_id)
    if asset is None or asset.module != REFERENCE_ASSET_MODULE:
        raise HeroPictureRefused("not_a_picture")
    with _held(database, campaign_id) as row:
        _give_up(row)
        row.update({"status": "ready", "asset_id": asset_id, "shown": PICTURE})
    return _answer(row)


def with_hero_faces(cards: Iterable[Mapping[str, Any]], *,
                    database: PostgresDatabase | None = None) -> list[dict[str, Any]]:
    """The title's cards, each hero with the face their player chose for them."""
    rows = [dict(card) for card in cards]
    database, context = reach(database)
    with unit_of_work(database) as work:
        chosen = work.rpg_hero_pictures.of(context, [str(card["id"]) for card in rows]) if rows else {}
        work.rollback()
    for card in rows:
        face = _d(chosen.get(str(card["id"]))).get("face")
        if face and card.get("hero"):
            card["hero"] = {**card["hero"], "look": with_face(card["hero"]["look"], face)}
    return rows


@contextmanager
def _held(database: PostgresDatabase | None, campaign_id: str) -> Iterator[dict[str, Any]]:
    """The campaign's row, brought up to its job, to be changed in place: what it is at the end is kept."""
    database, context = reach(database)
    with unit_of_work(database) as work:
        found = work.rpg_hero_pictures.of(context, [campaign_id]).get(campaign_id)
        if found is None:
            raise HeroPictureRefused("no_world")
        work.rpg_hero_pictures.hold(context, found["world_id"], campaign_id)
        row = _brought_up(work.rpg_hero_pictures.of(context, [campaign_id])[campaign_id])
        yield row
        work.rpg_hero_pictures.keep(context, row["world_id"], campaign_id, row)
        work.commit()


def _brought_up(row: Mapping[str, Any]) -> dict[str, Any]:
    """The row as its job has it. A finished painting is shown: it is what the player was waiting for."""
    if row["status"] not in _UNDER_WAY:
        return dict(row)
    state, asset_id, reason = job_state(row["job_id"])
    if state == READY:
        return {**row, "status": "ready", "asset_id": asset_id, "shown": PICTURE, "reason": ""}
    status = {WAITING: "queued", PAINTING: "generating", FAILED: "failed"}.get(state, _settled(row))
    return {**row, "status": status, "reason": reason}


def _settled(row: Mapping[str, Any]) -> str:
    return "ready" if row["asset_id"] else "missing"


def _give_up(row: dict[str, Any]) -> None:
    """Whatever was on its way, or failed, is over with; a picture from before it stays."""
    if row["status"] in _UNDER_WAY:
        give_up(row["job_id"], reason="rpg_hero_picture")
    row.update({"status": _settled(row), "job_id": "", "reason": ""})


def _next_face(document: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    now = face_of(_hero(document, face=row["face"])["look"])
    drawing = row["drawing"]
    for _ in range(_DRAWINGS_TRIED):
        drawing += 1
        face = face_of(_hero(document, drawing=drawing)["look"])
        if face != now:
            break
    return {"drawing": drawing, "face": face}


def _hero(document: Mapping[str, Any], **how: Any) -> dict[str, Any]:
    hero = hero_portrait(document, **how)
    if hero is None:
        raise HeroPictureRefused("no_hero")
    return hero


def _campaign_id(document: Mapping[str, Any]) -> str:
    return MetaSection.from_document(document).campaign_id


def _genre(database: PostgresDatabase, context: Any, world_id: str) -> str:
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        work.rollback()
    return str(_d(world).get("genre") or "")


def _can_paint(row: Mapping[str, Any] | None) -> bool:
    return row is not None and not row["archived"] and not is_cloud_profile()


def _answer(found: Mapping[str, Any] | None) -> dict[str, Any]:
    row: Mapping[str, Any] = found or _NOTHING
    state = {"queued": WAITING, "generating": PAINTING, "failed": FAILED}.get(
        row["status"], READY if row["asset_id"] else NONE)
    return {"state": state, "shown": row["shown"], "picture": row["asset_id"], "face": row["face"],
            "can_change": found is not None, "can_paint": _can_paint(found),
            "reason": (row["reason"] or NO_REASON) if state == FAILED else ""}


__all__ = ["DRAWING", "HeroPictureRefused", "PICTURE", "SIZE", "another_drawing", "hero_picture", "paint", "show",
           "use_uploaded", "with_hero_faces"]
