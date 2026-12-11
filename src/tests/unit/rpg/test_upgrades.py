"""Upgrades (evolution roadmap EV-5): a seller improves a carried piece of gear by one tier, for materials and coin, up
to the recipe's last tier and inside the hero's level's budget for its slot."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy.trade import buy
from app.apps.rpg.rules.interactions.gear import row_for
from app.apps.rpg.rules.interactions.gear_items import definition_id_of, derived, make
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
SMITH, HERE = "npc:orik-stonewake", "location:aurelia:starfall-village"
OFFER = f"{SMITH}:improve"


BLADE = {"id": "item:test-blade", "name": "Test Blade", "type": "weapon", "rarity": "common",
         "equipment": {"slot": "main_hand", "stats": {"damage_min": 2, "damage_max": 6}}}


def _document(level: int = 5, blades: int = 1, blade: dict | None = None) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    simulation = document["simulation_state"]
    simulation["player_state"]["level"] = level
    row = blade or BLADE
    simulation["world_model"]["items"].append({**row, "gear": derived(simulation["world_model"], row)})
    blade = make(simulation, "item:test-blade", quantity=blades)  # an instance at the hero's level (gear-and-items.md)
    document, _ = reduce(document, [
        c.LocationChanged(location_id=HERE, location_name="Starfall Village"),
        c.PresenceChanged(location_id=HERE, present_npc_ids=(SMITH,)),
        blade, c.ItemEquipped(slot="main_hand", item_id=blade.item_id),  # the one wielded, over the carried dagger
        c.ItemAdded(item_id="item:aether-shard", name="Aether Shard", quantity=3, category="material"),
        c.PurseChanged(delta_copper=5000)])
    document["simulation_state"]["world_model"]["offers"][SMITH].append({
        "offer_id": OFFER, "service_kind": "upgrade", "provider_id": SMITH, "label": "Improve a blade",
        "price": {"gold": 0, "silver": 6, "copper": 0}, "availability": "available",
        "recipe": {"slots": ["main_hand"], "materials": [{"item_id": "item:aether-shard", "quantity": 2}],
                   "per_tier": {"damage_max": 1}, "max_tier": 2}})
    return document


def _rows(document: dict, definition_id: str) -> list[dict]:
    items = document["simulation_state"]["player_state"]["inventory_state"]["items"]
    return [row for row in items if definition_id_of(row) == definition_id]


def _worn(document: dict) -> dict:
    return document["simulation_state"]["player_state"]["inventory_state"]["equipment"]


def _improve(document: dict, target: str = OFFER) -> tuple[dict, list[str]]:
    done = buy(document["simulation_state"], target, SMITH)
    assert not done.refused, done.lines
    return reduce(document, done.changes)[0], done.lines


def test_a_blade_is_improved_by_a_tier_for_its_materials_and_coin() -> None:
    document = _document()
    before = _rows(document, "item:test-blade")[0]
    after, lines = _improve(document)
    # Priced as the seller prices (a region's or seller's factor), by the tier; its place in its band up an eighth,
    # its rows made again: a new instance, worn where the old one was (gear-and-items.md sections 3 and 4).
    assert lines[0].startswith("Orik Stonewake works on your Test Blade for ") and ": it is tier 1 now (" in lines[0]
    blade = _rows(after, "item:test-blade")[0]
    assert blade["gear"]["tiers"] == 1 and blade["item_id"] != before["item_id"]
    assert row_for(blade["gear"], 5)["damage_max"] > row_for(before["gear"], 5)["damage_max"]
    assert _worn(after)["main_hand"] == blade["item_id"]
    assert _rows(after, "item:aether-shard")[0]["qty"] == 1
    again = buy(after["simulation_state"], blade["item_id"], SMITH)  # naming the blade finds who improves it
    assert again.refused and again.lines == ["Orik Stonewake needs 2 × Aether Shard for that."]


def test_no_tier_beyond_the_recipe_or_the_levels_budget() -> None:
    # At the top of its band already (a legendary "+3": gear-and-items.md section 4), nothing a tier could add.
    top_of_band = _document(blade={**BLADE, "rarity": "legendary", "name": "Test Blade +3"})
    low = buy(top_of_band["simulation_state"], OFFER, SMITH)
    assert low.refused and low.lines == ["The Test Blade +3 is as good as that work can make it."]
    assert not low.changes  # refused, and nothing paid
    document = _document()
    document["simulation_state"]["player_state"]["inventory_state"]["items"].append(
        {"item_id": "item:aether-shard-2", "definition_id": "item:aether-shard", "name": "Aether Shard", "qty": 4,
         "category": "material"})
    document, _ = reduce(document, [c.ItemAdded(item_id="item:aether-shard", name="Aether Shard", quantity=2,
                                                category="material")])
    document, _ = _improve(document)
    document, _ = _improve(document)
    blade = _rows(document, "item:test-blade")[0]
    top = buy(document["simulation_state"], blade["item_id"], SMITH)  # named: unnamed, the dagger would be chosen
    assert top.refused and top.lines == ["The Test Blade can be improved no further."]


def test_a_kit_weapon_is_improved_as_the_kind_it_is() -> None:
    # The kit's Iron Dagger is a knife (gear-and-items.md section 2): improved as one, by its place in its band.
    document = _document()
    dagger = make(document["simulation_state"], "kit:iron-dagger")  # one made at the hero's level
    document, _ = reduce(document, [dagger, c.ItemEquipped(slot="main_hand", item_id=dagger.item_id)])
    after, lines = _improve(document)  # the wielded weapon, improved
    assert "Iron Dagger" in lines[0] and ": it is tier 1 now (" in lines[0]
    (improved,) = [row for row in _rows(after, "kit:iron-dagger") if row["gear"].get("tiers")]
    assert improved["gear"]["kind"] == "knife" and improved["gear"]["tiers"] == 1
    assert _worn(after)["main_hand"] == improved["item_id"]


def test_one_of_a_stack_is_improved_and_the_rest_left_as_they_were() -> None:
    document = _document(blades=2)
    before = _rows(document, "item:test-blade")[0]
    after, _ = _improve(document)
    rows = {row["item_id"]: row for row in _rows(after, "item:test-blade")}
    assert rows[before["item_id"]]["qty"] == 1 and rows[before["item_id"]]["gear"] == before["gear"]
    (new,) = [row for item_id, row in rows.items() if item_id != before["item_id"]]
    assert new["qty"] == 1 and new["gear"]["tiers"] == 1 and _worn(after)["main_hand"] == new["item_id"]


def test_a_tier_always_changes_a_number_or_is_not_sold() -> None:
    # A new hero's kit dagger at level 1: an eighth of the knife's narrow band changes nothing, so the work goes on to
    # the next place where a number changes, as one tier (the review: three tiers paid for nothing).
    document = _document(level=1)
    dagger = make(document["simulation_state"], "kit:iron-dagger")
    document, _ = reduce(document, [dagger, c.ItemEquipped(slot="main_hand", item_id=dagger.item_id)])
    before = _rows(document, "kit:iron-dagger")[0]["gear"]
    after, lines = _improve(document)
    (improved,) = [row for row in _rows(after, "kit:iron-dagger") if row["gear"].get("tiers")]
    assert improved["gear"]["tiers"] == 1 and improved["gear"]["table"] != before["table"]
    assert "the gain shows" not in lines[0]
    # A running campaign's dagger kept above its band (1-5 where the knife's most is 4): no tier changes it.
    floored = {**before, "floor": {"damage_min": 1, "damage_max": 5}}
    floored = {**floored, "table": [{**row, "stats": {**row["stats"], "damage_max": 5}} for row in floored["table"]]}
    document["simulation_state"]["player_state"]["inventory_state"]["items"] = [
        {**row, "gear": floored} if row["item_id"] == dagger.item_id else row
        for row in document["simulation_state"]["player_state"]["inventory_state"]["items"]]
    refused = buy(document["simulation_state"], dagger.item_id, SMITH)
    assert refused.refused and not refused.changes


def test_a_tier_changes_what_the_hero_reads_not_only_rows_below_them() -> None:
    # A level 5 hero's dagger made at level 5: an eighth changes only the rows for levels 3 and 4, which they have
    # passed; the work goes on until the row they read changes (the second review).
    document = _document(level=5)
    dagger = make(document["simulation_state"], "kit:iron-dagger")
    document, _ = reduce(document, [dagger, c.ItemEquipped(slot="main_hand", item_id=dagger.item_id)])
    before = _rows(document, "kit:iron-dagger")[0]["gear"]
    after, lines = _improve(document)
    (improved,) = [row for row in _rows(after, "kit:iron-dagger") if row["gear"].get("tiers")]
    assert row_for(improved["gear"], 5) != row_for(before, 5) and "the gain shows" not in lines[0]
