"""Wayside encounters (docs/rpg/design/encounters.md, "More kinds of encounter"; roadmap §7 Q-86 to Q-90): hostile
bands and their tolls, travellers, others' fights, situations and the game master's specials, cast ahead and checked
by code, met on arriving where no one lives, and their strangers kept only when something notable passed."""
from __future__ import annotations

from copy import deepcopy

import pytest

from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.foundation.state.changes import (
    EncounterEnded,
    ExperienceGained,
    QuestOffered,
    RegardChanged,
    SettingsChanged,
    TradeRemembered,
    WaysideCardAdded,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines, wayside
from app.apps.rpg.rules.combat import others
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.fighters import ALLY
from app.apps.rpg.rules.economy.trade import purse, sellers_here
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from app.apps.rpg.rules.settings import BY_KEY, preset
from app.apps.rpg.session.turn.planning import plan_action
from app.apps.rpg.session.turn.resolution import journey
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.turn.travel import resolve_travel
from app.apps.rpg.session.turn.planning import PlannedAction

WOLF = {"definition_id": "creature:wolf", "name": "Wolf", "level": 1, "hp": 6, "defense": 5, "damage_min": 1,
        "damage_max": 1, "accuracy_bonus": -20, "xp_value": 30}
BAND = {"kind": "hostile", "title": "Toll at the ford", "told": "Three riders bar the ford and name their price.",
        "strangers": [{"name": "Hask Morrow", "calling": "road thief", "line": "Grins too much."},
                      {"name": "Tey Varn", "calling": "road thief", "line": "Says nothing."}]}
PEDLAR = {"kind": "traveller", "title": "A pedlar", "told": "A pedlar rests her mule by the road.",
          "strangers": [{"name": "Ilse Varrow", "calling": "pedlar", "line": "Tired but cheerful.",
                         "sells": [{"name": "Coil of rope", "kind": "shop_goods", "value": "ordinary"}]}]}
CARAVAN = {"kind": "skirmish", "title": "A caravan set upon", "told": "Raiders fall on a caravan in the cut.",
           "sides": [{"name": "the caravan", "strangers": [{"name": "Dorrel Quist", "calling": "caravan guard",
                                                            "line": "Bleeding but standing."}]},
                     {"name": "the raiders", "strangers": [{"name": "Brakka Sole", "calling": "raider",
                                                            "line": "Wild-eyed."}]}]}
FORD = {"kind": "situation", "title": "A flooded ford", "told": "The ford runs high and brown.", "check": "climb",
        "try": "Wade across", "success": "You find your footing and cross.", "failure": "The current takes you.",
        "hazard": True, "strangers": []}


def _campaign(*, level: int = 1, coin: int = 100, settings=None, here: str = "loc:wood") -> dict:
    world = {
        "start_location_id": "loc:ash",
        "locations": {
            "loc:ash": {"name": "Ashford", "region_id": "r1", "exits": {"east": "loc:wood"}},
            "loc:wood": {"name": "Elder Wood", "region_id": "r1", "exits": {"west": "loc:ash", "east": "loc:far"}},
            "loc:far": {"name": "Far Cut", "region_id": "r1", "exits": {"west": "loc:wood"}},
        },
        "routes": [{"id": "r:aw", "from": "loc:ash", "to": "loc:wood", "travel_time": "1 hour"},
                   {"id": "r:wf", "from": "loc:wood", "to": "loc:far", "travel_time": "1 hour"}],
        "npcs": {"npc:mara": {"id": "npc:mara", "name": "Mara Fenn", "role": "innkeeper", "location_id": "loc:ash"}},
        "providers": {}, "offers": {}, "items": [], "groups": {"faction:guild": {"name": "The Guild"}},
    }
    currency = {"gold": coin // 100, "silver": coin // 10 % 10, "copper": coin % 10}
    return {
        "manifest": {"turn_count": 1, "session_id": "s:way"},
        "state": {"turn_count": 1, "player": {"inventory": []}},
        "runtime_state": {"current_scene": {"present_npc_ids": []}},
        "simulation_state": {
            "world_model": world, "tick": 0, "environment": {"absolute_minutes": 8 * 60},
            "campaign_rules": {"settings": dict(settings or {})},
            "campaign_mechanics": {"creatures": {"creature:wolf": WOLF}},
            "player_state": {"location_id": here, "level": level, "hp": 50, "resources": {"hp": {"current": 50, "max": 50}},
                             "inventory_state": {"items": [], "currency": currency}},
            "present_npc_state": {"location_id": here, "present_npc_ids": []},
            "quest_state": {"quests": []},
        },
    }


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _dealt(document: dict, card: dict, card_id: str = "way:r1:0") -> dict:
    made, why = wayside.checked_card(_sim(document), card)
    assert why == ""
    return reduce(deepcopy(document), [WaysideCardAdded(region_id="r1", card={**made, "card_id": card_id})])[0]


def _met(document: dict, card: dict, *, turn_key: str = "2") -> tuple[dict, list[str]]:
    document = _dealt(document, card)
    changes, lines, _ = wayside.open_encounter(_sim(document), wayside.deck(_sim(document), "r1")[0], turn_key=turn_key)
    return reduce(document, changes)[0], lines


def _settled(document: dict, applied=()) -> tuple[dict, list, list[str]]:
    changes, lines = wayside.settle(_sim(document), list(applied))
    return reduce(document, changes)[0], changes, lines


# -- the game master's cards (Q-87) --------------------------------------------------------------------------------------
@pytest.mark.parametrize(("card", "why"), [
    ({**BAND, "kind": "dragon"}, "no kind of encounter"),
    ({**BAND, "kind": "special"}, "a special plays as"),
    ({**BAND, "told": "They want 40 crowns."}, "numbers are code's"),
    ({**BAND, "faction_id": "faction:new-order"}, "faction_id names none of the world's"),
    ({**BAND, "strangers": [{"name": "Mara Fenn", "calling": "thief", "line": "x"}]}, "clashes with a name"),
    ({**CARAVAN, "sides": [CARAVAN["sides"][0], {"name": "beasts", "creature_id": "creature:basilisk"}]},
     "creature is none of the world's"),
    ({**FORD, "check": "swim"}, "a situation's check is one of"),
])
def test_a_card_invents_people_only_and_names_no_number(card, why) -> None:
    made, said = wayside.checked_card(_sim(_campaign()), card)
    assert made == {} and why in said


def test_a_special_plays_as_a_shape_and_may_name_the_worlds_faction() -> None:
    made, why = wayside.checked_card(_sim(_campaign()), {**BAND, "kind": "special", "shape": "hostile",
                                                         "faction_id": "faction:guild"})
    assert why == "" and made["shape"] == "hostile" and made["faction_id"] == "faction:guild"
    assert wayside.shape_of(made) == "hostile"


def test_a_card_folds_into_its_regions_deck_unless_the_settings_bring_none_of_its_kind() -> None:
    document = _campaign()
    folded = wayside.fold_card(document, {"region_id": "r1", "card_id": "way:r1:0", "card": PEDLAR})
    assert isinstance(folded.changes[0], WaysideCardAdded) and folded.changes[0].card["card_id"] == "way:r1:0"
    off = wayside.fold_card(_campaign(settings={"traveller_encounters": "off"}),
                            {"region_id": "r1", "card_id": "way:r1:0", "card": PEDLAR})
    assert "no traveller encounters" in off.refused
    nowhere = wayside.fold_card(document, {"region_id": "r9", "card_id": "way:r9:0", "card": PEDLAR})
    assert nowhere.refused


def test_a_region_wants_one_card_of_each_kind_the_settings_bring() -> None:
    document = _dealt(_campaign(settings={"special_encounters": "off"}), PEDLAR)
    assert wayside.wanted(_sim(document), "r1") == {"hostile": 1, "skirmish": 1, "situation": 1}


# -- meeting one ---------------------------------------------------------------------------------------------------------
def test_one_is_met_only_where_no_one_lives_and_only_of_a_kind_the_settings_bring(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {"hostile": 0, "traveller": 100, "skirmish": 0, "situation": 0,
                                                 "special": 0})
    document = _dealt(_campaign(), PEDLAR)
    assert wayside.due(_sim(document), turn_key="2")["card_id"] == "way:r1:0"
    town = deepcopy(document)
    _sim(town)["player_state"]["location_id"] = "loc:ash"  # Mara lives there
    assert wayside.due(_sim(town), turn_key="2") is None
    off = reduce(document, [SettingsChanged(settings={"traveller_encounters": "off"})])[0]
    assert wayside.due(_sim(off), turn_key="2") is None


def test_a_journey_stops_where_an_encounter_waits_and_meets_it(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {"hostile": 0, "traveller": 100, "skirmish": 0, "situation": 0,
                                                 "special": 0})
    document = _dealt(_campaign(here="loc:ash"), PEDLAR)
    went = journey(document, resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far"), document))
    after = reduce(document, went.changes)[0]
    assert _sim(after)["player_state"]["location_id"] == "loc:wood"  # stopped at the wood, not on to the cut
    assert "A pedlar rests her mule by the road." in went.lines
    assert wayside.encounter_of(_sim(after))["place"] == "loc:wood"
    assert wayside.strangers_here(_sim(after)) == ["way:r1:0:1"]


# -- a hostile band and its toll (Q-90) ----------------------------------------------------------------------------------
def test_a_band_bars_the_way_asks_a_toll_and_paying_it_lets_the_hero_pass() -> None:
    document, lines = _met(_campaign(coin=300), BAND)
    toll = wayside.toll_for(_sim(_campaign(coin=300)))
    assert toll == 60  # a fifth of the purse, within two and forty of the world's meals
    assert f"They want {coins(toll)} to let you pass." in lines
    combat = _sim(document)["combat_state"]
    assert combat["active"] is True and combat["toll"] == toll and combat["current_actor_id"] == "player"
    assert routines.is_wild(_sim(document))  # strangers live nowhere: the wood stays wild
    cards = [row.label for row in suggestions(document)]
    assert f"Pay the toll ({coins(toll)})" in cards
    paid = fight(_sim(document), action="pay", turn_key="3")
    assert paid.ended == "paid" and "You pay the toll of 6 silver, and they let you pass." in paid.lines
    document = reduce(document, paid.changes)[0]
    assert purse(_sim(document)) == 240
    document, changes, _ = _settled(document, paid.changes)
    ended = next(change for change in changes if isinstance(change, EncounterEnded))
    assert ended.outcome == "paid_toll" and ended.kept == [] and len(ended.gone) == 1  # a level-1 hero faces one
    assert not any(npc.startswith("way:") for npc in _sim(document)["world_model"]["npcs"])
    assert wayside.encounter_of(_sim(document)) == {}


def test_a_challenger_is_met_though_no_deck_holds_them_and_asks_no_toll(monkeypatch) -> None:
    """The turn a famous hero was challenged failed whole: the reducer looked for the challenger in the region's deck."""
    from app.apps.rpg.rules.word import challengers

    monkeypatch.setattr(challengers, "due", lambda _simulation, _here, turn_key: {
        "card_id": "challenger:9", "kind": "hostile", "challenger": True, "title": "A challenger", "told": "Someone steps out.",
        "strangers": [{"name": "The challenger", "calling": "a fighter", "line": "Show me."}]})
    document = _campaign(coin=300)
    card = wayside.due(_sim(document), turn_key="2")
    changes, lines, _ = wayside.open_encounter(_sim(document), card, turn_key="2")
    met = _sim(reduce(document, changes)[0])
    assert met["combat_state"]["active"] is True and not met["combat_state"].get("toll")
    assert wayside.encounter_of(met)["card_id"] == "challenger:9" and not any("let you pass" in line for line in lines)


def test_a_toll_the_hero_cannot_pay_is_refused() -> None:
    document, _ = _met(_campaign(coin=5), BAND)
    refused = fight(_sim(document), action="pay", turn_key="3")
    assert refused.refused and refused.lines == [f"They want {coins(wayside.toll_for(_sim(document)))}, and you carry 5 copper."]


def test_a_band_grows_and_hardens_with_the_hero() -> None:
    assert (wayside.band_size(1), wayside.band_rank(1)) == (1, "hardy")
    assert (wayside.band_size(6), wayside.band_rank(6)) == (3, "fighter")
    assert wayside.band_size(20) == 4


def test_a_band_beaten_yields_and_those_spared_stay_on_where_they_were_met(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "band_rank", lambda level: "townsfolk")
    document, _ = _met(_campaign(), BAND)
    for count in range(40):
        turn = fight(_sim(document), action="attack", turn_key=str(10 + count))
        document = reduce(document, turn.changes)[0]
        if turn.ended:
            break
    assert turn.ended == "victory"
    document, changes, _ = _settled(document, turn.changes)
    ended = next(change for change in changes if isinstance(change, EncounterEnded))
    assert ended.kept == ["way:r1:0:1"] and ended.gone == []  # a life spared is notable (Q-86)
    kept = _sim(document)["world_model"]["npcs"]["way:r1:0:1"]
    assert kept["roams"] is True and "stranger" not in kept and kept["location_id"] == "loc:wood"
    assert routines.is_wild(_sim(document))  # the wood is still where creatures are met


# -- travellers ----------------------------------------------------------------------------------------------------------
def test_a_traveller_sells_at_the_worlds_prices_and_leaves_unless_traded_with() -> None:
    document, _ = _met(_campaign(), PEDLAR)
    assert [seller["provider_id"] for seller in sellers_here(_sim(document))] == ["way:r1:0:1"]
    offer = _sim(document)["world_model"]["offers"]["way:r1:0:1"][0]
    assert offer["label"] == "Coil of rope" and offer["price"] == {"gold": 0, "silver": 2, "copper": 0}
    assert "Go on your way" in [row.label for row in suggestions(document)]
    went = wayside.act(_sim(document), "go_on", turn_key="3")
    assert went.lines == ["Ilse Varrow goes on their way."]
    gone = reduce(document, went.changes)[0]
    assert "way:r1:0:1" not in _sim(gone)["world_model"]["npcs"] and "way:r1:0:1" not in _sim(gone)["world_model"]["offers"]


def test_a_traveller_traded_with_stays_on_when_the_hero_moves_on() -> None:
    document, _ = _met(_campaign(), PEDLAR)
    trade = TradeRemembered(provider_id="way:r1:0:1", provider_name="Ilse Varrow", deal="bought", what="rope", copper=20)
    document, _, _ = _settled(document, [trade])
    assert wayside.encounter_of(_sim(document))["traded"] == ["way:r1:0:1"]
    _sim(document)["player_state"]["location_id"] = "loc:far"  # the hero went on
    document, changes, _ = _settled(document)
    ended = next(change for change in changes if isinstance(change, EncounterEnded))
    assert ended.outcome == "left" and ended.kept == ["way:r1:0:1"]
    assert _sim(document)["world_model"]["offers"]["way:r1:0:1"]  # met again, they still sell


def test_one_who_offers_a_quest_is_kept() -> None:
    document, _ = _met(_campaign(), PEDLAR)
    offered = QuestOffered(quest_id="q:1", npc_id="way:r1:0:1", quest={"title": "Lost mule", "status": "available"})
    document, _, _ = _settled(document, [offered])
    assert wayside.kept(_sim(document), wayside.encounter_of(_sim(document))) == ["way:r1:0:1"]


# -- others' fights (Q-88) -----------------------------------------------------------------------------------------------
def test_joining_a_side_fights_beside_it_and_winning_earns_its_thanks(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "band_rank", lambda level: "townsfolk")
    document, _ = _met(_campaign(), CARAVAN)
    assert {row.label for row in suggestions(document)} >= {"Help the caravan", "Help the raiders", "Talk them down",
                                                           "Stand aside"}
    joined = wayside.act(_sim(document), "help", "way:r1:0:1", turn_key="3")
    assert joined.fought and joined.lines[0] == "You join the caravan against the raiders."
    document = reduce(document, joined.changes)[0]
    combat = _sim(document)["combat_state"]
    assert combat["participants"]["way:r1:0:1"]["side"] == ALLY
    assert combat["participants"]["way:r1:0:2"]["side"] == "enemy"
    turn = None
    for count in range(40):
        if not _sim(document)["combat_state"].get("active"):
            break
        turn = fight(_sim(document), action="attack", turn_key=str(10 + count))
        document = reduce(document, turn.changes)[0]
    assert _sim(document)["combat_state"]["ended_reason"] == "enemy_side_defeated"
    document, changes, _ = _settled(document, turn.changes if turn else ())
    assert RegardChanged(npc_id="way:r1:0:1", name="Dorrel Quist", delta=wayside.HELPED_REGARD, reason="helped") in changes
    assert any(isinstance(change, ExperienceGained) for change in changes)  # people yield and pay nothing of their own
    ended = next(change for change in changes if isinstance(change, EncounterEnded))
    assert sorted(ended.kept) == ["way:r1:0:1", "way:r1:0:2"]  # the guard helped, the raider spared


def test_a_fight_stood_aside_from_is_settled_at_once_and_reaches_only_regard() -> None:
    document, _ = _met(_campaign(), CARAVAN)
    stood = wayside.act(_sim(document), "stand_aside", turn_key="3")
    assert stood.lines[0].startswith("You stand aside. ") and "prevail over" in stood.lines[0]
    assert all(isinstance(change, (RegardChanged, EncounterEnded)) or change.type == "presence_changed"
               for change in stood.changes)
    assert stood.lines == wayside.act(_sim(document), "stand_aside", turn_key="3").lines  # seeded: replays the same
    document = reduce(document, stood.changes)[0]
    assert wayside.encounter_of(_sim(document)) == {}
    assert not any(npc.startswith("way:") for npc in _sim(document)["world_model"]["npcs"])


def test_leaving_others_fight_unjoined_settles_it_behind_the_hero() -> None:
    document, _ = _met(_campaign(), CARAVAN)
    _sim(document)["player_state"]["location_id"] = "loc:far"
    document, changes, lines = _settled(document)
    assert lines and lines[0].startswith("Behind you, ")
    assert next(change for change in changes if isinstance(change, EncounterEnded)).outcome == "left"


@pytest.mark.parametrize(("target", "band", "over"), [("", "cost", True), ("way:r1:0:2", "success", True),
                                                      ("", "failure", False), ("npc:else", "success", False)])
def test_words_that_reach_those_fighting_end_others_fight(target, band, over) -> None:
    document, _ = _met(_campaign(), CARAVAN)
    changes, lines = wayside.talked_down(_sim(document), "persuade", target, band)
    ended = [change for change in changes if isinstance(change, EncounterEnded)]
    assert [change.outcome for change in ended] == (["talked_down"] if over else [])
    if over:
        assert lines[0] == "The fight between the caravan and the raiders is over: they part without another blow."
        assert wayside.encounter_of(_sim(reduce(document, changes)[0])) == {}
    else:
        assert lines == ([] if target else ["The fight between the caravan and the raiders goes on."])


@pytest.mark.parametrize("speaks", [True, False])
def test_creatures_that_speak_can_be_talked_out_of_others_fight_and_beasts_cannot(speaks) -> None:
    document = _campaign()
    _sim(document)["campaign_mechanics"]["creatures"]["creature:wolf"] = {**WOLF, "speaks": speaks}
    card = {**CARAVAN, "sides": [CARAVAN["sides"][0], {"name": "the pack", "creature_id": "creature:wolf", "count": 2}]}
    document, _ = _met(document, card)
    assert wayside.can_be_talked_down(_sim(document)) is speaks
    changes, _ = wayside.talked_down(_sim(document), "persuade", "", "success")
    assert any(isinstance(change, EncounterEnded) for change in changes) is speaks


def test_a_check_said_to_those_fighting_is_their_encounters() -> None:
    from app.apps.rpg.session.turn.resolution import resolve_turn

    document, _ = _met(_campaign(), CARAVAN)
    ended = 0
    for turn in range(12):  # seeded rolls: some of these reach them, some don't, and the encounter follows the roll
        _sim(document)["turn_count"] = document["turn_count"] = 20 + turn
        result = resolve_turn(PlannedAction(mechanic="check", reason="persuade", ticks=1), document, "")
        over = any(isinstance(change, EncounterEnded) for change in result.changes)
        assert over is (result.action_result["band"] != "failure")
        ended += over
    assert ended


def test_a_look_round_tells_the_encounter_under_way_and_what_could_be_done() -> None:
    from app.apps.rpg.session.turn.resolvers import outcome_lines

    document, _ = _met(_campaign(), CARAVAN)
    said = " ".join(outcome_lines(PlannedAction(mechanic="look"), document))
    assert "Raiders fall on a caravan in the cut." in said
    assert "You could help the caravan, help the raiders, talk them down, or stand aside." in said
    document, _ = _met(_campaign(), FORD)
    assert "You could try this: wade across." in " ".join(outcome_lines(PlannedAction(mechanic="look"), document))


def test_foes_strike_those_beside_the_hero_too() -> None:
    combat = {"participants": {"player": {"side": "party", "hp": 9}, "a": {"side": "ally", "hp": 9},
                               "x": {"side": "enemy", "hp": 9}, "y": {"side": "enemy", "hp": 9}}}
    assert others.target_of(combat, "x") == "player" and others.target_of(combat, "y") == "a"
    assert others.target_of(combat, "a") == "x"


# -- situations ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("difficulty", "done"), [("trivial", True), ("beyond", False)])
def test_a_situation_is_tried_once_and_a_hazard_failed_hurts(monkeypatch, difficulty, done) -> None:
    from app.apps.rpg.rules import checks

    monkeypatch.setitem(checks.DIFFICULTIES, "beyond", 40)  # out of any roll's reach, for the test
    monkeypatch.setattr(wayside, "SITUATION_DIFFICULTY", difficulty)
    document, _ = _met(_campaign(), FORD)
    assert "Wade across" in [row.label for row in suggestions(document)]
    tried = wayside.act(_sim(document), "try", turn_key="5")
    assert ("You find your footing and cross." in tried.lines) is done
    assert ("The current takes you." in tried.lines) is not done
    assert any(change.type == "hp_changed" for change in tried.changes) is not done
    assert any(isinstance(change, EncounterEnded) for change in tried.changes)


def test_a_hazard_never_takes_the_last_of_the_heros_health_after_the_check_cost_some(monkeypatch) -> None:
    from app.apps.rpg.rules import checks

    monkeypatch.setitem(checks.DIFFICULTIES, "beyond", 40)
    monkeypatch.setattr(wayside, "SITUATION_DIFFICULTY", "beyond")
    document, _ = _met(_campaign(), FORD)
    _sim(document)["player_state"]["hp"] = 8
    _sim(document)["player_state"]["resources"]["hp"]["current"] = 8
    tried = wayside.act(_sim(document), "try", turn_key="5")
    lost = -sum(change.delta for change in tried.changes if change.type == "hp_changed")
    assert 0 < lost <= 7


# -- what the review found ---------------------------------------------------------------------------------------------------
def test_a_band_keeps_the_boss_the_hero_left_in_an_earlier_fight() -> None:
    document = _campaign()
    _sim(document)["combat_state"] = {"active": False, "left": {"creature:boss": 7}}
    document, _ = _met(document, BAND)
    assert _sim(document)["combat_state"]["left"] == {"creature:boss": 7}


def test_a_strangers_name_is_one_persons_across_every_regions_deck() -> None:
    document = _dealt(_campaign(), PEDLAR)
    made, why = wayside.checked_card(_sim(document), {**BAND, "strangers": [{"name": "Ilse Varrow", "calling": "thief",
                                                                             "line": "x"}]})
    assert made == {} and "clashes with a name" in why


def test_a_card_whose_stranger_a_town_has_since_named_is_passed_over_and_restocked(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {"hostile": 0, "traveller": 100, "skirmish": 0, "situation": 0,
                                                 "special": 0})
    document = _dealt(_campaign(), PEDLAR)
    _sim(document)["world_model"]["npcs"]["npc:ilse"] = {"id": "npc:ilse", "name": "Ilse Varrow", "role": "smith",
                                                          "location_id": "loc:ash"}
    assert wayside.due(_sim(document), turn_key="2") is None
    assert wayside.wanted(_sim(document), "r1")["traveller"] == 1


def test_a_creature_count_in_words_is_refused_not_raised() -> None:
    card = {**CARAVAN, "sides": [CARAVAN["sides"][0], {"name": "wolves", "creature_id": "creature:wolf",
                                                       "count": "two"}]}
    made, why = wayside.checked_card(_sim(_campaign()), card)
    assert made == {} and "number one to" in why


def test_an_encounter_walked_away_from_ends_where_the_next_is_met(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {"hostile": 0, "traveller": 0, "skirmish": 0, "situation": 100,
                                                 "special": 0})
    document, _ = _met(_campaign(), PEDLAR)
    document = _dealt(document, FORD, card_id="way:r1:1")
    went = journey(document, resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far"), document))
    after = reduce(document, went.changes)[0]
    assert wayside.encounter_of(_sim(after))["place"] == "loc:far"
    assert [row["outcome"] for row in _sim(after)["wayside"]["met"]] == ["left"]
    assert "way:r1:0:1" not in _sim(after)["world_model"]["npcs"]  # the pedlar, not traded with, gone


def test_striking_one_side_of_others_fight_joins_the_other(monkeypatch) -> None:
    from app.apps.rpg.session.turn.resolution import resolve_turn

    monkeypatch.setattr(wayside, "band_rank", lambda level: "townsfolk")
    document, _ = _met(_campaign(), CARAVAN)
    done = resolve_turn(PlannedAction(mechanic="fight", target_id="way:r1:0:2", reason="attack"), document,
                        "attack the raider")
    assert done is not None and "You join the caravan against the raiders." in done.lines
    document = reduce(document, done.changes)[0]
    assert _sim(document)["combat_state"]["participants"]["way:r1:0:1"]["side"] == ALLY
    assert wayside.encounter_of(_sim(document))["joined"] == 0


WOLVES = {**CARAVAN, "title": "Wolves at the carts", "told": "Wolves circle a caravan.",
          "sides": [CARAVAN["sides"][0], {"name": "the wolves", "creature_id": "creature:wolf", "count": 1}]}


def test_striking_the_creatures_of_others_fight_joins_the_people_but_striking_those_people_does_not() -> None:
    from app.apps.rpg.session.turn.resolution import resolve_turn

    document, _ = _met(_campaign(), WOLVES)
    assert not wayside.struck(_sim(document), "way:r1:0:1")  # the guard: a fight of the hero's own, not the wolves'
    assert wayside.struck(_sim(document), "creature:wolf")
    _sim(document)["world_model"]["npcs"]["npc:wolf_tamer"] = {"id": "npc:wolf_tamer", "name": "Odo Brisk",
                                                                "role": "tamer", "location_id": "loc:wood"}
    assert not wayside.struck(_sim(document), "npc:wolf_tamer")  # a person, whatever their id holds
    done = resolve_turn(PlannedAction(mechanic="fight", target_id="creature:wolf", reason="attack"), document,
                        "attack the wolf")
    assert done is not None and "You join the caravan against the wolves." in done.lines


def test_a_card_that_can_no_longer_be_met_leaves_the_deck_when_the_next_is_added() -> None:
    document = _dealt(_campaign(), PEDLAR)
    _sim(document)["world_model"]["npcs"]["npc:ilse"] = {"id": "npc:ilse", "name": "Ilse Varrow", "role": "smith",
                                                          "location_id": "loc:ash"}
    folded = wayside.fold_card(document, {"region_id": "r1", "card_id": "way:r1:1",
                                            "card": {**FORD, "title": "A steep bank"}})
    document = reduce(document, folded.changes)[0]
    assert [card["card_id"] for card in wayside.deck(_sim(document), "r1")] == ["way:r1:1"]


def test_a_fight_with_a_traveller_is_the_encounters(monkeypatch) -> None:
    document, _ = _met(_campaign(), PEDLAR)
    turn = fight(_sim(document), action="attack", target_ref="way:r1:0:1", turn_key="3")
    assert turn is not None and not turn.refused
    document = reduce(document, turn.changes)[0]
    document, _, _ = _settled(document, turn.changes)
    assert wayside.encounter_of(_sim(document))["combat_id"] == _sim(document)["combat_state"]["encounter_id"]


# -- the hero's words and the settings -------------------------------------------------------------------------------------
def test_the_wayside_family_plans_its_rule_and_in_a_fight_only_the_toll() -> None:
    reading = IntentCandidate(family="wayside", slots=ReadingSlots(wayside="stand_aside"))
    assert plan_action(reading).mechanic == "wayside" and plan_action(reading).reason == "stand_aside"
    paying = IntentCandidate(family="wayside", slots=ReadingSlots(wayside="pay"))
    for handed in ("give", "repay"):  # "I pay them the 6 credits", read as coin given or a debt repaid
        over = plan_action(IntentCandidate(family="lend", slots=ReadingSlots(finance=handed)), fighting=True)
        assert over is not None and (over.mechanic, over.reason) == ("fight", "pay")
    assert (plan_action(paying, fighting=True).mechanic, plan_action(paying, fighting=True).reason) == ("fight", "pay")
    assert plan_action(reading, fighting=True).reason == "busy"


def test_each_kind_has_its_settings_row_and_only_danger_is_harder() -> None:
    assert BY_KEY["road_encounters"].label == "Hostile encounters" and BY_KEY["others_fights"].harder == 1
    assert all(BY_KEY[key].harder == 0 for key in ("traveller_encounters", "situation_encounters",
                                                   "special_encounters"))
    assert set(wayside.SETTING_OF.values()) <= set(BY_KEY)
    assert preset(difficulty="harsh")["others_fights"] == "more" and preset(difficulty="story")["others_fights"] == "fewer"


def test_a_stranger_who_joined_the_party_stays_in_the_world_when_the_encounter_ends() -> None:
    document, _ = _met(_campaign(), PEDLAR)
    _sim(document)["player_state"].setdefault("party_state", {})["companions"] = [
        {"npc_id": "way:r1:0:1", "name": "Ilse Varrow", "status": "active", "hp": 20, "max_hp": 20}]
    assert wayside.kept(_sim(document), wayside.encounter_of(_sim(document))) == ["way:r1:0:1"]


def test_a_stranger_whose_nerve_broke_is_spared_like_one_beaten_down() -> None:
    document, _ = _met(_campaign(), PEDLAR)
    encounter = {**wayside.encounter_of(_sim(document)), "combat_id": "fight:1"}
    _sim(document)["combat_state"] = {"encounter_id": "fight:1", "ended_reason": "enemy_side_defeated", "participants": {
        "way:r1:0:1": {"npc_id": "way:r1:0:1", "side": "enemy", "kind": "person", "hp": 6, "status": "yielded"}}}
    assert wayside.kept(_sim(document), encounter) == ["way:r1:0:1"]
    _sim(document)["combat_state"]["participants"]["way:r1:0:1"]["status"] = "fled"
    assert wayside.kept(_sim(document), encounter) == []


# -- the world economy's roads (world-economy.md, sections 10 and 20) ------------------------------------------------------
def _with_a_caravan(document: dict) -> dict:
    """A caravan of the world's economy on a route through r1, its owner's stall holding coin."""
    simulation = _sim(document)
    simulation["world_model"]["economy"] = {
        "goods": {"goods:food": {"group": "food", "base": 2, "bulk": 1}},
        "routes": {"route:x|y": {"a": "x", "b": "y", "days": 2, "regions": ["r1"], "roads": []}}}
    simulation["world_model"]["item_definitions"] = {"goods:food": {"name": "Grain"}}
    simulation["world_economy"] = {
        "last_day": 0, "holders": {"holder:x:food": {"cash": 500}}, "households": {}, "treasuries": {},
        "caravans": {"caravan:holder:x:food:x:loc:ash:0": {
            "cash": 0, "owner": "holder:x:food", "route": "route:x|y", "origin": "x", "destination": "loc:ash",
            "departed": 0, "arrives": 2, "load": {"goods:food": 40}, "basis": 200, "guards": 0,
            "state": "travelling", "loss_day": 1}},
        "ledger": {"base": 100, "minted": {"start": 500}, "sunk": {}, "in": 0, "out": 0, "moved": {}}}
    return document


def test_a_caravan_set_upon_by_creatures_is_a_real_caravan_and_saving_it_pays(monkeypatch) -> None:
    raided = {**CARAVAN, "sides": [CARAVAN["sides"][0], {"name": "wolves", "creature_id": "creature:wolf"}]}
    document, lines = _met(_with_a_caravan(_campaign()), raided)
    caravan_id = "caravan:holder:x:food:x:loc:ash:0"
    assert wayside.encounter_of(_sim(document))["caravan"] == {"caravan_id": caravan_id, "side": 0}
    assert "They are a caravan bound for Ashford, carrying grain." in lines
    joined = wayside.act(_sim(document), "help", "way:r1:0:1", turn_key="3")
    document = reduce(document, joined.changes)[0]
    turn = None
    for count in range(40):
        if not _sim(document)["combat_state"].get("active"):
            break
        turn = fight(_sim(document), action="attack", turn_key=str(10 + count))
        document = reduce(document, turn.changes)[0]
    assert _sim(document)["combat_state"]["ended_reason"] == "enemy_side_defeated"
    before = purse(_sim(document))
    document, _, said = _settled(document, turn.changes if turn else ())
    caravan = _sim(document)["world_economy"]["caravans"][caravan_id]
    assert caravan["loss_day"] is None and caravan["spared"] is True
    assert purse(_sim(document)) == before + 20  # a tenth of what its load cost, from its owner's account
    assert _sim(document)["world_economy"]["holders"]["holder:x:food"]["cash"] == 480
    assert "Its owner pays you 2 silver for saving the load." in said


def test_people_fighting_people_are_no_caravan_of_the_economy() -> None:
    document, _ = _met(_with_a_caravan(_campaign()), CARAVAN)
    assert "caravan" not in wayside.encounter_of(_sim(document))


def test_a_loaded_hero_is_asked_a_bigger_toll() -> None:
    document = _with_a_caravan(_campaign(coin=300))
    bare = wayside.toll_for(_sim(document))
    _sim(document)["player_state"]["inventory_state"]["items"] = [
        {"item_id": "goods:food", "name": "Grain", "qty": 50, "gear": {"kind": "goods", "definition_id": "goods:food"}}]
    assert wayside.toll_for(_sim(document)) == bare + 100 // wayside.TOLL_SHARE  # 50 grain worth 100 at base
