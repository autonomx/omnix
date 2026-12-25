"""The shipped worlds have crafts worth following (docs/rpg/design/professions.md, 15, step 5): each named trade can be
taken to a master's piece, and nothing their authors wrote of a making is refused or loses by it."""
from __future__ import annotations

import copy
import io
import json
import zipfile
from typing import Any

import pytest

from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.genesis.worlds.contracts import ScenarioRevisionDocument, WorldRevisionDocument
from app.apps.rpg.genesis.worlds.play_section_authoring import _tree
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.profession_notes import begun, professions_notes
from app.apps.rpg.genesis.worlds.world_play_sections import PlaySectionsDraft
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.rules.aspirations import trades as craft
from app.apps.rpg.rules.crafts import knowing, orders, recipes as R
from app.apps.rpg.rules.economy import crafting, market_trade
from app.apps.rpg.rules.economy.offers import offered
from tests.rpg.playthrough.campaigns import AURELIA, BUNDLES, VESPER, bundle_bytes


def _published(data: dict[str, Any]) -> tuple[Any, list[Any]]:
    return (WorldRevisionDocument.model_validate(data["world_revisions"][-1]["document"]),
            [ScenarioRevisionDocument.model_validate(row["document"]) for row in data["scenario_revisions"]])


def _unpublished(data: dict[str, Any]) -> tuple[Any, list[Any]]:
    """Vesper-9 ships as lore and a draft: its revision, with the draft published into it, as its first play makes it."""
    kinds = {"places": "location", "regions": "region", "actors": "npc"}
    lore = {row["id"]: {**row, "kind": kinds.get(topic["topic_id"], row.get("kind") or "lore")}
            for topic in data["topics"] for row in topic["content"].get("entities") or ()}
    for row in lore.values():
        row.pop("personal_story", None)  # a quest of the draft, which is left out below
    places = [key for key, row in lore.items() if row["kind"] == "location"]
    revision = compile_world_revision(
        world_id=data["world"]["id"], revision=1, title="Vesper-9", canon={"entities": lore}, entity_manifest={},
        topology={"locations": places, "routes": [{"id": f"road:{at}", "from": places[0], "to": at}
                                                  for at in places[1:] if not lore[at].get("hidden")]})
    saved = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: data["world"]["metadata"]["play_sections"]}})
    kept = PlaySectionsDraft(economy=saved.economy, professions=saved.professions, texts=saved.texts)
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), kept)[0], []


WORLDS = {"road": (BUNDLES / "the-market-road", _published, ("smithing", "carpentry", "healing")),
          "aurelia": (AURELIA, _published, ("smithing", "carpentry")),
          "vesper": (VESPER, _unpublished, ("smithing", "healing"))}


@pytest.fixture(scope="module", params=sorted(WORLDS))
def world(request: pytest.FixtureRequest) -> dict[str, Any]:
    path, revision_of, trades = WORLDS[request.param]
    data = json.loads(zipfile.ZipFile(io.BytesIO(bundle_bytes(path))).read("world.json"))
    revision, openings = revision_of(data)
    tree = _tree(data["world"])
    return {"trades": trades, "simulation": begun(revision, data["world"], openings, tree),
            "notes": professions_notes(revision, data["world"], openings, tree)}


def test_each_named_trade_can_be_taken_to_a_masters_piece(world: dict[str, Any]) -> None:
    simulation = world["simulation"]
    seen = knowing.known(simulation, everything=True)
    able = {trade for who in seen.people for trade in craft.able_in(simulation, who)}
    for trade in world["trades"]:
        assert trade in able, trade  # somebody to begin it with
        made = {R.recipe(simulation, one)["rarity"] for one in knowing.attainable(simulation, trade, seen)}
        assert {"uncommon", "rare"} <= made, (trade, made)
        assert not knowing.closed_line(simulation, trade, seen)


def test_what_their_authors_wrote_of_a_making_loses_nothing_and_leads_somewhere(world: dict[str, Any]) -> None:
    found = {tuple(note.removeprefix("play_section_").split(":")[::2]) for note in world["notes"]}
    assert not {what for what, _ in found} & {"recipe_loses", "recipe_input_nowhere", "professions_unread"}
    assert not {("trade_closed", trade) for trade in world["trades"]} & found


def test_each_named_trade_has_its_station_for_rent(world: dict[str, Any]) -> None:
    """A healer's table is for rent where the world says somebody treats the sick, whatever their role is called."""
    simulation = world["simulation"]
    sellers = _providers(simulation)
    for trade in world["trades"]:
        stations = {R.recipe(simulation, one)["station"] for one in knowing.attainable(
            simulation, trade, knowing.known(simulation, everything=True))}
        for station in stations - {""}:
            assert any(crafting.rents(simulation, seller, station) for seller in sellers), (trade, station)


def _providers(simulation: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in simulation["world_model"]["providers"].values() if isinstance(row, dict)]


def test_a_shop_of_the_world_could_order_a_piece_and_pay_for_it(world: dict[str, Any]) -> None:
    """Section 9: somewhere a shopkeeper with an account of their own sells a kind the hero can learn to make, and has
    the coin for it when the campaign begins."""
    simulation = copy.deepcopy(world["simulation"])
    model, book = simulation["world_model"], market_trade.book_of(simulation)
    levels = {trade: {"level": "able", "practice": 60} for trade in world["trades"]}
    seen = knowing.known(simulation, everything=True)
    simulation["crafts"] = {"trades": levels, "patterns": {
        one: {"how": "taught"} for trade in levels for one in knowing.attainable(simulation, trade, seen)}}
    sells: dict[str, list[str]] = {}
    for provider_id, _offer, added in offered(model):
        sells.setdefault(provider_id, []).append(added.get("item_id") or added.get("definition_id") or "")
    could = []
    for person in sorted(set(sells) & set(model["npcs"])):
        simulation["player_state"]["location_id"] = model["npcs"][person]["location_id"]
        cash = coin_book.cash_of(book, person)
        could += [(person, one) for trade in levels
                  for one in orders._wanted(simulation, {"sells": sells[person]}, trade, seen, market_trade.market_here(simulation))
                  if orders.price_of(simulation, one) <= cash]
    assert could
