"""The party on the road, part one (docs/rpg/design/party.md, section 3, build step 3): waiting members, the party
size setting, a lowered size leaving members waiting, waiting members' day, and the version 33 upgrade."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.foundation.state.changes import (
    CompanionHpChanged,
    CompanionOrdered,
    CompanionReturned,
    RegardChanged,
    SettingsChanged,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines, settings
from app.apps.rpg.rules.party import join as joining
from app.apps.rpg.rules.party.members import active_members, limit, waiting_members
from app.apps.rpg.rules.party.orders import order
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.party.waiting import overflow
from app.apps.rpg.session.upgrades.party_road import upgrade_party_road
from tests.unit.rpg.test_party_bond import DACE, INES, KIN, MARA, _document, _member, _simulation

DAY = routines.MINUTES_PER_DAY


def _moved(simulation: dict, location_id: str) -> dict:
    simulation = deepcopy(simulation)
    simulation["world_model"]["locations"][location_id] = {"name": "Mill"}
    simulation["player_state"]["location_id"] = location_id
    simulation["present_npc_state"] = {"location_id": location_id, "present_npc_ids": []}
    return simulation


def _waiting(simulation: dict, npc_id: str) -> dict:
    asked = order(simulation, npc_id, "stay")
    assert asked is not None and not asked.refused
    document, _ = reduce(_document(simulation), asked.changes)
    return document["simulation_state"]


def test_a_member_told_to_wait_stays_there_out_of_the_active_count_and_comes_back_when_asked_there() -> None:
    simulation = _simulation(members=[_member(DACE), _member(INES)], profiles={}, trust={DACE: 20, INES: 20})
    asked = order(simulation, DACE, "stay")
    assert asked.lines == ["Dace will wait here for you."]
    assert asked.changes == [CompanionOrdered(npc_id=DACE, order="wait here", stance="stay", waiting_at="loc:square",
                                              since=600)]
    left = _waiting(simulation, DACE)
    assert [row["npc_id"] for row in active_members(left)] == [INES]
    assert routines.with_hero(left) == [INES] and routines.companions(left) == [DACE, INES]  # still in the party
    assert routines.whereabouts(left, 600)[DACE].location_id == "loc:square"
    away = _moved(left, "loc:mill")
    assert routines.whereabouts(away, 600)[DACE] == routines.Whereabouts("loc:square", "waiting")
    assert routines.whereabouts(away, 600)[INES].location_id == "loc:mill"
    assert DACE not in routines.present_at(away, "loc:mill", 600)
    # Asked from elsewhere: they are waiting where they were left; asked there, they come.
    refused = order(away, DACE, "follow")
    assert refused.refused and refused.lines == ["Dace is waiting at Square."]
    back = order(left, DACE, "follow")
    assert back.changes == [CompanionReturned(npc_id=DACE, limit=3)] and back.lines == ["Dace comes with you again."]
    document, _ = reduce(_document(left), back.changes)
    assert routines.with_hero(document["simulation_state"]) == [DACE, INES]
    assert "waiting_at" not in document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    # Asking a waiting member to join is asking them to come.
    assert joining.join(left, DACE, revision=7).changes == [CompanionReturned(npc_id=DACE, limit=3)]


def test_a_member_drinks_from_the_waterskin_before_a_night_and_beside_the_hero_at_a_well() -> None:
    from app.apps.rpg.foundation.state.changes import MemberNeedsChanged
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn.resolution import _lived

    simulation = _simulation(members=[_member(DACE)], profiles={}, trust={DACE: 20})
    simulation["survival"] = {"enabled": True, "waterskin": {"draughts": 5, "quality": "clean"}}
    simulation["player_state"].setdefault("inventory_state", {})["items"] = [
        {"item_id": "item:waterskin", "name": "Waterskin", "quantity": 1}]
    simulation["world_model"]["locations"]["loc:square"]["land"] = {
        "kind": "town", "size": "town", "setting": "plain", "terrain": "temperate", "settlement": "loc:square"}
    document = reduce(_document(simulation), [MemberNeedsChanged(npc_id=DACE, thirst=70)])[0]
    lived = _lived(document, 480, "asleep", stop_at="drain", segment="sleep")
    assert lived.said == ["Dace drinks from your waterskin."] and not lived.stopped
    after = reduce(document, lived.changes)[0]["simulation_state"]
    assert survival.member_bodies(after)[0][2]["thirst"] < survival.NEED_WARNING_AT
    at_the_well = survival.provision(document["simulation_state"], "fill", turn_key="t", now=600)
    assert not at_the_well.refused and at_the_well.lines[-1] == "Dace drinks their fill too."
    drunk = reduce(document, at_the_well.changes)[0]["simulation_state"]
    assert survival.member_bodies(drunk)[0][2]["thirst"] == 0


def test_the_party_size_counts_only_those_travelling_and_a_full_party_refuses_a_return() -> None:
    simulation = _simulation(members=[_member(DACE), _member(INES), _member(KIN)], profiles={},
                             trust={DACE: 20, INES: 20, KIN: 20})
    assert limit(simulation) == 3
    left = _waiting(simulation, DACE)
    assert joining._room(left) == 1  # a waiting member is outside the limit
    full = reduce(_document(left), [CompanionOrdered(npc_id=KIN, order="follow", stance="follow")])[0]
    full_simulation = full["simulation_state"]
    full_simulation["player_state"]["party_state"]["companions"].append(_member(MARA))
    refused = order(full_simulation, DACE, "follow")
    assert refused.refused and "party is full" in refused.lines[0]


def test_lowering_the_party_size_leaves_the_last_to_join_waiting_and_hardcore_may_only_lower_it() -> None:
    simulation = _simulation(members=[_member(DACE, joined_at=10), _member(INES, joined_at=30),
                                      _member(KIN, joined_at=20)], profiles={}, trust={DACE: 20, INES: 20, KIN: 20})
    changed = settings.change(simulation, {"party_size": "2"})  # a settings turn applies this, and nothing after it
    assert changed.changes == [SettingsChanged(settings={"party_size": "2"}),
                               CompanionOrdered(npc_id=INES, order="wait here", stance="stay", waiting_at="loc:square",
                                                since=600)]
    assert changed.lines[-1] == "Ines will wait here for you: the party is smaller now."
    document, _ = reduce(_document(simulation), changed.changes)
    assert overflow(document["simulation_state"], []) == ([], [])  # only a size change does it
    assert [change.type for change in settings.change(simulation, {"party_size": "4"}).changes] == ["settings_changed"]
    fighting = {**simulation, "combat_state": {"active": True, "participants": {}}}
    assert settings.change(fighting, {"party_size": "2"}).lines == [
        "The party can be made smaller when the fight is over."]
    simulation["campaign_rules"] = {"hardcore": True}
    assert settings.change(simulation, {"party_size": "4"}).refused
    assert not settings.change(simulation, {"party_size": "2"}).refused


def test_a_waiting_member_rests_at_each_days_start_and_minds_it_from_the_eighth_day() -> None:
    simulation = _simulation(members=[_member(DACE, hp=40)], profiles={}, trust={DACE: 20})
    left = _waiting(simulation, DACE)
    made, _ = party_upkeep(left, before=600, after=DAY + 600)
    assert made == [CompanionHpChanged(npc_id=DACE, hp=100)]
    made, _ = party_upkeep(left, before=7 * DAY + 600, after=9 * DAY + 600)  # days 8 and 9 of waiting
    assert [change for change in made if isinstance(change, RegardChanged)] == [
        RegardChanged(npc_id=DACE, name="Dace", delta=-1, reason="left_waiting")] * 2
    assert waiting_members(left)[0]["waiting_since"] == 600


def test_the_version_33_upgrade_moves_the_party_size_into_the_settings() -> None:
    simulation = _simulation(members=[_member(DACE)], profiles={})
    simulation["player_state"]["party_state"]["max_size"] = 4
    upgraded = upgrade_party_road(_document(simulation))["simulation_state"]
    assert "max_size" not in upgraded["player_state"]["party_state"]
    assert upgraded["campaign_rules"]["settings"]["party_size"] == "4" and limit(upgraded) == 4
    plain = _simulation(members=[_member(DACE)], profiles={})
    upgraded = upgrade_party_road(_document(plain))["simulation_state"]
    assert "max_size" not in upgraded["player_state"]["party_state"] and "campaign_rules" not in upgraded
    assert upgrade_party_road(_document(upgraded))["simulation_state"] == upgraded  # run twice, the same


def test_a_member_whose_calling_fits_helps_a_check_when_at_ease_and_two_help_more() -> None:
    from app.apps.rpg.rules.checks import _terms
    from app.apps.rpg.rules.party.callings import calling, help_terms

    assert calling({"role": "Old river Ranger"}) == "scout" and calling({"role": "baker"}) == ""
    simulation = _simulation(members=[_member(INES), _member(DACE, role="guard")], profiles={},
                             trust={INES: 20, DACE: 20})
    assert help_terms(simulation, "search") == [{"label": "Ines", "value": 1}]
    assert help_terms(simulation, "haggle") == []
    simulation["player_state"]["party_state"]["companions"].append(_member(MARA, role="hunter"))
    simulation["relationship_state"][MARA] = {"trust": 40}
    assert help_terms(simulation, "notice") == [{"label": "Ines and Mara", "value": 2}]
    assert {"label": "Ines and Mara", "value": 2} in _terms(simulation, "notice", "", "")[0]
    simulation["relationship_state"][INES] = {"trust": 0}  # strained: no help
    assert help_terms(simulation, "notice") == [{"label": "Mara", "value": 1}]
    assert help_terms(simulation, "intimidate", DACE) == []  # never their own check's target


def test_a_member_scouting_ahead_adds_to_a_search_and_one_waiting_helps_nothing() -> None:
    from app.apps.rpg.rules.party.callings import help_terms

    simulation = _simulation(members=[_member(DACE, role="guard", stance="scout")], profiles={}, trust={DACE: 0})
    assert help_terms(simulation, "search") == [{"label": "Scouting (Dace)", "value": 1}]
    simulation = _simulation(members=[_member(INES)], profiles={}, trust={INES: 20})
    assert help_terms(_waiting(simulation, INES), "search") == []


def test_an_order_names_whom_to_guard_or_which_foe_to_strike() -> None:
    simulation = _simulation(members=[_member(DACE), _member(INES)], profiles={})
    guarding = order(simulation, DACE, "guard", target=INES)
    assert guarding is not None and guarding.lines == ["Dace will guard Ines."]
    assert guarding.changes == [CompanionOrdered(npc_id=DACE, order="guard Ines", stance="guard", target=INES)]
    document, _ = reduce(_document(simulation), guarding.changes)
    row = document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert row["stance"] == "guard" and row["guards"] == INES
    assert order(simulation, DACE, "guard", target=DACE).refused  # not themselves
    assert order(simulation, DACE, "guard", target=MARA).refused  # not one of the party
    assert order(simulation, DACE, "strike", target="creature:wolf").refused  # no fight
    simulation["combat_state"] = {"active": True, "participants": {
        "creature:wolf": {"side": "enemy", "hp": 5, "name": "Grey Wolf"}}}
    striking = order(simulation, DACE, "guard", target="creature:wolf")  # any order naming a foe aims a blow
    assert striking is not None and striking.lines == ["Dace will go for Grey Wolf."]
    document, _ = reduce(_document(simulation), striking.changes)
    row = document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert row["strike_at"] == "creature:wolf" and row.get("stance", "") != "strike"


def test_joining_gives_a_member_their_calling_s_health_and_a_rest_heals_them_half_while_wounded() -> None:
    from app.apps.rpg.rules import rest

    simulation = _simulation(members=[], profiles={})
    joined = joining.joined(simulation, DACE)
    assert joined.max_hp == 22  # a guard fights as a fighter (fight.member_health)
    document, _ = reduce(_document(simulation), [joined])
    row = document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert (row["hp"], row["max_hp"]) == (22, 22)
    wound = {"kind": "wounded", "rests_left": 2, "healing_share": 0.5}
    simulation = _simulation(members=[_member(DACE, hp=2, max_hp=22, conditions=[wound]), _member(INES, hp=10, max_hp=18)],
                             profiles={})
    healed = [change for change in rest.night(simulation, kind="camp").changes if isinstance(change, CompanionHpChanged)]
    assert healed == [CompanionHpChanged(npc_id=DACE, hp=4), CompanionHpChanged(npc_id=INES, hp=12)]  # a quarter back
    waiting = _waiting(simulation, INES)
    healed = [change for change in rest.night(waiting, kind="camp").changes if isinstance(change, CompanionHpChanged)]
    assert [change.npc_id for change in healed] == [DACE]  # one waiting elsewhere rests at the day's start instead


def test_the_upgrade_gives_older_members_their_calling_s_health_at_the_same_share() -> None:
    simulation = _simulation(members=[_member(DACE, hp=50, max_hp=100), _member(INES, hp=0, max_hp=100),
                                      _member(MARA, hp=1, max_hp=100)], profiles={})
    document = _document(simulation)
    document["state"]["party"] = [{"npc_id": DACE, "hp": 50, "max_hp": 100}]
    upgrade_party_road(document)
    rows = {row["npc_id"]: row for row in document["simulation_state"]["player_state"]["party_state"]["companions"]}
    assert (rows[DACE]["hp"], rows[DACE]["max_hp"]) == (11, 22)
    assert (rows[INES]["hp"], rows[INES]["max_hp"]) == (0, 22)  # a scout fights as a fighter
    assert (rows[MARA]["hp"], rows[MARA]["max_hp"]) == (1, 10)  # one who had any keeps 1; a baker is townsfolk
    assert document["state"]["party"] == [{"npc_id": DACE, "hp": 11, "max_hp": 22}]


def _fed(simulation: dict, **needs: int) -> dict:
    """The first member's needs set, and food in the pack."""
    simulation = deepcopy(simulation)
    simulation["player_state"]["party_state"]["companions"][0]["needs"] = {"hunger": 0, "thirst": 0, "fatigue": 0,
                                                                            **needs}
    simulation["player_state"]["inventory_state"]["items"] = [
        {"item_id": "item:bread", "name": "Bread", "quantity": 2, "category": "food"}]
    return simulation


