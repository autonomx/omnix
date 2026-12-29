"""Word: news and reputation (docs/rpg/design/news-and-reputation.md, section 16's unit gates)."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.word import day as D
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.rules.word import reputation as Rep
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import tales as Tales
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T

DAY = 1440
NOW = 10


def _place(name: str, settlement: str = "", kind: str = "town") -> dict:
    return {"name": name, "kind": kind, "land": {"settlement": settlement}}


def _route(one: str, other: str, travel: str, **more) -> dict:
    return {"id": f"route:{one}-{other}", "from": one, "to": other, "travel_time": travel, **more}


def _world() -> dict:
    return {
        "locations": {
            "millbrook": _place("Millbrook", "millbrook"), "mill": _place("The Mill", "millbrook", "building"),
            "ashford": _place("Ashford", "ashford"), "hills": _place("Hill Towns", "hills"),
            "fen": _place("Kessel Fen", "fen", "village"), "valley": _place("Hidden Valley", "valley"),
            "road": _place("The North Road", "", "road"), "isle": _place("Gull Isle", "isle"),
        },
        "routes": [_route("millbrook", "ashford", "2 days"), _route("ashford", "hills", "3 days"),
                   _route("hills", "fen", "5 days"), _route("millbrook", "road", "2 hours"),
                   _route("millbrook", "isle", "1 day", ways=["water"])],
        "npcs": {"npc:miller": {"name": "Hob the miller", "location_id": "mill"},
                 "npc:reeve": {"name": "The reeve", "location_id": "millbrook"},
                 "npc:red": {"name": "The Red Hand", "title": "bandit chief", "location_id": "millbrook"},
                 "npc:smith": {"name": "Tam the smith", "location_id": "millbrook"},
                 "npc:trapper": {"name": "Old Wes", "location_id": "ashford"}},
    }


def _document(**simulation) -> dict:
    return {"manifest": {"id": "c", "schema_version": 51},
            "state": {"player": {"name": "Asha"}, "word_heard": []},
            "simulation_state": {"rng_seed": 7, "world_model": _world(), "environment": {"absolute_minutes": NOW * DAY},
                                 "player_state": {"location_id": "millbrook"}, "word": S.empty(), **simulation}}


def test_a_region_is_said_by_the_name_its_places_carry() -> None:
    """The Vesper-9 playthrough: "Those who heal in sump levels", for a published world keeps no list of regions."""
    simulation = _document()["simulation_state"]
    simulation["world_model"]["locations"]["mill"].update(region_id="ent:regions:sump-levels", region_name="The Sump Levels")
    assert Tl.name_of(simulation, "ent:regions:sump-levels") == "The Sump Levels"
    assert Tl.name_of(simulation, "ent:regions:far-side") == "far side"  # none carries it: the id, readably


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _deed(sim: dict, word_id: str, act: str, weight: int, *, origin: str = "millbrook", day: int = NOW,
          named: bool = True, subjects=()) -> c.WordMade:
    row = R.word_row(word_id=word_id, act=act, day=day, minute=day * DAY, source="seen", actor=S.HERO,
                     subjects=subjects, place=origin, settlement=origin, witnesses=["npc:smith"])
    return R.made(row, [T.transmission(sim, kind="release", origin=origin, day=day, weight=weight, named=named,
                                       start_band="here")])


# -- travel ------------------------------------------------------------------------------------------------------------


def test_word_reads_deaths_by_familys_one_set() -> None:
    """Word and family read the same deaths (news-and-reputation.md, section 3; family.md, section 5)."""
    from app.apps.rpg.foundation.state.family_book import DEATH_CHANGES

    assert {cls.model_fields["type"].default for cls in R.DEATH_CHANGES} == set(DEATH_CHANGES)


def test_days_to_a_place_in_no_settlement_go_by_its_own_path_both_ways() -> None:
    """Family's news to a home in no settlement, and the law's notice there, by the path to that place (section 4)."""
    from app.apps.rpg.rules.crime.law import NO_ROUTE_DAYS
    from app.apps.rpg.rules.family.news import due_day

    document = _document()
    world = _sim(document)["world_model"]
    world["locations"]["camp"] = _place("Charcoal Camp", "", "camp")
    world["locations"]["lost"] = _place("Lost Hut", "", "hut")
    world["routes"].append(_route("road", "camp", "3 days"))
    sim = _sim(document)
    assert T.days_to(sim, "millbrook", "camp") == 4  # 2 hours, then 3 days
    assert T.days_to(sim, "ashford", "camp") == 6 == T.days_to(sim, "camp", "ashford")
    assert T.days_to(sim, "mill", "millbrook") == 0
    assert T.days_to(sim, "millbrook", "lost") == NO_ROUTE_DAYS and T.days_to(sim, "millbrook", "lost",
                                                                              messengers=False) == -1
    assert due_day(sim, NOW, "ashford", "camp") == NOW + 6 and due_day(sim, NOW, "mill", "millbrook") == NOW + 1
    world["means_of_word"] = {"coverage": "all", "divisor": 10}  # the means divide both ways alike
    assert T.days_to(sim, "ashford", "camp") == 1 == T.days_to(sim, "camp", "ashford")


def test_arrival_days_over_open_routes_water_included_and_no_path_no_arrival() -> None:
    sim = _sim(_document())
    days = T.arrival_days(sim, "mill")
    assert days["millbrook"] == 0 and days["ashford"] == 2 and days["hills"] == 5 and days["fen"] == 10
    assert days["isle"] == 1  # a water route carries word as a road does
    assert "valley" not in days  # no open path, no arrival
    assert T.arrival_days(sim, "mill", messengers=True)["valley"] == T.NO_ROUTE_DAYS


def test_a_closed_route_and_a_one_way_route() -> None:
    document = _document()
    world = _sim(document)["world_model"]
    world["routes"][0]["status"] = "blocked"
    assert "ashford" not in T.arrival_days(_sim(document), "millbrook")
    world = _sim(_document())["world_model"]
    sim = {**_sim(_document()), "world_model": {**world, "routes": [_route("ashford", "millbrook", "1 day",
                                                                            one_way=True)]}}
    assert "ashford" not in T.arrival_days(sim, "millbrook") and T.arrival_days(sim, "ashford")["millbrook"] == 1


def test_reach_by_weight_and_a_place_outside_a_settlement_released_at_the_nearest() -> None:
    sim = _sim(_document())
    four = T.transmission(sim, kind="release", origin="millbrook", day=NOW, weight=4, named=True, start_band="here")
    three = T.transmission(sim, kind="release", origin="millbrook", day=NOW, weight=3, named=True, start_band="here")
    assert four["reach"]["fen"] == NOW + 10 and "fen" not in three["reach"] and three["reach"]["hills"] == NOW + 5
    assert T.nearest_settlement(sim, "road") == ("millbrook", 1)
    sent, due = R.releases(sim, {}, ["road"], day=NOW, weight=2, named=True)
    assert not sent and due[0]["settlement"] == "millbrook" and due[0]["day"] == NOW + 1


def test_a_crier_halves_arrival_but_not_the_band() -> None:
    sim = _sim(_document())
    sent = T.transmission(sim, kind="crier", origin="millbrook", day=NOW, weight=4, named=True, start_band="here",
                          crier=True)
    assert sent["reach"]["hills"] == NOW + 3 and Tl.band_at(sent, "hills") == "far"


# -- the reducer -------------------------------------------------------------------------------------------------------


def test_a_word_is_made_once_and_transmitted_heard_and_dropped() -> None:
    document = _document()
    made = _deed(_sim(document), "fight:1", "defeated", 2)
    document, _ = reduce(document, [made])
    with pytest.raises(ChangeRejected):
        reduce(document, [made])
    heard = c.WordHeard(word_id="fight:1", band="here", named=True, day=NOW, settlement="millbrook", line="You beat")
    document, _ = reduce(document, [heard])
    assert S.heard(_sim(document), "fight:1")["band"] == "here" and document["state"]["word_heard"] == ["You beat"]
    document, _ = reduce(document, [c.WordDropped(word_ids=["fight:1"])])
    assert not S.word(_sim(document), "fight:1") and not S.heard(_sim(document), "fight:1")


# -- telling and reputation ----------------------------------------------------------------------------------------------


def _millbrook(document: dict) -> dict:
    sim = _sim(document)
    deeds = [_deed(sim, "fight:red", "defeated", 4, subjects=["npc:red"]),
             _deed(sim, "fight:wolves", "defeated", 3, subjects=["wolf"]),
             _deed(sim, "quest:mill", "helped", 1, subjects=["npc:miller"]),
             _deed(sim, "quest:reeve", "helped", 1, subjects=["npc:reeve"])]
    return reduce(document, deeds)[0]


def test_section_7s_example_by_the_rules() -> None:
    sim = _sim(_millbrook(_document()))
    assert Rep.reputation(sim, "millbrook", NOW) | {"words": []} == {"fame": 36, "level": "known",
                                                                     "traits": ["brave", "helpful"], "words": []}
    told = Rep.told_of_hero(sim, "millbrook", NOW, most=9)
    assert len(Rep.told_of_hero(sim, "millbrook", NOW, most=9, told_by="npc:miller")) == len(told) - 1  # not of themself
    ashford = Rep.reputation(sim, "ashford", NOW + 2)
    assert (ashford["fame"], ashford["level"]) == (21, "heard_of")
    assert Rep.reputation(sim, "ashford", NOW + 1)["fame"] == 0  # two days later, not one
    hills = Rep.reputation(sim, "hills", NOW + 5)
    assert (hills["fame"], hills["level"]) == (0, "unknown")  # its far tellings describe the hero
    told = Tl.telling(S.word(sim, "fight:red"), "hills", NOW + 5)
    assert told["band"] == "far" and told["named"] is False


def test_fame_fades_from_the_current_tellings_arrival() -> None:
    sim = _sim(_millbrook(_document()))
    assert Rep.reputation(sim, "millbrook", NOW + 90)["fame"] == 18
    assert Rep.fading(0, 400) == 0.0


def test_a_later_named_claim_names_the_hero_without_losing_the_detail() -> None:
    document = _document()
    sim = _sim(document)
    document, _ = reduce(document, [_deed(sim, "crime:barge", "offence", 3, named=False)])
    assert Rep.reputation(_sim(document), "millbrook", NOW)["fame"] == 0
    claim = R.transmit(_sim(document), "crime:barge", kind="claimed", origin="millbrook", day=NOW + 7, weight=3,
                       named=True, start_band="near")
    document, _ = reduce(document, [claim])
    told = Tl.telling(S.word(_sim(document), "crime:barge"), "millbrook", NOW + 7)
    assert told["band"] == "here" and told["named"] is True


def test_the_willingness_term_by_leanings_and_recognition() -> None:
    document = _millbrook(_document())
    sim = _sim(document)
    sim["npc_profiles"] = {"npc:smith": {"leanings": {"daring": "for"}}}
    assert Rep.willingness_term(sim, "npc:smith", NOW) == 2
    assert Rep.recognizes(sim, "npc:smith", NOW) is True
    assert Rep.recognizes(sim, "npc:trapper", NOW) is False  # Ashford has only heard of the hero


# -- hearing -------------------------------------------------------------------------------------------------------------


def test_the_hero_hears_a_better_telling_once_and_a_name_counts_as_better() -> None:
    document = _document()
    sim = _sim(document)
    told, lines = R.told(sim, "gm:x:1", "The ferry has stopped running.", ["millbrook"], source="game_master")
    assert any(isinstance(change, c.WordHeard) for change in told) and lines
    document, _ = reduce(document, told)
    again, _ = R.hear(_sim(document), S.word(_sim(document), "gm:x:1"), settlement="millbrook", day=NOW, how="asked")
    assert again == []


# -- lies and the hero's tales -------------------------------------------------------------------------------------------


def test_a_made_up_deed_about_a_living_person_is_contradicted_at_home_only_where_the_record_is_complete() -> None:
    sim = _sim(_document())
    lie = R.word_row(word_id="tale:killed:npc:red", act="killed", day=NOW, minute=0, source="hero", actor=S.HERO,
                     subjects=["npc:red"], true=False, home="millbrook")
    assert D.contradicted_at_home(sim, lie)  # lethal, and he's alive
    spared = {**lie, "act": "spared"}
    assert D.contradicted_at_home(sim, spared)
    sim["word"]["records"] = {"upgraded": True, "day": 0, "people_before": ["npc:red"], "dead_before": []}
    assert not D.contradicted_at_home(sim, spared)  # he was in the world before the upgrade: no complete record
    assert D.contradicted_at_home(sim, lie)


def test_the_dead_are_checked_by_the_world() -> None:
    document = _document()
    sim = _sim(document)
    sim["world_model"]["npcs"]["npc:red"]["dead"] = True
    told = Tales.tale(sim, "killed", "npc:red", settlement="millbrook", day=NOW, turn_key="1")
    assert told.refused and "not by your hand" in told.lines[0]
    sim["word"]["records"]["dead_before"] = ["npc:red"]
    told = Tales.tale(sim, "killed", "npc:red", settlement="millbrook", day=NOW, turn_key="1")
    assert told.refused and "long talked out" in told.lines[0]


def test_a_true_deed_with_a_record_is_carried_not_told_as_a_tale() -> None:
    document = _document()
    _sim(document)
    record = R.made(R.word_row(word_id="fight:9", act="defeated", day=NOW, minute=0, source="seen", actor=S.HERO,
                               subjects=["npc:red", "npc:a", "npc:b"], place="road"))
    document, _ = reduce(document, [record])
    told = Tales.tale(_sim(document), "defeated", "npc:b", settlement="millbrook", day=NOW, turn_key="1")
    assert not told.refused and told.changes[0].transmission["kind"] == "carried"
    assert told.changes[0].transmission["start_band"] == "near"


def test_a_deed_passed_on_is_told_as_told_here_with_the_quest_it_ended_and_where_it_was() -> None:
    """The playtest: "You pass it on: You did a service for Tamsin Rho." was narrated as the service done there and
    then, with its giver standing by, half a city away."""
    document = _document()
    sim = _sim(document)
    sim["quest_state"] = {"quests": [{"quest_id": "q:2", "giver_id": "npc:smith", "title": "Nails"}]}
    record = R.made(R.word_row(word_id=f"quest:q:2:{NOW - 1}", act="helped", day=NOW - 1, minute=0, source="seen",
                               actor=S.HERO, subjects=["npc:smith"], place="mill"))
    document, _ = reduce(document, [record])
    sim = _sim(document)
    people, places = sim["world_model"]["npcs"], sim["world_model"]["locations"]
    [said] = Tales.act(sim, f"word:carry:quest:q:2:{NOW - 1}", turn_key="1").lines
    where = f" at {places['mill']['name']}" if places["mill"].get("name") else ""
    name = people["npc:smith"].get("name") or "smith"
    assert said == (f'You tell the people here of your own deed: you did a service for {name}, in "Nails", '
                    f"yesterday{where}.")


def test_word_is_told_only_where_someone_is_by_to_hear_it() -> None:
    """Out in the wild with nobody by, a fight's word is not passed on to a settlement's people: refused, unoffered."""
    document = _document()
    record = R.made(R.word_row(word_id="fight:9", act="defeated", day=NOW, minute=0, source="seen", actor=S.HERO,
                               subjects=["npc:red"], place="road"))
    document, _ = reduce(document, [record])
    sim = _sim(document)
    assert any(act_id == "word:carry:fight:9" for act_id, _ in Tales.choices(sim))
    sim["player_state"]["location_id"] = "fen"  # a settlement where no one lives, and no one is about
    assert Tales.choices(sim) == [] and Tales.tale_choices(sim) == []
    told = Tales.act(sim, "word:carry:fight:9", turn_key="1")
    assert told.refused and told.lines == ["There is no one here to tell."]
    sim["present_npc_state"] = {"location_id": "fen", "present_npc_ids": ["npc:trapper"]}
    assert not Tales.act(sim, "word:carry:fight:9", turn_key="1").refused


def test_exposure_makes_one_lied_word_at_the_lies_weight() -> None:
    document = _document()
    sim = _sim(document)
    lie = R.word_row(word_id="tale:defeated:wyrm", act="defeated", day=NOW, minute=0, source="hero", actor=S.HERO,
                     subjects=["wyrm"], true=False, home="fen")
    sent = T.transmission(sim, kind="release", origin="millbrook", day=NOW, weight=4, named=True, start_band="near")
    document, _ = reduce(document, [R.made(lie, [sent])])
    exposed = R.expose(_sim(document), "tale:defeated:wyrm", "fen", NOW + 10)
    assert isinstance(exposed[0], c.LieExposed) and exposed[1].word["id"] == "lie:tale:defeated:wyrm"
    assert exposed[1].word["transmissions"][0]["weight"] == 4
    document, _ = reduce(document, exposed)
    assert R.expose(_sim(document), "tale:defeated:wyrm", "fen", NOW + 11) == []
    assert Rep.exposed_day(_sim(document), "tale:defeated:wyrm", "fen", NOW + 10) == NOW + 10


# -- the upgrade ----------------------------------------------------------------------------------------------------------


def test_the_upgrade_moves_rumours_and_marks_a_running_campaign() -> None:
    from app.apps.rpg.session.upgrades.word import upgrade_word

    document = _document()
    sim = _sim(document)
    del sim["word"]
    sim["active_rumors"] = [
        {"rumour_id": "r:1@mill", "place_id": "mill", "text": "The mill wheel cracked.", "heard": True},
        {"rumour_id": "r:1@ashford", "place_id": "ashford", "text": "The mill wheel cracked."},
        {"rumour_id": "r:1@road", "place_id": "road", "text": "The mill wheel cracked."}]
    document["state"]["turn_count"] = 4
    upgraded = upgrade_word(copy.deepcopy(document))
    word = _sim(upgraded)["word"]
    row = word["words"]["r:1"]
    assert sorted(item["origin"] for item in row["transmissions"]) == ["ashford", "millbrook"]
    assert word["heard"]["r:1"]["band"] == "here" and "active_rumors" not in _sim(upgraded)
    from app.apps.rpg.rules.rumours import news_here

    assert "r:1" not in [row["id"] for row in news_here(_sim(upgraded), "millbrook")]  # heard: not news again
    assert word["records"]["upgraded"] is True and "npc:red" in word["records"]["people_before"]
    assert upgrade_word(copy.deepcopy(upgraded)) == upgraded


# -- the deed step, crime's answer and the tick (agent review round 1) ---------------------------------------------------

from app.apps.rpg.rules.crime import law as L  # noqa: E402
from app.apps.rpg.rules.crime import record as CR  # noqa: E402
from app.apps.rpg.rules.word import deeds as Deeds  # noqa: E402
from app.apps.rpg.rules.word import world as WorldWord  # noqa: E402

LAW = "faction:council"


def _seen(*awake: str) -> dict:
    return {"place": "millbrook", "day": NOW, "minute": NOW * DAY, "awake": list(awake)}


def _made(changes: list) -> dict:
    return {change.word["id"]: change for change in changes if isinstance(change, c.WordMade)}


def test_a_fight_won_counts_every_foe_down_or_yielded_and_its_subjects_are_witnesses_not_a_crowd() -> None:
    sim = _sim(_document())
    fight = c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        "npc:red": {"side": "enemy", "kind": "person", "npc_id": "npc:red", "hp": 0},
        "npc:reeve": {"side": "enemy", "kind": "person", "npc_id": "npc:reeve", "hp": 4, "status": "yielded"},
        "enemy:wolf:1": {"side": "enemy", "definition_id": "wolf", "hp": 0}}})
    made, _ = Deeds.deeds(sim, [fight], seen=_seen("npc:smith"), revision=5)
    word = _made(made)["fight:5"].word
    assert word["subjects"] == ["npc:red", "npc:reeve", "wolf"]
    assert word["witnesses"] == ["npc:red", "npc:reeve", "npc:smith"]
    assert word["transmissions"][0]["weight"] == 3  # defeated 2, a titled foe +1, one onlooker: no crowd


def test_a_deed_only_the_party_saw_is_a_record() -> None:
    sim = _sim(_document())
    gift = c.ItemRemoved(item_id="item:1", to_npc="npc:smith")
    made, _ = Deeds.deeds(sim, [gift], seen=_seen(), revision=5)
    word = next(iter(_made(made).values())).word
    assert word["witnesses"] == ["npc:smith"] and word["transmissions"]  # the receiver saw it
    fight = c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        "enemy:wolf:1": {"side": "enemy", "definition_id": "wolf", "hp": 0}}})
    record = _made(Deeds.deeds(sim, [fight], seen=_seen(), revision=6)[0])["fight:6"].word
    assert record["transmissions"] == [] and record["witnesses"] == []


def test_a_quest_done_away_from_its_giver_reaches_the_givers_town_when_word_would() -> None:
    sim = _sim(_document())
    sim["quest_state"] = {"quests": [{"quest_id": "q:1", "giver_id": "npc:trapper", "title": "Traps"}]}
    done = c.QuestStatusChanged(quest_id="q:1", status="completed")
    made = _made(Deeds.deeds(sim, [done], seen=_seen(), revision=5)[0])
    word = made[f"quest:q:1:{NOW}"]
    assert word.word["transmissions"] == [] and word.due == [{**word.due[0], "settlement": "ashford", "day": NOW + 2}]
    away = _made(Deeds.deeds(sim, [done], seen=None, revision=5)[0])[f"quest:q:1:{R.day_of(sim)}"]
    assert [item["origin"] for item in away.word["transmissions"]] == ["ashford"] and not away.due


def test_an_attacks_living_victim_talks_and_an_assault_is_one_word() -> None:
    sim = _sim(_document())
    act = c.ActCommitted(act_id="act:1:0", law_id=LAW, kind="assault", place_id="millbrook", victim_id="npc:smith",
                         decisions=[{"npc_id": "npc:reeve", "decision": "quiet", "due": 0}], present=["npc:reeve"])
    document, _ = reduce(_document(), [act])
    made = _made(Deeds.deeds(_sim(document), [act], seen=_seen("npc:reeve"), revision=5)[0])
    assert list(made) == ["attack:5:npc:smith"] and made["attack:5:npc:smith"].word["transmissions"]
    assert made["attack:5:npc:smith"].word["incident"] == CR.incident_of("act:1:0")
    del sim


def test_an_offences_word_is_held_on_crimes_answer_struck_when_no_report_is_due_and_released_otherwise() -> None:
    asked = c.ActCommitted(act_id="act:2:0", law_id=LAW, kind="theft", place_id="millbrook", victim_id="npc:smith",
                           decisions=[{"npc_id": "npc:smith", "decision": "ask_back", "due": 0}], present=["npc:smith"])
    document, _ = reduce(_document(), [asked])
    made = _made(Deeds.deeds(_sim(document), [asked], seen=_seen("npc:smith"), revision=5)[0])
    word_id = f"crime:{CR.incident_of('act:2:0')}"
    assert made[word_id].held["act_id"] == "act:2:0" and made[word_id].word["transmissions"] == []
    document, _ = reduce(document, list(made.values()))
    assert D.segment(_sim(document), before=NOW * DAY, after=NOW * DAY + 60)[0] == []  # still held that day
    released, _ = D.segment(_sim(document), before=NOW * DAY, after=(NOW + 1) * DAY)
    assert isinstance(released[0], c.WordTransmitted) and released[0].released == "held"  # the turn-over: word is out
    quiet = c.ActCommitted(act_id="act:3:0", law_id=LAW, kind="theft", place_id="millbrook", victim_id="npc:smith",
                           decisions=[{"npc_id": "npc:reeve", "decision": "quiet", "due": 0}], present=["npc:reeve"])
    document, _ = reduce(_document(), [quiet])
    struck = _made(Deeds.deeds(_sim(document), [quiet], seen=_seen("npc:reeve"), revision=6)[0])
    assert struck[f"crime:{CR.incident_of('act:3:0')}"].word["transmissions"] == [] and not struck[
        f"crime:{CR.incident_of('act:3:0')}"].held  # a record: no report is due


def test_report_due_and_answer_open() -> None:
    sim = {"law": {"hushed": {"act:1|npc:a": {"status": "paid"}, "act:1|npc:b": {"status": "open"}}}}
    act = {"act_id": "act:1", "law_id": LAW}
    assert not CR.report_due(sim, {**act, "decisions": [{"npc_id": "npc:a", "decision": "hush"}]})  # a paid hush
    assert CR.report_due(sim, {**act, "decisions": [{"npc_id": "npc:b", "decision": "hush"}]})
    assert CR.answer_open(sim, {**act, "decisions": [{"npc_id": "npc:b", "decision": "hush"}]})
    assert CR.report_due(sim, {**act, "decisions": [{"npc_id": "npc:c", "decision": "quiet", "done": "reported"}]})
    assert not CR.report_due(sim, {**act, "decisions": [{"npc_id": "npc:c", "decision": "report_later"}]},
                             owner="npc:c")  # restitution leaves the owner's own decision out


def test_an_identified_case_names_its_word_once_and_due_releases_land_on_their_day() -> None:
    document = _document()
    sim = _sim(document)
    row = R.word_row(word_id="crime:inc:9", act="robbed", day=NOW, minute=0, source="seen", actor=S.HERO,
                     place="millbrook", settlement="millbrook", incident="inc:9")
    document, _ = reduce(document, [R.made(row, due=[{"settlement": "ashford", "day": NOW + 2, "weight": 2,
                                                       "named": False, "kind": "release"}])])
    sim = _sim(document)
    sim["law"] = {"cases": {LAW: {"inc:9": {"identified": {"day": NOW + 1}, "place_id": "millbrook"}}}}
    named = D.segment(sim, before=NOW * DAY, after=NOW * DAY + 60)[0]
    assert named[0].transmission["kind"] == "identified" and named[0].transmission["named"] is True
    assert named[0].transmission["day"] == NOW + 1
    # nothing due yet (the caravans' cut-in day, living-world.md section 3, is word's own bookkeeping)
    assert [change for change in D.daily(sim, day=NOW + 1)[0] if not isinstance(change, c.WordCaravansRead)] == []
    due = D.daily(sim, day=NOW + 2)[0]
    assert due[0].released == "due" and due[0].transmission["origin"] == "ashford"


def test_the_laws_notice_is_stored_relative_days() -> None:
    sim = _sim(_document())
    sim["world_model"]["watch"] = [{"location_id": "millbrook", "group_id": "council"},
                                   {"location_id": "ashford", "group_id": "council"},
                                   {"location_id": "valley", "group_id": "council"}]
    notice = L.notice_for(sim, LAW, "mill")
    assert notice == {"ashford": 2, "millbrook": 0, "valley": T.NO_ROUTE_DAYS}
    assert L.notice_days(sim, {"place_id": "mill", "notice": notice}, "ashford") == 2
    assert L.notice_days(sim, {"place_id": "mill", "notice": notice}, "hills") == T.NO_ROUTE_DAYS


def test_a_war_declared_is_word_from_both_seats() -> None:
    sim = _sim(_document())
    sim["politics"] = {"polities": {"p:a": {"name": "Aston", "seat": "millbrook", "offices": {}},
                                    "p:b": {"name": "Brede", "seat": "hills", "offices": {}}}}
    war = c.WarMoved(polity_id="p:a", day=NOW, wars={"w:1": {"a": "p:a", "b": "p:b", "since": NOW}})
    made = _made(WorldWord.politics_word(sim, sim, [war], [], day=NOW))
    assert sorted(item["origin"] for item in made["war:declared:w:1"].word["transmissions"]) == ["hills", "millbrook"]


def test_a_true_claim_starts_near_and_a_lies_word_says_what_it_was_about() -> None:
    document = _document()
    sim = _sim(document)
    document, _ = reduce(document, [_deed(sim, "crime:barge", "offence", 3, named=False, subjects=["npc:red"])])
    told = Tales.act(_sim(document), "word:claim:crime:barge", turn_key="1", day=NOW)
    assert not told.refused and told.changes[0].transmission["start_band"] == "near"
    lie = R.word_row(word_id="tale:defeated:wolf", act="defeated", day=NOW, minute=0, source="hero", actor=S.HERO,
                     subjects=["wolf"], true=False)
    document, _ = reduce(document, [R.made(lie)])
    exposed = R.expose(_sim(document), "tale:defeated:wolf", "millbrook", NOW)
    assert exposed[1].word["subjects"] == ["wolf"]
    from app.apps.rpg.rules.rumours import news_here

    document, _ = reduce(document, exposed)
    assert all(not S.about_hero(row) for row in news_here(_sim(document), "millbrook"))  # the hero's own aren't news


def test_a_quest_for_a_giver_elsewhere_in_the_heros_town_starts_there() -> None:
    sim = _sim(_document())
    sim["quest_state"] = {"quests": [{"quest_id": "q:2", "giver_id": "npc:smith", "title": "Nails"}]}
    seen = {"place": "mill", "day": NOW, "minute": NOW * DAY, "awake": []}
    word = _made(Deeds.deeds(sim, [c.QuestStatusChanged(quest_id="q:2", status="completed")], seen=seen,
                             revision=5)[0])[f"quest:q:2:{NOW}"]
    assert [item["origin"] for item in word.word["transmissions"]] == ["millbrook"] and not word.due


def test_a_rulers_messenger_hears_a_war_declared_on_them_at_their_own_seat() -> None:
    sim = _sim(_document())
    sim["player_state"]["location_id"] = "ashford"  # away from both seats: the messenger finds them
    sim["politics"] = {"polities": {
        "p:a": {"name": "Aston", "seat": "millbrook", "offices": {}},
        "p:b": {"name": "Brede", "seat": "hills", "offices": {"o:r": {"kind": "ruler", "holder": "hero"}}}}}
    war = c.WarMoved(polity_id="p:a", day=NOW, wars={"w:1": {"a": "p:a", "b": "p:b", "since": NOW}})
    heard = [change for change in WorldWord.politics_word(sim, sim, [war], [], day=NOW) if isinstance(change, c.WordHeard)]
    assert [(change.how, change.settlement) for change in heard] == [("messenger", "hills")]


# -- build step 6: challengers and what people say of you ---------------------------------------------------------------

from app.apps.rpg.rules.word import challengers as Challengers  # noqa: E402


def _famous_and_brave(document: dict) -> dict:
    sim = _sim(document)
    deeds = [_deed(sim, f"fight:{n}", "defeated", 5, subjects=[f"npc:x{n}"]) for n in range(4)]
    return reduce(document, deeds)[0]


def test_a_famous_brave_hero_draws_a_challenger_at_most_once_a_season(monkeypatch) -> None:
    from app.apps.rpg.rules import fight_core as runtime_core

    monkeypatch.setattr(runtime_core, "deterministic_roll", lambda *_args, **_kw: 1)
    document = _famous_and_brave(_document())
    sim = _sim(document)
    assert Rep.reputation(sim, "millbrook", NOW)["level"] == "famous"
    card = Challengers.due(sim, "road", turn_key="1")
    assert card is not None and card["kind"] == "hostile" and card["challenger"] is True
    document, _ = reduce(document, [c.ChallengerMet(day=NOW)])
    assert Challengers.due(_sim(document), "road", turn_key="2") is None  # one a season
    assert Challengers.due(_sim(_document()), "road", turn_key="1") is None  # unknown: no one comes


def test_asked_what_folk_say_of_them_the_hero_hears_their_name_and_the_words_told_of_it() -> None:
    from app.apps.rpg.rules.player.requests import status

    lines = status(_sim(_millbrook(_document())), ("standing",)).lines
    assert "Your name here: known (brave, helpful)." in lines
    assert any(line.startswith("They say: you ") for line in lines)
    assert not any("Your name here" in line for line in status(_sim(_document()), ("standing",)).lines)


def test_what_people_say_of_you_and_a_persons_card() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import _heard_of_you, _reputation

    sim = _sim(_millbrook(_document()))
    rows = _reputation(sim)
    assert [(row["place_id"], row["level"]) for row in rows] == [("millbrook", "known")]
    assert rows[0]["known_for"] == ["brave", "helpful"] and rows[0]["said"] and rows[0]["here"] is True
    assert _heard_of_you(sim, "npc:smith")["heard_of_you"]
    assert _heard_of_you(sim, "npc:trapper") == {}  # Ashford hasn't heard yet on the day


def test_familys_events_are_word_at_the_wedding_and_the_home() -> None:
    """Family's events as word (section 10): a wedding at its place, a birth at the home; the hero's own are about the
    hero, never news told back to them."""
    from app.apps.rpg.rules.word.deeds import deeds

    document = _document()
    sim = _sim(document)
    sim["family"] = {"ties": {"kin:wed:x": {"id": "kin:wed:x", "kind": "partner", "a": "npc:smith", "b": "npc:reeve",
                                             "state": "wed", "since": NOW, "source": "made"}},
                     "home": {"place": "mill"}}
    wed = c.Wed(tie_id="kin:wed:x", day=NOW, place="millbrook")
    born = c.ChildBorn(expecting_id="e1", person={"id": "person:born:hero:1", "name": "child",
                                                  "born": {"day": NOW - 1, "exact": True}},
                       ties=[{"id": "kin:born:1", "kind": "parent", "a": "hero", "b": "person:born:hero:1"}],
                       care={"home": "mill"})
    match = c.MatchMade(tie={"id": "kin:match:1", "kind": "partner", "a": "hero", "b": "npc:reeve", "state": "wed"},
                        polity_id="polity:x", day=NOW)
    made, _ = deeds(sim, [wed, born, match])
    words = {change.word["id"]: change.word for change in made if isinstance(change, c.WordMade)}
    assert words["family:wed:kin:wed:x"]["text"] == "Tam the smith and The reeve were wed."
    assert words["family:wed:kin:wed:x"]["actor"] == "" and words["family:wed:kin:wed:x"]["settlement"] == "millbrook"
    assert words["family:born:person:born:hero:1"]["actor"] == S.HERO  # the hero's child: about the hero
    assert words["family:born:person:born:hero:1"]["place"] == "mill"
    assert words["family:born:person:born:hero:1"]["day"] == NOW - 1  # dated by the birth
    matched = words["family:wed:kin:match:1"]  # a house's match: word where the hero is, about the hero
    assert matched["actor"] == S.HERO and matched["text"].startswith("The stranger and ") and "by match" in matched["text"]
    heard = [change.word_id for change in made if isinstance(change, c.WordHeard)]
    # Others' wedding is the world's (the lives tick, on its day): never heard where the hero ends the turn, but as its
    # word reaches them (living-world.md, section 5); their own child isn't news
    assert heard == []
    again, _ = deeds(_sim(reduce(document, made)[0]), [wed])
    assert not [change for change in again if isinstance(change, c.WordMade)]  # one word an event


def test_a_worlds_words_for_word_parse_and_are_read() -> None:
    """A world's words for word (section 12): its play section, checked; the fame levels, traits, crier and means read
    from the world model; the engine's own names where it writes none."""
    from app.apps.rpg.edge.api.payloads.player_view import _reputation
    from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
    from app.apps.rpg.rules.word.reputation import crier_word, level_word, trait_word
    from app.apps.rpg.rules.word.tales import _crier_name

    words = {"levels": {"known": "a name in every taproom"}, "traits": {"brave": "bold"}, "crier": "the market crier",
             "means": {"divisor": 4}}
    sections, findings = parse_play_sections({"word": words})
    assert not findings and sections.word is not None and sections.word.written()
    _, bad = parse_play_sections({"word": {"levels": {"legendary": "x"}}})
    assert bad and bad[0].startswith("play_section_invalid:word:")
    sim = _sim(_millbrook(_document()))
    assert level_word(sim, "heard_of") == "heard of" and trait_word(sim, "brave") == "brave"
    assert crier_word(sim) == "the crier" and T.means_of_word(sim) == {}
    sim["world_model"]["word_words"] = sections.word.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    assert T.means_of_word(sim) == {"coverage": "all", "divisor": 4}
    assert _crier_name(sim) == "the market crier" and _crier_name(sim, bare=True) == "market crier"
    sim["world_model"]["word_words"] = {"crier": "a feed booster"}
    assert (_crier_name(sim), _crier_name(sim, start=True)) == ("the feed booster", "The feed booster")
    sim["world_model"]["word_words"] = {"crier": "Old Bell"}
    assert _crier_name(sim) == "Old Bell" and _crier_name(sim, bare=True) == "Old Bell"
    sim["world_model"]["word_words"] = sections.word.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    row = _reputation(sim)[0]
    assert row["level"] == "a name in every taproom" and row["known_for"][0] == "bold"


