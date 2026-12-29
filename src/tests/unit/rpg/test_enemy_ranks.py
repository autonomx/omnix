"""Ranks, affixes, champions and an encounter's experience (docs/rpg/design/enemies.md, step 4): a rank's part of the
range and its numbers, the seeded rolls, what a rank changes of fleeing, the champion's roll, name and record, the
experience an encounter pays, and the version-41 upgrade."""
from __future__ import annotations

import copy
import random
from collections import Counter

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import EcologyAdvanced
from app.apps.rpg.rules import ecology, ranks
from app.apps.rpg.rules.combat import others
from tests.support.rpg_fights import fight
from app.apps.rpg.session.upgrades.ranks import upgrade_ranks
from tests.unit.rpg.test_enemy_habitats import WOLF, _document, _sim

LEVELLED = {**WOLF, "kind": "beast", "archetype": "striker", "levels": {"low": 1, "high": 6}}


def test_a_ranks_part_of_the_range() -> None:
    assert ranks.rank_levels("young", 2, 7) == (2, 3)  # the lowest third
    assert ranks.rank_levels("elder", 2, 7) == (5, 7)  # the upper half
    assert ranks.rank_levels("alpha", 2, 7) == (7, 7)
    assert ranks.rank_levels("champion", 2, 7) == (7, 9)  # the top, up to two above
    assert ranks.rank_levels("young", 3, 4) == (3, 4)  # a part with no level: the whole range


def test_ranks_are_rolled_young_normal_elder_and_a_swarm_has_no_elder() -> None:
    rolled = Counter(ranks.rolled_rank(random.Random(seed)) for seed in range(2000))
    assert 400 < rolled["young"] < 600 and 1000 < rolled["normal"] < 1200 and 300 < rolled["elder"] < 500
    assert "elder" not in {ranks.rolled_rank(random.Random(seed), "swarm") for seed in range(200)}


def test_a_rank_and_its_affixes_change_the_numbers() -> None:
    base = {"hp": 20, "damage_min": 2, "damage_max": 6, "accuracy_bonus": 1, "armor": 0, "initiative_bonus": 0,
            "xp_value": 60}
    elder = ranks.ranked(base, "elder")
    assert (elder["hp"], elder["damage_max"], elder["accuracy_bonus"], elder["xp_value"]) == (26, 7, 2, 90)
    young = ranks.ranked(base, "young")
    assert (young["hp"], young["damage_min"], young["xp_value"]) == (14, 1, 30)
    boss = ranks.ranked(base, "boss", ("armoured", "tough", "swift"))  # x2 health, then tough's x1.3; armour +1
    assert (boss["hp"], boss["armor"], boss["initiative_bonus"], boss["damage_max"]) == (52, 1, 3, 7)


def test_a_rank_is_shown_in_the_name_with_its_kinds_words() -> None:
    assert ranks.rank_name("Wolf", "young", "beast") == "Young Wolf"
    assert ranks.rank_name("Bandit", "elder", "humanoid") == "Veteran Bandit"
    assert ranks.rank_name("Wight", "alpha", "undead") == "Lord Wight"
    assert ranks.rank_name("The Hushed Choir", "elder", "undead").endswith(" Hushed Choir")  # not "Greater The Hushed"
    assert ranks.rank_name("Wolf", "normal", "beast") == ranks.rank_name("Wolf", "boss", "beast") == "Wolf"


def test_affixes_never_repeat_a_creatures_nature_and_ward_only_against_a_material() -> None:
    caller = {"behaviour": "calls_allies"}
    picked = {affix for seed in range(200) for affix in ranks.rolled_affixes(random.Random(seed), "boss", caller)}
    assert "rallying" not in picked and "warded" not in picked  # no weapon of a material: nothing to ward
    warded = {affix for seed in range(200)
              for affix in ranks.rolled_affixes(random.Random(seed), "boss", {}, material="silver")}
    assert "warded" in warded
    assert all(len(ranks.rolled_affixes(random.Random(seed), "champion", {})) == 1 for seed in range(20))
    elders = Counter(len(ranks.rolled_affixes(random.Random(seed), "elder", {})) for seed in range(300))
    assert set(elders) == {0, 1} and 60 < elders[1] < 140  # one in three


def _composed(document: dict, key: int, **kwargs) -> dict:
    return ecology.compose_encounter(_sim(document), place="loc:wood", purpose="test", seed_key=str(key), **kwargs)


