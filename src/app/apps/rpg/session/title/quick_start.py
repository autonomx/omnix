"""One click into a story: a ready-made hero in the starter world, or in the opening of any world a player chose under
*New campaign* (docs/rpg/design/opening-screen.md, 1.4 and 2.3).

One request makes one campaign, however often it is sent. The campaign's id is made from the workspace, the request and
the number of the attempt, and one request is worked on at a time. A repeat goes through the attempts in order: a
campaign bound to its world is the answer; one that isn't was cut off or failed, and is passed over.
"""
from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Mapping
from functools import partial
from typing import Any

from app.apps.rpg.foundation.persistence.quick_start_rows import QUICK_START_PREFIX
from app.persistence.database import PostgresDatabase
from app.persistence.tenant import TenantContext
from app.persistence.unit_of_work import unit_of_work

logger = logging.getLogger(__name__)

ATTEMPTS = 3


class QuickStartRefused(Exception):
    """No campaign: ``reason`` is ``unknown_hero``, ``unknown_opening``, ``not_adopted`` (a world made in another
    Omnix), ``deleted`` (the player deleted the one this request made) or ``failed`` (the launch, or every attempt before
    it)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def attempt_id(workspace_id: str, request_id: str, attempt: int) -> str:
    made_from = "\n".join((workspace_id, request_id, str(attempt)))
    return QUICK_START_PREFIX + hashlib.sha256(made_from.encode()).hexdigest()[:20]


def quick_start(hero_id: str, request_id: str, *, world_id: str = "", scenario_id: str = "",
                gameplay: Mapping[str, Any] | None = None, features: Mapping[str, Any] | None = None,
                choices: Mapping[str, Any] | None = None, database: PostgresDatabase | None = None) -> str:
    """The id of the campaign the request makes, or made before. Without ``world_id`` and ``scenario_id`` it begins in
    the starter world's first opening. ``choices``: the player's own ``seed`` and ``main_story_premise``, where given.
    ``QuickStartRefused`` when there is none."""
    from app.apps.rpg.session.jobs.game_master_job import fill_areas_at_launch
    from app.apps.rpg.session.persistence.turn_order import campaign_turn
    from app.apps.rpg.session.service import SESSION_CAMPAIGN_SESSIONS
    from app.apps.rpg.session.title.service import reach

    database, context = reach(database)
    launch = _launch(hero_id, world_id, scenario_id, database)
    with campaign_turn(f"quick-start:{request_id}"):
        for attempt in range(1, ATTEMPTS + 1):
            campaign_id = attempt_id(context.workspace_id, request_id, attempt)
            found = _found(database, context, campaign_id)
            if found is None:
                try:
                    launch(sessions=SESSION_CAMPAIGN_SESSIONS, session_id=campaign_id,
                           gameplay=gameplay, features=features, choices=choices, database=database)
                except Exception as error:
                    logger.exception("rpg_quick_start_failed campaign=%s", campaign_id)
                    raise QuickStartRefused("failed") from error
                fill_areas_at_launch(campaign_id)  # the start's areas, filled in ahead (EV-10)
                return campaign_id
            status, opened = found
            if opened and status == "archived":
                raise QuickStartRefused("deleted")
            if opened:
                return campaign_id
            if status != "archived":
                SESSION_CAMPAIGN_SESSIONS.archive(campaign_id)
    raise QuickStartRefused("failed")


def _launch(hero_id: str, world_id: str, scenario_id: str, database: PostgresDatabase) -> Callable[..., Any]:
    """What launches the hero in the opening asked for; refused when either isn't there."""
    from app.apps.rpg.genesis.worlds.builtin_worlds import launch_ready_hero, quick_start_page
    from app.apps.rpg.genesis.worlds.new_campaign_choices import OpeningNotFound, launch_opening, opening_choices

    if not world_id:
        if hero_id not in {hero["id"] for hero in quick_start_page()["heroes"]}:
            raise QuickStartRefused("unknown_hero")
        return partial(launch_ready_hero, hero_id)
    try:
        chosen = opening_choices(world_id, database=database)
    except OpeningNotFound as error:
        raise QuickStartRefused("unknown_opening") from error
    if chosen["world"]["state"] == "adopt":
        raise QuickStartRefused("not_adopted")
    opening = next((row for row in chosen["openings"] if row["id"] == scenario_id), None)
    if opening is None:
        raise QuickStartRefused("unknown_opening")
    if hero_id not in {hero["id"] for hero in opening["heroes"]}:
        raise QuickStartRefused("unknown_hero")
    return partial(launch_opening, world_id, scenario_id, hero_id)


def _found(database: PostgresDatabase, context: TenantContext, campaign_id: str) -> tuple[str, bool] | None:
    with unit_of_work(database) as work:
        found = work.rpg_campaign_cards.opened(context, campaign_id)
        work.rollback()
    return found


__all__ = ["ATTEMPTS", "QuickStartRefused", "attempt_id", "quick_start"]
