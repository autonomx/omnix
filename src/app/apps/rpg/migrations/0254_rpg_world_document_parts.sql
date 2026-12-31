-- omnix-migration: phase=expand transactional=true
-- after-hollowmere-plan.md, 6: a published world's revision and its release are stored as a small head
-- (document_jsonb, as before) and parts, each part once per workspace by the hash of its text: drawing one place of a big
-- world published the same 20 MB again for a few kilobytes that changed. Only
-- app.apps.rpg.foundation.persistence.world_documents reads or writes them.
--
-- part_count says how a row is stored: null, whole, as every row before this; a number, a head and so many parts, each a
-- row of omnix_rpg_world_document_links. A row is read as it is stored, so nothing has to be moved. Moving the older
-- ones over is a command of its own (docs/rpg/operator-notes.md).
--
-- The links' foreign keys are what keeps a part that is in use: it cannot be deleted while a link names it, and a link
-- goes with its revision or release. A part nobody links to is removed by the retention job.
ALTER TABLE omnix_rpg_world_revisions ADD COLUMN IF NOT EXISTS part_count INTEGER CHECK (part_count >= 0);
ALTER TABLE omnix_rpg_world_releases ADD COLUMN IF NOT EXISTS part_count INTEGER CHECK (part_count >= 0);

CREATE TABLE IF NOT EXISTS omnix_rpg_world_document_parts (
    workspace_id TEXT NOT NULL REFERENCES omnix_workspaces(id) ON DELETE CASCADE,
    part_hash TEXT NOT NULL CHECK (length(part_hash) = 64),
    content_jsonb JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (workspace_id, part_hash)
);

CREATE TABLE IF NOT EXISTS omnix_rpg_world_document_links (
    workspace_id TEXT NOT NULL,
    world_id TEXT NOT NULL,
    world_revision BIGINT NOT NULL,
    release BIGINT,  -- null: a part of the revision itself
    path TEXT NOT NULL CHECK (length(path) BETWEEN 2 AND 1000),
    part_hash TEXT NOT NULL,
    FOREIGN KEY (workspace_id, part_hash)
        REFERENCES omnix_rpg_world_document_parts (workspace_id, part_hash),
    FOREIGN KEY (workspace_id, world_id, world_revision)
        REFERENCES omnix_rpg_world_revisions (workspace_id, world_id, revision)
        ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, world_id, world_revision, release)
        REFERENCES omnix_rpg_world_releases (workspace_id, world_id, world_revision, release)
        ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS omnix_rpg_world_document_links_revision_idx
    ON omnix_rpg_world_document_links (workspace_id, world_id, world_revision, path) WHERE release IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS omnix_rpg_world_document_links_release_idx
    ON omnix_rpg_world_document_links (workspace_id, world_id, world_revision, release, path) WHERE release IS NOT NULL;
CREATE INDEX IF NOT EXISTS omnix_rpg_world_document_links_part_idx
    ON omnix_rpg_world_document_links (workspace_id, part_hash);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_settings
         WHERE name = 'default_toast_compression' AND 'lz4' = ANY(enumvals)
    ) THEN
        ALTER TABLE omnix_rpg_world_document_parts ALTER COLUMN content_jsonb SET COMPRESSION lz4;
    END IF;
END $$;

-- Row-level security, like every other table with workspace_id (WP-4.4): a workspace's parts are its own, even where two
-- hold the same world.
ALTER TABLE omnix_rpg_world_document_parts ENABLE ROW LEVEL SECURITY;
ALTER TABLE omnix_rpg_world_document_parts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON omnix_rpg_world_document_parts;
CREATE POLICY tenant_isolation ON omnix_rpg_world_document_parts
    USING (workspace_id = current_setting('omnix.workspace_id', true) OR current_setting('omnix.system', true) = 'on')
    WITH CHECK (workspace_id = current_setting('omnix.workspace_id', true) OR current_setting('omnix.system', true) = 'on');

ALTER TABLE omnix_rpg_world_document_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE omnix_rpg_world_document_links FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON omnix_rpg_world_document_links;
CREATE POLICY tenant_isolation ON omnix_rpg_world_document_links
    USING (workspace_id = current_setting('omnix.workspace_id', true) OR current_setting('omnix.system', true) = 'on')
    WITH CHECK (workspace_id = current_setting('omnix.workspace_id', true) OR current_setting('omnix.system', true) = 'on');
