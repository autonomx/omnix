"""Drops, bosses and the bestiary (docs/rpg/design/enemies.md, step 5): a kind's drop definitions and what a rank
leaves, a boss's phase, entrance and wounds kept where it stands, a region's master gone and its region calm, what the
bestiary learns and shows, and the version-42 upgrade."""
from __future__ import annotations

import copy

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import EcologyAdvanced, ItemAdded, PurseChanged
from app.apps.rpg.rules import ecology, loot
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.checks import check
from tests.support.rpg_fights import fight
from app.apps.rpg.session.upgrades.loot import upgrade_loot
from tests.unit.rpg.test_enemy_habitats import _BASE, WOLF, _document, _sim

# Easy to fell in a turn, and harmless.
FRAIL = {**WOLF, "kind": "beast", "hp": 1, "defense": 1, "damage_min": 1, "damage_max": 1, "accuracy_bonus": -20}
BANDIT = {**_BASE, "definition_id": "creature:bandit", "name": "Bandit", "kind": "humanoid", "hp": 1, "defense": 1,
          "accuracy_bonus": -20, "habitats": {"terrains": ["forest"], "site_kinds": []}}


def _with_drops(document: dict) -> dict:
    sim = _sim(document)
    sim["world_model"]["item_definitions"] = loot.all_drop_definitions(sim["campaign_mechanics"]["creatures"])
    return document


def _always(key: str) -> float:
    return 0.01


def _never(key: str) -> float:
    return 1.0


def test_a_kinds_parts_are_defined_as_drops_beside_the_worlds_items() -> None:
    rows = loot.drop_definitions("creature:wolf", {**WOLF, "kind": "beast", "level": 3})
    assert set(rows) == {"item:drop:wolf:fang", "item:drop:wolf:pelt", "item:drop:wolf:meat",
                         "item:drop:wolf:fang:fine", "item:drop:wolf:fang:flawless"}
    pelt = rows["item:drop:wolf:pelt"]
    assert (pelt["name"], pelt["loot"], pelt["origin"], pelt["price"]) == ("Wolf Pelt", "material", "drop", {"copper": 2})
    assert rows["item:drop:wolf:fang:flawless"]["rarity"] == "rare"
    assert loot.drop_definitions("creature:bandit", BANDIT) == {}  # people carry coin, not parts
    # A creature its lore names all of leaves one of them's parts (the playtest: "Glass Wasps Gears").
    of_many = loot.drop_definitions("creature:wasp", {"name": "Glass Wasps", "kind": "beast", "level": 1})
    assert {row["name"].partition(" Pelt")[0] for row in of_many.values() if row["rarity"] == "common"} & {"Glass Wasp"}
    # One of a kind is named with "the", which its parts are not ("Fine The Pulse-Sleeper Eye").
    of_one = loot.drop_definitions("creature:sleeper", {"name": "The Pit Sleeper", "kind": "beast", "level": 1})
    assert of_one and not any("The " in row["name"] for row in of_one.values())


def test_what_a_creature_leaves_follows_its_rank() -> None:
    wolf = {**WOLF, "kind": "beast"}
    assert loot.dropped("creature:wolf", wolf, "normal", _never) == ([], 0)
    every, _ = loot.dropped("creature:wolf", wolf, "normal", _always)
    assert [item for item, _ in every] == ["item:drop:wolf:fang", "item:drop:wolf:pelt", "item:drop:wolf:meat"]
    half = loot.dropped("creature:wolf", wolf, "young", lambda key: 0.3)[0]
    assert half == []  # a young creature's odds are halved (0.25)
    champion = [item for item, _ in loot.dropped("creature:wolf", wolf, "champion", _never)[0]]
    assert champion == ["item:drop:wolf:fang:fine"]  # one sure fine part
    boss = [item for item, _ in loot.dropped("creature:wolf", {**wolf, "signature": "item:crown"}, "boss", _never)[0]]
    assert boss == ["item:drop:wolf:fang:flawless", "item:crown"]
    assert loot.dropped("creature:bandit", BANDIT, "normal", _always)[1] == 2  # coin, by level
    assert loot.dropped("creature:bandit", BANDIT, "normal", _always, level=3)[1] == 6  # the level it was met at
    authored = {**wolf, "loot": [{"item_id": "item:tail", "chance": 0.5, "quantity": 2}]}
    assert loot.dropped("creature:wolf", authored, "normal", lambda key: 0.4 if key == "0" else 1.0)[0] == [
        ("item:tail", 2)]  # an author's drop, on its own roll as before


