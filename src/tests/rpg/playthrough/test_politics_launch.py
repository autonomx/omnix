"""Playthrough: each shipped world starts with its polities (politics.md, section 23; build step 4). Their treasuries
are opened with the author's coin, minted once; every law, market and customs reading is the one the world had before
politics; the coin book balances; and a turn plays."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, in_worlds
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import law_authority_of, sovereign_of, watch_group as faction_of

pytestmark = POSTGRES

POLITIES = {
    "starter": ["faction:market-road:town-council"],
    "aurelia": ["faction:ashen-remnant", "faction:free-marches", "faction:glass-synod", "faction:meridian-crown",
                "faction:rootbound-covenant"],
    "vesper": ["ent:groups:civic-continuity-authority", "ent:groups:helix-meridian", "ent:groups:kestrel-dynamics",
               "ent:groups:orison-cloudworks", "ent:groups:red-knives-union"],
}


@pytest.mark.parametrize("world", in_worlds())
def test_a_world_starts_with_its_polities_and_reads_as_before(launch, world) -> None:
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.politics import authority as A
    from app.apps.rpg.rules.politics.effective import effective_model

    play = launch(world)
    simulation = play.simulation()
    polities = simulation["politics"]["polities"]
    assert sorted(polities) == POLITIES[world]
    book = simulation["world_economy"]
    for polity_id, row in polities.items():
        account = coin_book.treasury_of(polity_id)
        assert coin_book.record(book, account).get(coin_book.POLITY) is True
        assert coin_book.cash_of(book, account) == row["treasury"]
    assert coin_book.balanced(book, play.purse())
    # every reading as the world had it before politics (section 23)
    bare = {key: value for key, value in simulation.items() if key != "politics"}
    model = simulation["world_model"]
    assert effective_model(simulation, model) == effective_model(bare, model)
    for row in model.get("watch") or ():
        place = row["location_id"]
        assert law_authority_of(simulation, place) == faction_of(model, place, settlement_of(model, place))
    regions = {str(row.get("region")) for row in economy_of(model).get("laws") or () if row.get("kind") == "customs"}
    for region in regions:
        assert A.customs_authority_of(simulation, region) == A.customs_authority_of(bare, region)
    before = play.turn_count()
    play.turn("look around")
    assert play.turn_count() == before + 1
    assert coin_book.balanced(play.simulation()["world_economy"], play.purse())


def test_the_market_road_council_is_the_town_sovereign(launch) -> None:
    from app.apps.rpg.rules.politics.card import polity_card

    play = launch("starter")
    simulation = play.simulation()
    square = "location:market-road:market-square"
    assert sovereign_of(simulation, square) == "faction:market-road:town-council"
    card = polity_card(simulation, square, met={})
    assert card["sovereign"] == "the Town Council" and card["differs"] == []
    # the watchtower keeps the Northern Watch's law, under no sovereign of the council's
    assert law_authority_of(simulation, "location:market-road:northern-watch") == "faction:market-road:northern-watch"
