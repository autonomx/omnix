"""The three shipped worlds' creeds and cultures (belief-and-culture.md, section 13) pass the import's checks on
their own places and regions, every creed has an observance place where it is meant to, and the faithful polities
name their creeds and mark their devout blocs."""
from __future__ import annotations

import json
from typing import Any

from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows, polity_rows
from app.apps.rpg.genesis.worlds.world_play_sections import belief_findings
from app.apps.rpg.rules.belief.world import checked, release_findings
from app.apps.rpg.rules.politics.polities import from_factions

from .test_world_polities import BUNDLES, _aurelia, _market_road, _vesper


def _play_belief(bundle: str) -> dict[str, Any]:
    return json.loads((BUNDLES / bundle / "play-sections.json").read_text(encoding="utf-8"))["belief"]


def _findings(canon: dict[str, Any], topology: dict[str, Any]) -> tuple[list[str], list[str]]:
    places = {str(row["id"]) for row in lore_location_rows(canon, topology)}
    regions = {str(row.get("id") or "") for row in lore_rows(canon, "regions")} - {""}
    return (belief_findings(canon, location_ids=places, region_ids=regions),
            belief_findings(canon, location_ids=places, region_ids=regions, notes=True))


def test_the_market_road_keeps_the_hill_and_its_founding_day() -> None:
    canon, topology = _market_road()
    assert _findings(canon, topology) == ([], ["belief_release:creeds.hill:rites_without_officiants"])
    belief, _refused = checked(canon["belief"], regions=[row["id"] for row in lore_rows(canon, "regions")])
    assert list(belief["creeds"]) == ["hill"]
    assert [day["name"] for day in belief["cultures"]["road-town"]["festivals"]] == ["Founding Day"]
    assert set(belief["places"]) == {f"region:market-road:{name}" for name in ("town", "trade-road", "quarry", "pass", "north")}


def test_aurelia_holds_three_creeds_and_two_cultures() -> None:
    canon, topology = _aurelia()
    canon = {**canon, "belief": canon.get("belief") or _play_belief("aurelia-echoes-beyond-the-gate")}
    assert _findings(canon, topology) == ([], [f"belief_release:creeds.{creed}:rites_without_officiants"
                                               for creed in ("ashen-oath", "glass-light", "rootbound")])
    belief, _refused = checked(canon["belief"])
    assert sorted(belief["creeds"]) == ["ashen-oath", "glass-light", "rootbound"]
    assert sorted(belief["cultures"]) == ["crownlands", "free-marches"]
    polities = from_factions(polity_rows(canon))
    assert {pid: polities[pid].get("creed") for pid in ("faction:glass-synod", "faction:rootbound-covenant",
                                                         "faction:ashen-remnant")} == {
        "faction:glass-synod": "glass-light", "faction:rootbound-covenant": "rootbound",
        "faction:ashen-remnant": "ashen-oath"}
    devout = {bloc for polity in polities.values() for bloc, row in polity["blocs"].items() if row.get("devout")}
    assert devout == {"bloc:inner-choir", "bloc:pilgrims", "bloc:archivists", "bloc:root-wardens", "bloc:veterans"}


def test_vesper_holds_the_charter_and_a_street_faith() -> None:
    canon, topology = _vesper()
    canon = {**canon, "belief": _play_belief("vesper-9-city-of-borrowed-minds")}
    refused, notes = _findings(canon, topology)
    assert refused == []
    # the Authority's civic creed is sworn, not kept at a place: the release says so and publishes
    assert notes == ["belief_release:creeds.continuity:no_observance_place"]
    belief, _refused = checked(canon["belief"])
    assert belief["creeds"]["erased-names"]["sanctuary"] is True
    assert [day["name"] for day in belief["cultures"]["undercity"]["festivals"]] == ["Lantern Drift"]
    # someone of the city leads each creed's rites: a service, a confession and the Charter's oath can be had
    roles = [str(row.get("role") or "").casefold() for row in lore_rows(canon, "characters")]
    for creed in belief["creeds"].values():
        assert any(word in role for word in creed["officiant_roles"] for role in roles), creed["id"]


def test_rites_nobody_can_lead_are_a_release_note() -> None:
    row = {"id": "hill", "name": "The Hill", "kind": "faith", "rites": ["service"],
           "observance_places": [{"location": "shrine", "primary": True}]}
    cleaned, _refused = checked({"creeds": [row]}, locations={"shrine": {}})
    assert release_findings(cleaned) == ["belief_release:creeds.hill:rites_without_officiants"]
    cleaned, _refused = checked({"creeds": [{**row, "rites": ["offering"]}]}, locations={"shrine": {}})
    assert release_findings(cleaned) == []  # an offering needs no one