def _won(document: dict, creature: str = "creature:wolf", rank: str = "normal", key: str = "", level: int = 1,
         **kwargs):
    member = {"definition_id": creature, "level": level, "rank": rank, "affixes": []}
    started = fight(_sim(document), action="confront", turn_key=f"{key}1",
                    encounter={"members": [member], "context": ""})
    document, _ = reduce(document, started.changes)
    for blow in range(8):  # a foe has twice its health (action-points.md, 6)
        turn = fight(_sim(document), action="attack", turn_key=f"{key}2:{blow}", **kwargs)
        document, _ = reduce(document, turn.changes)
        if turn.ended or kwargs:
            break
    return document, started, turn


def test_a_won_fight_pays_the_kinds_drops_and_the_bestiary_notes_it() -> None:
    document = _with_drops(_document(FRAIL))
    document, started, turn = _won(document)
    assert turn.ended == "victory"
    met = next(change for change in started.changes if isinstance(change, EcologyAdvanced))
    assert met.bestiary == {"creature:wolf": {"met": 1, "rank": "normal", "region": "region:vale",
                                              "terrain": "forest"}}
    taken = [change.name for change in turn.changes if isinstance(change, ItemAdded)]
    entry = _sim(document)["ecology"]["bestiary"]["creature:wolf"]
    assert entry["met"] == entry["beaten"] == 1 and entry["drops"] == taken
    assert all(name.startswith("Wolf ") for name in taken)
    # named as the fight named it: the playtest's "You take the gear from Lesser Resonance-Bound Skeleton."
    from app.apps.rpg.rules.combat.spoils import spoils

    beaten = copy.deepcopy(started.report["combat_state"])
    for row in beaten["participants"].values():
        row["hp"] = 0 if row.get("side") == "enemy" else row.get("hp")
    told = [line for seed in range(30) for line in spoils(_sim(document), {**beaten, "encounter_id": f"e{seed}"})[1]
            if " from " in line]
    assert told and all(" from the Wolf" in line for line in told)


def test_people_of_a_kind_that_carries_coin_leave_it() -> None:
    document = _document(BANDIT)
    paid = [change.delta_copper for seed in range(12)
            for change in _won(copy.deepcopy(document), "creature:bandit", key=f"s{seed}:")[2].changes
            if isinstance(change, PurseChanged) and change.reason == "loot"]
    assert paid and set(paid) == {2}  # on its chance, 2 copper a level
    from app.apps.rpg.rules.combat.spoils import spoils

    higher = _document({**BANDIT, "levels": {"low": 1, "high": 5}})
    member = {"definition_id": "creature:bandit", "level": 3, "rank": "normal", "affixes": []}
    paid = []
    for seed in range(40):
        started = fight(_sim(higher), action="confront", turn_key=f"s{seed}", encounter={"members": [member]})
        combat = copy.deepcopy(started.report["combat_state"])
        for row in combat["participants"].values():
            row["hp"] = 0 if row.get("side") == "enemy" else row.get("hp")
        paid += [change.delta_copper for change in spoils(_sim(higher), combat)[0]
                 if isinstance(change, PurseChanged) and change.reason == "loot"]
    assert paid and set(paid) == {6}  # met at level 3: its level met, not its written one