def test_a_member_s_body_is_carried_along_the_hero_s_time_and_eats_from_the_pack() -> None:
    from app.apps.rpg.foundation.state.changes import ItemRemoved, MemberNeedsChanged
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn.body import members_said

    simulation = _fed(_simulation(members=[_member(DACE)], profiles={}))
    [carried] = survival.members_lived(simulation, now=0, minutes=8 * 60, activity="awake", key="t")
    assert carried.npc_id == DACE and 16 <= carried.hunger <= 17 and 33 <= carried.thirst <= 34
    assert survival.members_lived(_waiting(simulation, DACE), now=0, minutes=480, activity="awake", key="t") == []
    hungry = _fed(simulation, hunger=70)
    meals: list = []
    fed, used = survival.provisions(hungry, minutes=60, activity="awake", now=600, roll_key="t", hero=False,
                                    fed_members=meals)
    assert fed[0] == ItemRemoved(item_id="item:bread", quantity=1) and isinstance(fed[1], MemberNeedsChanged)
    assert fed[1].hunger == -13 and used == {"Bread": 1} and meals == [("Dace", "Bread")]
    document, _ = reduce(_document(simulation), [MemberNeedsChanged(npc_id=DACE, hunger=70, fatigue=90)])
    assert document["state"]["party"][0]["body"] == ["hungry", "exhausted"]  # the party card, in words
    assert members_said(_document(simulation), document) == ["Dace is hungry and exhausted."]
    assert members_said(document, document) == []  # said once, when it changes