def _starter_keyed_by(place: str) -> dict[str, Any]:
    """The starter town's revision with its creed's list keyed by ``place``: its places carry no map level, so the
    atlas reads them from their people's services and roads, as the launch does."""
    import copy

    from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, _revision

    revision = _revision(STARTER)
    canon = copy.deepcopy(dict(revision.canon or {}))
    canon["belief"]["places"] = {place: {"creeds": {"hill": 1000}}}
    return {"canon": canon, "topology": dict(revision.topology or {}),
            "entity_manifest": dict(revision.entity_manifest or {}),
            "blueprint_requirements": list(revision.blueprint_requirements or ())}


def test_the_wizards_creeds_are_the_launchs_at_each_opening() -> None:
    """A creed keyed by the square is held at the inn on it, read as the launch reads it, its people placed and its
    roads joined from the start (review rounds 2 and 3)."""
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds.library_service import _creed_choices
    from app.apps.rpg.genesis.worlds.published_launch import opening_creeds

    square, inn = "location:market-road:market-square", "location:market-road:rusty-flagon"
    document = _starter_keyed_by(square)
    world = {"genre": "fantasy"}
    choices = _creed_choices(document, world, [inn, square])
    assert choices[0]["id"] == "hill" and choices[0]["held_at"] == [square, inn]  # in id order
    assert opening_creeds(SimpleNamespace(**document), inn, world) == ["hill"]  # the launch's own check
    assert _creed_choices(document, world, [])[0]["held_at"] == []  # no opening on this revision


def test_a_world_whose_roads_cant_be_drawn_still_lists_its_creeds() -> None:
    from app.apps.rpg.genesis.worlds.library_service import _creed_choices

    document = _starter_keyed_by("location:market-road:market-square")
    square, inn = "location:market-road:market-square", "location:market-road:rusty-flagon"
    document["topology"]["routes"] = [*(document["topology"].get("routes") or ()), {"from": square, "to": inn}]  # no id
    assert [row["id"] for row in _creed_choices(document, {"genre": "fantasy"}, [inn])] == ["hill"]


def _oakford(places: dict[str, Any]) -> dict[str, Any]:
    """A town with an inn in it (the lore's map levels say so), its creed's list keyed as ``places`` says."""
    canon = {"regions": [{"id": "r", "name": "Vale", "summary": "green hills", "capital": "loc:town"}],
             "locations": [{"id": "loc:town", "name": "Oakford", "region_id": "r"},
                           {"id": "loc:inn", "name": "The Oak Inn", "region_id": "r"}],
             "belief": {"creeds": [{"id": "hill", "name": "The Hill"}], "places": places}}
    return {"canon": canon,
            "topology": {"locations": [{"id": "loc:town", "region_id": "r"}, {"id": "loc:inn", "region_id": "r"}],
                         "routes": [{"id": "road", "from": "loc:town", "to": "loc:inn"}]},
            "blueprint_requirements": [{"location_id": "loc:inn", "level": "interior"},
                                       {"location_id": "loc:town", "level": "settlement"}]}


def test_the_wizards_creeds_read_places_as_the_launch_does() -> None:
    """A creed held by a town is held at the inn in it; one keyed by the inn is not, since the launch reads the inn's
    town (review round 2)."""
    from app.apps.rpg.genesis.worlds.library_service import _creed_choices

    starts = ["loc:inn", "loc:town"]
    by_town = _creed_choices(_oakford({"loc:town": {"creeds": {"hill": 1000}}}), {"genre": "fantasy"}, starts)
    assert by_town[0]["held_at"] == ["loc:inn", "loc:town"]
    by_inn = _creed_choices(_oakford({"loc:inn": {"creeds": {"hill": 1000}}}), {"genre": "fantasy"}, starts)
    assert by_inn[0]["held_at"] == []


def test_the_launch_takes_a_creed_held_at_its_start_and_refuses_another() -> None:
    from types import SimpleNamespace

    import pytest

    from app.apps.rpg.genesis.worlds.published_launch import _take_hero_creed

    revision = SimpleNamespace(**_starter_keyed_by("location:market-road:market-square"))
    world = {"genre": "fantasy"}

    def session() -> dict[str, Any]:
        return {"simulation_state": {"player_state": {"location_id": "location:market-road:rusty-flagon"}}}

    taken = _take_hero_creed(session(), {"hero_creed": "hill"}, revision=revision, world=world)
    assert taken["simulation_state"]["belief"]["creed"] == {"held": "hill", "since": None, "past": []}
    with pytest.raises(ValueError, match="hero_creed_refused"):
        _take_hero_creed(session(), {"hero_creed": "elsewhere"}, revision=revision, world=world)
    assert _take_hero_creed(session(), {}, revision=revision, world=world) == session()
