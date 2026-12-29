from __future__ import annotations

from typing import Any, Mapping

from app.persistence.errors import EntityNotFound, RevisionConflict
from .rpg_repository import canonical_json
from app.persistence.tenant import TenantContext


# RPG is being retired; reads stay bounded until it is removed (WP-5.5).
MAX_ROWS_PER_READ = 10_000

# The two rows' columns as ``_definition_row`` and ``_instance_row`` read them, for a read of both.
_DEFINITION = ", ".join(f"definition.{column}" for column in (
    "map_id", "definition_revision", "world_id", "world_revision", "document_jsonb", "definition_hash",
    "semantic_interface_hash", "created_at"))
_INSTANCE = ", ".join(f"instance.{column}" for column in (
    "map_instance_id", "campaign_id", "location_id", "map_id", "map_definition_revision", "definition_hash",
    "map_state_revision", "applied_event_sequence", "snapshot_jsonb", "created_at", "updated_at"))


class MapInstanceRevisionConflict(RevisionConflict):
    pass


class PostgresRpgMapInstanceRepository:
    """Immutable map definitions plus optimistic event/snapshot persistence."""

    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def put_definition(
        self,
        context: TenantContext,
        *,
        map_id: str,
        definition_revision: int,
        world_id: str,
        world_revision: int,
        document: Mapping[str, Any],
        definition_hash: str,
        semantic_interface_hash: str,
        campaign_id: str | None = None,
    ) -> dict[str, Any]:
        """A map definition, kept once; ``campaign_id``: one of a campaign's own (a site's room, EV-10)."""
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_map_definitions (
                workspace_id, map_id, definition_revision, world_id,
                world_revision, document_jsonb, definition_hash,
                semantic_interface_hash, campaign_id
            ) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
            ON CONFLICT (workspace_id, map_id, definition_revision) DO NOTHING
            RETURNING map_id, definition_revision, world_id, world_revision,
                      document_jsonb, definition_hash, semantic_interface_hash,
                      created_at
            """,
            (
                context.workspace_id,
                map_id,
                int(definition_revision),
                world_id,
                int(world_revision),
                canonical_json(dict(document)),
                definition_hash,
                semantic_interface_hash,
                campaign_id,
            ),
        ).fetchone()
        if row is None:
            current = self.get_definition(context, map_id, definition_revision)
            if current is None or current["definition_hash"] != definition_hash:
                raise MapInstanceRevisionConflict(
                    f"map definition revision already exists: {map_id}:{definition_revision}"
                )
            return current
        return _definition_row(row)

    def next_definition_revision(self, context: TenantContext, map_id: str) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(MAX(definition_revision), 0) + 1 FROM omnix_rpg_map_definitions "
            "WHERE workspace_id = %s AND map_id = %s",
            (context.workspace_id, map_id),
        ).fetchone()
        return int(row[0])

    def get_definition(
        self,
        context: TenantContext,
        map_id: str,
        definition_revision: int,
    ) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT map_id, definition_revision, world_id, world_revision, "
            "document_jsonb, definition_hash, semantic_interface_hash, created_at "
            "FROM omnix_rpg_map_definitions WHERE workspace_id = %s "
            "AND map_id = %s AND definition_revision = %s",
            (context.workspace_id, map_id, int(definition_revision)),
        ).fetchone()
        return _definition_row(row) if row is not None else None

    def latest_definition(self, context: TenantContext, map_id: str, *, standing: str = "") -> dict[str, Any] | None:
        """A map's newest definition: the one a campaign's first visit to its place stands on. ``standing``: a map
        instance read with it, as ``instance``, when it stands on this very definition (else None)."""
        row = self.connection.execute(
            f"SELECT {_DEFINITION}, {_INSTANCE} FROM (SELECT * FROM omnix_rpg_map_definitions "
            "WHERE workspace_id = %s AND map_id = %s ORDER BY definition_revision DESC LIMIT 1) AS definition "
            "LEFT JOIN omnix_rpg_campaign_map_instances AS instance ON instance.workspace_id = definition.workspace_id "
            "AND instance.map_instance_id = %s AND instance.map_id = definition.map_id "
            "AND instance.map_definition_revision = definition.definition_revision",
            (context.workspace_id, map_id, standing),
        ).fetchone()
        return _with_instance(row) if row is not None else None

    def instance_on_definition(self, context: TenantContext, map_instance_id: str) -> dict[str, Any] | None:
        """A map instance as it stands (``instance``) and the definition it stands on (``document`` and the rest; no
        ``document`` when there is no such definition), in one read; None when there is no such instance."""
        row = self.connection.execute(
            f"SELECT {_DEFINITION}, {_INSTANCE} FROM omnix_rpg_campaign_map_instances AS instance "
            "LEFT JOIN omnix_rpg_map_definitions AS definition ON definition.workspace_id = instance.workspace_id "
            "AND definition.map_id = instance.map_id "
            "AND definition.definition_revision = instance.map_definition_revision "
            "WHERE instance.workspace_id = %s AND instance.map_instance_id = %s",
            (context.workspace_id, map_instance_id),
        ).fetchone()
        return _with_instance(row) if row is not None else None

    def create_instance(
        self,
        context: TenantContext,
        *,
        map_instance_id: str,
        campaign_id: str,
        location_id: str,
        map_id: str,
        definition_revision: int,
        definition_hash: str,
        snapshot: Mapping[str, Any],
    ) -> dict[str, Any]:
        definition = self.get_definition(context, map_id, definition_revision)
        if definition is None:
            raise EntityNotFound(f"{map_id}:{definition_revision}")
        if definition["definition_hash"] != definition_hash:
            raise MapInstanceRevisionConflict("map_instance_definition_hash_mismatch")
        row = self.connection.execute(
            """
            INSERT INTO omnix_rpg_campaign_map_instances (
                workspace_id, map_instance_id, campaign_id, location_id, map_id,
                map_definition_revision, definition_hash, map_state_revision,
                applied_event_sequence, snapshot_jsonb
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (workspace_id, map_instance_id) DO NOTHING
            RETURNING map_instance_id, campaign_id, location_id, map_id,
                      map_definition_revision, definition_hash,
                      map_state_revision, applied_event_sequence,
                      snapshot_jsonb, created_at, updated_at
            """,
            (
                context.workspace_id,
                map_instance_id,
                campaign_id,
                location_id,
                map_id,
                int(definition_revision),
                definition_hash,
                int(snapshot.get("map_state_revision") or 0),
                int(snapshot.get("applied_event_sequence") or 0),
                canonical_json(dict(snapshot)),
            ),
        ).fetchone()
        if row is None:
            current = self.get_instance(context, map_instance_id)
            if current is None or current["snapshot"] != dict(snapshot):
                raise MapInstanceRevisionConflict(
                    f"map instance already exists: {map_instance_id}"
                )
            return current
        return _instance_row(row)

    def get_instance(
        self,
        context: TenantContext,
        map_instance_id: str,
        *,
        for_update: bool = False,
    ) -> dict[str, Any] | None:
        suffix = " FOR UPDATE" if for_update else ""
        row = self.connection.execute(
            "SELECT map_instance_id, campaign_id, location_id, map_id, "
            "map_definition_revision, definition_hash, map_state_revision, "
            "applied_event_sequence, snapshot_jsonb, created_at, updated_at "
            "FROM omnix_rpg_campaign_map_instances WHERE workspace_id = %s "
            "AND map_instance_id = %s" + suffix,
            (context.workspace_id, map_instance_id),
        ).fetchone()
        return _instance_row(row) if row is not None else None

    def list_instances(self, context: TenantContext, campaign_id: str) -> list[dict[str, Any]]:
        """A campaign's local maps as they stand, in id order (a campaign exported with them, RQ-8.6)."""
        rows = self.connection.execute(
            "SELECT map_instance_id, campaign_id, location_id, map_id, "
            "map_definition_revision, definition_hash, map_state_revision, "
            "applied_event_sequence, snapshot_jsonb, created_at, updated_at "
            "FROM omnix_rpg_campaign_map_instances WHERE workspace_id = %s "
            "AND campaign_id = %s ORDER BY map_instance_id LIMIT 5000",
            (context.workspace_id, campaign_id),
        ).fetchall()
        return [_instance_row(row) for row in rows]

    def append_event(
        self,
        context: TenantContext,
        *,
        map_instance_id: str,
        command_id: str,
        event_id: str,
        event_type: str,
        event_sequence: int,
        revision_before: int,
        revision_after: int,
        event: Mapping[str, Any],
        snapshot: Mapping[str, Any],
    ) -> dict[str, Any]:
        existing = self.connection.execute(
            "SELECT payload_jsonb FROM omnix_rpg_campaign_map_events "
            "WHERE workspace_id = %s AND map_instance_id = %s AND command_id = %s",
            (context.workspace_id, map_instance_id, command_id),
        ).fetchone()
        if existing is not None:
            return {"idempotent": True, "event": dict(existing[0])}
        instance = self.get_instance(context, map_instance_id, for_update=True)
        if instance is None:
            raise EntityNotFound(map_instance_id)
        if instance["map_state_revision"] != int(revision_before):
            raise MapInstanceRevisionConflict(
                f"map instance {map_instance_id} expected revision "
                f"{revision_before}; current {instance['map_state_revision']}"
            )
        if instance["applied_event_sequence"] + 1 != int(event_sequence):
            raise MapInstanceRevisionConflict("map_event_sequence_mismatch")
        self.connection.execute(
            """
            INSERT INTO omnix_rpg_campaign_map_events (
                workspace_id, map_instance_id, event_sequence, event_id,
                command_id, event_type, map_state_revision_before,
                map_state_revision_after, payload_jsonb
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            """,
            (
                context.workspace_id,
                map_instance_id,
                int(event_sequence),
                event_id,
                command_id,
                event_type,
                int(revision_before),
                int(revision_after),
                canonical_json(dict(event)),
            ),
        )
        updated = self.connection.execute(
            """
            UPDATE omnix_rpg_campaign_map_instances
               SET map_state_revision = %s,
                   applied_event_sequence = %s,
                   snapshot_jsonb = %s::jsonb,
                   updated_at = CURRENT_TIMESTAMP
             WHERE workspace_id = %s AND map_instance_id = %s
               AND map_state_revision = %s
            RETURNING map_instance_id, campaign_id, location_id, map_id,
                      map_definition_revision, definition_hash,
                      map_state_revision, applied_event_sequence,
                      snapshot_jsonb, created_at, updated_at
            """,
            (
                int(revision_after),
                int(event_sequence),
                canonical_json(dict(snapshot)),
                context.workspace_id,
                map_instance_id,
                int(revision_before),
            ),
        ).fetchone()
        if updated is None:
            raise MapInstanceRevisionConflict("map_instance_compare_and_swap_failed")
        return {
            "idempotent": False,
            "event": dict(event),
            "instance": _instance_row(updated),
        }

    def list_events(
        self,
        context: TenantContext,
        map_instance_id: str,
        *,
        after_sequence: int = 0,
    ) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT payload_jsonb FROM omnix_rpg_campaign_map_events "
            "WHERE workspace_id = %s AND map_instance_id = %s "
            "AND event_sequence > %s ORDER BY event_sequence LIMIT %s",
            (context.workspace_id, map_instance_id, int(after_sequence), MAX_ROWS_PER_READ),
        ).fetchall()
        return [dict(row[0]) for row in rows]

    def stood_at(self, context: TenantContext, *, campaign_id: str, map_instance_id: str, actor_id: str,
                 revision: int) -> tuple[int, int] | None:
        """The square an actor stood on at a campaign's ``revision``: where the first of their moves by a later turn
        set out from (a turn and its map events are one transaction, so they bear one time). ``None``: no later turn
        moved them."""
        row = self.connection.execute(
            """
            SELECT event.payload_jsonb -> 'from_cell' FROM omnix_rpg_campaign_map_events AS event
              JOIN omnix_rpg_turns AS turn
                ON turn.workspace_id = event.workspace_id AND turn.created_at = event.created_at
             WHERE event.workspace_id = %s AND event.map_instance_id = %s AND event.event_type = 'actor_moved'
               AND event.payload_jsonb ->> 'actor_id' = %s
               AND turn.campaign_id = %s AND turn.resulting_revision > %s
             ORDER BY event.event_sequence LIMIT 1
            """,
            (context.workspace_id, map_instance_id, actor_id, campaign_id, int(revision)),
        ).fetchone()
        return (int(row[0][0]), int(row[0][1])) if row is not None else None


def _with_instance(row: Any) -> dict[str, Any]:
    """A read of both: the definition's row, with the instance's as ``instance`` (None: none there)."""
    definition = _definition_row(row[:8]) if row[0] is not None else {}
    return {**definition, "instance": _instance_row(row[8:]) if row[8] is not None else None}


def _definition_row(row: Any) -> dict[str, Any]:
    return {
        "map_id": str(row[0]),
        "definition_revision": int(row[1]),
        "world_id": str(row[2]),
        "world_revision": int(row[3]),
        "document": dict(row[4]),
        "definition_hash": str(row[5]),
        "semantic_interface_hash": str(row[6]),
        "created_at": row[7].isoformat(),
    }


def _instance_row(row: Any) -> dict[str, Any]:
    return {
        "map_instance_id": str(row[0]),
        "campaign_id": str(row[1]),
        "location_id": str(row[2]),
        "map_id": str(row[3]),
        "definition_revision": int(row[4]),
        "definition_hash": str(row[5]),
        "map_state_revision": int(row[6]),
        "applied_event_sequence": int(row[7]),
        "snapshot": dict(row[8]),
        "created_at": row[9].isoformat(),
        "updated_at": row[10].isoformat(),
    }
