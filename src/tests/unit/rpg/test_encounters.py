"""Creatures act like themselves (RQ-5.6; docs/rpg/design/encounters.md): they flee when hurt, call allies, keep
their post, strike from ambush; and a creature the world says nothing of behaves as its lore tells."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import ExperienceGained
from app.apps.rpg.genesis.worlds.published_world_setup import derived_behaviour
from app.apps.rpg.rules.combat import others
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature, one_like
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.combat.ways_out import busy_said
from tests.support.rpg_fights import whole_turn
from tests.unit.rpg.test_fight import _document

# Each easy to hit and harmless, so the fight runs long enough for the creature to show what it is.
_BASE = {"level": 1, "defense": 1, "damage_min": 1, "damage_max": 1, "accuracy_bonus": -20, "xp_value": 40,
         "rank": "normal"}  # met as written: no rank rolled (enemies.md, 8)
WOLF = {**_BASE, "definition_id": "creature:wolf", "name": "Wolf", "hp": 12, "initiative_bonus": 20,
        "behaviour": "flees_when_hurt"}
BRUTE = {**_BASE, "definition_id": "creature:brute", "name": "Brute", "hp": 12, "behaviour": "calls_allies"}
WARDEN = {**_BASE, "definition_id": "creature:warden", "name": "Warden", "hp": 400, "defense": 45,
          "initiative_bonus": 30, "behaviour": "guards"}
LURKER = {**_BASE, "definition_id": "creature:lurker", "name": "Lurker", "hp": 400, "defense": 45,
          "initiative_bonus": -30, "accuracy_bonus": 0, "behaviour": "ambushes"}


def _with(*creatures: dict) -> dict:
    document = _document()
    document["simulation_state"]["campaign_mechanics"] = {"creatures": {row["definition_id"]: row for row in creatures}}
    return document


def _play(document: dict, creature: str, *, limit: int = 80) -> tuple[dict, list]:
    turns = []
    for count in range(limit):
        turn = fight(document["simulation_state"], action="attack", target_ref=creature, turn_key=str(count))
        document, _ = reduce(document, turn.changes)
        turns.append(turn)
        if turn.ended:
            return document, turns
    raise AssertionError("the fight did not end")


def test_a_creature_that_flees_when_hurt_gets_away_and_the_fight_yields_nothing() -> None:
    document, turns = _play(_with(WOLF), "wolf")
    assert turns[-1].ended == "foe_fled"
    assert document["simulation_state"]["combat_state"]["ended_reason"] == "enemy_fled"
    assert not any(isinstance(change, ExperienceGained) for turn in turns for change in turn.changes)
    lines = [line for turn in turns for line in turn.lines]
    assert "The Wolf breaks away and flees." in lines and lines[-1] == "The fight is over; it yields you nothing."


def test_a_creature_that_calls_allies_does_once_and_its_ally_joins(monkeypatch) -> None:
    monkeypatch.setattr(others, "CALL_CHANCE", 100)  # answered, for the test (the chance is seeded, even)
    monkeypatch.setattr(others.nerve, "tested", lambda combat: [])  # both fight to the end (morale is tested apart)
    document, turns = _play(_with(BRUTE), "brute")
    joined = [line for turn in turns for line in turn.lines if "calls for help" in line]
    assert joined == ["The first Brute calls for help, and the second Brute joins the fight."]  # once, not by the ally too
    participants = document["simulation_state"]["combat_state"]["participants"]
    assert sorted(actor for actor in participants if actor.startswith("enemy:")) == ["enemy:creature-brute:1", "enemy:creature-brute:2"]
    assert turns[-1].ended == "victory"
    assert ExperienceGained(amount=68) in turns[-1].changes  # both fell: both pay, as one encounter of two (x0.85)


def test_the_ally_a_creature_calls_comes_at_its_callers_level_and_not_at_the_one_it_is_written_at() -> None:
    document = _with({**BRUTE, "level": 5, "hp": 56, "archetype": "bruiser", "rank": ""})
    simulation = document["simulation_state"]
    caller = instantiate_campaign_creature(simulation, "creature:brute", level=3, rank="elder")
    ally = one_like(simulation, caller, 2)
    ordinary = instantiate_campaign_creature(simulation, "creature:brute", level=3)
    assert (ally["level"], ally["max_hp"], ally["damage_max"]) == (3, ordinary["max_hp"], ordinary["damage_max"])
    assert ally["max_hp"] < 56 and ally["max_hp"] < caller["max_hp"]  # smaller than as written, and of no rank
    assert ally["actor_id"].endswith(":2")


def test_from_a_guardian_the_hero_walks_away_unpursued() -> None:
    document = _with(WARDEN)
    document, _, _ = whole_turn(document, action="attack", target_ref="warden", turn_key="0")
    fled = fight(document["simulation_state"], action="flee", turn_key="1")
    assert fled.ended == "fled" and fled.report["parting_blows"] == []


def test_an_ambusher_strikes_first() -> None:
    started = fight(_with(LURKER)["simulation_state"], action="attack", target_ref="lurker", turn_key="0")
    order = started.report["combat_state"]["initiative_order"]
    assert order[0]["actor_id"] == "enemy:creature-lurker:1" == started.report["earlier_turns"][0]["actor_id"]


@pytest.mark.parametrize(("name", "traits", "behaviour"), [
    ("Echo Wolf", ["mimics voices"], "flees_when_hurt"), ("Glass Wight", ["wears a stolen face"], "ambushes"),
    ("Rootbound Knight", ["obeys ancient oaths"], "guards"), ("Sky Manta", ["docile unless nesting"], "flees_when_hurt"),
    ("Hollow Archon", ["splits into conflicting versions"], "calls_allies"), ("Giant Rat", ["filthy"], "fights")])
def test_a_creature_the_world_says_nothing_of_behaves_as_its_lore_tells(name, traits, behaviour) -> None:
    assert derived_behaviour({"name": name, "traits": traits}) == behaviour


BANDIT = {**_BASE, "definition_id": "creature:bandit", "name": "Bandit", "hp": 400, "defense": 45, "speaks": True}


def _facing(creature: dict, name: str) -> dict:
    document = _with(creature)
    # Met as it was before contexts (enemies.md, 3): doing nothing in particular, so the hero chooses first.
    met = fight(document["simulation_state"], action="confront", turn_key="0",
                encounter={"members": [{"definition_id": creature["definition_id"], "level": 1}], "context": ""})
    assert met.report["reason"] == "combat_confronted" and met.report["combat_state"]["active"] is True
    # Words are offered only against one who speaks: a playtest was told to talk a machine down that would not be.
    assert met.lines[0].endswith("slip past, or talk it down." if creature.get("speaks") else "break away, or slip past.")
    document, _ = reduce(document, met.changes)
    return document


def test_a_hunter_who_strikes_first_leaves_no_way_past_and_none_is_offered() -> None:
    """The Vesper-9 playthrough: "bars your way: fight, break away, slip past", and slipping past was refused, as its
    first blow had been traded."""
    from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange

    combat = _facing(BANDIT, "bandit")["simulation_state"]["combat_state"]
    struck = {**combat, "combat_log": [{"kind": "early_blow"}]}
    told = describe_combat_exchange({"reason": "combat_confronted", "combat_state": struck})
    assert told[0] == "The Bandit bars your way and strikes first: fight, or break away."


def _until_band(document: dict, action: str, band: str, **kwargs):
    """Tries ``action`` on fresh campaigns (seeded rolls) until one lands ``band``: the turn, and its campaign."""
    for key in range(40):
        turn = fight(document["simulation_state"], action=action, turn_key=f"try{key}", **kwargs)
        if turn.refused or any(getattr(change, "band", None) == band for change in turn.changes):
            return turn
    raise AssertionError(f"no {band} in 40 tries")


def test_before_blows_a_foe_can_be_slipped_past_or_talked_down_and_after_them_not() -> None:
    wolf = _facing(WOLF, "wolf")
    slipped = _until_band(wolf, "sneak", "success")
    assert slipped.ended == "evaded" and slipped.report["combat_state"]["ended_reason"] == "evaded"
    assert slipped.lines[-1] == "You go on your way; no blow was struck."
    assert not any(isinstance(change, ExperienceGained) and change.amount == 40 for change in slipped.changes)
    assert fight(wolf["simulation_state"], action="parley", turn_key="1").lines == ["The Wolf will not be talked to."]

    bandit = _facing(BANDIT, "bandit")
    talked = _until_band(bandit, "parley", "success", parley="intimidate")
    assert talked.ended == "talked_down" and "The Bandit gives way." in talked.lines
    band = _facing({**BANDIT, "name": "Marrow-Mad Diggers"}, "bandit")
    assert "The Marrow-Mad Diggers give way." in _until_band(band, "parley", "success", parley="intimidate").lines
    bluffed = _until_band(bandit, "parley", "success", parley="deceive")  # a lie serves as well as a threat
    assert bluffed.ended == "talked_down"
    failed = _until_band(bandit, "parley", "failure")
    assert failed.ended == "" and failed.report["combat_state"]["active"] is True  # the try was the hero's turn

    struck = fight(bandit["simulation_state"], action="attack", target_ref="bandit", turn_key="2")
    bloodied, _ = reduce(bandit, struck.changes)
    # A line that is no move of the fight is told the ways past while there still are any.
    def said(document: dict) -> str:
        return busy_said(document["simulation_state"]["combat_state"])

    assert said(bandit) == ("They bar your way, and no blow is struck yet: talk your way past (persuade, bluff or "
                            "threaten them), slip past, strike, or break away.")
    asking = {**bandit["simulation_state"]["combat_state"], "toll": 6}  # a band that asks one is told to be payable
    assert busy_said(asking).startswith("They bar your way, and no blow is struck yet: pay the toll, talk your way")
    assert "talk" not in said(wolf) and "slip past" in said(wolf)
    assert said(bloodied) == "You are in a fight: strike, break away, or use something you carry."
    late = fight(bloodied["simulation_state"], action="sneak", turn_key="3")
    assert late.refused and late.lines[0].startswith("Blows have been traded")


def test_a_dangerous_road_bars_the_way_where_no_one_lives() -> None:
    from app.apps.rpg.rules.pressures import road_encounter
    from tests.unit.rpg.test_pressures import _document as _pressured

    document = _pressured(severity=90)  # 50 points above the floor: an even chance
    simulation = document["simulation_state"]
    simulation["player_state"]["location_id"] = "loc:far"
    simulation["world_model"]["locations"]["loc:far"]["region_id"] = "region:march"
    def first(encounter: dict) -> str:
        return encounter["members"][0]["definition_id"] if encounter else ""

    met = {first(road_encounter(simulation, turn_key=str(key))) for key in range(40)}
    assert met == {"", "creature:wolf"}  # sometimes, and one of the pressure's creatures
    assert road_encounter(_pressured(severity=90)["simulation_state"], turn_key="1") == {}  # Rhea lives at the gate
    calm = _pressured(severity=40)["simulation_state"]
    calm["player_state"]["location_id"] = "loc:far"
    assert {first(road_encounter(calm, turn_key=str(key))) for key in range(40)} == {""}


def test_a_regions_cast_encounters_are_stored_for_the_next_turn(monkeypatch) -> None:
    """The road's cards the game master casts (encounters.md) reach the campaign's proposals."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.foundation.persistence import rpg_proposal_repository
    from app.apps.rpg.narration.game_master import wayside_call
    from app.apps.rpg.rules import wayside

    class Gateway:
        def generate(self, prompt: str, **_: object) -> str:
            return '{"cards": [{"kind": "traders"}]}'

    stored: list = []
    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", Gateway)
    monkeypatch.setattr(wayside, "wanted", lambda *_: {"traders": 1})
    monkeypatch.setattr(wayside_call, "checked", lambda _document, _region, rows: (rows, []))
    monkeypatch.setattr(rpg_proposal_repository, "record_proposals",
                        lambda _session, proposals: stored.extend(proposals) or len(proposals))
    report = wayside_call.cast("rpg_x", _document(), "ent:regions:vale", revision=3)
    assert report["proposed"] == 1
    assert (stored[0].kind, stored[0].after_revision, stored[0].payload["card"]) == ("gm_wayside", 3, {"kind": "traders"})


