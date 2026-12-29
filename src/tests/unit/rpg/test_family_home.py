"""Family, build steps 3 and 4 (docs/rpg/design/family.md, sections 6 to 8): the wedding, a marriage's end, a home,
a child expected and born, care's state machine, milestones and a home lost."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.family import acts, home
from app.apps.rpg.rules.family.outcomes import family_consequences

DAY = 10
COUPLE = {"id": "kin:committed:npc:fay:3", "kind": "partner", "a": "hero", "b": "npc:fay", "state": "couple",
          "since": 3, "source": "made"}


def _person(name: str, **extra) -> dict:
    return {"id": name, "name": name.split(":")[-1].title(), "location_id": "loc:home", **extra}


def _simulation(*, family: dict | None = None, day: int = DAY, where: str = "loc:home") -> dict:
    people = {"npc:fay": _person("npc:fay"), "npc:gil": _person("npc:gil", location_id="loc:mill",
                                                                 kin=[{"id": "kin:gil-fay", "tie": "child",
                                                                       "with": "npc:fay"}]),
              "npc:hal": _person("npc:hal", age_band="child")}
    return {"world_model": {"npcs": people, "locations": {}}, "environment": {"absolute_minutes": day * 1440},
            "player_state": {"location_id": where},
            "present_npc_state": {"location_id": where, "present_npc_ids": ["npc:fay", "npc:hal"]},
            "relationship_state": {"npc:fay": {"trust": 40},
                                                                           "npc:gil": {"trust": 10}},
            "family": family or {}}


def _doc(simulation: dict) -> dict:
    return {"manifest": {}, "state": {}, "simulation_state": simulation, "runtime_state": {}}


def _after(simulation: dict, changes: list) -> dict:
    document, _ = reduce(_doc(copy.deepcopy(simulation)), list(changes))
    return document["simulation_state"]


def test_a_couple_weds_and_the_marriage_can_end():
    sim = _simulation(family={"ties": {COUPLE["id"]: COUPLE}})
    asked = acts.act(sim, "npc:fay", "wed")
    assert not asked.refused and any(isinstance(change, c.Wed) for change in asked.changes)
    wed = _after(sim, asked.changes)
    assert K.partner_tie(wed, K.HERO, "npc:fay")["state"] == "wed"
    assert acts.act(wed, "npc:fay", "wed").refused
    ended = acts.act(wed, "npc:fay", "end_marriage")
    assert [change.by for change in ended.changes if isinstance(change, c.MarriageEnded)] == ["hero"]
    assert any(isinstance(change, c.RegardChanged) and change.delta == acts.LEAVER_COST for change in ended.changes)
    assert not K.current_partner(_after(wed, ended.changes), K.HERO)


def test_no_wedding_without_a_vow_and_none_with_a_child():
    sim = _simulation()
    assert acts.act(sim, "npc:fay", "wed").refused
    assert acts.act(sim, "npc:hal", "wed").refused  # a child: never
    off = {**sim, "family": {"ties": {COUPLE["id"]: COUPLE}}, "campaign_rules": {"settings": {"family": "off"}}}
    assert acts.act(off, "npc:fay", "wed").refused


def test_a_spouse_request_stands_a_day_then_ends_it():
    sim = _simulation(family={"ties": {COUPLE["id"]: {**COUPLE, "state": "wed"}}})
    ended = c.RomanceEnded(npc_id="npc:fay", by="them", reason="unhappy", day=DAY, until=DAY + 30)
    made, _ = family_consequences(sim, [ended])
    assert [type(change) for change in made] == [c.MarriageAsked]
    asked = _after(sim, made)
    assert home.requests_day(asked, DAY)[0] == []  # not the same day
    granted, said = home.requests_day(asked, DAY + 1)
    assert [change.by for change in granted] == ["them"] and said


def test_a_child_is_expected_and_born_on_the_due_day():
    sim = _simulation(family={"ties": {COUPLE["id"]: COUPLE}, "home": {"place": "loc:home", "kind": "partner",
                                                                        "since": 1}})
    asked = acts.act(sim, "npc:fay", "child")
    expecting = next(change for change in asked.changes if isinstance(change, c.ChildExpected))
    due = expecting.expecting["due"]
    assert due == DAY + acts.TERM_DAYS["brisk"]
    waiting = _after(sim, asked.changes)
    assert home.births(waiting, due - 1)[0] == []
    born, lines = home.births({**waiting, "environment": {"absolute_minutes": due * 1440}}, due)
    child = f"person:born:hero:{due}"
    assert any(isinstance(change, c.ChildBorn) and change.person["id"] == child for change in born) and lines
    after = _after(waiting, born)
    assert K.close_kin(after, child) == {"hero": "parent", "npc:fay": "parent"}
    assert after["family"]["care"][child]["state"] == "cared"  # the hero is at the home
    assert after["family"]["closeness"][child]["hero"]["value"] == home.BORN_AT_HOME
    assert K.is_minor(after, child)


def test_care_goes_to_grace_then_taken_in_by_kin():
    family = {"home": {"place": "loc:home", "kind": "partner", "since": 1},
              "care": {"npc:hal": {"state": "cared", "since": 1, "home": "loc:home"}},
              "ties": {"kin:hal-fay": {"id": "kin:hal-fay", "kind": "parent", "a": "npc:fay", "b": "npc:hal",
                                       "by": "birth", "since": 1, "source": "made"}}}
    sim = _simulation(family=family, where="loc:road")
    sim["world_model"]["npcs"]["npc:fay"]["location_id"] = "loc:mill"  # no one at home
    graced, said = home.care_day(sim, DAY)
    assert graced[0].care["state"] == "grace" and said
    waiting = _after(sim, graced)
    assert home.care_day(waiting, DAY + 3)[0] == []
    taken, _ = home.care_day(waiting, DAY + home.GRACE_DAYS)
    assert taken[0].care == {**taken[0].care, "state": "taken_in", "by": "npc:fay"}
    back = _after(waiting, taken)
    assert home.care_day(back, DAY + 20)[0] == []  # taken in: nothing worse
    sim["player_state"]["location_id"] = "loc:home"
    assert home.care_day(sim, DAY)[0] == []  # the hero at home is enough


def test_milestones_fall_on_their_seeded_day_once():
    family = {"born": {"npc:hal": {"day": 0, "exact": True, "in_play": True}},
              "care": {"npc:hal": {"state": "cared", "since": 0, "home": "loc:home"}}}
    sim = _simulation(family=family, day=40)
    last = max(day for day in range(1, 400) if home.K.stage_of(sim, "npc:hal", day) == "infant")
    assert home.milestones_day(sim, last // 2) == ([], [])  # a newborn doesn't walk or talk
    reached, lines = home.milestones_day(sim, last)
    assert {change.kind for change in reached} == {"first_word", "first_steps"} and lines
    assert home.milestones_day(_after(sim, reached), last)[0] == []


def test_a_home_whose_holding_ends_is_lost_and_the_keeper_takes_the_children():
    family = {"home": {"place": "loc:home", "kind": "holding", "holding_id": "h:1", "since": 1, "keeper": "npc:fay"},
              "care": {"npc:hal": {"state": "cared", "since": 1, "home": "loc:home"}}}
    sim = _simulation(family=family)
    sold = c.HoldingChanged(holding_id="h:1", record={"state": "seized"})
    made, lines = family_consequences(sim, [sold])
    assert isinstance(made[0], c.HomeLost) and made[0].why == "seized" and lines
    moved = next(change for change in made if isinstance(change, c.CareChanged))
    assert moved.care["with"] == "npc:fay" and moved.care["state"] == "cared"
    after = _after(sim, made)
    assert after["family"]["home"] == {} and home.able_carers(after, "npc:hal") == ["npc:fay"]


def test_taking_in_an_orphan_needs_a_home():
    sim = _simulation()
    assert acts.act(sim, "npc:hal", "adopt").refused
    homed = {**sim, "family": {"home": {"place": "loc:home", "kind": "partner", "since": 1}}}
    taken = acts.act(homed, "npc:hal", "adopt")
    assert not taken.refused
    after = _after(homed, taken.changes)
    assert K.close_kin(after, "npc:hal")["hero"] == "parent"
    assert after["family"]["care"]["npc:hal"]["state"] == "cared"


def test_the_hero_kin_from_the_wizard_make_one_graph():
    from app.apps.rpg.rules.family.hero_kin import hero_kin

    sim = _simulation()
    made = hero_kin(sim, [{"who": "parent", "name": "Mara"}, {"who": "sibling", "name": "Tam"},
                          {"who": "step_parent", "name": "Odo", "partner_of": 1, "raised": True}], home="loc:home")
    after = _after(sim, [made])
    mother, brother, step = "person:hero_kin:1", "person:hero_kin:2", "person:hero_kin:3"
    assert K.close_kin(after, K.HERO) == {mother: "parent", brother: "sibling", step: "parent"}
    assert K.close_kin(after, brother)[mother] == "parent" and K.close_kin(after, brother)[step] == "parent"
    assert K.current_partner(after, mother) == step
    assert after["family"]["hero"]["kin_made"] is True


def test_the_hero_kin_refuse_what_cannot_be_made_whole():
    import pytest

    from app.apps.rpg.foundation.state.reducer import ChangeRejected
    from app.apps.rpg.rules.family.hero_kin import KinRefused, hero_kin

    sim = _simulation()
    with pytest.raises(KinRefused):
        hero_kin(sim, [{"who": "child", "name": "Ivo", "grown": True}])  # an adult hero has no grown child
    with pytest.raises(KinRefused):
        hero_kin(sim, [{"who": "child", "name": "Ivo"}])  # a young child lives with someone
    with pytest.raises(KinRefused):
        hero_kin(sim, [{"who": "parent", "name": f"P{n}"} for n in range(4)])
    spouse = hero_kin(sim, [{"who": "spouse", "name": "Rin"}, {"who": "child", "name": "Ivo"}])
    after = _after(sim, [spouse])
    assert K.partner_tie(after, K.HERO, "person:hero_kin:1")["state"] == "wed"
    assert K.is_minor(after, "person:hero_kin:2") and after["family"]["care"]["person:hero_kin:2"]["state"] == "cared"
    with pytest.raises(ChangeRejected):
        _after(after, [spouse])  # once, at launch
    taken = _simulation(family={"ties": {COUPLE["id"]: COUPLE}})
    with pytest.raises(ChangeRejected):
        _after(taken, [hero_kin(taken, [{"who": "spouse", "name": "Rin"}])])  # one partner
    # A step-parent with parents together is refused with the wizard's reason, never the reducer's bare one.
    three = [{"who": "parent", "name": "Ilse"}, {"who": "parent", "name": "Odo"},
             {"who": "step_parent", "name": "Bram", "partner_of": 1}]
    with pytest.raises(KinRefused, match="parted or separated"):
        hero_kin(sim, three)
    separated = [{**three[0], "parents": "separated"}, three[1], three[2]]
    with pytest.raises(KinRefused, match="partner instead"):
        hero_kin(sim, separated)
    assert hero_kin(sim, [{**three[0], "parents": "ended"}, three[1], three[2]])


def test_launch_commits_the_wizard_family_and_refuses_a_broken_one():
    import pytest

    from app.apps.rpg.genesis.worlds.published_launch import _make_hero_kin

    session = _doc(_simulation())
    made = _make_hero_kin(session, {"hero_family": [{"who": "parent", "name": "Mara"}], "hero_band": "elder"})
    assert K.close_kin(made["simulation_state"], K.HERO) == {"person:hero_kin:1": "parent"}
    assert K.band_of(made["simulation_state"], K.HERO) == "elder"
    assert _make_hero_kin(session, {}) is session
    with pytest.raises(ValueError, match="hero_family_refused"):
        _make_hero_kin(session, {"hero_family": [{"who": "cousin", "name": "X"}]})


def test_the_person_card_tells_kin_the_hero_has_met_and_the_bond():
    from app.apps.rpg.narration.lore_links import _kin_lines

    sim = _simulation(family={"ties": {COUPLE["id"]: {**COUPLE, "state": "wed"}}})
    told = _kin_lines(sim, "npc:fay")
    assert told["family"] == "your spouse" and told["kin"] == ["Gil, their parent"]
    del sim["relationship_state"]["npc:gil"]
    assert "kin" not in _kin_lines(sim, "npc:fay")  # kin the hero hasn't met are not told


def test_a_wed_hero_courts_no_one_past_interested():
    from app.apps.rpg.rules.party import romance

    sim = _simulation(family={"ties": {COUPLE["id"]: {**COUPLE, "state": "wed"}}})
    assert romance.wed_elsewhere(sim, "npc:gil") and not romance.wed_elsewhere(sim, "npc:fay")
    assert not romance.wed_elsewhere(_simulation(family={"ties": {COUPLE["id"]: COUPLE}}), "npc:gil")


def test_an_approximate_child_taken_in_grows_from_the_middle_of_their_stage():
    homed = _simulation(family={"home": {"place": "loc:home", "kind": "partner", "since": 1}})
    taken = acts.act(homed, "npc:hal", "adopt")
    care = next(change for change in taken.changes if isinstance(change, c.CareChanged))
    assert care.born["exact"] is False and care.born["day"] < DAY
    after = _after(homed, taken.changes)
    assert K.stage_of(after, "npc:hal") == "young_child" and not K.born_of(after, "npc:hal")["exact"]
    assert K.stage_of(after, "npc:hal", DAY + 7 * 360) == "adolescent"  # they grow on


def test_unpaid_household_weeks_count_the_world_week():
    after = _after(_simulation(), [c.HouseholdOwed(day=10, amount=5, paid=False, days=6)])
    assert after["family"]["household"]["arrears"] == 6


def test_the_hero_ending_a_marriage_ends_the_romance_too():
    sim = _simulation(family={"ties": {COUPLE["id"]: {**COUPLE, "state": "wed"}}})
    sim["relationship_state"]["npc:fay"]["romance"] = {"stage": "committed", "since": 3}
    ended = acts.act(sim, "npc:fay", "end_marriage")
    assert [change.by for change in ended.changes if isinstance(change, c.RomanceEnded)] == ["hero"]
    made, _ = family_consequences(_after(sim, ended.changes), [c.RomanceEnded(
        npc_id="npc:fay", by="hero", reason="marriage_ended", day=DAY, until=DAY + 30)])
    assert not any(isinstance(change, c.MarriageEnded) for change in made)  # ended once


def test_a_death_resolves_a_grandfathered_conflict():
    sim = _simulation(family={"ties": {COUPLE["id"]: COUPLE}, "conflicts": {"npc:gil": {"day": 4, "told": True}}})
    sim["relationship_state"]["npc:gil"]["romance"] = {"stage": "committed", "since": 4}
    made, lines = family_consequences(sim, [c.PersonFinished(npc_id="npc:fay", name="Fay")])
    resolved = next(change for change in made if isinstance(change, c.ConflictResolved))
    assert resolved.npc_id == "npc:gil" and resolved.tie["b"] == "npc:gil" and lines
    killed = _after(sim, [c.PersonFinished(npc_id="npc:fay", name="Fay")])
    after = _after(killed, family_consequences(killed, [c.PersonFinished(npc_id="npc:fay", name="Fay")])[0])
    assert K.current_partner(after, K.HERO) == "npc:gil" and not after["family"]["conflicts"]


def test_an_elder_hero_with_no_kin_keeps_the_band_and_absent_people_are_not_wed():
    from app.apps.rpg.genesis.worlds.published_launch import _make_hero_kin

    made = _make_hero_kin(_doc(_simulation()), {"hero_band": "elder"})
    assert K.band_of(made["simulation_state"], K.HERO) == "elder"
    away = _simulation(family={"ties": {COUPLE["id"]: COUPLE}})
    away["present_npc_state"]["present_npc_ids"] = []
    assert acts.act(away, "npc:fay", "wed").refused


# -- the merged-features review (2026-12-17) -------------------------------------------------------------------------

WED = {**COUPLE, "state": "wed"}


def test_a_marriage_ended_leaves_the_home_with_its_owner():
    """Section 7: a home that is the hero's keeps no ex as its keeper; the ex's own home is lost to the hero."""
    own = _simulation(family={"ties": {WED["id"]: WED}, "home": {"place": "loc:home", "kind": "holding",
                                                                 "holding_id": "h:1", "since": 1, "keeper": "npc:fay"}})
    after = _after(own, acts.act(own, "npc:fay", "end_marriage").changes)
    assert after["family"]["home"]["place"] == "loc:home" and after["family"]["home"]["keeper"] == ""
    theirs = _simulation(family={"ties": {WED["id"]: WED}, "home": {"place": "loc:home", "kind": "partner",
                                                                    "holding_id": "", "since": 1, "keeper": "npc:fay"}})
    ended = acts.act(theirs, "npc:fay", "end_marriage")
    assert any(isinstance(change, c.HomeLost) for change in ended.changes)
    assert _after(theirs, ended.changes)["family"]["home"] == {}


def test_a_spouses_granted_request_ends_the_romance_and_a_death_ends_the_request():
    sim = _simulation(family={"ties": {WED["id"]: WED}, "requests": {"npc:fay": {"day": DAY, "why": "strain"}},
                              "home": {"place": "loc:home", "kind": "holding", "holding_id": "h:1", "since": 1,
                                       "keeper": "npc:fay"}})
    sim["relationship_state"]["npc:fay"]["romance"] = {"stage": "committed", "since": 3}
    granted, _ = home.requests_day(sim, DAY + 1)
    assert [change.by for change in granted if isinstance(change, c.RomanceEnded)] == ["them"]
    dead = _after(sim, [c.KinUntied(tie_id=WED["id"], day=DAY, why="death")])
    assert dead["family"]["requests"] == {} and dead["family"]["home"]["keeper"] == ""


def test_a_births_ties_are_only_its_parents_and_two_born_one_day_are_two_people():
    expecting = {"e1": {"id": "e1", "parents": ["hero", "npc:fay"], "due": DAY},
                 "e2": {"id": "e2", "parents": ["hero", "npc:gil"], "due": DAY}}
    sim = _simulation(family={"expecting": expecting, "home": {"place": "loc:home", "kind": "holding",
                                                               "holding_id": "h:1", "since": 1}})
    made, _ = home.births(sim, DAY)
    born = [change.person["id"] for change in made if isinstance(change, c.ChildBorn)]
    assert len(born) == 2 and len(set(born)) == 2
    _after(sim, made)  # both are committed
    bad = c.ChildBorn(expecting_id="e1", person={"id": "person:x", "born": {"day": DAY}},
                      ties=[{"id": "kin:x", "kind": "partner", "a": "hero", "b": "npc:fay"}])
    import pytest

    from app.apps.rpg.foundation.state.reducer import ChangeRejected

    with pytest.raises(ChangeRejected):
        _after(sim, [bad])


def test_a_spouse_talked_round_about_a_war_isnt_asked_again_while_it_lasts(monkeypatch) -> None:
    """Review 2026-12-17 (version 54): talking round a war's request held only until the next midnight."""
    from app.apps.rpg.rules.politics import matches
    from app.apps.rpg.session.upgrades.empty_parts import EMPTY_PARTS

    monkeypatch.setattr(matches, "war_since", lambda simulation, tie: 5)  # the houses at war since day 5
    sim = _simulation(family={"ties": {WED["id"]: WED}})
    asked, _ = home.strain_day(sim, DAY)
    assert [change.why for change in asked if isinstance(change, c.MarriageAsked)] == ["war"]
    calmed = _after(_after(sim, asked), [c.MarriageAsked(npc_id="npc:fay", day=DAY, withdrawn=True)])
    assert calmed["family"]["talked_round"]["npc:fay"] == {"day": DAY, "why": "war"}
    again, _ = home.strain_day(calmed, DAY + 1)
    assert not [change for change in again if isinstance(change, c.MarriageAsked)]
    monkeypatch.setattr(matches, "war_since", lambda simulation, tie: DAY + 3)  # a new war
    anew, _ = home.strain_day(calmed, DAY + 4)
    assert [change.why for change in anew if isinstance(change, c.MarriageAsked)] == ["war"]
    document = _doc({"family": {"ties": {}}})
    assert EMPTY_PARTS[54](document)["simulation_state"]["family"]["talked_round"] == {}
    assert EMPTY_PARTS[54](copy.deepcopy(document)) == document