def test_an_encounters_creature_has_a_rank_lowered_to_fit_and_an_authors_rank_stands() -> None:
    document = _document(LEVELLED)
    met = Counter(_composed(document, key)["members"][0]["rank"] for key in range(200))
    assert set(met) <= {"young", "normal", "elder"} and met["young"] and met["normal"]
    _sim(document)["campaign_mechanics"]["creatures"]["creature:wolf"]["rank"] = "elder"
    assert _composed(document, 1) is None  # an elder's levels are past a level-1 hero's reach: quiet
    _sim(document)["player_state"]["level"] = 4
    assert {_composed(document, key)["members"][0]["rank"] for key in range(30)} == {"elder"}
    tough = _document({**LEVELLED, "hp": 21})  # twice the middle of its band: an elder never fits a level-1 budget
    assert "elder" not in {_composed(tough, key)["members"][0]["rank"] for key in range(100)}


@pytest.mark.parametrize(("rank", "share"), [("young", 0.5), ("normal", 0.3), ("elder", 0.15), ("alpha", None),
                                             ("champion", None)])
def test_a_rank_moves_only_when_a_creature_that_flees_does(rank: str, share: float | None) -> None:
    actor = {"behaviour": "flees_when_hurt", "rank": rank}
    assert others.flee_below(actor) == share
    assert others.flee_below({**actor, "context": "defending"}) is None  # what it is doing comes first
    assert others.flee_below({**actor, "context": "scavenging"}) == 0.5
    assert others.flee_below({"behaviour": "fights", "rank": rank}) is None  # no rank gives it a flight


def test_an_encounter_pays_as_one_capped_with_a_champions_own_outside() -> None:
    normal = {"xp_value": 40, "rank": "normal"}
    assert ranks.encounter_experience([normal], 3) == 40
    assert ranks.encounter_experience([normal, normal], 3) == 68  # two: x0.85
    assert ranks.encounter_experience([normal] * 4, 1) == 75  # 112, capped at 75 a level
    assert ranks.encounter_experience([normal, normal, {"xp_value": 300, "rank": "champion"}], 1) == 68 + 300


def _always_a_champion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ranks, "CHAMPION_ODDS", 1)


def test_a_wild_encounter_may_be_a_champions_named_from_its_list_then_by_code(monkeypatch) -> None:
    _always_a_champion(monkeypatch)
    document = _document({**LEVELLED, "champion_names": ["Greyfang"]})
    met = ecology.compose_encounter(_sim(document), place="loc:wood", purpose="road", seed_key="1")["members"][0]
    assert met["rank"] == "champion" and met["name"] == "Greyfang" and len(met["affixes"]) == 1
    # The hero's level + 2 (3) within the top of its range and two above (6 to 8), lowered to fit twice the budget.
    assert met["level"] <= 6 and ecology.member_cost(_sim(document), met) <= 2 * ecology.danger_high(_sim(document))
    room = ecology.compose_encounter(_sim(document), place="loc:wood", purpose="room", seed_key="1")["members"][0]
    assert room["rank"] != "champion"  # a room's is never a champion's
    turn = fight(_sim(document), action="confront", turn_key="1",
                 encounter={"members": [met], "context": "hunting"})
    assert "Greyfang is a champion of its kind." in turn.lines  # its own name, no "the"
    assert f"Greyfang is {met['affixes'][0]}." in turn.lines  # its one affix (section 8, as built)
    record = next(change for change in turn.changes if isinstance(change, EcologyAdvanced) and change.last_champion)
    assert record.name_used == "Greyfang" and record.last_champion["name"] == "Greyfang"
    document, _ = reduce(document, turn.changes)
    assert _sim(document)["ecology"]["names_used"] == {"creature:wolf": ["Greyfang"]}
    again = ecology.compose_encounter(_sim(document), place="loc:wood", purpose="road", seed_key="2")
    assert again["members"][0]["rank"] != "champion"  # never twice in a row
    _sim(document)["combat_state"]["encounter_id"] = "enc:other:9"  # another fight since
    named = ecology.compose_encounter(_sim(document), place="loc:wood", purpose="road", seed_key="3")["members"][0]
    assert named["rank"] == "champion" and named["name"].startswith("the ") and named["name"].endswith(" Wolf")


