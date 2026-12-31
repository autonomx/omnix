"""Reading every row of a query that nothing bounds, one keyset page at a time."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

KEYSET_PAGE = 1000


def keyset_rows(connection: Any, statement: str, parameters: Sequence[Any], *, key: Sequence[str]) -> list[Any]:
    """All rows of ``statement``, in the order of ``key``.

    ``statement`` is a SELECT with no order or limit of its own; ``key`` names columns it selects that are never null
    and together tell its rows apart.
    """
    columns = ", ".join(key)
    after = f"WHERE ({columns}) > ({', '.join(['%s'] * len(key))})"
    rows: list[Any] = []
    last: tuple[Any, ...] = ()
    while True:
        cursor = connection.execute(
            f"SELECT * FROM ({statement}) AS page {after if last else ''} ORDER BY {columns} LIMIT %s",
            (*parameters, *last, KEYSET_PAGE),
        )
        page = cursor.fetchmany(KEYSET_PAGE)
        rows.extend(page)
        if len(page) < KEYSET_PAGE:
            return rows
        names = [column.name for column in cursor.description]
        last = tuple(page[-1][names.index(name)] for name in key)


__all__ = ["KEYSET_PAGE", "keyset_rows"]
