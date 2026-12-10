"""How common creatures are, and what they are doing (docs/rpg/design/enemies.md, step 2): ``compose_encounter``'s
choosing order and weights, a quiet place, the contexts in a fight, a site's rooms and its ending, a site's kind, and
the version-32 upgrade."""
from __future__ import annotations

import copy
from collections import Counter

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.exploration import build_site, site_ending
from app.apps.rpg.session.upgrades.site_ecology import upgrade_site_ecology
from tests.unit.rpg.test_enemy_habitats import _BASE, BAT, BEAR, WOLF, _document, _sim

COMMON = {**WOLF, "definition_id": "creature:common", "name": "Common", "encounter_weight": 10}
RARE = {**WOLF, "definition_id": "creature:rare", "name": "Rare", "encounter_weight": 1}
HUGE = {**BAT, "definition_id": "creature:huge", "name": "Huge", "level": 9, "hp": 47}  # far over a level-1 budget


def _compose(document: dict, place: str, key: int, **kwargs) -> dict | None:
    return ecology.compose_encounter(_sim(document), place=place, purpose="test", seed_key=str(key), **kwargs)


def _first(encounter: dict | None) -> str:
    return encounter["members"][0]["definition_id"] if encounter else ""


def test_a_creature_is_met_only_where_it_lives_and_never_from_another_habitat() -> None:
    cave = _document(WOLF, BAT, here="loc:cave")
    assert {_first(_compose(cave, "loc:cave", key)) for key in range(20)} == {"creature:bat"}  # the cave's own first
    assert {_first(_compose(cave, "loc:wood", key)) for key in range(20)} == {"creature:wolf"}
    assert _compose(cave, "loc:waste", 1) is None  # nothing lives in the snow: quiet


def test_a_very_rare_creature_is_met_far_less_often_than_a_common_one() -> None:
    document = _document(COMMON, RARE)
    met = Counter(_first(_compose(document, "loc:wood", key)) for key in range(300))
    assert met["creature:common"] > 5 * met["creature:rare"] > 0


def test_nothing_that_fits_means_the_nearest_within_one_ranks_step_else_quiet() -> None:
    near = {**BAT, "definition_id": "creature:near", "name": "Near", "level": 3, "hp": 20}  # 1.2 x a level-1 budget
    assert _first(_compose(_document(near, here="loc:cave"), "loc:cave", 1)) == "creature:near"
    assert _compose(_document(HUGE, WOLF, here="loc:cave"), "loc:cave", 1) is None  # never the forest's wolf


def test_a_named_creature_that_lives_here_comes_first_whatever_the_budget() -> None:
    document = _document(HUGE, here="loc:cave")
    assert _first(_compose(document, "loc:cave", 1, named="creature:huge")) == "creature:huge"
    assert _compose(document, "loc:wood", 1, named="creature:huge") is None


def test_what_a_creature_is_doing_follows_the_place_and_the_creature() -> None:
    document = _document(WOLF, {**BEAR, "behaviour": "guards"})
    sim = _sim(document)
    contexts = Counter(_compose(document, "loc:wood", key, named="creature:wolf")["context"] for key in range(200))
    assert set(contexts) == {"hunting", "passing"} and 20 < contexts["passing"] < 70  # 1 in 5 in the open
    assert _compose(document, "loc:wood", 1, named="creature:cave-bear")["context"] == "defending"  # it guards
    scavenger = {**WOLF, "kind": "beast", "habitats": {"terrains": ["road"], "site_kinds": []}}
    assert ecology.encounter_context(sim, "loc:road", scavenger, [{}], None) == "scavenging"


def _met(document: dict, context: str, creature: dict = WOLF, **kwargs):
    encounter = {"members": [{"definition_id": creature["definition_id"], "level": 1}], "context": context}
    return fight(_sim(document), action="confront", turn_key="0", encounter=encounter, **kwargs)


