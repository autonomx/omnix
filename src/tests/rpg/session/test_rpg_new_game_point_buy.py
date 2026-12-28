"""The wizard's point-buy stats set the hero's starting health, stamina and mana (new_game ``_derive_resources``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.contract import CampaignGenesisContract
from app.apps.rpg.genesis.forge.legacy_adapter import adapt_genesis_payload_to_new_game_payload
from app.apps.rpg.session.new_game import CORE_STAT_MAP, STARTING_BUILDS, RpgNewGameRequest
from app.apps.rpg.session.service import SESSION_CAMPAIGN_SESSIONS

_LOW = {"strength": 8, "agility": 8, "endurance": 8, "intellect": 8, "charisma": 10, "perception": 8}


def _hero(state_or_session: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    session = state_or_session.get("session") or state_or_session
    state = session["state"]
    return state["player"], state["metadata"]


def _built_from_wizard(initial_stats: dict[str, int]) -> tuple[dict[str, Any], dict[str, Any]]:
    """A campaign built the way the wizard's launch builds it: genesis contract, then the new-game request."""
    contract = CampaignGenesisContract.model_validate({"initial_stats": initial_stats, "world_options": {"seed": 3}})
    payload = adapt_genesis_payload_to_new_game_payload({"genesis": contract.model_dump(mode="json")})
    return _hero(SESSION_CAMPAIGN_SESSIONS.build_new_game(SESSION_CAMPAIGN_SESSIONS.new_game_request(payload)))


def _maxima(player: dict[str, Any]) -> dict[str, int]:
    return {name: player["resources"][name]["max"] for name in ("hp", "stamina", "mana")}


@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        ({}, {"hp": 84, "stamina": 82, "mana": 24}),
        ({"endurance": 15}, {"hp": 140, "stamina": 103, "mana": 24}),
        ({"intellect": 15}, {"hp": 84, "stamina": 82, "mana": 59}),
        ({"agility": 15, "strength": 12}, {"hp": 84, "stamina": 118, "mana": 24}),
        # A build's boost past point-buy's 16 counts, as the hero's sheet keeps it.
        ({"endurance": 18}, {"hp": 164, "stamina": 112, "mana": 24}),
    ],
)
def test_point_buy_stats_derive_starting_resources(raised: dict[str, int], expected: dict[str, int]) -> None:
    player, metadata = _built_from_wizard({**_LOW, **raised})

    assert _maxima(player) == expected
    assert all(player["resources"][name]["current"] == value for name, value in expected.items())
    assert metadata["stat_source"] == "new_game_point_buy"
    assert metadata["initial_stats"] == {**_LOW, **raised}


def test_the_players_backstory_is_kept_on_the_heros_sheet() -> None:
    from app.apps.rpg.foundation.state.access import hero_of
    from app.apps.rpg.session.new_game import BACKSTORY_MAX_CHARS

    told = "  Raised by smugglers\n at the docks.  " + "x" * 700
    built = SESSION_CAMPAIGN_SESSIONS.build_new_game(
        RpgNewGameRequest(seed=3, player={"name": "Wren", "pronouns": "she/her", "backstory": told}))
    sheet = built["state"]["player"]
    assert sheet["backstory"].startswith("Raised by smugglers at the docks. x")  # its spaces folded
    assert len(sheet["backstory"]) == BACKSTORY_MAX_CHARS
    assert hero_of(built)["backstory"] == sheet["backstory"] and hero_of(built)["name"] == "Wren"
    # The genesis path (the /api/rpg/new-game wizard request) keeps it too.
    contract = CampaignGenesisContract.model_validate({"identity": {"backstory": "A lighthouse keeper's child."}})
    payload = adapt_genesis_payload_to_new_game_payload({"genesis": contract.model_dump(mode="json")})
    built = SESSION_CAMPAIGN_SESSIONS.build_new_game(SESSION_CAMPAIGN_SESSIONS.new_game_request(payload))
    assert built["state"]["player"]["backstory"] == "A lighthouse keeper's child."
    plain = SESSION_CAMPAIGN_SESSIONS.build_new_game(RpgNewGameRequest(seed=3))
    assert plain["state"]["player"]["backstory"] == "" and "backstory" not in hero_of(plain)


def test_request_without_point_buy_keeps_the_builds_resources() -> None:
    player, metadata = _hero(SESSION_CAMPAIGN_SESSIONS.build_new_game(RpgNewGameRequest(seed=3)))

    assert _maxima(player) == {"hp": 100, "stamina": 100, "mana": 40}
    assert metadata["stat_source"] == "build_default"


def test_the_campaign_setup_page_starts_from_the_builds_own_stats() -> None:
    page = Path(__file__).parents[4] / "web/src/features/rpg/rpgStartingBuildStats.json"
    assert json.loads(page.read_text(encoding="utf-8")) == {
        build: {chosen: values["stats"][core] for chosen, core in CORE_STAT_MAP.items()}
        for build, values in STARTING_BUILDS.items()
    }