def test_a_beats_reach_and_its_facts_told_to_are_authored() -> None:
    """A beat's ``reach`` and each fact's ``told_to`` in the bundle (section 12), kept only when written."""
    import pydantic

    from app.apps.rpg.genesis.worlds.world_play_sections import GoalBeat

    beat = GoalBeat.model_validate({"id": "b1", "rumour": "The bridge is out.", "reach": 4,
                                    "sets": [{"fact": "bridge_out", "told_to": "far"}, {"fact": "toll_up"}]})
    dumped = beat.model_dump(mode="json")
    assert dumped["reach"] == 4 and dumped["sets"][0]["told_to"] == "far" and "told_to" not in dumped["sets"][1]
    assert "reach" not in GoalBeat.model_validate({"id": "b2"}).model_dump(mode="json")
    with pytest.raises(pydantic.ValidationError):
        GoalBeat.model_validate({"id": "b3", "reach": 6})


# -- the merged-features review (2026-12-17) -------------------------------------------------------------------------

def test_a_launched_towns_crier_is_read_from_its_ground_and_a_district_has_one() -> None:
    sim = _sim(_document())
    sim["world_model"]["locations"]["millbrook"] = {"name": "Millbrook", "kind": "location",
                                                    "land": {"settlement": "millbrook", "kind": "town"}}
    assert Tales._has_crier(sim, "millbrook")
    sim["world_model"]["locations"]["millbrook"]["land"] = {"settlement": "millbrook", "kind": "", "size": "city"}
    assert Tales._has_crier(sim, "millbrook") and Tales._has_crier(sim, "region:docks")
    assert not Tales._has_crier(sim, "fen")  # a village has none


