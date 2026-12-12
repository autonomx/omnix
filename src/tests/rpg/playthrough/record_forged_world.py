"""Record the playthrough suite's forged world (``forged-world.omnix-world.zip``) from a world World Forge made and
published on a test database, with its openings prepared (docs/rpg/design/world-forge.md, Q-308).

    OMNIX_DATABASE_URL=<test database> OMNIX_TEST_DATABASE_URL=<the same> \\
        python -m tests.rpg.playthrough.record_forged_world <world id>

The bundle keeps what a launch reads: the latest revision, its release, its maps and its prepared openings. It leaves
out the draft topics, their history, the generation run and the canon's generation provenance, about nine tenths of
an export, so the fixture stays small. Import certifies the release again and recomputes every hash it stores.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Any

TARGET = Path(__file__).resolve().parent / "forged-world.omnix-world.zip"


def pruned(world: dict[str, Any]) -> dict[str, Any]:
    latest = max(int(row["revision"]) for row in world["world_revisions"])
    world["world_revisions"] = [row for row in world["world_revisions"] if row["revision"] == latest]
    world["world_releases"] = [row for row in world["world_releases"] if row["world_revision"] == latest]
    world["map_definitions"] = [row for row in world["map_definitions"] if row["world_revision"] == latest]
    world["scenario_revisions"] = [row for row in world["scenario_revisions"] if row["world_revision"] == latest]
    if not world["scenario_revisions"]:
        raise SystemExit(f"no opening is prepared on revision {latest}: prepare the openings first")
    kept = {row["scenario_id"] for row in world["scenario_revisions"]}
    world["scenarios"] = [row for row in world["scenarios"] if row["id"] in kept]
    for key in ("topics", "topic_history", "generation_runs"):
        world[key] = []
    for row in world["world_revisions"]:
        row["document"]["canon"].pop("generation_provenance", None)
    return world


def main(world_id: str) -> None:
    url = os.environ.get("OMNIX_DATABASE_URL", "")
    if not url or url != os.environ.get("OMNIX_TEST_DATABASE_URL"):
        raise SystemExit("set OMNIX_DATABASE_URL and OMNIX_TEST_DATABASE_URL to the same test database")
    from app.runtime.tenant_context import install_process_tenant, local_tenant_context

    install_process_tenant(local_tenant_context())
    import app.apps.rpg.feature  # noqa: F401 - registers the RPG's repositories' owners
    from app.apps.rpg.genesis.worlds.world_bundle_export import export_world_bundle
    from app.persistence.repository_registry import register_feature_repositories

    register_feature_repositories("rpg")
    with zipfile.ZipFile(io.BytesIO(export_world_bundle(world_id).content)) as exported:
        manifest = json.loads(exported.read("manifest.json"))
        world = pruned(json.loads(exported.read(manifest["data_path"])))
    data = json.dumps(world, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    manifest.update({"data_sha256": hashlib.sha256(data).hexdigest(), "exported_at": "2026-01-01T00:00:00+00:00"})
    with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        bundle.writestr("manifest.json", json.dumps(manifest, sort_keys=True, separators=(",", ":")))
        bundle.writestr(manifest["data_path"], data)
    print(f"{TARGET.name}: revision {world['world_revisions'][0]['revision']}, {TARGET.stat().st_size} bytes")


if __name__ == "__main__":
    main(sys.argv[1])
