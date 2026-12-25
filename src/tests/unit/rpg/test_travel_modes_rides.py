"""Travel modes phase 1b (docs/rpg/design/travel-modes.md, sections 3, 9, 14 and 15): eras, kits, rides as rows,
legacy rides, ride sellers and the version's upgrade."""
from __future__ import annotations

import gzip
import json
from copy import deepcopy
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import eras, rides
from app.apps.rpg.rules.economy import carrying, trade
from app.apps.rpg.rules import economy_figures
from app.apps.rpg.rules.eras import genre_kind
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.upgrades.travel_rides import split_rows, upgrade_rides

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"


def _old_genre_kind(genre: str) -> str:  # the rule before eras.py, kept here to prove it unchanged
    words = {"fantasy": ("fantasy", "isekai", "myth", "medieval", "sword", "sorcery"),
             "future": ("cyber", "sci", "future", "space", "tech", "punk")}
    lowered = str(genre or "").casefold()
    if "steam" in lowered:
        return ""
    return next((kind for kind, found in words.items() if any(word in lowered for word in found)), "")


@pytest.mark.parametrize("genre", ["fantasy", "fantasy_isekai", "dark_fantasy", "cyberpunk", "steampunk", "sci_fi",
                                   "space_opera", "post_apocalyptic", "modern", "noir", "western", "mythic",
                                   "medieval", "sword_and_sorcery", "solarpunk", "hard_tech", "horror", "", "Cyber"])
def test_genre_kind_reads_as_it_did(genre: str) -> None:
    assert genre_kind(genre) == _old_genre_kind(genre)


def test_eras_from_the_world() -> None:
    assert eras.era_of({"genre": "fantasy"}) == "pre_industrial"
    assert eras.era_of({"genre": "cyberpunk"}) == "future"
    assert eras.era_of({"genre": "steampunk"}) == "industrial"
    assert eras.era_of({"genre": "fantasy", "travel": {"era": "modern"}}) == "modern"  # the world's own first
    assert eras.era_of({"genre": "horror"}) == eras.DEFAULT_ERA


@pytest.mark.parametrize("era", sorted(rides.KITS))
def test_every_kit_ride_is_inside_its_bands(era: str) -> None:
    for ride in rides.KITS[era]["rides"]:
        assert rides.out_of_band(ride) == [], (era, ride["id"])


def test_resolved_money_is_copper_at_the_worlds_meal_and_legacy_kept_as_it_was() -> None:
    model = {"locations": {}}
    meal = rides.resolved({"genre": "fantasy"}, model)["meal"]
    found = rides.resolved({"genre": "fantasy"}, model, legacy=True)
    horse = next(row for row in rides.KITS["pre_industrial"]["rides"] if row["id"] == "riding_horse")
    assert found["rides"]["riding_horse"]["price"] == max(1, rides.half_up(horse["price"] * meal, rides.K))
    assert found["rides"]["pack_animal"]["price"] == 150 and found["rides"]["cart"]["hire"] == 8
    assert "pack_animal" not in rides.resolved({"genre": "fantasy"}, model)["rides"]  # a new campaign: the kit only
    assert rides.resolved({"genre": "fantasy"}, model) == rides.resolved({"genre": "fantasy"}, model)


def test_a_worlds_ride_outside_its_bands_is_left_out() -> None:
    wild = {"id": "dragon", "name": "Dragon", "role": "mount", "seller": "animals", "ways": ["road"], "pace": 9000,
            "cargo": 10, "seats": 1, "size": 5, "price": 1, "hire": 1, "upkeep": "feed", "feed": 1}
    found = rides.resolved({"genre": "fantasy", "travel": {"rides": [wild]}}, {"locations": {}})
    assert "dragon" not in found["rides"]


def test_split_rows_one_row_per_ride_numbered_and_hired_kept() -> None:
    items = [{"item_id": "carry:pack_animal", "definition_id": "carry:pack_animal", "qty": 2, "name": "Pack animal"},
             {"item_id": "torch", "qty": 3},
             {"item_id": "carry:cart_hired", "definition_id": "carry:cart_hired", "qty": 1,
              carrying.HIRED_UNTIL: 4}]
    out, number = split_rows(items, 1)
    ids = [row["item_id"] for row in out]
    assert ids == ["carry:pack_animal:1", "carry:pack_animal:2", "torch", "carry:cart_hired:3"]
    assert number == 4
    assert all(row["qty"] == 1 and row["place"] == rides.WITH_PARTY for row in out if row["item_id"] != "torch")
    assert out[3][carrying.HIRED_UNTIL] == 4 and carrying.is_hired(out[3])


def _document() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))