def test_a_boss_raised_by_code_gets_a_phase_its_entrance_and_keeps_its_wounds_where_it_stands() -> None:
    lone = {**WOLF, "kind": "beast", "group": "solitary", "hp": 40, "entrance": "The old wolf bares its teeth."}
    document = _document(lone)
    member = {"definition_id": "creature:wolf", "level": 1, "rank": "boss", "affixes": []}
    turn = fight(_sim(document), action="confront", turn_key="1", encounter={"members": [member], "context": ""})
    boss = turn.report["combat_state"]["participants"]["enemy:creature-wolf:1"]
    assert boss["phases"] == [{"at": 0.5, "defense_bonus": 2}]  # alone by habit: it stands harder
    assert boss["left_key"] == "at:loc:wood" and boss["recovers"] == 0.5
    assert "The old wolf bares its teeth." in turn.lines
    # Wounded, then left: met again where it stands, it has regained half of what it lost, not all of it.
    wounded, _ = reduce(copy.deepcopy(document), turn.changes)
    combat = _sim(wounded)["combat_state"]
    combat["participants"]["enemy:creature-wolf:1"]["hp"] = 20
    for key in range(1, 40):
        left = fight(_sim(wounded), action="flee", turn_key=f"flee{key}")
        wounded, _ = reduce(wounded, left.changes)
        if not _sim(wounded)["combat_state"].get("active"):
            break
    whole = boss["max_hp"]
    assert _sim(wounded)["combat_state"]["left"] == {"at:loc:wood": 20 + round(0.5 * (whole - 20))}
    again = fight(_sim(wounded), action="confront", turn_key="2", encounter={"members": [member], "context": ""})
    assert again.report["combat_state"]["participants"]["enemy:creature-wolf:1"]["hp"] == 20 + round(0.5 * (whole - 20))
    pack = _document({**lone, "group": "pack"})
    turn = fight(_sim(pack), action="confront", turn_key="1", encounter={"members": [member], "context": ""})
    assert turn.report["combat_state"]["participants"]["enemy:creature-wolf:1"]["phases"] == [
        {"at": 0.5, "calls_ally": True}]


def test_a_boss_left_and_met_again_five_times_keeps_the_health_the_rule_says() -> None:
    """Its health is doubled as it is met and kept as the fight has it: never doubled twice (action-points.md, 10)."""
    document = _document({**WOLF, "kind": "beast", "group": "solitary", "hp": 41})
    written = copy.deepcopy(_sim(document)["campaign_mechanics"]["creatures"])
    member = {"definition_id": "creature:wolf", "level": 1, "rank": "boss", "affixes": []}
    expected, whole = None, None
    for meeting in range(5):
        turn = fight(_sim(document), action="confront", turn_key=f"m{meeting}", encounter={"members": [member], "context": ""})
        document, _ = reduce(document, turn.changes)
        foe = _sim(document)["combat_state"]["participants"]["enemy:creature-wolf:1"]
        whole = whole or foe["max_hp"]
        assert foe["max_hp"] == whole and foe["hp"] == (whole if expected is None else expected)
        foe["hp"] -= 7  # struck, and an odd number of it
        struck = foe["hp"]
        for key in range(60):
            left = fight(_sim(document), action="flee", turn_key=f"flee{meeting}:{key}")
            document, _ = reduce(document, left.changes)
            if not _sim(document)["combat_state"].get("active"):
                break
            foe = _sim(document)["combat_state"]["participants"]["enemy:creature-wolf:1"]
        expected = struck + (whole - struck + 1) // 2  # half of what it lost, rounded up
        assert _sim(document)["combat_state"]["left"] == {"at:loc:wood": expected}
    assert _sim(document)["campaign_mechanics"]["creatures"] == written


def test_a_fallen_master_is_gone_and_its_region_is_calm_for_twenty_days() -> None:
    document = _with_drops(_document({**FRAIL, "levels": {"low": 1, "high": 6}}))
    sim = _sim(document)
    sim["world_model"]["region_play"] = {"region:vale": {"danger": {"low": 3, "high": 5},
                                                         "master": {"creature": "creature:wolf", "lair": "loc:cave"}}}
    document, _, turn = _won(document)
    calm = next(change.calm for change in turn.changes if isinstance(change, EcologyAdvanced) and change.calm)
    assert calm["region"] == "region:vale" and calm["master"] == "creature:wolf"
    sim = _sim(document)
    assert ecology.master_beaten(sim, "creature:wolf") and ecology.calm_here(sim, "loc:wood")
    import random

    other = {**FRAIL, "definition_id": "creature:other", "levels": {"low": 1, "high": 9}}
    assert {ecology.level_for(sim, other, "loc:wood", random.Random(seed)) for seed in range(20)} == {3}
    refused = fight(sim, action="attack", target_ref="creature:wolf", turn_key="9")
    assert refused.refused and "gone" in refused.lines[0]


