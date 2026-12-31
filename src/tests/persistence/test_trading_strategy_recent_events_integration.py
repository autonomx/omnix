"""The strategy's newest events of chosen types, against PostgreSQL: the same ones as reading them all and choosing."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.apps.trading.strategy_repository import TradingStrategyRepository
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.persistence.unit_of_work import unit_of_work

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not os.environ.get("OMNIX_TEST_DATABASE_URL"), reason="OMNIX_TEST_DATABASE_URL is required"),
]

START = datetime(2026, 12, 29, 15, tzinfo=timezone.utc)
KINDS = ("episode", "decision", "decision", "state")


def test_recent_events_of_types_chooses_within_the_newest_events_only() -> None:
    database = PostgresDatabase(
        DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2, connect_timeout_seconds=10,
                         statement_timeout_ms=30_000, application_name="omnix-recent-events-tests")
    )
    strategy_id = f"recent-{uuid.uuid4().hex[:10]}"
    try:
        context = ensure_local_identity(database)
        repository = TradingStrategyRepository(context=context, uow_factory=lambda: unit_of_work(database))
        with unit_of_work(database) as uow:
            # The events' strategy isn't needed here; the rows go with the transaction's replica role.
            uow.connection.execute("SET LOCAL session_replication_role = replica")
            for index in range(24):
                uow.connection.execute(
                    """
                    INSERT INTO omnix_trading_strategy_events (
                        workspace_id, strategy_id, event_id, instrument_id, event_type, state, observed_at, idempotency_key
                    ) VALUES (%s, %s, %s, 'equity:NASDAQ:AAPL', %s, 'observed', %s, %s)
                    """,
                    (context.workspace_id, strategy_id, f"e{index}", KINDS[index % 4],
                     START + timedelta(minutes=index), f"{strategy_id}-{index}"),
                )
            uow.commit()

        for within in (10, 200):
            chosen = repository.recent_events_of_types(strategy_id, event_types=("episode", "state"), within=within)
            everything = repository.recent_events(strategy_id, within)
            assert chosen == [event for event in everything if event.event_type in ("episode", "state")]
            assert chosen
        assert repository.recent_events_of_types(strategy_id, event_types=("absent",), within=200) == []
    finally:
        with database.transaction() as connection:
            connection.execute("DELETE FROM omnix_trading_strategy_events WHERE strategy_id = %s", (strategy_id,))
        database.close()
