# Rolling upgrade and rollback

## Upgrade

1. Back up the database: `python -m app.persistence backup <file>`.
2. Apply expand migrations: `python -m app.persistence migrate`; check
   `python -m app.persistence status`.
3. One replica at a time: stop it (it drains: `/ready` 503 `draining`, new
   requests 503 with `Retry-After`, in-flight work gets `OMNIX_DRAIN_SECONDS`),
   start it on the new revision, and wait until `/ready` reports the new
   `build_revision`.
4. Then each job worker (they stop claiming and finish or release their jobs).
5. Contract migrations run only after every process runs the new revision
   ([OPERATIONS: Rolling restarts and draining](../../OPERATIONS.md#rolling-restarts-and-draining)).

Watch during the rollout: `OmnixErrorBudgetFastBurn`, *5xx ratio*, *Chat
admission p95* and *Oldest waiting job* on the overview dashboard.

## Rollback

1. Before contract migrations: roll replicas back the same way, one at a time,
   to the previous revision. Expand migrations stay; older code ignores the
   new columns and indexes.
2. After a contract migration: older code may not run against the new schema.
   Restore the backup taken in step 1 into a new database ([Restore](restore.md))
   rather than editing the schema by hand.

## RPG worlds and migration 0254

From migration 0254 on, the RPG stores a published world in parts. A process of
an older revision can't read a world, or a new place of one, that a newer
process published. Most reads refuse it with an error (`stored_in_parts`: extra
inputs are not permitted); some, a campaign's lore among them, may show it as
empty instead. Nothing is changed. Worlds published before are read by both.

- While old and new processes run side by side, finish the rollout before
  anybody publishes a world, imports one or travels to a place that is still to
  be drawn. Whoever does it early gets errors for that world from the old
  processes until these are replaced.
- Run `store_worlds_in_parts` only after every process runs the new revision.
- To go back to a revision from before 0254 once a world was published or
  moved, restore the backup taken before the upgrade ([Restore](restore.md)).

## Verification

- Every `/ready` reports the intended `build_revision`; the 5xx ratio and
  latencies are back to their pre-upgrade values.
