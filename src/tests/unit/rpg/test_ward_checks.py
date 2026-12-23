"""A world's wards held against the world (docs/rpg/design/powers.md, sections 10 and 15): each written well, none that
stops the main story, and each carried from its author to the campaign and never to a page a player reads."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.author_main_story import story_canon
from app.apps.rpg.genesis.worlds.contracts import WorldRevisionDocument
from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.ward_checks import stops_in, ward_findings, ward_notes
from app.apps.rpg.rules.arc.setup import ArcRefused, checked_main_story

ODA, WARDEN = "npc:oda", "npc:warden"
BARS = {"id": "ward:gate", "source": "magic", "strength": 13, "job": "bars", "name": "the salt line"}
HOLDS = {"id": "ward:ledger", "source": "magic", "strength": 13, "job": "holds", "name": "the shut ledger",
         "holds": {"fact": "world:debts", "text": "Half the square owes the Council."}}
SEES = {"id": "ward:eye", "source": "divine", "strength": 11, "job": "sees", "owner": WARDEN}
GO = {"id": "go", "summary": "Go into the vault", "all_of": [{"reach": "loc:vault"}]}
STORY = {"title": "The Debts", "premise": "The square is owned.", "question": "Who owns the square?",
         "force": {"id": WARDEN, "aims": "Keep the debts"}, "opening": ["quest:first"], "epic_facts": []}


def _revision(*wards: tuple[str, dict[str, Any]], steps: tuple[dict[str, Any], ...] = (GO,), oda: str = "loc:square",
              roads: tuple[tuple[str, str], ...] = (("loc:square", "loc:mill"), ("loc:square", "loc:vault")),
              **canon: Any) -> dict[str, Any]:
    """A square with a mill and a vault beside it, each place under the wards given."""
    places = [{"id": place, "name": place[4:].title(), "region_id": "region:town"} for place in ("loc:square", "loc:mill", "loc:vault")]
    for row in places:
        if held := [ward for place, ward in wards if place == row["id"]]:
            row["wards"] = held
    return {"canon": {
        "characters": [{"id": ODA, "name": "Oda", "location_id": oda, "secrets": ["Oda burned the mill herself."]},
                       {"id": WARDEN, "name": "The Warden", "location_id": "loc:mill"}],
        "items": [{"id": "item:key", "name": "Salt Key"}, {"id": "item:copy", "name": "Copied Ledger"}],
        "regions": [{"id": "region:town", "name": "Town"}],
        "quests": [{"id": "quest:first", "title": "The Vault", "giver_id": ODA, "steps": list(steps)}], **canon},
        "topology": {"locations": places, "routes": [{"id": f"r{n}", "from": a, "to": b, "travel_time": "10 minutes"}
                                                     for n, (a, b) in enumerate(roads)]},
        "entity_manifest": {}}


def _wrong(ward: dict[str, Any], place: str = "loc:vault") -> list[str]:
    revision = _revision((place, ward))
    found = ward_findings(revision["canon"], revision["topology"]["locations"])
    document = WorldRevisionDocument(world_id="world:x", revision=1, title="X", **revision)
    assert found == tuple(row for row in play_section_release_findings(document) if "bad_ward" in row)
    return [row.rsplit(":", 1)[1] for row in found]


# -- each written well ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("ward", "why"), [
    (BARS, []), ({**BARS, "from": "loc:square"}, []), (HOLDS, []), (SEES, []),
    ({**BARS, "also": {"key": "item:key"}}, []), ({**HOLDS, "also": {"person": ODA, "copy": "item:copy"}}, []),
    ({**BARS, "id": ""}, ["id"]), ({**BARS, "job": "sings"}, ["job"]), ({**BARS, "source": "steam"}, ["source"]),
    ({**BARS, "strength": 9}, ["strength"]), ({**BARS, "strength": 23}, ["strength"]), ({**BARS, "strength": True}, ["strength"]),
    ({**SEES, "owner": ""}, ["owner"]), ({**BARS, "owner": "npc:none"}, ["owner"]),
    ({**BARS, "from": "loc:none"}, ["from"]), ({**HOLDS, "from": "loc:square"}, ["from"]),
    ({**HOLDS, "holds": {}}, ["holds"]), ({**HOLDS, "holds": {"fact": "world:debts", "text": " "}}, ["holds"]),
    ({**HOLDS, "holds": {"fact": "world:mill", "text": "Oda burned the mill herself."}}, ["secret"]),
    ({**BARS, "also": {"key": "item:none"}}, ["key"]), ({**HOLDS, "also": {"copy": "item:none"}}, ["copy"]),
    ({**HOLDS, "also": {"person": "npc:none"}}, ["person"]),
])
def test_a_ward_written_wrong_keeps_its_world_from_publishing(ward: dict[str, Any], why: list[str]) -> None:
    assert _wrong(ward) == why


def test_two_wards_of_one_id_are_refused() -> None:
    revision = _revision(("loc:mill", BARS), ("loc:vault", BARS))
    assert ward_findings(revision["canon"], revision["topology"]["locations"]) == ("play_section_bad_ward:ward:gate:id",)


def test_an_author_is_told_of_a_source_no_hero_has_and_of_the_only_way_and_refused_for_neither() -> None:
    places = _revision(("loc:mill", BARS), ("loc:vault", {**HOLDS, "also": {"copy": "item:copy"}}))["topology"]["locations"]
    assert ward_notes(places, ["magic"]) == ["play_section_ward_no_other_way:ward:gate"]
    assert ward_notes(places, ["faith"])[:2] == ["play_section_unknown_source:ward:ward:gate", "play_section_unknown_source:ward:ward:ledger"]


# -- none that stops the main story ----------------------------------------------------------------------------------------
def _ask(kind: str, subject: str, **more: Any) -> dict[str, Any]:
    return {"id": "ask", "summary": "Do it", "all_of": [{kind: subject, **more}]}


OPENED = {"id": "ask", "summary": "Ask Oda", "all_of": [{"talk": ODA}], "sets": [{"fact": "world:debts"}]}


@pytest.mark.parametrize("revision", [
    _revision(("loc:vault", BARS)),                                                          # the place itself
    _revision(("loc:vault", BARS), steps=(_ask("talk", ODA),), oda="loc:vault"),             # who is in it
    _revision(("loc:mill", HOLDS), steps=(_ask("fact", "world:debts"),)),                    # what one holds
    _revision(("loc:vault", {**BARS, "from": "loc:square"})),                                # its only road
    _revision(("loc:mill", BARS), ("loc:mill", {**HOLDS, "also": {"person": WARDEN}}), steps=(_ask("fact", "world:debts"),)),
    _revision(("loc:vault", {**BARS, "also": {"key": "item:key"}}),                          # its key is inside it
              providers=[], economy={"providers": [{"provider_id": ODA, "location_id": "loc:vault", "sells": [
                  {"offer_key": "key", "service": "shop_goods", "name": "Key", "item_id": "item:key", "price": {"silver": 1}}]}]}),
])
def test_a_main_story_never_opens_on_what_only_a_power_gets_at(revision: dict[str, Any]) -> None:
    assert list(stops_in(revision)) == ["quest:first"]
    canon = story_canon(revision["canon"], revision)
    with pytest.raises(ArcRefused, match="cannot be done"):
        checked_main_story(STORY, canon)
    # An opening of its own that can't be done is left out: that opening starts on the story's own quest.
    assert "openings" not in checked_main_story({**STORY, "opening": [], "openings": {"scenario:x": ["quest:first"]}}, canon)


@pytest.mark.parametrize("revision", [
    _revision(),
    _revision(("loc:vault", SEES)),                                                          # it bars nothing
    _revision(("loc:mill", BARS)),                                                           # the story goes nowhere near
    _revision(("loc:vault", {**BARS, "also": {"key": "item:key"}})),                         # a key
    _revision(("loc:vault", {**BARS, "from": "loc:square"}), roads=(("loc:square", "loc:mill"), ("loc:square", "loc:vault"),
                                                                    ("loc:mill", "loc:vault"))),  # another road
    _revision(("loc:mill", {**HOLDS, "also": {"person": ODA}}), steps=(_ask("fact", "world:debts"),)),
    _revision(("loc:mill", {**HOLDS, "also": {"copy": "item:copy"}}), steps=(_ask("fact", "world:debts"),)),
    _revision(("loc:mill", HOLDS), steps=(OPENED, _ask("fact", "world:debts"))),             # a quest's step tells it
    _revision(("loc:vault", BARS), steps=({"id": "a", "summary": "In, or ask", "any_of": [{"reach": "loc:vault"}, {"talk": ODA}]},)),
])
def test_a_story_with_another_way_past_its_wards_opens(revision: dict[str, Any]) -> None:
    assert stops_in(revision) == {}
    assert checked_main_story(STORY, story_canon(revision["canon"], revision))["opening"] == ["quest:first"]


# -- carried --------------------------------------------------------------------------------------------------------------
def test_a_wards_row_goes_from_its_author_to_the_campaign_and_to_no_page() -> None:
    revision = _revision(("loc:vault", BARS))
    start = SimpleNamespace(starting_location_id="loc:square")
    model = session_world_model(SimpleNamespace(**revision, world_id="world:x", revision=1), start)
    assert model["locations"]["loc:vault"]["wards"] == [BARS] and "wards" not in model["locations"]["loc:mill"]
    # A world written as lore keeps them on the place's own entity; its topology names the place by a bare id.
    place = {"id": "loc:vault", "kind": "location", "name": "Vault", "wards": [BARS]}
    lore = SimpleNamespace(canon={"entities": [place]}, topology={"locations": ["loc:vault"]}, entity_manifest={}, world_id="world:x", revision=1)
    assert session_world_model(lore, SimpleNamespace(starting_location_id="loc:vault"))["locations"]["loc:vault"]["wards"] == [BARS]
    for more in ({}, {"documents": [{"title": "The Vault", "full_text": "Cold."}]}):  # its pages made here, or its own
        bible = project_published_canon({**lore.canon, **more, "locations": [place]}, campaign_id="c", canon_revision=1,
                                        topology={"locations": [place]})
        assert "Vault" in str(bible) and "salt line" not in str(bible)