def test_a_hero_with_no_partner_makes_their_own_house_their_home(monkeypatch) -> None:
    """Review 2026-12-17: a home needs no partner (section 7), so a single hero can take a child in (Q-385)."""
    from app.apps.rpg.rules.economy import property as P
    from app.apps.rpg.rules.family.card import family_acts

    sim = _simulation()
    assert acts.act(sim, "", "home").refused  # nothing of their own here
    monkeypatch.setattr(P, "keeps_here", lambda simulation: "h:1")
    assert {"label": "Make this your home", "command": "I make this place my home"} in family_acts(sim)
    made = acts.act(sim, "", "home")
    assert not made.refused and isinstance(made.changes[0], c.HomeSet)
    after = _after(sim, made.changes)
    assert after["family"]["home"]["kind"] == "holding"
    assert not [act for act in family_acts(after) if act["label"] == "Make this your home"]  # it is, now


def test_a_wedding_is_told_with_the_guests_named_the_heros_own_kin_among_them() -> None:
    sim = _simulation(family={"ties": {
        COUPLE["id"]: COUPLE,
        "kin:hero:sib": {"id": "kin:hero:sib", "kind": "sibling", "a": "hero", "b": "npc:gil", "since": "before"}}})
    sim["relationship_state"]["npc:gil"] = {"trust": 0, "history": []}  # a brother needs no great trust to be there
    sim["present_npc_state"] = {"present_npc_ids": ["npc:fay", "npc:gil"]}
    asked = acts.act(sim, "npc:fay", "wed")
    brother, partner = (sim["world_model"]["npcs"][person]["name"] for person in ("npc:gil", "npc:fay"))
    assert asked.lines == [f"You and {partner} are wed, before {brother}."]
    assert {change.npc_id for change in asked.changes if isinstance(change, c.MemoryNoted)} == {"npc:fay", "npc:gil"}
    assert [change.scene["residents"] for change in asked.changes if isinstance(change, c.FamilyScene)] == [
        ["npc:fay", "npc:gil"]]
    sim["present_npc_state"] = {"present_npc_ids": ["npc:fay"]}
    sim["npc_index"] = {"npc:gil": {"location_id": "loc:far"}}
    assert acts.act(sim, "npc:fay", "wed").lines == [f"You and {partner} are wed, with only the two of you there."]


