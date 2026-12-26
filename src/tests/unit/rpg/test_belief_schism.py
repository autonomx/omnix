"""The schism (docs/rpg/design/belief-and-culture.md, section 10.3; Q-478, Q-518, Q-551): politics' challenge to a
theocratic or sect polity founds a runtime creed built by code, a break-away polity keeping it, and the record the
resolver turns believers by; all three written by politics in one batch, saved together or not at all."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.belief import creeds as Cr
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.politics import challenges as C
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import polities as P
from app.apps.rpg.rules.politics import schism as Sch

WEEK = 7


def _document(*, kit: str = "theocratic", tenets: dict | None = None, creed: str = "hill") -> dict:
    hill = {"id": "hill", "name": "the Keeping of the Hill", "kind": "faith", "secret": "the hill is hollow",
            "tenets": {"mercy": "for", "honesty": "for"} if tenets is None else tenets,
            "observance_places": [{"location": "shrine", "primary": True}]}
    locations = {place: {"location_id": place, "name": place.title(), "region_id": "r", "land": {"settlement": "town"}}
                 for place in ("town", "shrine", "market")}
    belief, findings = W.checked({"creeds": [hill], "places": {"town": {"creeds": {"hill": 1000}}}}, calendar={},
                                 locations=locations, regions=["r"])
    assert findings == []
    temple = P.authored({"id": "temple", "name": "The Temple", "leader": "priest", "polity": {
        "kit": kit, "creed": creed, "seat": "shrine", "ground": ["town"], "honours_sanctuary": True,
        "offices": {"office:ruler": {"kind": "ruler", "holder": "priest", "bloc": "bloc:clergy"}},
        "blocs": {"bloc:clergy": {"influence": 40, "devout": True}, "bloc:reformers": {"influence": 60, "devout": True}}}})
    temple["blocs"]["bloc:clergy"]["members"] = ["priest"]
    temple["blocs"]["bloc:reformers"]["members"] = ["elder"]
    temple["legitimacy"] = 0
    people = {person: {"id": person, "name": name, "location_id": "market", "home_location_id": "market"}
              for person, name in (("priest", "Mother Ide"), ("elder", "Old Brannoc"))}
    people.update({f"npc:{n}": {"id": f"npc:{n}", "name": f"Townsfolk {n}", "location_id": "market",
                                "home_location_id": "market"} for n in range(40)})
    simulation = {
        "rng_seed": 11, "environment": {"absolute_minutes": 30 * 1440},
        "world_model": {"locations": locations, "belief": belief, "npcs": people,
                        "economy": {"settlements": {"town": {"anchor": "market", "households": 40}}}},
        "politics": {"polities": {"temple": temple}, "authority": {"town": {"law": "temple", "sovereign": "temple"}}},
        "campaign_rules": {"settings": {"customs_faith": "usual"}}}
    return {"manifest": {"id": "c", "schema_version": 56}, "state": {"player": {"name": "Asha"}},
            "simulation_state": simulation}


def _challenge(simulation: dict) -> tuple[int, list]:
    """The first week-end, from day 7 on, whose roll brings the temple a schism that succeeds."""
    for day in range(WEEK, WEEK * 400, WEEK):
        out, kind = C.weekly(simulation, "temple", day, WEEK, 0, K.KITS["theocratic"].challenges)
        if kind == Sch.KIND and out and out[0].success:
            return day, out
    raise AssertionError("no schism in 400 weeks")


def test_the_new_creed_is_built_by_code_from_its_parent() -> None:
    simulation = _document()["simulation_state"]
    creed, roll = Sch.new_creed(simulation, "hill", "polity:schism:market:14", 14, "Market", "Old Brannoc")
    parent = W.creed(simulation, "hill")
    changed = [leaning for leaning in parent["tenets"] if creed["tenets"][leaning] != parent["tenets"][leaning]]
    assert len(changed) == 1 and set(creed["tenets"]) == set(parent["tenets"])  # one tenet flipped by the roll
    assert creed["relations"] == [{"heresy_of": "hill"}] and creed["observance_places"] == []
    assert "secret" not in creed and creed["kind"] == "faith"
    assert creed["name"] == "the Market reform of Keeping of the Hill"
    assert Sch.new_creed(simulation, "hill", "polity:schism:market:14", 14, "Market", "")[1] == roll  # seeded
    bare = Sch.new_creed(_document(tenets={})["simulation_state"], "hill", "polity:schism:market:14", 14, "Market", "")[0]
    assert len(bare["tenets"]) == 1  # one leaning added where the parent has none


def test_a_schism_founds_a_polity_its_creed_and_its_record_in_one_batch() -> None:
    document = _document()
    day, out = _challenge(document["simulation_state"])
    kinds = [type(change).__name__ for change in out]
    assert kinds[0] == "ChallengeResolved" and {"CreedFounded", "PolityFounded", "SchismRecorded"} <= set(kinds)
    after = reduce(document, out)[0]["simulation_state"]
    politics = after["politics"]
    new_id = next(pid for pid in politics["polities"] if pid != "temple")
    polity = politics["polities"][new_id]
    creed_id = polity["creed"]
    assert creed_id in politics["runtime_creeds"] and W.creed(after, creed_id)["relations"] == [{"heresy_of": "hill"}]
    assert polity.get("honours_sanctuary") is True and polity["origin"]["cause"] == "schism"
    record = next(iter(politics["schisms"].values()))
    assert (record["parent_creed"], record["new_creed"], record["seceding_settlements"], record["day"]) == (
        "hill", creed_id, ["town"], day)
    assert record["share"] == 600  # the reformers' influence × 10
    assert politics["polities"]["temple"]["blocs"]["bloc:reformers"]["influence"] == 30  # halved in the old polity
    # the resolver's schism stage turns part of the town's believers; a stranger's creed is untouched
    turned = sum(1 for n in range(40) if Cr.belief_of(after, f"npc:{n}")[0] == creed_id)
    assert 0 < turned < 40


def test_none_of_it_is_saved_when_the_batch_fails() -> None:
    document = _document()
    _day, out = _challenge(document["simulation_state"])
    record = next(change for change in out if isinstance(change, c.SchismRecorded))
    with pytest.raises(ChangeRejected):
        reduce(document, [*out, record])  # the same record twice: the turn fails
    politics = document["simulation_state"]["politics"]
    assert list(politics["polities"]) == ["temple"] and "runtime_creeds" not in politics and "schisms" not in politics


def test_no_schism_without_a_creed_or_a_backer_or_room() -> None:
    assert Sch.may_come(_document()["simulation_state"], "temple", "bloc:clergy") == "bloc:reformers"
    assert Sch.may_come(_document(creed="none")["simulation_state"], "temple", "bloc:clergy") == ""
    assert Sch.may_come(_document(kit="feudal")["simulation_state"], "temple", "bloc:clergy") == ""
    assert Sch.may_come(_document()["simulation_state"], "temple", "bloc:clergy", founded=P.RUNTIME_MOST) == ""
    lonely = _document()["simulation_state"]
    lonely["politics"]["polities"]["temple"]["blocs"]["bloc:reformers"]["members"] = []
    assert Sch.may_come(lonely, "temple", "bloc:clergy") == ""


def test_the_creeds_a_campaign_ever_founds_are_capped() -> None:
    """A runtime creed outlives its polity, so founded creeds count against their own cap, not only living polities."""
    worn = _document()
    worn["simulation_state"]["politics"]["runtime_creeds"] = {
        f"creed:old{n}": {"id": f"creed:old{n}", "name": f"old {n}"} for n in range(c.RUNTIME_CREEDS_MOST)}
    assert Sch.may_come(worn["simulation_state"], "temple", "bloc:clergy") == ""  # no runtime polity left, no room
    _day, out = _challenge(_document()["simulation_state"])
    founded = next(change for change in out if isinstance(change, c.CreedFounded))
    with pytest.raises(ChangeRejected, match="creeds at most"):
        reduce(worn, [founded])