def test_a_person_who_beats_the_hero_is_told_by_their_name() -> None:
    """The Vesper-9 playtest: "You fall to the Hesk Orrin"."""
    from app.apps.rpg.rules.combat.exchange_lines import _defeat_lines

    def told(name: str, kind: str) -> str:
        return _defeat_lines({"participants": {"foe:1": {"name": name, "side": "enemy", "kind": kind}},
                              "defeat": {"defeated_by": [name]}}, "")[0]

    assert told("Hesk Orrin", "person").startswith("You fall to Hesk Orrin,")
    assert told("Echo Wolf", "creature").startswith("You fall to the Echo Wolf,")


def test_a_name_keeps_its_capital_inside_a_fights_line() -> None:
    """The Hollowmere playtest: "As the Boneworm goes, ysolde Marrowhand hits it for 3"."""
    from app.apps.rpg.rules.combat.exchange_lines import _blow

    state = {"participants": {
        "foe:1": {"actor_id": "foe:1", "name": "Boneworm", "side": "enemy", "kind": "creature", "max_hp": 30},
        "npc:orik": {"actor_id": "npc:orik", "name": "Orik Vane", "side": "party", "kind": "person", "max_hp": 20},
        "player": {"actor_id": "player", "name": "You", "side": "party", "max_hp": 40}}}
    blow = {"target_id": "foe:1", "reaction": True, "hit": True, "damage_applied": 3, "target_hp_after": 9}
    assert _blow(state, {**blow, "actor_id": "npc:orik"}).startswith("As the Boneworm goes, Orik Vane hits it for 3")
    assert _blow(state, {**blow, "actor_id": "player"}).startswith("As the Boneworm goes, you hit it for 3")
    # A foe's name (a person's) in the line of a blow the hero took for a companion.
    state["participants"]["foe:2"] = {"actor_id": "foe:2", "name": "Hesk", "side": "enemy", "kind": "person", "max_hp": 9}
    taken = {"actor_id": "foe:2", "target_id": "player", "hit": False, "stepped_between": "npc:orik"}
    assert _blow(state, taken) == "You step in front of Orik Vane, and Hesk misses you."
    assert _blow(state, {**taken, "actor_id": "foe:1"}) == "You step in front of Orik Vane, and the Boneworm misses you."