def test_passing_creatures_are_let_pass_with_no_roll_and_nothing_won() -> None:
    document = _document(WOLF, here="loc:wood")
    met = _met(document, "passing")
    assert "The Wolf is passing by." in met.lines
    # Nothing bars the way of a creature only passing by: the opening line says so.
    assert "The Wolf crosses your path: let it pass, or fight." in met.lines
    assert not any("bars your way" in line for line in met.lines)
    document, _ = reduce(document, met.changes)
    gone = fight(_sim(document), action="flee", turn_key="1")
    assert gone.ended == "let_pass" and gone.report["combat_state"]["ended_reason"] == "let_pass"
    assert not gone.report["parting_blows"] and not gone.report.get("rolls")
    assert gone.lines[-1] == "You let the Wolf pass and go on your way; no blow was struck."
    assert not any(change.type in {"experience_gained", "item_added"} for change in gone.changes)
    # Sneaking past or talking to it needs no roll either: it is let pass the same way.
    for action in ("sneak", "parley"):
        crept = fight(_sim(document), action=action, parley="persuade", turn_key="1")
        assert crept.ended == "let_pass" and not crept.report.get("rolls"), action


def test_scavengers_are_driven_off_without_speech_and_defenders_never_flee() -> None:
    document = _document(WOLF, here="loc:wood")
    met = _met(document, "scavenging")
    document, _ = reduce(document, met.changes)
    for key in range(30):
        turn = fight(_sim(document), action="parley", parley="intimidate", turn_key=f"t{key}")
        assert not turn.refused  # no speech needed
        if turn.ended:
            assert turn.ended == "talked_down"
            break
    from app.apps.rpg.rules.combat.fight import _flee_share

    assert _flee_share({"context": "scavenging"}) == 0.5
    assert _flee_share({"context": "defending", "behaviour": "flees_when_hurt"}) is None
    assert _flee_share({"behaviour": "flees_when_hurt"}) == 0.3 and _flee_share({}) is None


def test_a_defender_lets_the_hero_walk_away_unpursued() -> None:
    document = _document(WOLF, here="loc:wood")
    met = _met(document, "defending")
    document, _ = reduce(document, met.changes)
    fled = fight(_sim(document), action="flee", turn_key="1")
    assert fled.ended == "fled" and fled.report["parting_blows"] == []


def test_a_named_creature_comes_in_the_encounter_composed_for_it() -> None:
    contexts = {fight(_sim(_document(WOLF, here="loc:wood")), action="attack", target_ref="wolf", turn_key=str(key))
                .report["combat_state"]["participants"]["enemy:creature-wolf:1"].get("context") for key in range(30)}
    assert contexts == {"hunting", "passing"}


def _site_document(*creatures: dict) -> dict:
    document = _document(*creatures, here="loc:wood")
    document["simulation_state"]["world_model"]["locations"]["gm:hollow"] = {
        "name": "The Hollow", "region_id": "region:vale", "land": {"kind": "site", "site": "cave", "terrain": "temperate"},
        "hidden": True}
    return document


def test_a_sites_rooms_keep_their_encounters_and_end_with_its_named_boss() -> None:
    sim = _sim(_site_document(BAT, BEAR))
    rooms = build_site(sim, "gm:hollow", [{"name": "In"}, {"name": "Deep"}, {"name": "End"}], boss_id="creature:cave-bear")
    assert all(room["encounter"]["members"][0]["definition_id"] in {"creature:bat", "creature:cave-bear"}
               for room in rooms[:-1] if room.get("encounter"))
    boss = rooms[-1]["encounter"]["members"][0]
    assert {key: boss[key] for key in ("definition_id", "level", "rank")} == {
        "definition_id": "creature:cave-bear", "level": 1, "rank": "boss"}
    assert len(boss["affixes"]) == 1 and rooms[-1]["encounter"]["context"] == "defending"  # a boss's one (8)


def test_with_no_boss_named_a_site_ends_with_its_most_met_family_raised_else_a_person_or_a_trap() -> None:
    sim = _sim(_site_document({**BAT, "group": "swarm"}))
    ending = site_ending(sim, "gm:hollow", kind="cave", boss_id="", met=[{"members": [{"definition_id": "creature:bat"}]}])
    boss = ending["encounter"]["members"][0]
    assert {key: boss[key] for key in ("definition_id", "level", "rank")} == {
        "definition_id": "creature:bat", "level": 1, "rank": "boss"}
    empty = _sim(_site_document())
    assert site_ending(empty, "gm:hollow", kind="camp", boss_id="", met=[])["encounter"]["people"][0]["rank"] == "hardy"
    assert site_ending(empty, "gm:hollow", kind="cave", boss_id="", met=[])["hazard"]["final"] is True