def test_a_sources_weight_one_word_in_the_wilds_reaches_the_nearest_settlement() -> None:
    made, _ = R.told(_sim(_document()), "gm:1", "Wolves on the north road.", ["road"], source="rumour", weight=1)
    word = next(change for change in made if isinstance(change, c.WordMade))
    assert [row["settlement"] for row in word.due] == ["millbrook"]
    assert T.arrival_days(_sim(_document()), "") == {}  # a word with nowhere to start reaches nowhere


def test_the_heros_own_office_isnt_news_to_them_and_a_regency_takes_no_office(monkeypatch: pytest.MonkeyPatch
                                                                             ) -> None:
    from app.apps.rpg.rules.word import world as W

    monkeypatch.setattr(W, "_polity", lambda simulation, polity_id: {
        "name": "Millbrook", "seat": "millbrook", "offices": {"ruler": {"kind": "ruler"}}})
    sim = _sim(_document())  # the hero is at Millbrook, the seat

    def word(change: c.StateChange) -> list:
        return W.politics_word(sim, sim, [change], [], day=NOW)

    chosen = word(c.OfficeFilled(polity_id="polity:x", office_id="ruler", holder=S.HERO, how="chosen", day=NOW))
    assert [change for change in chosen if isinstance(change, c.WordMade)]
    assert not [change for change in chosen if isinstance(change, c.WordHeard)]  # their own office: not news to them
    for how in ("came_of_age", "regent"):
        regency = word(c.OfficeFilled(polity_id="polity:x", office_id="ruler", holder="npc:reeve", how=how, day=NOW))
        assert not [change for change in regency if isinstance(change, c.WordMade)]
    other = word(c.OfficeFilled(polity_id="polity:x", office_id="ruler", holder="npc:reeve", how="chosen", day=NOW))
    assert [change for change in other if isinstance(change, c.WordHeard)]  # someone else's: heard there


