-- omnix-migration: phase=expand transactional=true
-- Parts of published worlds (omnix_rpg_world_document_parts, 0254) that no revision and no release links to any more go
-- a day after they were written; app.apps.rpg.declarations deletes them. The policy row is the platform's table, so it is
-- written here, not in the RPG module's migration (AL016).
INSERT INTO omnix_retention_policies (record_type, retention_days, terminal_only)
VALUES ('rpg_world_document_parts', 1, FALSE)
ON CONFLICT (record_type) DO NOTHING;
