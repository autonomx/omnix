"""The session read's table look (play-screen-look.md, 6.4): the genre and the art style the play screen dresses by."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads import table_look as module


@pytest.fixture
def atlas(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    found: dict[str, Any] = {"art_style": "cyber"}
    monkeypatch.setattr(
        "app.apps.rpg.genesis.worlds.map_atlas_source.campaign_map_inputs", lambda session: (found, None)
    )
    return found


def test_the_genre_is_normalized_as_the_server_normalizes_it(atlas: dict[str, Any]) -> None:
    assert module.table_look({"setup_payload": {"genre": "Space Opera"}}) == {"genre": "space_opera", "art_style": "cyber"}


def test_a_missing_genre_or_world_is_empty(monkeypatch: pytest.MonkeyPatch, atlas: dict[str, Any]) -> None:
    assert module.table_look({}) == {"genre": "", "art_style": "cyber"}
    assert module.table_look({"setup_payload": {"genre": "  "}})["genre"] == ""
    monkeypatch.setattr(
        "app.apps.rpg.genesis.worlds.map_atlas_source.campaign_map_inputs", lambda session: (None, None)
    )
    assert module.table_look({"setup_payload": {"genre": "noir"}}) == {"genre": "noir", "art_style": ""}


def test_a_world_that_cannot_be_read_leaves_the_style_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(session: Any) -> Any:
        raise RuntimeError("no database")

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.map_atlas_source.campaign_map_inputs", broken)
    assert module.table_look({"setup_payload": {"genre": "horror"}}) == {"genre": "horror", "art_style": ""}