def test_a_written_means_of_word_with_nothing_faster_switches_the_eras_off() -> None:
    sim = _sim(_document())
    sim["world_model"]["genre"] = "cyberpunk"
    assert T.means_of_word(sim)  # the era's feeds
    sim["world_model"]["word_words"] = {"means": {}}
    assert T.means_of_word(sim) == {"coverage": "all", "divisor": 1}


def test_gifts_are_one_word_a_recipient_a_day_and_only_deeds_are_boasted_or_denied() -> None:
    from app.apps.rpg.rules.word.deeds import deeds

    sim = _sim(_document())
    gifts = [c.ItemRemoved(item_id=f"bread:{n}", to_npc="npc:smith") for n in range(3)]
    made, _ = deeds(sim, gifts, seen={"awake": ["npc:smith", "npc:reeve"]})
    assert len([change for change in made if isinstance(change, c.WordMade)]) == 1
    document = _document()
    wed = R.word_row(word_id="family:wed:t", act="told", day=NOW, minute=NOW * DAY, source="family", actor=S.HERO,
                     place="millbrook", settlement="millbrook", text="The stranger and Tam the smith were wed.")
    document = reduce(document, [R.made(wed, [T.transmission(_sim(document), kind="release", origin="millbrook",
                                                             day=NOW, weight=3, named=True, start_band="here")])])[0]
    acts = [act for act, _ in Tales.choices(_sim(document))]
    assert not [act for act in acts if act.endswith(":family:wed:t") and (":boast:" in act or ":deny:" in act)]