def test_no_champion_when_hostile_encounters_are_off(monkeypatch) -> None:
    _always_a_champion(monkeypatch)
    document = _document(LEVELLED)
    _sim(document)["campaign_rules"] = {"settings": {"road_encounters": "off"}}
    assert {_composed(document, key)["members"][0]["rank"] for key in range(20)} != {"champion"}
    assert all(ecology.compose_encounter(_sim(document), place="loc:wood", purpose="road", seed_key=str(key))
               ["members"][0]["rank"] != "champion" for key in range(20))


def test_a_swift_creature_acts_first_and_a_warded_one_resists_the_heros_weapon(monkeypatch) -> None:
    document = _document({**LEVELLED, "initiative_bonus": -30})
    from app.apps.rpg.rules.combat import meetings

    monkeypatch.setattr(meetings, "weapon_material", lambda simulation: "silver")
    member = {"definition_id": "creature:wolf", "level": 1, "rank": "normal", "affixes": ["swift", "warded"]}
    turn = fight(_sim(document), action="confront", turn_key="1", encounter={"members": [member], "context": ""})
    combat = turn.report["combat_state"]
    wolf = combat["participants"]["enemy:creature-wolf:1"]
    assert wolf["resists"] == ["silver"] and wolf["affixes"] == ["swift", "warded"]
    assert combat["initiative_order"][0]["actor_id"] == "enemy:creature-wolf:1"


def test_the_upgrade_makes_an_open_fights_creatures_normal_and_starts_the_record() -> None:
    document = _document(WOLF)
    _sim(document)["combat_state"] = {"active": True, "participants": {
        "player": {"actor_id": "player", "side": "party"},
        "enemy:wolf": {"actor_id": "enemy:wolf", "side": "enemy", "hp": 5},
        "keeper": {"actor_id": "keeper", "side": "enemy", "kind": "person"}}}
    upgraded = upgrade_ranks(copy.deepcopy(document))
    participants = _sim(upgraded)["combat_state"]["participants"]
    assert participants["enemy:wolf"]["rank"] == "normal" and participants["enemy:wolf"]["affixes"] == []
    assert "rank" not in participants["keeper"] and "rank" not in participants["player"]
    assert _sim(upgraded)["ecology"] == {}
    assert upgrade_ranks(copy.deepcopy(upgraded)) == upgraded


def test_a_hero_below_level_three_meets_fewer_elders() -> None:
    early = Counter(ranks.rolled_rank(random.Random(seed), hero_level=1) for seed in range(1000))
    later = Counter(ranks.rolled_rank(random.Random(seed), hero_level=3) for seed in range(1000))
    assert early["elder"] < 100 < later["elder"]  # 5 in 100 against 20 (owner, 2026-12-10)
    assert early["young"] == later["young"]  # the same one roll: only elder's share goes to normal


@pytest.mark.parametrize(("lore", "met"), [
    ("Licensed Debt Collectors", "Licensed Debt Collector"), ("Glass Wasps", "Glass Wasp"), ("Ash Wolves", "Ash Wolf"),
    ("Hedge Witches", "Hedge Witch"), ("Grave Harpies", "Grave Harpy"), ("Nullborn", "Nullborn"),
    ("Kestrel Cerberus", "Kestrel Cerberus"), ("Glass Colossus", "Glass Colossus"), ("Lone Cyclops", "Lone Cyclops")])
def test_one_of_a_creature_its_lore_names_in_the_plural_is_met_as_one(lore: str, met: str) -> None:
    from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
    from app.apps.rpg.rules.pressures import plural

    assert ranks.one_named(lore) == met
    creature = {"definition_id": "creature:it", "name": lore, "hp": 5}
    simulation = {"campaign_mechanics": {"creatures": {"creature:it": creature}}}
    enemy = instantiate_campaign_creature(simulation, "creature:it")
    assert enemy is not None and enemy["name"] == met
    named = instantiate_campaign_creature(simulation, "creature:it", rank="champion", name="Old Scars")
    assert named is not None and named["name"] == "Old Scars"  # a champion's own name stays
    assert ranks.champion_name(creature, (), ["warded"]) == (f"the Warded {met}", False)  # and code's names one of them
    if lore != met:
        assert plural(lore) == lore


def test_a_kind_named_for_its_place_is_counted_by_its_kind() -> None:
    from app.apps.rpg.rules.pressures import plural

    assert plural("Boneworm of the Haulage Road") == "Boneworms of the Haulage Road"  # not "Boneworm of the Haulage Roads"
    assert plural("Wolf") == "Wolves"
    assert plural("The Hushed Choir") == "Hushed Choirs"  # "Defeat 3 The Hushed Choirs" was a bounty's words
