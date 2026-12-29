"""A campaign's card on the title screen (docs/rpg/design/opening-screen.md, 2.2): what the hero knows of where the story
stopped, from the saved document alone. The fixed cards say when ``CARD_VERSION`` has to go up."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy

import pytest

from app.apps.rpg.foundation.core.wayside_spots import wayside_id
from app.apps.rpg.session.title.card import CARD_VERSION, UnreadableCampaign, card_of, plain_card
from app.apps.rpg.world.environment import build_initial_environment_seed_state

# What the cards below come to with each version of the code. A stored card isn't worked out again while its version is
# this one: when this test fails, raise CARD_VERSION and add its line here, and players' cards follow.
FIXED_CARDS = {1: "663fbb567889fb83"}


def _document(*, style: str = "", clock: str = "19:30", place: str = "square") -> dict:
    environment = build_initial_environment_seed_state(
        campaign_seed=7, campaign_contract={}, location_id="square", location={"time_label": f"Day 1 • {clock}"},
        place_environment={"region_id": "town", "climate_profile_id": "temperate_hills"})["environment"]
    hills = {"region_id": "town", "environment": {"climate_profile_id": "temperate_hills"}}
    return {
        "manifest": {"session_id": "campaign:one"},
        "state": {"player": {"name": "Wren"}},
        "setup_payload": {"genre": style} if style else {},
        "simulation_state": {
            "environment": environment,
            "player_state": {"location_id": place, "party_state": {"companions": [
                {"npc_id": "npc:bran", "name": "Bran", "status": "active"},
                {"npc_id": "npc:mara", "name": "Mara", "status": "active", "waiting_at": "inn"}]}},
            "world_model": {
                "locations": {"square": {**hills, "name": "Market Square", "land": {"kind": "town", "settlement": "town"}},
                              "inn": {**hills, "name": "The Rusty Flagon", "land": {"kind": "building"}}},
                "npcs": {"npc:bran": {"name": "Bran", "role": "guard"}, "npc:mara": {"name": "Mara"}}}},
    }


def test_the_fixed_cards_are_what_this_version_of_the_code_makes() -> None:
    cards = [card_of(_document(style=style, clock=clock, place=place)) for style, clock, place in (
        ("", "19:30", "square"), ("", "06:30", "inn"), ("cyberpunk", "23:00", "square"))]
    digest = hashlib.sha256(json.dumps([*cards, plain_card()], sort_keys=True).encode()).hexdigest()[:16]
    assert FIXED_CARDS.get(CARD_VERSION) == digest, "cards have changed: raise CARD_VERSION and add its digest"


def test_a_card_says_where_the_story_stopped() -> None:
    card = card_of(_document())
    assert (card["place"], card["day"], card["part_of_day"]) == ("Market Square", 1, "evening")
    assert card["hero"]["name"] == "Wren" and card["hero"]["look"]
    assert card["scene"]["ground"] == "street"
    assert [figure["name"] for figure in card["companions"]] == ["Bran"], "nobody who waits elsewhere"


@pytest.mark.parametrize(("change", "part", "after"), [
    (lambda doc: doc["state"]["player"].update(name="Isolde"), lambda card: card["hero"]["name"], "Isolde"),
    (lambda doc: doc["simulation_state"]["player_state"].update(location_id="inn"),
     lambda card: (card["place_id"], card["place"], card["scene"]["ground"]), ("inn", "The Rusty Flagon", "room")),
    (lambda doc: doc["simulation_state"]["environment"].update(absolute_minutes=3 * 1440 + 60),
     lambda card: (card["day"], card["part_of_day"], card["scene"]["light"]), (4, "deep night", "night")),
    (lambda doc: doc["simulation_state"]["player_state"]["party_state"]["companions"].clear(),
     lambda card: card["companions"], []),
])
def test_every_part_of_a_card_follows_the_document(change, part, after) -> None:
    document = _document()
    assert part(card_of(document)) != after
    change(document)
    assert part(card_of(document)) == after


def test_a_stop_on_a_journey_is_named_by_its_road() -> None:
    card = card_of(_document(place=wayside_id("square", "inn", 0.5)))
    assert card["place"] == "The road between The Rusty Flagon and Market Square" and card["scene"]["ground"] == "road"


def test_a_card_changes_nothing_in_the_document() -> None:
    document = _document()
    before = deepcopy(document)
    card_of(document)
    assert document == before


def test_a_campaign_without_its_world_is_unreadable_and_has_the_plain_card() -> None:
    document = _document(place="gone")
    with pytest.raises(UnreadableCampaign):
        card_of(document)
    with pytest.raises(UnreadableCampaign):
        card_of({})
    for broken in (None, {}, {"simulation_state": 4}, document):
        card = plain_card(broken)
        assert not card["readable"] and card["hero"] is None and set(card) == set(card_of(_document()))


def test_the_play_screen_draws_the_same_place_as_the_title() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    document = _document()
    card, seen = card_of(document), player_session_view(document)["scene"]
    assert seen.pop("music")  # the play screen names the music that fits too; the title doesn't play it
    assert seen == {"place_id": card["place_id"], "style": card["style"], "scene": card["scene"]}
    document["simulation_state"]["player_state"]["location_id"] = ""
    assert "scene" not in player_session_view(document)
