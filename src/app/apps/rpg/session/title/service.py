"""The title screen's reads: which of three states the player is in, and the cards that go with it
(docs/rpg/design/opening-screen.md, 2.2). A campaign is read here without the ordinary load, which would store an older
document's upgrade: it is brought to the current version in memory only."""
from __future__ import annotations

import copy
import logging
import math
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.apps.rpg.genesis.worlds.builtin_worlds import quick_start_page
from app.apps.rpg.genesis.worlds.world_scenery import cards_with_scenery
from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION, NewerCampaignDocumentError
from app.apps.rpg.session.persistence.feature_repositories import RPG_REPOSITORY_SPECS
from app.apps.rpg.session.title.card import CARD_VERSION, card_of, plain_card
from app.apps.rpg.session.title.recap import recap_of
from app.persistence.database import PostgresDatabase, default_database
from app.persistence.repository_registry import register_repository_specs
from app.persistence.tenant import TenantContext
from app.persistence.unit_of_work import unit_of_work
from app.security.tenant_context import current_tenant

logger = logging.getLogger(__name__)

RETURNING, ONLY_DELETED, FIRST_VISIT = "returning", "only_deleted", "first_visit"
CARDS_SHOWN = 5  # the one in front and up to four others
PAGE_SIZE = 12  # of *All campaigns*