def test_a_companion_asked_to_mind_the_child_to_come_isnt_told_to_stand_guard() -> None:
    """Play 2026-12-29: "Edda, will you look after the child when it comes?" set her to guard the hero."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn.corrections import people
    from app.apps.rpg.session.turn.intent_line import Line

    def read(text: str, ward: str = "") -> object:
        order = IntentCandidate(family="order", target_id="npc:gil", target_kind="person", confidence=0.6,
                                reason="model_reading", second_target_id=ward or None, slots=ReadingSlots(order="guard"))
        return people.asked_to_mind_a_child.apply(Line({}, _simulation(), None, text, [], [], [], readings=[order]))

    asked = read("Gil, will you look after the child when it comes, while we are on the road?")
    assert (asked.reading.family, asked.reading.target_id) == ("talk", "npc:gil")
    assert read("Gil, guard me") is None
    assert read("Gil, watch over the child", ward="npc:hal") is None  # one who is here to be guarded


def test_grown_close_kin_may_keep_the_home_and_a_stranger_may_not() -> None:
    """The Hollowmere playthrough: a mother asked to stay and keep the house only left the party."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn.corrections import people
    from app.apps.rpg.session.turn.intent_line import Line

    house = {"id": "holding:house:loc:home", "place": "loc:home", "since": 1, "keeper": ""}
    brother = {"id": "kin:hero:sib", "kind": "sibling", "a": "hero", "b": "npc:gil", "since": "before"}
    sim = _simulation(family={"home": house, "ties": {brother["id"]: brother}})
    sim["present_npc_state"]["present_npc_ids"] = ["npc:gil", "npc:fay"]
    kept = acts.act(sim, "npc:gil", "keep_home")
    assert not kept.refused and _after(sim, kept.changes)["family"]["home"]["keeper"] == "npc:gil"
    assert acts.act(sim, "npc:fay", "keep_home").lines == ["Fay is neither your partner nor close family, to keep your home."]
    cold = {**sim, "relationship_state": {"npc:gil": {"trust": -5}}}
    assert acts.act(cold, "npc:gil", "keep_home").refused
    away = {**sim, "present_npc_state": {"location_id": "loc:home", "present_npc_ids": []}}
    assert acts.act(away, "npc:gil", "keep_home").lines == ["Gil is not here."]

    def read(who: str, text: str) -> object:
        parting = IntentCandidate(family="party", target_id=who, target_kind="person", confidence=0.8,
                                  reason="model_reading", slots=ReadingSlots(parting=True))
        return people.keeps_our_home.apply(Line({}, sim, None, text, [], [], [], readings=[parting]))

    [asked] = read("npc:gil", "Gil, would you stay behind and keep our house while we're away?")
    assert (asked.family, asked.slots.kin, asked.slots.parting) == ("party", "keep_home", ReadingSlots().parting)
    assert read("npc:gil", "Gil, stay here for now") is None
    assert read("npc:fay", "Fay, stay and keep our house") is None


