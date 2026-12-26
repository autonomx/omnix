"""The shipped worlds' own games and contests (docs/rpg/design/leisure.md, section 6): three games each, a contest for
each of their festivals, held in some town of theirs that people take part from."""
from __future__ import annotations

import copy
import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.play_section_authoring import _tree
from app.apps.rpg.genesis.worlds.profession_notes import begun
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_play_sections import PlaySectionsDraft, play_section_findings
from app.apps.rpg.rules import contests as K
from app.apps.rpg.rules import leisure
from app.apps.rpg.rules.population import unit_count
from tests.rpg.playthrough.campaigns import AURELIA, BUNDLES, VESPER, bundle_bytes
from tests.unit.rpg.test_crafts_worlds import _published
from app.apps.rpg.foundation.state.settlements import settlement_at


def _unpublished(data: dict[str, Any]) -> tuple[Any, list[Any]]:
    """Vesper-9 ships as a draft: its places and people, with its games and beliefs published into them."""
    kinds = {"places": "location", "regions": "region", "actors": "npc"}
    lore = {row["id"]: {**row, "kind": kinds.get(topic["topic_id"], row.get("kind") or "lore")}
            for topic in data["topics"] for row in topic["content"].get("entities") or ()}
    for row in lore.values():
        row.pop("personal_story", None)  # a quest of the draft, which is left out below
    places = [key for key, row in lore.items() if row["kind"] == "location"]
    revision = compile_world_revision(
        world_id=data["world"]["id"], revision=1, title="Vesper-9", canon={"entities": lore}, entity_manifest={},
        topology={"locations": places, "routes": [{"id": f"road:{at}", "from": places[0], "to": at} for at in places[1:]
                                                  if not lore[at].get("hidden")]})  # no road is known to a hidden one
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: data["world"]["metadata"]["play_sections"]}})
    kept = PlaySectionsDraft(economy=saved.economy, belief=saved.belief, games=saved.games,
                             texts=saved.texts)  # what its places have written on them
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), kept)[0], []


WORLDS = {"road": (BUNDLES / "the-market-road", _published), "aurelia": (AURELIA, _published), "vesper": (VESPER, _unpublished)}


@pytest.fixture(scope="module", params=sorted(WORLDS))
def world(request: pytest.FixtureRequest) -> dict[str, Any]:
    path, revision_of = WORLDS[request.param]
    data = json.loads(zipfile.ZipFile(io.BytesIO(bundle_bytes(path))).read("world.json"))
    revision, openings = revision_of(data)
    return {"canon": revision.canon, "simulation": begun(revision, data["world"], openings, _tree(data["world"]))}


def test_a_world_has_a_game_of_each_kind_and_nothing_wrong_with_them(world: dict[str, Any]) -> None:
    games = leisure.games(world["simulation"])
    assert [row["kind"] for row in games] == [leisure.CHANCE, leisure.SKILL, leisure.BODY]
    found = play_section_findings(world["canon"], location_ids=set(), region_ids=set())
    assert not [one for one in found if ":games" in one or "contest" in one]


def test_each_festival_has_a_contest_in_a_town(world: dict[str, Any]) -> None:
    simulation = copy.deepcopy(world["simulation"])
    named = {day["name"]: day["contest"]["game"] for culture in world["canon"]["belief"]["cultures"]
             for day in culture["festivals"]}
    assert len(named) == 2
    held: dict[str, int] = {}
    towns = {settlement_at(simulation, place) for place in simulation["world_model"]["locations"]} - {""}
    for settlement in sorted(towns):
        for day in range(1, 367):
            contest = K.contest_of(simulation, settlement, day)
            if contest:
                assert contest.game["id"] == named[contest.festival]
                held[contest.festival] = max(held.get(contest.festival, 0), len(K.drawn(simulation, contest)))
    # Its author's people only: the hero's first arrival peoples a town, a hamlet with five and any other with more.
    assert set(held) == set(named) and min(held.values()) >= 1
    assert unit_count("hamlet") >= K.SIZES[-1]


def test_honest_play_pays_less_than_work_in_every_market(world: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """The balance run's figures (scenario 17); ``rpg_economy_sim.py`` holds the campaign fixtures to the same."""
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / "scripts"))
    import rpg_leisure_sim

    found = rpg_leisure_sim.pays("world", world["simulation"])
    assert found["broken"] == []
    assert len(found["markets"]) >= 3 and found["roads"]
    assert all(0 < row["honest"]["coin_k"] for row in found["markets"].values())
    assert any("cheat +3" in row for row in found["markets"].values())
