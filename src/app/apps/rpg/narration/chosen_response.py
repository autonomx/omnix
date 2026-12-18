"""The words a turn shows: the take the player chose, else its first telling (takes-inspector-pacing-settings.md, part 1).

For a turn narrated after its commit, whose words the campaign document does not hold. The story the play screen shows
(``session/turn/narration_timing.py``) and the story so far the narrator is told (``session/scene_telling.py``) ask
here; a reader of the document's own rows alone finds the game's plain line for such a turn. What identifies, certifies, delivers, replays or
exports the first telling reads the canonical table itself, which no take changes.
"""
from __future__ import annotations

from collections.abc import Sequence

from app.apps.rpg.narration.narrative_engine import CanonicalNarrativeResponse


def chosen_responses(campaign_id: str, turn_ids: Sequence[str]) -> dict[str, CanonicalNarrativeResponse]:
    """The response each turn shows, by interaction id; a turn not narrated yet is left out."""
    from app.apps.rpg.narration.narrative_repository import build_production_narrative_repository

    found = chosen_takes(campaign_id, turn_ids)
    repository = build_production_narrative_repository()
    for turn_id in turn_ids:
        if turn_id not in found:
            told = repository.get_for_turn(campaign_id, turn_id)
            if told is not None:
                found[turn_id] = told
    return found


def chosen_response(campaign_id: str, turn_id: str) -> CanonicalNarrativeResponse | None:
    return chosen_responses(campaign_id, [turn_id]).get(turn_id)


def first_telling(campaign_id: str, turn_id: str) -> CanonicalNarrativeResponse | None:
    """The turn's canonical response whatever it shows: take 1 of its chooser."""
    from app.apps.rpg.narration.narrative_repository import build_production_narrative_repository

    return build_production_narrative_repository().get_for_turn(campaign_id, turn_id)


def chosen_takes(campaign_id: str, turn_ids: Sequence[str]) -> dict[str, CanonicalNarrativeResponse]:
    """Only the turns that show another take than their first telling. Takes are kept in PostgreSQL alone."""
    from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict
    from app.apps.rpg.narration.narrative_repository import narrations_in_postgresql

    if not turn_ids or not narrations_in_postgresql():
        return {}
    from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import PostgresRpgNarrationTakeRepository
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    with unit_of_work() as work:
        rows = PostgresRpgNarrationTakeRepository(work.connection).chosen(current_tenant(), campaign_id, turn_ids)
        work.rollback()
    return {turn_id: canonical_response_from_dict(row) for turn_id, row in rows.items()}


__all__ = ["chosen_response", "chosen_responses", "chosen_takes", "first_telling"]
