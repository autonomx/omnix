"""Companions can die (docs/rpg/design/party.md, section 4, Q-183; build step 7): a setting, off by default and locked
on in hardcore; where it is on, a seeded ``mortal_wound`` roll for each member down when a fight ends (a win kills 1
in 5, a flight or a loss 1 in 2), shown as a die; the dead leave the party and the world, witnesses remember it, and
their personal story closes; one who lives through a flight waits at the fight's place."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import CompanionDied, CompanionOrdered, QuestStatusChanged
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import settings
from app.apps.rpg.rules.combat.fight import SURVIVES_ON, _come_round
from app.apps.rpg.rules.party import stories
from app.apps.rpg.rules.people_memory import SAW_DEATH, witnessed

from tests.unit.rpg.test_fight_depth import _document

LIORA = "npc:liora"


def _down(*, deaths: str = "on", hardcore: bool = False) -> tuple[dict, dict]:
    document = _document(companion={"npc_id": LIORA, "name": "Liora Fen", "hp": 0, "max_hp": 22, "status": "active"})
    rules = {"settings": {"companion_deaths": deaths}, **({"hardcore": True} if hardcore else {})}
    document["simulation_state"]["campaign_rules"] = rules
    return document, {"participants": {LIORA: {"side": "party", "hp": 0, "name": "Liora Fen"}}}


def _with_roll(ended: str, lives: bool) -> tuple[dict, dict, list, list[str], list]:
    """A fight whose seeded mortal_wound roll comes out as asked: encounters are tried in turn."""
    for number in range(200):
        document, combat = _down()
        combat["encounter_id"] = f"encounter:{number}"
        rolls: list = []
        lines, after = _come_round(document["simulation_state"], combat, {}, ended, rolls)
        if (rolls[0]["result"] == "success") == lives:
            return document, combat, rolls, lines, after
    raise AssertionError("no roll found")


def test_the_setting_is_off_by_default_and_locked_on_in_hardcore() -> None:
    document, _ = _down(deaths="")
    simulation = document["simulation_state"]
    simulation["campaign_rules"] = {}
    assert settings.settings(simulation)["companion_deaths"] == "off" and not settings.companions_can_die(simulation)
    simulation["campaign_rules"] = {"hardcore": True, "settings": {"companion_deaths": "off"}}
    assert settings.companions_can_die(simulation)
    assert settings.catalog(simulation)["groups"]  # shown as on in the panel too
    refused = settings.change(simulation, {"companion_deaths": "off"})
    assert refused.refused and "cannot turn off companions can die" in refused.lines[0]
    simulation["campaign_rules"] = {"settings": {"companion_deaths": "off"}}
    assert not settings.change(simulation, {"companion_deaths": "on"}).refused


def test_with_deaths_off_a_member_down_only_comes_round() -> None:
    document, combat = _down(deaths="off")
    rolls: list = []
    assert _come_round(document["simulation_state"], combat, {}, "victory", rolls) == (
        ["Liora Fen comes round, wounded."], [])
    assert rolls == []


def test_a_failed_mortal_wound_roll_kills_and_is_shown_as_a_die() -> None:
    document, combat, rolls, lines, after = _with_roll("victory", lives=False)
    assert rolls[0]["label"] == "Mortal wound · Liora Fen" and rolls[0]["high"] == 10
    assert rolls[0]["natural"] < SURVIVES_ON["win"] == rolls[0]["against"]
    assert after == [CompanionDied(npc_id=LIORA, name="Liora Fen")] and lines == ["Liora Fen does not get up again."]
    assert combat["participants"][LIORA]["hp"] == 0  # never brought round
    dead, _ = reduce(document, after)
    simulation = dead["simulation_state"]
    assert simulation["player_state"]["party_state"]["companions"] == []
    assert simulation["world_model"]["npcs"][LIORA]["dead"] is True


def test_a_win_kills_one_in_five_and_a_flight_or_loss_one_in_two() -> None:
    assert SURVIVES_ON == {"win": 3, "flee": 6, "loss": 6}  # on a d10: 2 of 10, 5 of 10
    _, _, rolls, lines, after = _with_roll("defeat", lives=True)
    assert rolls[0]["natural"] >= 6 and after == [] and lines == ["Liora Fen comes round, battered."]


def test_one_who_lives_through_a_flight_waits_at_the_fights_place() -> None:
    document, _, _, lines, after = _with_roll("fled", lives=True)
    assert [type(change) for change in after] == [CompanionOrdered]
    assert after[0].waiting_at == "loc:road" and after[0].stance == "stay"
    assert lines[0] == "Liora Fen was left behind, alive, and waits here to be found."


def test_a_hardcore_loss_ends_the_campaign_and_rolls_nothing() -> None:
    document, combat = _down(hardcore=True)
    combat["defeat"] = {"hardcore": True}
    rolls: list = []
    assert _come_round(document["simulation_state"], combat, {}, "defeat", rolls) == ([], []) and rolls == []


def test_witnesses_remember_the_death_and_the_dead_members_story_closes() -> None:
    document, _, _, _, after = _with_roll("victory", lives=False)
    simulation = document["simulation_state"]
    simulation["world_model"]["npcs"]["npc:ines"] = {"name": "Ines"}
    simulation["player_state"]["party_state"]["companions"].append(
        {"npc_id": "npc:ines", "name": "Ines", "hp": 10, "max_hp": 10, "status": "active"})
    simulation["quest_state"] = {"quests": [{"quest_id": "gm:s:story-2", "title": "Liora's", "story": True,
                                             "status": "active", "personal_of": LIORA}]}
    dead, _ = reduce(document, after)
    seen = witnessed(dead["simulation_state"], after, revision=4)
    assert [(change.npc_id, change.event) for change in seen] == [("npc:ines", SAW_DEATH)]
    assert seen[0].text == "I saw Liora Fen die beside the hero."
    closed, _ = stories.personal_stories(dead["simulation_state"], after, revision=4)
    assert closed == [QuestStatusChanged(quest_id="gm:s:story-2", status="failed")]
