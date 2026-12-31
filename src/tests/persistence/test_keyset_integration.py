"""A read that nothing bounds comes whole, one keyset page at a time (app.persistence.keyset)."""
from __future__ import annotations

import os

import pytest

from app.persistence import keyset
from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]

# Ties on the first key column, and names out of order.
STATEMENT = "SELECT 'row-' || n AS name, mod(n, %s) AS shelf FROM generate_series(1, %s) AS n"


@pytest.mark.parametrize("count", [0, 1, 3, 4, 12, 13])
def test_every_row_comes_once_and_in_order(monkeypatch, count):
    monkeypatch.setattr(keyset, "KEYSET_PAGE", 4)
    database = PostgresDatabase(DatabaseSettings(
        url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=1, connect_timeout_seconds=10,
        statement_timeout_ms=30_000, application_name="omnix-keyset"))
    try:
        with database.transaction() as connection:
            rows = keyset.keyset_rows(connection, STATEMENT, (3, count), key=("shelf", "name"))
            whole = connection.execute(f"{STATEMENT} ORDER BY shelf, name", (3, count)).fetchall()
    finally:
        database.close()
    assert len(rows) == count
    assert [tuple(row) for row in rows] == [tuple(row) for row in whole]
