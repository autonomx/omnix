"""A campaign carried to another Omnix (RQ-8.6; PostgreSQL, scripted model).

An Aurelia campaign is played a little, exported, and taken out of the library; importing the file brings it back
under its own id, with its world, its bible, its local map and its narrations, and it plays on. A second import is
refused while it is in the library, and so is one whose world is not installed.
"""
from __future__ import annotations

import os
from contextlib import ExitStack

import pytest

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]


def _remove(session_id: str) -> None:
    """Take the campaign out of this library, as on another machine it never was."""
    with unit_of_work() as work:
        context = current_tenant()
        for table in ("omnix_rpg_narrative_retirement_records", "omnix_rpg_narrative_deliveries",
                      "omnix_rpg_narrative_responses"):
            work.connection.execute(f"DELETE FROM {table} WHERE workspace_id = %s AND response_id IN ("
                                    "SELECT response_id FROM omnix_rpg_narrative_responses "
                                    "WHERE workspace_id = %s AND campaign_id = %s)",
                                    (context.workspace_id, context.workspace_id, session_id))
        work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE workspace_id = %s AND id = %s",
                                (context.workspace_id, session_id))
        work.connection.execute("DELETE FROM omnix_rpg_map_definitions WHERE workspace_id = %s AND campaign_id = %s",
                                (context.workspace_id, session_id))  # its drawn rooms' grids, its own
        work.commit()


