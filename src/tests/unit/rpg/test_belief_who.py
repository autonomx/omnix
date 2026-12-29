"""Who believes (docs/rpg/design/belief-and-culture.md, sections 3, 4, 5.2 and 15): the world's creeds and cultures
checked at import, and the resolver's order."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.belief import creeds as C
from app.apps.rpg.rules.belief import cultures as U
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.session.upgrades.empty_parts import EMPTY_PARTS

DAY = 1440
YEAR = 360


def _creed(creed_id: str, **more) -> dict:
    return {"id": creed_id, "name": creed_id.title(), "kind": "faith", **more}


def _block() -> dict:
    return {
        "creeds": [_creed("hill", tenets={"mercy": "for"}, taboos=["kill_in_sacred_place", "eat:meat"],
                          rites=["offering", "service", "confession"], penances=["fast", "gift"],
                          observance_places=[{"location": "shrine"}], officiant_roles=["priest"]),
                   _creed("sun", tenets={"law": "for", "daring": "against"})],
        "cultures": [{"id": "valley", "name": "Valley folk", "hospitality": "guest_right", "outsiders": "cold"}],
        "places": {"town": {"creeds": {"hill": 600, "sun": 300}, "culture": "valley"}},
    }


def _locations() -> dict:
    return {place: {"location_id": place, "region_id": "r", "land": {"settlement": "town"}}
            for place in ("town", "shrine", "inn", "farm")}


def _simulation(people: dict | None = None, ties: dict | None = None) -> dict:
    belief, findings = W.checked(_block(), calendar={}, locations=_locations(), regions=["r"])
    assert findings == []
    return {"rng_seed": 7, "environment": {"absolute_minutes": 100 * DAY},
            "world_model": {"locations": _locations(), "belief": belief,
                            "npcs": {npc: {"id": npc, "location_id": "farm", **row}
                                     for npc, row in (people or {}).items()}},
            "family": {"ties": ties or {}}}


def _tie(tie_id: str, kind: str, a: str, b: str, **more) -> dict:
    return {tie_id: {"id": tie_id, "kind": kind, "a": a, "b": b, **more}}


# --- the import's checks -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("change, finding", [
    (lambda b: b["creeds"][0].update(tenets=[{"leaning": "mercy", "stance": "for"},
                                             {"leaning": "mercy", "stance": "against"}]), "tenets:twice"),
    (lambda b: b["creeds"][0].update(observance_days=[{"name": "Lost day", "month": 14, "day": 1}]),
     "not_on_the_calendar"),
    (lambda b: b["creeds"][0].update(observance_days=[{"name": f"d{n}", "day_of_year": n} for n in range(1, 14)]),
     "more_than_12"),
    (lambda b: b["creeds"][1].update(relations=[{"heresy_of": "sun"}]), "relations:names_nothing"),
    (lambda b: b["creeds"][1].update(relations=[{"heresy_of": "moon"}]), "relations:names_nothing"),
    (lambda b: b["creeds"][0].update(observance_places=[{"location": "shrine"}, {"location": "inn"}]),
     "one_primary_in:town"),
    (lambda b: b["creeds"][0].update(taboos=["work_on_rest_day"]), "work_on_rest_day_without_a_no_work_day"),
    (lambda b: b["creeds"][1].update(rites=["confession"], penances=["gift"]), "confession_without_a_penance"),
    (lambda b: b["creeds"][1].update(observance_places=[{"location": "shrine"}]), "place_of_two_creeds"),
    (lambda b: b["creeds"][0].update(taboos=[f"eat:g{n}" for n in range(9)]), "more_than_8"),
    (lambda b: b["places"]["town"]["creeds"].update({f"c{n}": 10 for n in range(7)}), "creeds:c0"),
    (lambda b: b["cultures"][0].update(family_customs={"ages": {"adult": 14}}), "ages_are_the_worlds"),
    (lambda b: b["cultures"][0].update(taboos=["work_on_rest_day"]), "not_a_culture_taboo"),
    (lambda b: b["creeds"][0].update(description="Its firstborn children are offered to the hill."), "harms_a_child"),
])
def test_the_import_refuses_what_the_plan_refuses(change, finding) -> None:
    block = copy.deepcopy(_block())
    change(block)
    _cleaned, findings = W.checked(block, calendar={"months": [{"name": "One", "days": 180},
                                                               {"name": "Two", "days": 180}]},
                                   locations=_locations(), regions=["r"])
    assert any(finding in item for item in findings), findings


def test_seven_creeds_in_a_settlement_are_refused_at_import() -> None:
    block = copy.deepcopy(_block())
    block["creeds"] += [_creed(f"c{n}") for n in range(5)]
    block["places"]["town"]["creeds"] = {"hill": 100, "sun": 100, **{f"c{n}": 100 for n in range(5)}}
    assert any("more_than_6" in item for item in W.checked(block, locations=_locations(), regions=["r"])[1])


def test_a_world_with_no_block_has_nothing_and_nothing_changes() -> None:
    assert W.checked(None) == ({}, [])
    simulation = {"world_model": {"npcs": {"a": {"id": "a"}}}}
    assert C.creed_of(simulation, "a") == "" and C.devotion_of(simulation, "a") == "none"
    assert U.culture_of(simulation, "a") == ""


def test_observance_days_on_odd_calendars() -> None:
    five_day = {"days_per_week": 5, "days_per_year": 390,
                "months": [{"name": f"m{n}", "days": 30} for n in range(13)]}
    assert W.annual_day(five_day, {"month": 13, "day": 30}) == 390
    assert W.annual_day(five_day, {"month": 14, "day": 1}) == 0
    assert W.annual_day({}, {"day_of_year": 200}) == 200  # the default calendar, no months
    assert W.annual_day({}, {"month": 1, "day": 1}) == 0
    assert W.weekday(five_day, 7) == 3


# --- the resolver ------------------------------------------------------------------------------------------------


def test_an_adult_with_no_kin_takes_the_home_roll_over_the_first_homes_shares() -> None:
    simulation = _simulation({f"p{n}": {} for n in range(200)})
    held = [C.creed_of(simulation, f"p{n}") for n in range(200)]
    assert {"hill", "sun", ""} >= set(held) and held.count("hill") > held.count("sun") > held.count("")
    assert held == [C.creed_of(copy.deepcopy(simulation), f"p{n}") for n in range(200)]  # stable


def test_authored_creed_and_none() -> None:
    simulation = _simulation({"a": {"creed": "sun", "devotion": "zealous"}, "b": {"creed": "none"}})
    assert C.belief_of(simulation, "a") == ("sun", "zealous")
    assert C.belief_of(simulation, "b") == ("", "none")


def test_a_minor_follows_the_guardian_over_a_parent_the_hero_included() -> None:
    people = {"kid": {"age_band": "child"}, "aunt": {"creed": "sun"}}
    ties = {**_tie("kin:p", "parent", "hero", "kid"), **_tie("kin:g", "guardian", "aunt", "kid")}
    simulation = _simulation(people, ties)
    simulation["belief"] = {"creed": {"held": "hill", "since": None, "past": []}}
    assert C.creed_of(simulation, "kid") == "sun"  # raised by another guardian
    del simulation["family"]["ties"]["kin:g"]
    assert C.creed_of(simulation, "kid") == "hill"  # the hero's now, as their parent


def test_the_hero_comes_first_among_a_minors_parents() -> None:
    people = {"kid": {"age_band": "child"}, "spouse": {"creed": "sun"}}
    ties = {**_tie("kin:a", "parent", "spouse", "kid"), **_tie("kin:b", "parent", "hero", "kid")}
    simulation = _simulation(people, ties)
    simulation["belief"] = {"creed": {"held": "hill", "since": None, "past": []}}
    assert C.creed_of(simulation, "kid") == "hill"


def test_a_minor_never_holds_an_authored_or_rolled_creed_and_follows_a_new_guardian() -> None:
    people = {"kid": {"age_band": "child", "creed": "hill"}, "first": {"creed": "sun"}, "second": {"creed": "hill"}}
    simulation = _simulation(people, _tie("kin:g1", "guardian", "first", "kid"))
    assert C.creed_of(simulation, "kid") == "sun"
    simulation["family"]["ties"]["kin:g1"]["ended"] = 50
    simulation["family"]["ties"].update(_tie("kin:g2", "guardian", "second", "kid"))
    assert C.creed_of(simulation, "kid") == "hill"


def test_a_parents_death_changes_nobodys_creed() -> None:
    people = {"son": {}, "father": {"creed": "sun"}}
    simulation = _simulation(people, _tie("kin:p", "parent", "father", "son"))
    assert C.creed_of(simulation, "son") == "sun"
    simulation["family"]["ties"]["kin:p"].update(ended=60, why="death")
    simulation["world_model"]["npcs"]["father"]["dead"] = True
    assert C.creed_of(simulation, "son") == "sun"


def test_the_heros_grown_child_keeps_the_creed_of_their_coming_of_age() -> None:
    born = 50 - 18 * YEAR  # came of age on day 50
    people = {"grown": {"born": {"day": born, "exact": True}}, "young": {"age_band": "child"}}
    ties = {**_tie("kin:a", "parent", "hero", "grown"), **_tie("kin:b", "parent", "hero", "young")}
    simulation = _simulation(people, ties)
    simulation["belief"] = {"creed": {"held": "sun", "since": 80,
                                      "past": [{"creed": "hill", "from": None, "to": 80}]}}
    assert C.creed_of(simulation, "grown") == "hill"  # the hero renounced after the child came of age
    assert C.creed_of(simulation, "young") == "sun"  # a minor the hero raises follows the hero now


def test_a_grown_creation_child_with_no_birth_date_holds_the_heros_first_creed() -> None:
    people = {"grown": {"age_band": "adult"}}
    simulation = _simulation(people, _tie("kin:a", "parent", "hero", "grown"))
    simulation["belief"] = {"creed": {"held": "sun", "since": 10, "past": [{"creed": "hill", "from": None, "to": 10}]}}
    assert C.creed_of(simulation, "grown") == "hill"
    # the midnight's pruning keeps the wizard-dated entry the grown child's creed reads
    from app.apps.rpg.rules.belief import day as D

    assert all(change.past_kept is None for change in D.prune(simulation, day=11))


def test_a_lineage_past_four_generations_and_a_cycle_end_at_the_home_roll() -> None:
    chain = {f"g{n}": {} for n in range(7)}
    chain["g6"] = {"creed": "sun"}
    ties = {}
    for n in range(6):
        ties.update(_tie(f"kin:{n}", "parent", f"g{n + 1}", f"g{n}"))
    simulation = _simulation(chain, ties)
    assert C.creed_of(simulation, "g4") == "sun"  # two generations up: read
    assert C.creed_of(simulation, "g0") == C._home_roll(simulation, "g5")  # g5 is past the fourth: its home roll
    looped = _simulation({"x": {}, "y": {}}, {**_tie("kin:1", "parent", "y", "x"), **_tie("kin:2", "parent", "x", "y")})
    assert C.creed_of(looped, "x") == C._home_roll(looped, "x")  # x reached again: x's own home roll


def test_first_home_is_the_home_before_the_first_move_and_a_moved_person_keeps_their_creed() -> None:
    simulation = _simulation({"kid": {}})
    simulation["world_model"]["locations"]["far"] = {"location_id": "far", "land": {"settlement": "far"}}
    before = C.creed_of(simulation, "kid")
    simulation["family"]["care"] = {"kid": {"home": "far", "first_home": "farm"}}
    assert C.first_home(simulation, "kid") == "farm" and C.creed_of(simulation, "kid") == before
    simulation["family"]["care"] = {"kid": {"home": "far"}}  # moved before this version: the home they have
    assert C.first_home(simulation, "kid") == "farm"  # their authored home, never the care row's


def test_devotion_minors_and_officiants() -> None:
    people = {"kid": {"age_band": "child", "role": "priest"}, "mother": {"creed": "hill", "devotion": "zealous"},
              "priest": {"role": "Village priest", "creed": "hill"}}
    simulation = _simulation(people, _tie("kin:p", "parent", "mother", "kid"))
    assert C.devotion_of(simulation, "kid") == "observant"  # at most observant, never the officiant floor
    assert C.devotion_of(simulation, "priest") in ("devout", "zealous")
    assert C.devotion_of(simulation, "mother") == "zealous"


def test_two_schisms_in_order_the_second_splitting_the_first() -> None:
    simulation = _simulation({f"p{n}": {"creed": "hill"} for n in range(60)})
    simulation["politics"] = {"schisms": {
        "s2": {"id": "s2", "parent_creed": "hill:new", "new_creed": "hill:newer", "seceding_settlements": ["town"],
               "share": 1000, "day": 9},
        "s1": {"id": "s1", "parent_creed": "hill", "new_creed": "hill:new", "seceding_settlements": ["town"],
               "share": 1000, "day": 3}}, "runtime_creeds": {"hill:new": {"id": "hill:new"},
                                                            "hill:newer": {"id": "hill:newer"}}}
    assert {C.creed_of(simulation, f"p{n}") for n in range(60)} == {"hill:newer"}


def test_merged_leanings_by_devotion() -> None:
    own, tenets = (("mercy", "against"),), (("mercy", "for"), ("law", "for"))
    assert C.merged_leanings(own, tenets, "lax") == own
    assert C.merged_leanings(own, tenets, "observant") == (("mercy", "against"), ("law", "for"))
    assert C.merged_leanings(own, tenets, "devout") == tenets


def test_culture_of_is_the_first_homes_and_customs_resolve_field_by_field() -> None:
    simulation = _simulation({"a": {}})
    simulation["world_model"]["family_customs"] = {"feast": "world feast", "wedding_places": ["inn"]}
    simulation["world_model"]["belief"]["cultures"]["valley"]["family_customs"] = {"feast": "valley feast"}
    assert U.culture_of(simulation, "a") == "valley"
    assert U.family_custom(simulation, "a", "feast") == "valley feast"
    assert U.family_custom(simulation, "a", "wedding_places") == ["inn"]
    assert U.outsiders_term(simulation, "a") == -1
    simulation["relationship_state"] = {"a": {"trust": 0}}
    assert U.outsiders_term(simulation, "a") == 0  # the first row ends it


def test_a_town_that_names_only_its_culture_holds_its_regions_creeds() -> None:
    """The Hollowmere playtest: a region listed three creeds, its towns only cultures, and nobody held any creed."""
    block = _block()
    block["places"] = {"r": {"creeds": {"hill": 700}}, "town": {"culture": "valley"}}
    belief, findings = W.checked(block, calendar={}, locations=_locations(), regions=["r"])
    simulation = _simulation()
    simulation["world_model"]["belief"] = belief
    assert findings == [] and W.shares(simulation, "farm") == [("hill", 700)]
    assert W.local_culture(simulation, "farm") == "valley"
    assert {row["id"]: row["held_at"] for row in W.creed_choices(block, _locations())} == {
        "hill": sorted(_locations()), "sun": []}
    belief["places"]["town"]["creeds"] = {"hill": 0}  # a town whose people hold none says so
    assert W.shares(simulation, "farm") == []


# --- the section, the version and the children's refusals --------------------------------------------------------


def test_the_upgrade_makes_an_empty_section_once() -> None:
    document = {"simulation_state": {}}
    assert EMPTY_PARTS[56](document)["simulation_state"]["belief"] == {}
    document["simulation_state"]["belief"] = {"creed": {"held": "x"}}
    assert EMPTY_PARTS[56](document)["simulation_state"]["belief"] == {"creed": {"held": "x"}}


def _document(people: dict | None = None) -> dict:
    return {"simulation_state": {**_simulation(people), "player_state": {}}, "state": {}, "runtime_state": {}}


@pytest.mark.parametrize("change", [
    c.CreedTaken(creed="hill", day=1, actor="kid"),
    c.RiteObserved(creed="hill", rite="service", day=1, held=True, actor="kid"),
    c.PenanceSet(penance={"creed": "hill", "kind": "fast"}, actor="kid"),
    c.PilgrimageBegun(creed="hill", destination="shrine", day=1, deadline=91, actor="kid"),
    c.SanctuaryTaken(place="shrine", minute=1, until=2, actor="kid"),
])
def test_no_minor_is_the_actor_of_a_rite(change) -> None:
    with pytest.raises(ChangeRejected):
        reduce(_document({"kid": {"age_band": "child"}}), [change])


def test_the_sections_bounds_hold() -> None:
    document = _document()
    document, _ = reduce(document, [c.CreedTaken(creed="hill", day=1)])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.CreedTaken(creed="sun", day=2)])  # one at a time
    document, _ = reduce(document, [c.PilgrimageBegun(creed="hill", destination="shrine", day=1, deadline=91)])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.PilgrimageBegun(creed="hill", destination="shrine", day=2, deadline=92)])
    document, _ = reduce(document, [c.SanctuaryTaken(place="shrine", minute=10, until=20)])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.SanctuaryTaken(place="shrine", minute=11, until=21)])  # no reset, no extension
    document, _ = reduce(document, [c.SanctuaryLeft(place="shrine", why="left", minute=15)])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.SanctuaryTaken(place="shrine", minute=16, until=26)])  # the cooldown
    document, _ = reduce(document, [c.CreedLeft(creed="hill", day=5)])
    held = document["simulation_state"]["belief"]
    assert held["creed"] == {"held": "", "since": 5, "past": [{"creed": "hill", "from": 1, "to": 5}]}


# --- what anybody can say of the faiths of their world -----------------------------------------------------------


def _faithful() -> dict:
    simulation = _simulation({"baker": {"name": "Renna"}})
    creeds = simulation["world_model"]["belief"]["creeds"]
    creeds["hill"].update(name="The Quiet Church of the Hill", description="It keeps bells and vigils.",
                          followers_called="Silent Mourners, or Hushed", secret="The bell is empty.")
    creeds["sun"].update(name="The Lamp-Bearers", description="It counts every lamp.")
    return simulation


@pytest.mark.parametrize("line, faiths", [
    ("I ask her what she thinks of the Quiet Church", ["The Quiet Church of the Hill"]),
    ("Who are the silent mourners?", ["The Quiet Church of the Hill"]),
    ("What do people here believe in?", ["The Quiet Church of the Hill", "The Lamp-Bearers"]),
    ("It is a quiet morning, what is bread today?", []),
    ("I don't believe you", []),
])
def test_anybody_can_say_what_a_faith_of_their_world_is(line, faiths):
    from app.apps.rpg.rules.belief.telling import faiths_known

    known = faiths_known(_faithful(), line, "baker", "inn")
    assert [row["faith"] for row in known] == faiths
    assert "empty" not in str(known)
    if faiths:
        assert known[0]["is"] == "It keeps bells and vigils." and "most people" in known[0]["how_many_here"]
