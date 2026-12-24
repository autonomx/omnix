"""Fixtures for the playthrough suite (RQ-0.3): a scripted model, and campaigns to play."""
from __future__ import annotations

import pytest

from tests.rehearsal.rpg.kept_back import Watch, ended, watch
from tests.rehearsal.rpg.recording import plant_campaign
from tests.rpg.playthrough.campaigns import (Playthrough, launch_aurelia, launch_forged, launch_vesper, new_genesis_game,
                                             new_starter_game)
from tests.rpg.playthrough.scripted_model import ScriptedRoleModel, scripted_model_installed


@pytest.fixture(autouse=True)
def recorded_model_calls(request):
    """Every model call a playthrough makes is recorded, and must be (takes-inspector-pacing-settings.md, part 2);
    ``--prompts DIR`` writes each test's records under DIR, and ``--canaries`` marks each campaign's secrets and fails
    a test whose prompts hold one, or one whose answers or prompts hold what the hero hasn't found yet (``launch``)."""
    from tests.rehearsal.rpg.recording import recorded

    option = request.config.getoption
    with recorded(prompts=option("--prompts", default=""), case=request.node.nodeid,
                  canaries=option("--canaries", default=False)) as recording:
        yield recording


@pytest.fixture
def model(monkeypatch) -> ScriptedRoleModel:
    """Every RPG model call answered by role; the PostgreSQL job store installed."""
    with scripted_model_installed(monkeypatch) as scripted:
        yield scripted


@pytest.fixture
def launch(model, tmp_path, monkeypatch, request, recorded_model_calls):
    """Start a campaign ("aurelia", "vesper", "starter", "forged": a world World Forge made, or "genesis": a wizard-made
    new game) and return its
    playthrough. ``opening`` picks an authored opening of a bundled world by part of its scenario id (the starter's:
    the opening hook the player picked, ``tavern_rumor``)."""

    def start(world: str, *, gameplay: dict | None = None, opening: str = "") -> Playthrough:
        if world == "aurelia":
            session_id, _ = launch_aurelia(tmp_path, monkeypatch, gameplay=gameplay, **({"opening": opening} if opening else {}))
        elif world == "vesper":
            session_id, _ = launch_vesper(tmp_path, monkeypatch, opening=opening)
        elif world == "forged":
            session_id, _ = launch_forged(tmp_path, monkeypatch, opening=opening)
        elif world == "starter":
            session_id = new_starter_game(seed=7, opening_hook=opening)
        elif world == "genesis":
            session_id = new_genesis_game()
        else:
            raise ValueError(world)
        plant_campaign(session_id)
        play = Playthrough(session_id)
        play.model = model  # every typed line goes to the model, which reads it against this campaign
        play.world = world
        if request.config.getoption("--canaries", default=False):
            watched.append(watch(play, recorded_model_calls))
        return play

    watched: list[Watch] = []
    yield start
    leaks = [leak for one in watched for leak in ended(one)]
    assert not leaks, f"kept back, and sent: {'; '.join(leaks[:20])}"