def test_a_campaign_exported_from_one_omnix_plays_on_in_another(tmp_path, monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_session_routes import register_rpg_session_routes
    from tests.rpg.playthrough.campaigns import launch_aurelia
    from tests.rpg.playthrough.scripted_model import scripted_model_installed
    from tests.support.routers import include_router_registrar

    installed = ExitStack()
    model = installed.enter_context(scripted_model_installed(monkeypatch))  # reads "go to ..." as travel
    try:
        session_id, _ = launch_aurelia(tmp_path, monkeypatch)
        model.session_id = session_id
        app = FastAPI()
        include_router_registrar(app, register_rpg_session_routes)
        client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"})

        def turn(command: str) -> dict:
            response = client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": command})
            assert response.status_code == 200, response.text[:500]
            return response.json()

        turn("look around")
        turn("go to Starfall Village")
        turn("go to Wayfarers' Guild")  # a drawn room: its local grid is the campaign's own, made from the drawing
        before = client.get(f"/api/rpg/sessions/{session_id}").json()["session"]
        # Overheard lines (ambient-talk.md, 8): those of a conversation the document lists travel, written, and
        # arrive closed; those of one it no longer lists stay behind.
        from app.apps.rpg.session.persistence import campaign_transfer

        monkeypatch.setattr(campaign_transfer, "_talk_listed", lambda _document: ["talk:1:loc:here"])
        said = [{"speaker": "npc:a", "text": "The toll doubled."}, {"speaker": "npc:b", "text": "Doubled?"}]
        with unit_of_work() as work:
            for conversation in ("talk:1:loc:here", "talk:1:loc:gone"):
                work.rpg_talk_lines.make(current_tenant(), session_id, conversation, revision=1, minute=60)
                work.rpg_talk_lines.store(current_tenant(), session_id, conversation, said)
            work.commit()

        # The chronicle (living-world.md, section 5): the current line's rows travel, and read as they did.
        from app.apps.rpg.foundation.persistence.rpg_chronicle_repository import insert_rows

        def line() -> list[str]:
            with unit_of_work() as work:
                found = work.rpg_chronicle.on_line(current_tenant(), session_id, int(
                    work.rpg.get_campaign(current_tenant(), session_id, read_only=True)["revision"]))
                work.rollback()
            return [row["text"] for row in found]

        with unit_of_work() as work:
            revision = int(work.rpg.get_campaign(current_tenant(), session_id, read_only=True)["revision"])
            insert_rows(work.connection, current_tenant().workspace_id, session_id, revision,
                        [{"kind": "word", "act": "told", "text": text, "weight": 2, "day": 1}
                         for text in ("older news", "newer news")])
            work.commit()
        chronicled = line()
        assert chronicled[:2] == ["newer news", "older news"]

        exported = client.get(f"/api/rpg/sessions/{session_id}/export")
        assert exported.status_code == 200
        assert exported.headers["content-disposition"].endswith('.omnix-campaign.json"')
        package = exported.json()
        transfer = package["transfer"]
        assert transfer["world_binding"]["world_id"].startswith("world:aurelia-play-")
        assert transfer["campaign_bible"] and transfer["map_instances"] and transfer["narrative_responses"]
        drawn = [row for row in transfer["map_instances"] if row["map_id"].startswith(f"drawn:{session_id}:")]
        assert drawn and all(row["definition"]["map_id"] == row["map_id"] for row in drawn)  # the grid travels with it
        assert before["state"]["current_map_instance_id"] in {row["map_instance_id"] for row in drawn}
        assert transfer["talk_lines"] == [{"conversation_id": "talk:1:loc:here", "revision": 1, "minute": 60,
                                           "lines": said}]

        refused = client.post("/api/rpg/sessions/import", json=package)
        assert refused.status_code == 409 and refused.json()["detail"]["error"] == "rpg_campaign_already_in_library"

        _remove(session_id)
        assert client.get(f"/api/rpg/sessions/{session_id}").status_code == 404
        imported = client.post("/api/rpg/sessions/import", json=package)
        assert imported.status_code == 200, imported.text[:500]
        after = client.get(f"/api/rpg/sessions/{session_id}").json()["session"]
        for key in ("current_location_name", "title", "turn_count", "current_map_instance_id"):
            assert after["state"].get(key) == before["state"].get(key), key
        def told(session: dict) -> list:
            rows = (session.get("runtime_state") or {}).get("recent_interactions") or []
            return [(row.get("interaction_id"), (row.get("visible_response") or {}).get("plain_text")) for row in rows]

        assert told(after) == told(before) and any(text for _, text in told(after))  # the narrations came with it
        with unit_of_work() as work:  # the drawn room's grid was written again, the same
            kept = [work.map_instances.get_definition(current_tenant(), row["map_id"], row["definition_revision"])
                    for row in drawn]
            work.rollback()
        assert [grid and grid["definition_hash"] for grid in kept] == [row["definition_hash"] for row in drawn]
        with unit_of_work() as work:
            talk = work.rpg_talk_lines.rows(current_tenant(), session_id, ["talk:1:loc:here", "talk:1:loc:gone"])
            work.rollback()
        assert list(talk) == ["talk:1:loc:here"] and talk["talk:1:loc:here"]["closed"]
        assert talk["talk:1:loc:here"]["lines"] == said
        assert [row["text"] for row in transfer["chronicle"]] == list(reversed(chronicled))  # oldest first
        assert line() == chronicled  # the imported line, opened at once, newest first as before

        played = turn("look around")  # and it plays on, in its world, on its local map
        assert played.get("ok") is not False

        unbound = {**package, "transfer": {**transfer, "world_binding": {
            **transfer["world_binding"], "world_id": "world:not-here"}}}
        _remove(session_id)
        missing = client.post("/api/rpg/sessions/import", json=unbound)
        assert missing.status_code == 409
        assert missing.json()["detail"] == {"ok": False, "error": "rpg_campaign_world_not_installed",
                                            "subject": "world:not-here",
                                            "message": "Its world is not installed here: import the world first."}
        # A world made elsewhere that no one here has adopted plays no campaign brought to it.
        from app.apps.rpg.genesis.worlds.world_adoption import shared_world_state

        world_id = transfer["world_binding"]["world_id"]
        with unit_of_work() as work:
            world = work.world_scenarios.get_world(current_tenant(), world_id)
            work.rollback()
        if shared_world_state(world)["shared"]:
            metadata = {key: value for key, value in dict(world.get("metadata") or {}).items() if key != "world_adoption"}
            with unit_of_work() as work:
                work.world_scenarios.replace_world_metadata(current_tenant(), world_id, metadata)
                work.commit()
            unadopted = client.post("/api/rpg/sessions/import", json=package)
            assert unadopted.status_code == 409 and unadopted.json()["detail"]["error"] == "rpg_campaign_world_not_adopted"
        garbled = client.post("/api/rpg/sessions/import", json={"package_type": "something else"})
        assert garbled.status_code == 422
        assert client.get(f"/api/rpg/sessions/{session_id}").status_code == 404  # nothing was written
    finally:
        installed.close()