def test_a_member_at_their_worst_strikes_less_true_loses_bond_daily_and_rests_with_the_hero() -> None:
    from app.apps.rpg.foundation.state.changes import MemberNeedsChanged
    from app.apps.rpg.rules import rest
    from app.apps.rpg.rules.combat.fighters import numbers_of

    combat = {"participants": {DACE: {"side": "party", "hp": 22}}}
    well = numbers_of(_fed(_simulation(members=[_member(DACE)], profiles={})), combat, DACE)["accuracy_bonus"]
    starving = _fed(_simulation(members=[_member(DACE)], profiles={}), hunger=90)
    assert numbers_of(starving, combat, DACE)["accuracy_bonus"] == well - 1
    changes, _ = party_upkeep(starving, before=600, after=600 + DAY)
    assert RegardChanged(npc_id=DACE, name="Dace", delta=-1, reason="going_without") in changes
    tired = _fed(_simulation(members=[_member(DACE)], profiles={}), fatigue=50)
    assert MemberNeedsChanged(npc_id=DACE, fatigue=-40) in rest.night(tired, kind="camp").changes
    waiting = _waiting(_fed(_simulation(members=[_member(DACE)], profiles={}), hunger=50, fatigue=20), DACE)
    changes, _ = party_upkeep(waiting, before=600, after=600 + DAY)
    assert MemberNeedsChanged(npc_id=DACE, hunger=-50, fatigue=-20) in changes  # fed where they wait