def test_the_upgrade_gives_legacy_rides_their_sellers_and_a_balanced_book() -> None:
    document = _document()
    simulation = document["simulation_state"]
    world = simulation["world_model"]
    assert world["travel"]["era"] == "pre_industrial"
    assert {"pack_animal", "cart", "riding_horse"} <= set(world["travel"]["rides"])
    animals = [key for key in world["providers"] if key.startswith(economy_figures.ANIMALS_PREFIX)]
    assert animals and all(f"{key}:pack_animal" in {row["offer_id"] for row in world["offers"][key]}
                           for key in animals)
    assert "carry:riding_horse" in world["item_definitions"]
    purse = copper_in(simulation["player_state"]["currency"])
    assert B.balanced(simulation["world_economy"], purse)
    assert simulation["passage"]["next_ride_number"] == 1


def test_the_upgrade_splits_a_running_campaigns_carriers_and_is_idempotent() -> None:
    document = _document()
    simulation = document["simulation_state"]
    simulation["world_model"].pop("travel")
    simulation["player_state"]["inventory_state"]["items"].append(
        {"item_id": "carry:pack_animal", "definition_id": "carry:pack_animal", "qty": 2, "name": "Pack animal"})
    once = upgrade_rides(deepcopy(document))
    rows = rides.ride_rows(once["simulation_state"])
    assert [row["item_id"] for row in rows] == ["carry:pack_animal:1", "carry:pack_animal:2"]
    assert once["simulation_state"]["passage"]["next_ride_number"] == 3
    assert carrying.capacity(once["simulation_state"], 0) == carrying.F.HAND_BULK + 2 * 40
    assert upgrade_rides(deepcopy(once)) == once


def test_buying_two_rides_makes_two_rows_numbered_from_the_counter() -> None:
    document = _document()
    simulation = document["simulation_state"]
    made = trade.ride_rows_made(simulation, "carry:riding_horse", count=2, paid=10)
    after = reduce(document, made)[0]
    rows = rides.ride_rows(after["simulation_state"])
    assert [row["item_id"] for row in rows] == ["carry:riding_horse:1", "carry:riding_horse:2"]
    assert after["simulation_state"]["passage"]["next_ride_number"] == 3
    again = trade.ride_rows_made(after["simulation_state"], "carry:riding_horse", count=1)
    assert again[0].item_id == "carry:riding_horse:3"


def test_capacity_and_pace_count_only_the_rides_with_the_party() -> None:
    document = _document()
    simulation = document["simulation_state"]
    hand = carrying.capacity(simulation, 0)
    after = reduce(document, trade.ride_rows_made(simulation, "carry:pack_animal", count=1))[0]
    cargo = rides.definition_of(after["simulation_state"], "pack_animal")["cargo"]
    assert carrying.capacity(after["simulation_state"], 0) == hand + cargo
    assert carrying.pace_k(after["simulation_state"]) == 1100
    from app.apps.rpg.foundation.state.changes import RideMoved

    parked = reduce(after, [RideMoved(item_id="carry:pack_animal:1", place="parked", place_id="somewhere")])[0]
    assert carrying.capacity(parked["simulation_state"], 0) == hand
    assert carrying.pace_k(parked["simulation_state"]) == 1000


def test_a_kit_change_does_not_reach_a_running_campaign(monkeypatch: pytest.MonkeyPatch) -> None:
    document = _document()
    simulation = document["simulation_state"]
    before = rides.definition_of(simulation, "riding_horse")
    changed = [{**row, "pace": 500} if row["id"] == "riding_horse" else row
               for row in rides.KITS["pre_industrial"]["rides"]]
    monkeypatch.setitem(rides.KITS, "pre_industrial", {**rides.KITS["pre_industrial"], "rides": changed})
    assert rides.definition_of(simulation, "riding_horse") == before
    assert upcast_campaign_document(deepcopy(document))["simulation_state"]["world_model"]["travel"] \
        == simulation["world_model"]["travel"]


def test_a_rides_place_and_marks_survive_a_save_and_load() -> None:
    from app.apps.rpg.foundation.state.changes import RideMarked, RideMoved

    document = _document()
    made = trade.ride_rows_made(document["simulation_state"], "carry:riding_horse", count=1)
    after = reduce(document, [*made, RideMoved(item_id="carry:riding_horse:1", place="parked", place_id="here"),
                              RideMarked(item_id="carry:riding_horse:1", marks={"unfed_days": 1})])[0]
    loaded = upcast_campaign_document(json.loads(json.dumps(after)))
    row = rides.ride_rows(loaded["simulation_state"])[0]
    assert (row["place"], row["place_id"], row["unfed_days"]) == ("parked", "here", 1)