def test_a_weakness_is_learned_from_a_blow_a_check_or_the_clue_never_a_phase_alone() -> None:
    weak = {**FRAIL, "hp": 30, "vulnerabilities": [{"trigger_tag": "fire", "aliases": ["fire"], "condition": "stunned",
                                                    "duration_turns": 1, "magnitude": 1}]}
    document = _document(weak)
    member = {"definition_id": "creature:wolf", "level": 1, "rank": "normal", "affixes": []}
    started = fight(_sim(document), action="confront", turn_key="1", encounter={"members": [member], "context": ""})
    document, _ = reduce(document, started.changes)
    struck = fight(_sim(document), action="attack", turn_key="2", weakness="fire")
    notes = [change.bestiary for change in struck.changes if isinstance(change, EcologyAdvanced)]
    assert {"creature:wolf": {"learned": "fire"}} in notes
    clue = fight(_sim(document), action="ability", turn_key="3", ability=FightEffect(reveals="weakness"),
                 ability_name="Know Their Weakness")
    assert "You know this kind of foe: its weakness is fire." in clue.lines
    assert any(change.bestiary == {"creature:wolf": {"learned": "fire"}} for change in clue.changes
               if isinstance(change, EcologyAdvanced))
    plain = fight(_sim(document), action="defend", turn_key="4")
    assert not any(change.bestiary.get("creature:wolf", {}).get("learned") for change in plain.changes
                   if isinstance(change, EcologyAdvanced))
    recalled = check(_sim(_document(weak)), "recall_lore", "creature:wolf", turn_key="5", difficulty=1)
    assert any(isinstance(change, EcologyAdvanced) and change.bestiary == {"creature:wolf": {"learned": "fire"}}
               for change in recalled.changes)


def test_the_play_screen_shows_the_bestiary_without_numbers_and_only_what_was_met() -> None:
    document = _with_drops(_document(FRAIL, {**BANDIT, "hp": 5}))
    assert player_session_view(document)["bestiary"] == []
    document, _, _ = _won(document)
    view = player_session_view(document)
    assert [row["name"] for row in view["bestiary"]] == ["Wolf"]
    row = view["bestiary"][0]
    assert row["regions"] == ["Vale"] and row["terrains"] == ["forest"] and row["beaten"] == 1
    assert not {"hp", "defense", "level", "habitats", "damage_max"} & set(row)
    assert "ecology" not in view["simulation_state"] and "campaign_mechanics" not in view["simulation_state"]


def test_an_invented_creatures_drops_are_defined_when_it_is_folded_in() -> None:
    from app.apps.rpg.foundation.state.changes import InventionAdded

    document = _document()
    drops = loot.drop_definitions("gm:creature:hound", {"name": "Ash Hound", "level": 2})
    change = InventionAdded(entry_id="gm:creature:hound", family="creature", name="Ash Hound", row={"name": "Ash Hound"},
                            play={"combat": {"name": "Ash Hound", "level": 2}, "item_definitions": drops})
    document, _ = reduce(document, [change])
    assert set(_sim(document)["world_model"]["item_definitions"]) == set(drops)


def test_the_upgrade_defines_every_creatures_drops_and_starts_an_empty_bestiary() -> None:
    document = _document(WOLF, BANDIT)
    _sim(document)["world_model"]["item_definitions"] = {"item:drop:wolf:pelt": {"name": "Kept"}}
    upgraded = upgrade_loot(copy.deepcopy(document))
    definitions = _sim(upgraded)["world_model"]["item_definitions"]
    assert definitions["item:drop:wolf:pelt"] == {"name": "Kept"} and "item:drop:wolf:fang" in definitions
    assert _sim(upgraded)["ecology"] == {"bestiary": {}, "calm": {}}
    assert upgrade_loot(copy.deepcopy(upgraded)) == upgraded
