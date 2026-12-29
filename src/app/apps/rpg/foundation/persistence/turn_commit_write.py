"""What a turn's commit writes, in one statement (after-hollowmere-plan.md, section 0b).

The campaign's changed parts and head, the turn, its interaction, the new revision's place on its line and the settling of
the telling before it all succeed or fail together, so they go to the database together: one round trip where there were
five. The caller holds the campaign's row ``FOR UPDATE``. Everything that is only right once the campaign has its new
revision is written from the ``UPDATE``'s own row, so a campaign that moved on gets none of it.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.apps.rpg.foundation.persistence.rpg_chronicle_repository import on_a_line


def turn_write(connection: Any, *, parts_write: str, parts: Sequence[Any], turn_columns: str, turn: Sequence[Any],
               campaign_columns: str, campaign: Sequence[Any], revision: int, parent: int, event: str) -> Any:
    """Write a turn; the campaign's written row followed by the turn's, or None when the campaign had moved on (the
    caller's transaction then fails). ``parts_write`` is the ``WITH`` that writes the document's parts (Q-13).

    The telling the turn before shows is its own from here on: its request and its other takes go (``told``, ``others``;
    takes-inspector-pacing-settings.md, part 1). ``parent``: the revision this one follows."""
    return connection.execute(
        parts_write + f"""
        , turn AS (
            INSERT INTO omnix_rpg_turns (
                id, workspace_id, campaign_id, sequence, submission_id, expected_revision, resulting_revision,
                command_jsonb, canonical_effects_jsonb, state_hash_before, state_hash_after, engine_version, schema_version,
                interaction_id, compact_response, state_delta_jsonb, document_version, maps_hash_after,
                folded_proposals_jsonb)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s,
                    %s::jsonb)
            RETURNING {turn_columns}
        ), updated AS (
            UPDATE omnix_rpg_campaigns
               SET state_jsonb = %s::jsonb, state_hash = %s, revision = %s, engine_version = %s, schema_version = %s,
                   updated_at = CURRENT_TIMESTAMP
             WHERE id = %s AND workspace_id = %s AND revision = %s
            RETURNING {campaign_columns}
        ), line AS (
            INSERT INTO omnix_rpg_chronicle_lines (workspace_id, campaign_id, revision, parent)
            SELECT workspace_id, id, revision, %s FROM updated WHERE %s
            ON CONFLICT (workspace_id, campaign_id, revision) DO NOTHING
        ), interaction AS (
            INSERT INTO omnix_rpg_interactions (interaction_id, workspace_id, campaign_id, turn_id, sequence,
                                                state_revision, event_jsonb)
            SELECT turn.interaction_id, turn.workspace_id, turn.campaign_id, turn.id, turn.sequence,
                   turn.resulting_revision, %s::jsonb FROM turn, updated
        ), asked AS (
            DELETE FROM omnix_rpg_narration_take_requests AS request USING updated
             WHERE request.workspace_id = updated.workspace_id AND request.campaign_id = updated.id
            RETURNING request.workspace_id, request.campaign_id, request.turn_id, request.revision,
                      request.linked_entry_ids
        ), told AS (
            INSERT INTO omnix_rpg_narration_choice (workspace_id, campaign_id, turn_id, take, revision, linked_entry_ids,
                                                    fixed_at)
            SELECT workspace_id, campaign_id, turn_id, 1, revision, linked_entry_ids, CURRENT_TIMESTAMP FROM asked
            ON CONFLICT (workspace_id, campaign_id, turn_id) DO UPDATE
               SET linked_entry_ids = EXCLUDED.linked_entry_ids, fixed_at = EXCLUDED.fixed_at
            RETURNING workspace_id, campaign_id, turn_id, take
        ), others AS (
            DELETE FROM omnix_rpg_narration_takes AS other USING told
             WHERE other.workspace_id = told.workspace_id AND other.campaign_id = told.campaign_id
               AND other.turn_id = told.turn_id AND other.take <> told.take
        )
        SELECT updated.*, turn.* FROM updated, turn
        """,
        (*parts, *turn, *campaign, int(parent), on_a_line(revision, parent), event)).fetchone()


__all__ = ["turn_write"]