def test_an_office_and_a_wedding_of_a_hero_word_names_are_told_with_the_name() -> None:
    from app.apps.rpg.rules.word import telling as Tl

    sim = _sim(_document())

    def said(act: str, source: str, text: str, named: bool, hero: str) -> str:
        row = R.word_row(word_id=f"{source}:t", act=act, day=NOW, minute=NOW * DAY, source=source, actor=S.HERO,
                         subjects=["npc:smith"], place="millbrook", settlement="millbrook", text=text)
        return Tl.line(sim, row, {"band": "here", "named": named}, settlement="millbrook", day=NOW, hero_name=hero)

    wed, office = "The stranger and Tam the smith were wed.", "The stranger takes office in Ashmark."
    assert said("told", "family", wed, True, "Wren") == "Wren and Tam the smith were wed."
    assert said("told", "family", wed, True, "you") == "You and Tam the smith were wed."
    assert said("told", "family", wed, False, "Wren") == wed
    assert said("took_office", "politics", office, True, "you").startswith("You took office in ")
    assert said("took_office", "politics", office, False, "you") == office


def test_word_of_an_office_says_which_office_it_is() -> None:
    from app.apps.rpg.rules.word.world import _office_line

    sim = {"world_model": {"npcs": {"npc:vane": {"name": "Vane"}}}, "politics": {"polities": {"p:hall": {"name": "The Hall"}}}}
    assert _office_line(sim, "npc:vane", "takes", "p:hall", {"kind": "chair", "title": "Master of the Hall"}) \
        == "Vane takes office in The Hall, as Master of the Hall."
    assert _office_line(sim, "npc:vane", "loses", "p:hall", {"kind": "seat", "title": "Gate Bench"}) \
        == "Vane loses office in The Hall: Gate Bench."
    assert _office_line(sim, "npc:vane", "takes", "p:hall", {}) == "Vane takes office in The Hall."
