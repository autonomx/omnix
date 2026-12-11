from __future__ import annotations

import os

import pytest
from tests.support.routers import include_router_registrar

from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.apps.rpg.edge.api.feature_routes.rpg_session_routes as routes
from app.apps.rpg.edge.api.feature_routes.rpg_session_routes import register_rpg_session_routes
from app.apps.rpg.session import durable_store
from app.apps.rpg.session.service import load_session

# PostgreSQL tests skip without a test database, as their neighbours do (RQ-0.7).
requires_postgres = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


def _client(monkeypatch, tmp_path) -> TestClient:
    monkeypatch.setattr(durable_store, "_SESSION_DIR", tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)
    app = FastAPI()
    include_router_registrar(app, register_rpg_session_routes)
    return TestClient(app)


def _new_game_payload() -> dict[str, object]:
    return {
        "campaign_template": "classic_fantasy",
        "tone": "heroic adventure",
        "starting_location": "rusty_flagon_tavern",
        "seed": 42,
    }


def _sky(region_id: str, climate: str, condition: str) -> dict[str, object]:
    """A region's stored sky (weather-and-seasons.md, 2.2) whose front runs from 480 to 1080."""
    front = {"index": 0, "condition": condition, "intensity": "moderate", "start": 480, "end": 1080, "memory": {}}
    return {"climate_profile_id": climate, "anchor": front, "checkpoint": dict(front)}


@pytest.mark.postgres
@requires_postgres
def test_new_game_response_includes_non_persisted_environment_snapshot(monkeypatch, tmp_path) -> None:
    client = _client(monkeypatch, tmp_path)

    response = client.post("/api/rpg/new-game", json=_new_game_payload())

    assert response.status_code == 200
    result = response.json()
    assert result["ok"] is True
    snapshot = result["environment_snapshot"]
    contract = result["environment_narration_contract"]
    assert snapshot == result["game"]["environment_snapshot"]
    assert contract == result["game"]["environment_narration_contract"]
    assert contract["authority"] == "read_only_environment_snapshot"
    assert "create_new_weather" in contract["forbidden"]
    assert snapshot["region_id"] == "region:market-road:town"
    assert snapshot["weather"]["condition"] == "rain"
    assert snapshot["context"]["exposure"] == "indoor"

    persisted = load_session(result["session_id"])
    assert "environment_snapshot" not in persisted["state"]
    assert "environment_narration_contract" not in persisted["state"]
    assert persisted["state"]["world"]["environment"]["region_id"] == "region:market-road:town"


@pytest.mark.postgres
@requires_postgres
def test_read_session_response_includes_environment_snapshot_for_existing_session(monkeypatch, tmp_path) -> None:
    client = _client(monkeypatch, tmp_path)
    created = client.post("/api/rpg/new-game", json=_new_game_payload()).json()

    response = client.get(f"/api/rpg/sessions/{created['session_id']}")

    assert response.status_code == 200
    result = response.json()
    assert result["environment_snapshot"]["display"]["day_time"] == "Day 1 • 08:00"
    assert result["environment_narration_contract"]["environment_snapshot"] == result["environment_snapshot"]
    assert result["game"]["environment_snapshot"]["light_level"] == "tavern_lit"
    assert result["session"]["state"]["environment_snapshot"]["terrain_condition"] == "interior_floor"


def test_read_session_response_reads_the_heros_region_sky(monkeypatch, tmp_path) -> None:
    """The snapshot is the hero's place's, read from its region's own timeline: each region has its own sky."""
    client = _client(monkeypatch, tmp_path)
    environment = {
        "environment_version": 2, "region_id": "northern_mountains", "climate_profile_id": "northern_mountains",
        "environment_seed": 42, "calendar": {"year": 1, "day_of_year": 278, "days_per_year": 360},
        "absolute_minutes": 600, "weather_since": 480,
        "skies": {"northern_mountains": _sky("northern_mountains", "northern_mountains", "snow"),
                  "southern_coast": _sky("southern_coast", "road_lowlands", "rain")},
    }
    session = {
        "session_id": "multi-region",
        "simulation_state": {
            "environment": environment,
            "player_state": {"location_id": "coast_road"},
            "world_model": {"locations": {"coast_road": {"region_id": "southern_coast", "name": "Coast Road"},
                                          "high_pass": {"region_id": "northern_mountains", "name": "High Pass"}}},
        },
        "state": {
            "world": {"environment": environment},
            "scene": {"environment_context": {"exposure": "outdoor", "shelter": "exposed",
                                              "region_id": "southern_coast", "location_id": "coast_road"}},
        },
    }
    monkeypatch.setattr(routes, "load_session", lambda session_id: session)

    response = client.get("/api/rpg/sessions/multi-region")

    assert response.status_code == 200
    snapshot = response.json()["environment_snapshot"]
    assert snapshot["region_id"] == "southern_coast"
    assert snapshot["climate_profile_id"] == "road_lowlands"
    assert snapshot["weather"]["condition"] == "rain"


@pytest.mark.postgres
@requires_postgres
def test_list_sessions_decorates_session_state_with_environment_snapshot(monkeypatch, tmp_path) -> None:
    client = _client(monkeypatch, tmp_path)
    client.post("/api/rpg/new-game", json=_new_game_payload())

    response = client.get("/api/rpg/sessions")

    assert response.status_code == 200
    sessions = response.json()["sessions"]
    assert sessions
    snapshot = sessions[0]["state"]["environment_snapshot"]
    contract = sessions[0]["state"]["environment_narration_contract"]
    assert snapshot["climate_profile_id"] == "temperate_hills"
    assert snapshot["visibility"] == "interior"
    assert contract["environment_snapshot"] == snapshot