def title_screen(campaign_id: str = "", *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """The player's state and cards. ``campaign_id`` is a campaign the browser remembers: ``remembered`` is its card, or
    None unless it is this workspace's and active. ``quick_start`` is what the page of ready-made heroes shows."""
    from app.apps.rpg.session.hero_picture import with_hero_faces
    from app.apps.rpg.session.title.pictures import with_pictures

    database, context = reach(database)
    rows, days_kept = _rows(database, context, status="active", limit=CARDS_SHOWN)
    remembered = next((row for row in rows if row["id"] == campaign_id), None)
    if campaign_id and rows and remembered is None:
        remembered = next(iter(_rows(database, context, status="active", limit=1, campaign_id=campaign_id)[0]), None)
    state = RETURNING
    if not rows:
        rows, days_kept = _rows(database, context, status="archived", limit=CARDS_SHOWN)
        state = ONLY_DELETED if rows else FIRST_VISIT
    shown = {row["id"]: _shown(database, context, row, days_kept if state == ONLY_DELETED else None)
             for row in (*rows, *((remembered,) if remembered else ()))}
    shown = {card["id"]: card for card in cards_with_scenery(shown.values(), database=database)}
    shown = {card["id"]: card for card in with_hero_faces(shown.values(), database=database)}
    cards = with_pictures(shown.values(), database=database) if state == RETURNING else shown
    return {"ok": True, "state": state, "quick_start": quick_start_page(), "cards": [cards[row["id"]] for row in rows],
            "remembered": cards[remembered["id"]] if remembered else None}


def campaigns(*, deleted: bool = False, search: str = "", after: str = "",
              database: PostgresDatabase | None = None) -> dict[str, Any]:
    """*All campaigns*, twelve at a time: the active ones or, with ``deleted``, those that can still be brought back,
    never both. ``after`` is an answer's ``next``. ``total`` counts them all, whatever was searched for. ValueError when
    ``after`` is no such mark."""
    from app.apps.rpg.session.hero_picture import with_hero_faces

    database, context = reach(database)
    status = "archived" if deleted else "active"
    played, _, last_id = after.partition("|")
    if after:
        datetime.fromisoformat(played)
    with unit_of_work(database) as work:
        total = work.rpg_campaign_cards.count(context, status=status)
        work.rollback()
    rows, days_kept = _rows(database, context, status=status, limit=PAGE_SIZE + 1, search=" ".join(search.split()),
                            before=(played, last_id) if after else None)
    shown, rest = rows[:PAGE_SIZE], rows[PAGE_SIZE:]
    return {"ok": True, "total": total, "next": f"{shown[-1]['updated_at']}|{shown[-1]['id']}" if rest else "",
            "cards": with_hero_faces(cards_with_scenery(
                (_shown(database, context, row, days_kept if deleted else None) for row in shown), database=database),
                database=database)}


def campaign_card(campaign_id: str, *, database: PostgresDatabase | None = None) -> dict[str, Any]:
    """An active campaign's card; KeyError when there is none."""
    from app.apps.rpg.session.hero_picture import with_hero_faces
    from app.apps.rpg.session.title.pictures import with_pictures

    database, context = reach(database)
    rows, _ = _rows(database, context, status="active", limit=1, campaign_id=campaign_id)
    if not rows:
        raise KeyError(campaign_id)
    cards = cards_with_scenery([_shown(database, context, rows[0], None)], database=database)
    return with_pictures(with_hero_faces(cards, database=database), database=database)[rows[0]["id"]]


def recap(campaign_id: str, *, database: PostgresDatabase | None = None) -> str:
    """The campaign's "When last we left", "" when nothing was told or it can't be read; KeyError when there is none."""
    database, context = reach(database)
    stored = _stored(database, context, campaign_id)
    if stored is None:
        raise KeyError(campaign_id)
    try:
        document = _current(stored["state"])
        return recap_of({**document, "manifest": {**(document.get("manifest") or {}), "session_id": campaign_id}})
    except Exception:  # a campaign older than its tellings still has its card and its button
        logger.warning("rpg_title_recap_unreadable campaign=%s", campaign_id, exc_info=True)
        return ""


def reach(database: PostgresDatabase | None) -> tuple[PostgresDatabase, TenantContext]:
    """The database with the RPG's repositories, and whose campaigns are meant."""
    register_repository_specs(RPG_REPOSITORY_SPECS)
    return database or default_database(), current_tenant()


def _rows(database: PostgresDatabase, context: TenantContext, **page: Any) -> tuple[list[dict[str, Any]], int | None]:
    with unit_of_work(database) as work:
        rows = work.rpg_campaign_cards.page(context, card_version=CARD_VERSION, **page)
        days_kept = work.rpg_campaign_cards.days_kept()
        work.rollback()
    return rows, days_kept


def _stored(database: PostgresDatabase, context: TenantContext, campaign_id: str) -> dict[str, Any] | None:
    """The campaign's row; None when there is none, or a quick start never opened it."""
    with unit_of_work(database) as work:
        campaign = work.rpg.get_campaign(context, campaign_id, read_only=True)
        found = work.rpg_campaign_cards.opened(context, campaign_id)
        work.rollback()
    return campaign if found and found[1] else None


def _current(document: dict[str, Any]) -> dict[str, Any]:
    """A stored document at the current version, in memory; the stored one, which other readers share, isn't touched."""
    from app.apps.rpg.session.campaign_state import schema_version, upcast_if_outdated

    if schema_version(document) == CURRENT_SCHEMA_VERSION:
        return document
    return upcast_if_outdated(copy.deepcopy(document))


def _shown(database: PostgresDatabase, context: TenantContext, row: Mapping[str, Any],
           days_kept: int | None) -> dict[str, Any]:
    card = row["card"] or _worked_out(database, context, str(row["id"]))
    days_left = None if days_kept is None else max(1, math.ceil(days_kept - row["days_ago"]))
    return {**card, "id": row["id"], "title": row["title"], "last_played": row["last_played"], "turns": row["turns"],
            "level": row["level"], "place": card.get("place") or row["location_name"], "days_left": days_left}


def _worked_out(database: PostgresDatabase, context: TenantContext, campaign_id: str) -> dict[str, Any]:
    """A campaign's card from its document, kept for the next opening. One that can't be read gets the plain card, kept
    too, and never hides the others; only what may be read another time (a row that couldn't be loaded, a document of a
    newer version of the game) isn't kept."""
    document: dict[str, Any] = {}
    try:
        stored = _stored(database, context, campaign_id)
        if stored is None:
            return plain_card()
        document = stored["state"]
    except Exception:
        logger.warning("rpg_title_campaign_unloadable campaign=%s", campaign_id, exc_info=True)
        return plain_card()
    try:
        card = card_of(_current(document))
    except NewerCampaignDocumentError:
        return plain_card(document)
    except Exception as error:
        logger.info("rpg_title_plain_card campaign=%s reason=%s", campaign_id, error)
        card = plain_card(document)
    try:
        with unit_of_work(database) as work:
            work.rpg_campaign_cards.put(context, campaign_id, revision=int(stored["revision"]),
                                        card_version=CARD_VERSION, card=card)
            work.commit()
    except Exception:  # a card that isn't kept is worked out again
        logger.warning("rpg_title_card_not_kept campaign=%s", campaign_id, exc_info=True)
    return card


__all__ = ["CARDS_SHOWN", "FIRST_VISIT", "ONLY_DELETED", "PAGE_SIZE", "RETURNING", "campaign_card", "campaigns", "reach", "recap", "title_screen"]