def test_in_a_fight_no_member_is_made_to_wait_dismissed_or_courted() -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    from tests.unit.rpg.test_turn_pipeline_steps import _campaign

    simulation = _simulation(members=[_member(DACE), _member(INES)], profiles={}, trust={DACE: 20, INES: 20})
    fighting = {**simulation, "combat_state": {"active": True, "participants": {}}}
    assert order(fighting, DACE, "stay").lines == ["Dace can wait when the fight is over."]
    campaign = _campaign(combat_state={"active": True, "participants": {}})
    for mechanic, reason in (("party", "party_leave"), ("party", "ultimatum_accept"), ("romance", "romance_ask")):
        planned = PlannedAction(mechanic=mechanic, target_id="npc:wren", ticks=0, reason=reason)
        resolved = resolve_turn(planned, campaign, "now")
        assert resolved.refused and resolved.lines == ["That can wait until the fight is over."]
        assert not resolved.told and [change.type for change in resolved.changes] == ["turn_counted"]


def test_one_left_waiting_too_long_warns_and_then_leaves() -> None:
    from app.apps.rpg.foundation.state.changes import CompanionFlagged, CompanionLeft
    from app.apps.rpg.rules.party.deeds import party_deeds

    left = _waiting(_simulation(members=[_member(DACE)], profiles={}, trust={DACE: -30}), DACE)
    waited = [RegardChanged(npc_id=DACE, name="Dace", delta=-1, reason="left_waiting")]
    made, lines = party_deeds(left, waited, revision=5)
    assert made[0] == CompanionFlagged(npc_id=DACE, warned_at=5) and lines == ["Dace is tiring of waiting for you."]
    assert party_deeds(left, [], revision=5)[1] == [  # brought low by something else: a wage, a deed
        "Word reaches you that Dace, waiting where you left them, is losing patience with you."]
    for row in left["player_state"]["party_state"]["companions"]:
        row["warned_at"] = 5
    made, lines = party_deeds(left, waited, revision=6)
    assert [change.type for change in made if isinstance(change, CompanionLeft)] == ["companion_left"]
    assert lines == ["Dace, left waiting too long, gives up on you and leaves your party."]
    content = _waiting(_simulation(members=[_member(DACE)], profiles={}, trust={DACE: 20}), DACE)
    assert party_deeds(content, [], revision=6)[0] == []
