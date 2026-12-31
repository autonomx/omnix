"""Move the published worlds stored whole into shared parts (after-hollowmere-plan.md, 6): run once, after a backup.

    python -m app.apps.rpg.genesis.worlds.store_worlds_in_parts --count   # what is still stored whole
    python -m app.apps.rpg.genesis.worlds.store_worlds_in_parts

Every revision and release written since migration 0254 is in parts already, and one from before reads the same either way:
the move only frees space. It takes one row at a time in a transaction of its own, reads each back and undoes a row that
isn't the same document with its keys in the same order. So it can be stopped and run again, and it can run beside play.
The space is PostgreSQL's to use again after its next vacuum of the tables; ``VACUUM FULL`` gives it back to the disk.
"""
from __future__ import annotations

import argparse
import json
import logging
from typing import Any

from app.apps.rpg.foundation.persistence.world_documents import stored_whole, store_in_parts
from app.persistence.identity_service import list_active_workspace_contexts
from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import pop_tenant, push_tenant

logger = logging.getLogger(__name__)


def move_worlds(database: Any, *, count_only: bool = False) -> dict[str, Any]:
    """Move every row still stored whole, a workspace at a time and as that workspace; how many moved, and which failed."""
    report: dict[str, Any] = {"stored_whole": 0, "moved": 0, "failed": []}
    for context in list_active_workspace_contexts(database, include_inactive=True):
        token = push_tenant(context)
        try:
            with unit_of_work(database) as work:
                rows = stored_whole(work.connection, context.workspace_id)
                work.rollback()
            report["stored_whole"] += len(rows)
            for world_id, revision, release in () if count_only else rows:
                name = f"{world_id}:{revision}" + ("" if release is None else f":{release}")
                try:
                    with unit_of_work(database) as work:
                        moved = store_in_parts(work.connection, context.workspace_id, world_id, revision, release)
                        work.commit()
                    report["moved"] += int(moved)
                except Exception as error:  # one row must not keep the others whole; it stays as it was and is named
                    logger.exception("rpg_world_document_not_moved workspace=%s document=%s", context.workspace_id, name)
                    report["failed"].append({"workspace_id": context.workspace_id, "document": name,
                                             "error": type(error).__name__})
        finally:
            pop_tenant(token)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.apps.rpg.genesis.worlds.store_worlds_in_parts",
                                     description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--count", action="store_true", help="only count the documents still stored whole")
    arguments = parser.parse_args(argv)

    from app.persistence.startup import bootstrap_postgresql_runtime

    bootstrap_postgresql_runtime()
    from app.persistence.database import default_database

    report = move_worlds(default_database(), count_only=arguments.count)
    print(json.dumps(report, indent=2))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