def test_a_boss_too_strong_for_the_allowance_is_not_the_ending_unless_it_is_the_regions_master() -> None:
    document = _site_document(HUGE)
    assert "encounter" not in site_ending(_sim(document), "gm:hollow", kind="cave", boss_id="creature:huge", met=[])
    document["simulation_state"]["world_model"]["region_play"] = {
        "region:vale": {"master": {"creature": "creature:huge", "lair": "gm:hollow"}}}
    ending = site_ending(_sim(document), "gm:hollow", kind="lair", boss_id="creature:huge", met=[])
    assert ending["encounter"]["members"][0]["rank"] == "boss"


def test_an_invented_site_gets_its_kind_from_its_theme_and_the_atlas_word_in_its_ground() -> None:
    from app.apps.rpg.rules.inventions import _invent

    document = _document(BAT, here="loc:wood")
    folded = _invent(document, {"family": "place", "name": "Rootfall Hollow", "description": "A hollow.",
                                "hidden": True, "play": {"roads": [{"to": "loc:wood"}]},
                                "site": {"theme": "an old burial crypt", "rooms": [{"name": "Gate"}]}}, limited=False)
    added = folded.changes[0]
    assert added.play["site"]["kind"] == "crypt" and added.row["land"]["site"] == "dungeon"


def test_the_upgrade_gives_weights_companies_and_sites_kinds_and_keeps_built_rooms() -> None:
    document = _document({**_BASE, "definition_id": "creature:rat", "name": "Rat", "tags": ["swarms the cellars"]})
    sim = document["simulation_state"]
    sim["world_model"]["locations"]["gm:pit"] = {"name": "The Pit", "region_id": "region:vale", "land": {"terrain": "temperate"}}
    sim["lore_layer"] = {"entries": {"gm:pit": {"family": "place", "name": "The Pit", "play": {"site": {
        "theme": "a flooded mine shaft", "rooms": [{"id": "gm:pit:room-1", "creature_id": "creature:rat"}]}}}}}
    upgraded = upgrade_site_ecology(copy.deepcopy(document))
    rat = upgraded["simulation_state"]["campaign_mechanics"]["creatures"]["creature:rat"]
    assert (rat["encounter_weight"], rat["group"], rat["companions"]) == (6, "swarm", [])
    site = upgraded["simulation_state"]["lore_layer"]["entries"]["gm:pit"]["play"]["site"]
    assert site["kind"] == "mine" and site["rooms"][0]["creature_id"] == "creature:rat"
    assert upgraded["simulation_state"]["world_model"]["locations"]["gm:pit"]["land"]["site"] == "mine"
    assert upgrade_site_ecology(copy.deepcopy(upgraded)) == upgraded


def test_the_upgrade_groups_a_creature_by_the_kind_its_words_name() -> None:
    document = _document({**_BASE, "definition_id": "creature:wolf", "name": "Wolf", "tags": ["grey"]})
    upgraded = upgrade_site_ecology(copy.deepcopy(document))
    wolf = upgraded["simulation_state"]["campaign_mechanics"]["creatures"]["creature:wolf"]
    assert wolf["group"] == "pack"


def test_a_swift_creature_passing_by_leaves_the_hero_the_first_move() -> None:
    encounter = {"members": [{"definition_id": "creature:wolf", "level": 1, "rank": "elder", "affixes": ["swift"]}]}
    passing = fight(_sim(_document(WOLF)), action="confront", turn_key="0", encounter={**encounter, "context": "passing"})
    assert passing.report["combat_state"]["initiative_order"][0]["actor_id"] == "player"
    assert not passing.report["combat_state"]["combat_log"]
    defending = fight(_sim(_document(WOLF)), action="confront", turn_key="0",
                      encounter={**encounter, "context": "defending"})
    assert defending.report["combat_state"]["combat_log"]  # swift: it strikes first otherwise
