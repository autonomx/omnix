"""The calendar and customs (docs/rpg/design/belief-and-culture.md, sections 5.1, 5.2, 8 and 11): a creed's day in
routines, the market and crime; the day's name; ``harm_host``; family customs by field and naming; funerals."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.belief import cultures as U
from app.apps.rpg.rules.belief import day as Dy
from app.apps.rpg.rules.belief import days as D
from app.apps.rpg.rules.belief import taboos as T
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.economy import events as E
from app.apps.rpg.rules.family import funerals as F
from app.apps.rpg.rules.family import news as N

DAY = 1440
NOW = 10
SERVICE = NOW * DAY + 10 * 60  # within the default service hours (9 to 11)


def _weekday() -> int:
    return W.weekday({}, NOW)


def _block(*, rest: bool = True, festival: bool = False, culture: dict | None = None) -> dict:
    hill = {"id": "hill", "name": "The Hill", "kind": "faith", "taboos": [],
            "observance_places": [{"location": "shrine", "primary": True}],
            **({"rest_day": {"name": "Hillrest", "weekday": _weekday(), "no_work": True}} if rest else {})}
    plains = {"id": "plains", "name": "Plainsfolk", "hospitality": "guest_right", "naming": "patronymic",
              "funeral": {"kind": "pyre", "words": "a pyre on the hill"},
              "family_customs": {"marriages_end": False},
              "festivals": [{"name": "Harvest Fair", "day_of_year": W.day_of_year({}, NOW)}] if festival else [],
              **(culture or {})}
    return {"creeds": [hill], "cultures": [plains],
            "places": {"town": {"creeds": {"hill": 1000}, "culture": "plains"}}}


def _locations() -> dict:
    return {place: {"location_id": place, "name": place.title(), "region_id": "r", "land": {"settlement": "town"}}
            for place in ("town", "shrine", "market", "inn")}


def _people() -> dict:
    return {"baker": {"id": "baker", "name": "Bram", "location_id": "market", "creed": "hill", "devotion": "devout"},
            "idler": {"id": "idler", "name": "Ilse", "location_id": "market", "creed": "hill", "devotion": "lax"},
            "host": {"id": "host", "name": "Hana", "location_id": "inn"},
            "elder": {"id": "elder", "name": "Old Edda", "location_id": "town", "creed": "hill", "dead": True},
            "son": {"id": "son", "name": "Sten", "location_id": "town"},
            "far": {"id": "far", "name": "Farra", "location_id": "elsewhere"}}


def _document(*, minute: int = SERVICE, at: str = "town", belief: bool = True, **block) -> dict:
    checked, findings = W.checked(_block(**block), calendar={}, locations=_locations(), regions=["r"])
    assert findings == []
    day = {"from_hour": 0, "to_hour": 24}
    routines_ = [{"npc_id": npc, "schedule": [{**day, "location_id": "market", "activity": "selling"}]}
                 for npc in ("baker", "idler")]
    return {"manifest": {"id": "c", "schema_version": 56}, "state": {"player": {"name": "Asha"}},
            "simulation_state": {
                "rng_seed": 7, "environment": {"absolute_minutes": minute},
                "world_model": {"locations": _locations(), "npcs": _people(), "routines": routines_,
                                "family_customs": {"marriages_end": True},
                                **({"belief": checked} if belief else {})},
                "player_state": {"location_id": at},
                "present_npc_state": {"location_id": at, "present_npc_ids": []}}}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


# --- routines ------------------------------------------------------------------------------------------------------


def test_observant_believers_go_to_their_creeds_place_within_its_hours_on_its_day() -> None:
    found = routines.whereabouts(_sim(_document()), SERVICE)
    assert found["baker"] == routines.Whereabouts("shrine", routines.OBSERVANCE)
    assert found["idler"].location_id == "market"  # lax: keeps their day
    assert routines.whereabouts(_sim(_document()), NOW * DAY + 14 * 60)["baker"].location_id == "market"  # after
    assert routines.whereabouts(_sim(_document(rest=False)), SERVICE)["baker"].location_id == "market"  # no day
    assert routines.whereabouts(_sim(_document(belief=False)), SERVICE)["baker"].location_id == "market"


def test_a_believer_with_no_day_of_their_own_goes_back_after_the_service() -> None:
    document = _document()
    simulation = _sim(document)
    simulation["world_model"]["routines"] = []
    assert routines.whereabouts(simulation, SERVICE)["baker"] == routines.Whereabouts("shrine", routines.OBSERVANCE)
    simulation["npc_index"] = {"baker": {"location_id": "shrine", "activity": routines.OBSERVANCE}}  # as the tick put
    assert routines.whereabouts(simulation, NOW * DAY + 14 * 60)["baker"].location_id == "market"
    assert routines.whereabouts(simulation, (NOW + 1) * DAY + 8 * 60)["baker"].location_id == "market"


def test_the_service_turns_a_persons_day_even_in_the_heros_scene() -> None:
    document = _document(at="market")
    _sim(document)["present_npc_state"]["present_npc_ids"] = ["baker"]
    before = NOW * DAY + 8 * 60
    assert routines.whereabouts(_sim(document), SERVICE, since=before)["baker"].location_id == "shrine"
    assert routines.whereabouts(_sim(document), before + 10, since=before)["baker"].location_id == "market"


# --- the market ----------------------------------------------------------------------------------------------------


def test_a_believers_stall_is_shut_on_a_no_work_day_and_others_trade() -> None:
    sim = _sim(_document())
    assert D.stall_shut(sim, "baker", NOW) and D.stall_shut(sim, "idler", NOW)  # every believer
    assert not D.stall_shut(sim, "far", NOW)  # a home in no creed's lands
    assert not D.stall_shut(_sim(_document(rest=False)), "baker", NOW)


def test_a_festival_is_one_demand_term_for_drink_and_luxury_at_the_markets_keeping_it() -> None:
    sim = _sim(_document(festival=True))
    assert D.festival_markets(sim, ["town", "elsewhere"], NOW) == ["town"]
    assert D.festival_markets(sim, ["town"], NOW + 1) == []
    effects = E.festival(E.Effects())
    assert (effects.demand("drink"), effects.demand("luxury"), effects.demand("food")) == (1500, 1500, 1000)


# --- crime and the day's name --------------------------------------------------------------------------------------


def test_a_gathering_is_a_crowd_at_the_place_within_its_hours_and_a_fair_at_the_market_place() -> None:
    sim = _sim(_document())
    assert D.crowd(sim, "shrine", SERVICE) == "Hillrest"
    assert D.crowd(sim, "shrine", NOW * DAY + 14 * 60) == ""
    assert D.crowd(sim, "market", SERVICE) == ""
    fair = _sim(_document(rest=False, festival=True))
    assert D.crowd(fair, "town", NOW * DAY + 15 * 60) == "Harvest Fair"  # no economy: the settlement itself
    assert D.crowd(fair, "shrine", SERVICE) == ""


def test_stealing_in_a_crowd_is_harder_to_notice() -> None:
    from app.apps.rpg.rules.crime import notice as Nt
    from app.apps.rpg.rules.crime import steal

    who = Nt.Present()
    at_service = _sim(_document(at="shrine"))
    quiet = _sim(_document(at="shrine", rest=False))
    assert steal.difficulty(at_service, who, pocket=False) == steal.difficulty(quiet, who, pocket=False) + steal.CROWD


def test_a_new_day_kept_where_the_hero_stands_is_named_once() -> None:
    sim = _sim(_document(festival=True))
    assert D.day_named(sim, "town", NOW) == ["Hillrest", "Harvest Fair"]
    _changes, lines = Dy.segment(sim, before=NOW * DAY - 60, after=NOW * DAY + 60)
    assert lines == ["Today is Hillrest and Harvest Fair here."]
    assert Dy.segment(sim, before=NOW * DAY + 60, after=NOW * DAY + 120)[1] == []  # the same day: nothing new


# --- hospitality, customs and naming -------------------------------------------------------------------------------


def _lodging(document: dict) -> dict:
    sim = _sim(document)
    sim["world_model"]["providers"] = {"host": {"provider_id": "host", "location_id": "inn",
                                                "service_kinds": ["lodging"]}}
    sim["active_services"] = [{"provider_id": "host", "service_kind": "lodging", "status": "active"}]
    return document


def test_harming_the_host_or_under_their_roof_breaks_guest_right() -> None:
    sim = _sim(_lodging(_document(at="inn")))
    theft = c.ActCommitted(act_id="a1", kind="theft", place_id="inn", victim_id="host", outcome="done")
    broken = T.taboos_broken(sim, [theft])[0]
    assert broken[0].holders == [{"kind": "culture", "id": "plains", "taboos": ["harm_host"]}]
    elsewhere = c.ActCommitted(act_id="a2", kind="assault", place_id="market", victim_id="baker", outcome="done")
    assert T.taboos_broken(sim, [elsewhere])[0] == []
    sim.pop("active_services")
    assert T.taboos_broken(sim, [theft])[0] == []  # no lodging held: no guest


def test_family_customs_resolve_field_by_field_and_naming_follows_the_home_culture() -> None:
    sim = _sim(_document())
    assert U.family_custom(sim, "son", "marriages_end") is False  # the culture's own field
    assert U.family_custom(_sim(_document(belief=False)), "son", "marriages_end") is True  # the world's
    assert U.family_custom(sim, "son", "lineage") is None  # a field the culture names not: the world's
    assert U.naming_of(sim, "son") == U.NAMING_WORDS["patronymic"]
    assert U.naming_of(sim, "far") == ""  # a home in no culture's lands


# --- funerals ------------------------------------------------------------------------------------------------------


def _died(document: dict, *, son_due: int = NOW - 1, far_due: int = NOW + 3) -> dict:
    records = [{"id": f"news:died:elder:{to}:{NOW - 2}", "about": "elder", "event": "died", "day": NOW - 2,
                "place": "town", "to": to, "home": home, "tie": "child", "due": due, "blamed": False}
               for to, home, due in (("son", "town", son_due), ("far", "elsewhere", far_due))]
    document = reduce(document, [c.KinNewsSent(records=records)])[0]
    landed = c.KinLearned(record_id=f"news:died:elder:son:{NOW - 2}", day=son_due)
    return reduce(document, [landed])[0] if son_due < NOW else document


def test_a_funeral_is_at_the_creeds_place_the_day_after_the_earliest_home_news() -> None:
    sim = _sim(_died(_document()))
    row = F.funeral(sim, "elder")
    assert (row["place"], row["day"], row["kind"], row["words"]) == ("shrine", NOW, "pyre", "a pyre on the hill")
    assert F.funeral(sim, "son") == {}  # no kin news: no funeral
    assert F.choices(sim) == []  # the hero is in the town, not at the shrine
    at = _sim(_died(_document(at="shrine")))
    assert F.choices(at) == [("funeral:elder", "attend Old Edda's funeral")]
    # a world with no creeds and no cultures has no funerals: its play is as before the plan
    bare = _sim(_died(_document(at="shrine", belief=False)))
    assert F.funeral(bare, "elder") == {} and F.choices(bare) == [] and F.attend(bare, "elder").refused


def test_attending_is_remembered_at_once_by_those_who_heard_and_later_by_the_rest() -> None:
    document = _died(_document(at="shrine"))
    done = F.attend(_sim(document), "elder")
    assert not done.refused
    attended, regard, memory = done.changes
    assert (attended.recipients, regard.npc_id, regard.delta, regard.reason, memory.npc_id) == (
        ["far"], "son", 5, "funeral", "son")
    document = reduce(document, done.changes)[0]
    assert F.choices(_sim(document)) == [] and F.attend(_sim(document), "elder").refused  # once
    record = dict(_sim(document)["family"]["news"][f"news:died:elder:far:{NOW - 2}"])
    later = N._landing(_sim(document), record["id"], record, NOW + 3, set())[0]
    assert [change.type for change in later] == ["kin_learned", "funeral_remembered", "regard_changed",
                                                 "memory_noted"]
    document = reduce(document, later)[0]
    assert _sim(document)["family"].get("funerals", {}) == {}
    assert F.remembered(_sim(document), record, NOW + 4, delivered=True) == []  # never twice


@pytest.mark.parametrize("minute", [NOW * DAY - 60, (NOW + 1) * DAY + 60])
def test_a_funeral_is_offered_on_its_day_only(minute: int) -> None:
    sim = _sim(_died(_document(at="shrine", minute=minute)))
    assert F.choices(sim) == [] and F.attend(sim, "elder").refused


def test_a_trader_standing_by_a_stall_shut_for_the_day_is_not_told_as_away() -> None:
    """The Hollowmere playthrough: "See Yeva Brack's wares" was offered on Lamp-Rest, then refused as "Yeva Brack is
    not here now: their day here begins at 06:00", with Yeva at her stall."""
    from app.apps.rpg.rules.economy.trade import buy
    from app.apps.rpg.session.turn.suggestions import suggestions

    for rest in (True, False):
        document = _document(at="market", rest=rest)
        simulation = _sim(document)
        simulation["present_npc_state"]["present_npc_ids"] = ["baker"]
        simulation["world_model"]["providers"] = {"baker": {"provider_id": "baker", "provider_name": "Bram",
                                                            "location_id": "market"}}
        simulation["world_model"]["offers"] = {"baker": [
            {"offer_id": "baker:loaf", "provider_id": "baker", "label": "Loaf", "category": "food", "price": {"copper": 4}}]}
        labels = [row.label for row in suggestions(document)]
        assert ("See Bram's wares" in labels) is not rest
        if rest:
            assert buy(simulation, "baker:loaf", "baker").lines == [
                "Bram keeps Hillrest today and sells nothing until it is over."]


def test_a_seller_with_a_stall_shut_for_the_day_is_seen_keeping_it() -> None:
    """The Hollowmere playthrough: on Lamp-Rest the market was full of believers "selling" who sold nothing."""
    simulation = _sim(_document(at="market"))
    for row in simulation["world_model"]["routines"]:
        row["schedule"][0]["kind"] = "work"
    simulation["world_model"]["providers"] = {"baker": {"provider_id": "baker", "location_id": "market"}}
    after = NOW * DAY + 14 * 60
    assert routines.whereabouts(simulation, after)["baker"] == routines.Whereabouts("market", "keeping Hillrest")
    assert routines.whereabouts(simulation, after)["idler"].activity == "selling"  # keeps no stall
    assert routines.whereabouts(simulation, after + DAY)["baker"].activity == "selling"
