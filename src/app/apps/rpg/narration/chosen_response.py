"""The words a turn shows: the take the player chose, else its first telling (takes-inspector-pacing-settings.md, part 1).

For a turn narrated after its commit, whose words the campaign document does not hold. The story the play screen shows
(``session/turn/narration_timing.py``) and the story so far the narrator is told (``session/scene_telling.py``) ask
here; a reader of the document's own rows alone finds the game's plain line for such a turn. What identifies, certifies, delivers, replays or
exports the first telling reads the canonical table itself, which no take changes.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.apps.rpg.narration.narrative_engine import CanonicalNarrativeResponse


def chosen_responses(campaign_id: str, turn_ids: Sequence[str]) -> dict[str, CanonicalNarrativeResponse]:
    """The response each turn shows, by interaction id; a turn not narrated yet is left out."""
    from app.apps.rpg.narration.narrative_repository import (
        build_production_narrative_repository,
        narrations_in_postgresql,
    )

    if not turn_ids:
        return {}
    if not narrations_in_postgresql():
        repository = build_production_narrative_repository()
        told = {turn_id: repository.get_for_turn(campaign_id, turn_id) for turn_id in turn_ids}
        return {turn_id: response for turn_id, response in told.items() if response is not None}
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work() as work:  # one transaction, two reads, however many turns: a turn asks this on its own path
        found = _takes(work, context, campaign_id, turn_ids)
        first = [turn_id for turn_id in turn_ids if turn_id not in found]
        if first:
            found.update(work.narrative_responses.get_for_turns(context, campaign_id, first))
        work.rollback()
    return found


def first_telling(campaign_id: str, turn_id: str) -> CanonicalNarrativeResponse | None:
    """The turn's canonical response whatever it shows: take 1 of its chooser."""
    from app.apps.rpg.narration.narrative_repository import build_production_narrative_repository

    return build_production_narrative_repository().get_for_turn(campaign_id, turn_id)


def chosen_takes(campaign_id: str, turn_ids: Sequence[str]) -> dict[str, CanonicalNarrativeResponse]:
    """Only the turns that show another take than their first telling. Takes are kept in PostgreSQL alone."""
    from app.apps.rpg.narration.narrative_repository import narrations_in_postgresql

    if not turn_ids or not narrations_in_postgresql():
        return {}
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        found = _takes(work, current_tenant(), campaign_id, turn_ids)
        work.rollback()
    return found


def _takes(work: Any, context: Any, campaign_id: str, turn_ids: Sequence[str]) -> dict[str, CanonicalNarrativeResponse]:
    from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import PostgresRpgNarrationTakeRepository
    from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict

    rows = PostgresRpgNarrationTakeRepository(work.connection).chosen(context, campaign_id, turn_ids)
    return {turn_id: canonical_response_from_dict(row) for turn_id, row in rows.items()}


__all__ = ["chosen_responses", "chosen_takes", "first_telling"]