def test_a_bought_house_becomes_the_home_and_a_lapsed_one_leaves_it_to_the_other():
    """The rent on the home's first house would have run out on the family though the hero had bought one in the town."""
    rented = {"kind": "house", "tenure": "rent", "settlement": "loc:home", "state": "held"}
    bought = {"kind": "house", "tenure": "own", "settlement": "loc:home", "state": "held", "place_id": "loc:house"}
    family = {"home": {"place": "loc:home", "kind": "holding", "holding_id": "h:1", "settlement": "loc:home", "since": 1,
                       "keeper": "npc:fay"},
              "care": {"npc:hal": {"state": "cared", "since": 1, "home": "loc:home"}}}
    sim = {**_simulation(family=family), "world_economy": {"holdings": {"h:1": rented}}}
    buying = c.HoldingChanged(holding_id="h:2", record=bought)
    made, lines = family_consequences(sim, [buying])
    assert len(lines) == 1 and lines[0].startswith("Your home is ")
    after = _after(sim, made)["family"]
    assert (after["home"]["holding_id"], after["home"]["place"], after["home"]["keeper"]) == ("h:2", "loc:house", "npc:fay")
    assert after["care"]["npc:hal"]["home"] == "loc:house" and after["care"]["npc:hal"]["state"] == "cared"

    both = {**sim, "world_economy": {"holdings": {"h:1": rented, "h:2": bought}}}
    made, _ = family_consequences(both, [c.HoldingChanged(holding_id="h:1", record={**rented, "state": "ended"})])
    assert not [change for change in made if isinstance(change, c.HomeLost)]
    assert _after(both, made)["family"]["home"]["holding_id"] == "h:2"
    elsewhere = {**sim, "world_economy": {"holdings": {"h:1": rented, "h:2": {**bought, "settlement": "loc:mill"}}}}
    made, _ = family_consequences(elsewhere, [c.HoldingChanged(holding_id="h:1", record={**rented, "state": "ended"})])
    assert [change for change in made if isinstance(change, c.HomeLost)]
