"""Nothing writes narration events any more (Q-1100); the table stays, and what it still holds ages out."""
from __future__ import annotations

from pathlib import Path

from app.apps.rpg.declarations import RETENTION


class _Cursor:
    rowcount = 3


class _Connection:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params=()):
        self.calls.append((" ".join(statement.split()), params))
        return _Cursor()


def test_retention_deletes_oldest_events_in_bounded_batches():
    connection = _Connection()
    declaration = next(item for item in RETENTION if item.record_type == "rpg_narration_events")

    assert declaration.record_type == "rpg_narration_events" and declaration.capacity_cleanup
    assert declaration.delete(connection, 1, 250) == 3
    assert "ORDER BY created_at, event_id" in connection.calls[0][0]
    assert connection.calls[0][1] == (1, 250)


def test_migration_installs_durable_feed_and_lifecycle_retention():
    migration = (Path(__file__).resolve().parents[2] / "app/persistence/migrations/0104_rpg_narration_events.sql").read_text(
        encoding="utf-8"
    )

    assert "CREATE TABLE IF NOT EXISTS omnix_rpg_narration_events" in migration
    assert "idx_omnix_rpg_narration_events_session_id" in migration
    assert "('rpg_narration_events', 1, FALSE)" in migration
