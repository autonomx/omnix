"""What the hero is after for a quest, told where they can meet it (docs/rpg/design/enemies.md)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.rules.combat.meetings import hunted_here
from app.apps.rpg.rules.dialogue.quests_told import _grounds
from app.apps.rpg.rules.ecology import comes_out_near, whereabouts
from app.apps.rpg.rules.exploration import hidden_here, hunt
from app.apps.rpg.rules.hero_knowledge import heard_of, places_told
from app.apps.rpg.rules.unfound import search_difficulty
from app.apps.rpg.session.turn.suggestions import _QuestCards

REVENANT = {"definition_id": "creature:revenant", "name": "Tally Revenant", "rank": "common"}


def _sim(here: str = "loc:camp", done: int = 0, status: str = "active", fighting: bool = False) -> dict[str, Any]:
    quest = {"quest_id": "q", "title": "Danger on the road", "status": status, "locations": ["loc:camp"],
             "steps": [{"id": "s1", "all_of": [{"defeat": "creature:revenant", "count": 3}]}],
             "progress": {"stage": 0, "counts": {"creature:revenant": done}}}
    return {"player_state": {"location_id": here}, "combat_state": {"active": fighting},
            "world_model": {"locations": {"loc:camp": {"name": "Camp"}, "loc:town": {"name": "Town"}}},
            "campaign_mechanics": {"creatures": {"creature:revenant": dict(REVENANT)}}, "quest_state": {"quests": [quest]}}


def test_the_quarry_is_told_where_the_quest_meets_it() -> None:
    """The Hollowmere playtest: arriving at the camp a bounty's Revenant keeps to, only the card spoke of it."""
    assert hunted_here(_sim()) == ["The Tally Revenant you are after lives in these parts."]
    many = _sim()
    for row in many["campaign_mechanics"]["creatures"].values():
        row["name"] = "Tally Revenants"  # a kind the world names as many is met one at a time
    assert hunted_here(many) == ["The Tally Revenant you are after lives in these parts."]
    assert hunted_here(_sim(done=2)) == ["The Tally Revenant you are after lives in these parts. You have beaten 2 of 3."]


@pytest.mark.parametrize("sim", [_sim(here="loc:town"), _sim(done=3), _sim(status="inactive"), _sim(fighting=True)])
def test_nothing_is_told_elsewhere_or_once_enough_are_beaten(sim: dict[str, Any]) -> None:
    assert hunted_here(sim) == []


SITE = "gm:c1:tally-house"


def _hidden_ground(here: str = "loc:town", status: str = "active", hidden: bool = True) -> dict[str, Any]:
    """The bounty's kind lives in ruins alone, and the only ruin is a site the game master hid behind the town."""
    sim = _sim(here=here, status=status)
    sim["quest_state"]["quests"][0]["locations"] = []
    sim["campaign_mechanics"]["creatures"]["creature:revenant"] = {**REVENANT, "habitats": {"site_kinds": ["ruin"]}}
    sim["world_model"]["locations"] = {
        "loc:town": {"name": "Town", "kind": "town"}, "loc:mill": {"name": "The Mill", "kind": "town"},
        SITE: {"name": "Tally-House", "site_id": SITE, "hidden": hidden, "difficulty": 25,
               "site_kind": "ruin"},
        f"{SITE}:room-1": {"name": "Counting Floor", "site_id": SITE, "site_kind": "ruin"}}
    sim["world_model"]["routes"] = [{"id": "r", "from": "loc:town", "to": "loc:mill"},
                                    {"id": "in", "from": SITE, "to": f"{SITE}:room-1"}]
    sim["lore_layer"] = {"entries": {SITE: {"play": {"roads": [{"to": "loc:town"}]}}}}
    return sim


def test_a_quarry_whose_only_ground_is_hidden_is_told_by_where_its_road_comes_out() -> None:
    """The Hollowmere playtest: the giver, the hunt and the card all named rooms of a ruin no road led to yet."""
    sim = _hidden_ground()
    revenant = sim["campaign_mechanics"]["creatures"]["creature:revenant"]
    assert comes_out_near(sim, revenant) == ["loc:town"] and _grounds(sim, sim["world_model"], "creature:revenant") == ["loc:town"]
    assert whereabouts(sim, revenant).endswith("it is seen near here: a search there may find the way in.")
    assert whereabouts(_hidden_ground(here="loc:mill"), revenant).endswith("it is seen near Town: a search there may find the way in.")
    assert "search" not in whereabouts(_hidden_ground(status="completed"), revenant)  # no secret given away for nothing
    found = _hidden_ground(hidden=False)
    assert comes_out_near(found, revenant) == [] and SITE in _grounds(found, found["world_model"], "creature:revenant")


def test_its_card_goes_to_the_way_in_and_searches_there() -> None:
    for here, label, family in (("loc:mill", "Go to Town", "move"), ("loc:town", "Search for the Tally Revenant", "explore")):
        cards = _QuestCards(_hidden_ground(here=here), [])
        cards.condition({"defeat": "creature:revenant", "count": 3}, "Danger on the road", set(), "")
        assert [(row.label, row.action["family"]) for row in cards.offered] == [(label, family)]


def test_a_room_of_a_hidden_site_is_not_heard_of() -> None:
    sim = _hidden_ground()
    assert heard_of({"simulation_state": sim}, {"entry_id": f"{SITE}:room-1", "npc_id": "npc:x"}).refused
    sim["hero_knowledge"] = {"entries": {f"{SITE}:room-1": "heard_of"}}
    assert "Counting Floor" not in " ".join(places_told(sim))


@pytest.mark.parametrize("said, needed", [(8, 8), (20, 20), (25, 12), (45, 12), ("moderate", 12), (None, 12), (0, 12), (True, 12)])
def test_a_hidden_place_can_always_be_found(said: Any, needed: int) -> None:
    """The writer's percentages were cut to 25, which no d20 reaches."""
    assert search_difficulty(said) == needed
    sim = _hidden_ground()
    sim["world_model"]["locations"][SITE]["difficulty"] = said
    assert [row["difficulty"] for row in hidden_here(sim)] == [needed]


def test_a_hunt_for_what_a_quest_sends_the_hero_here_after_finds_it() -> None:
    """The Hollowmere playtest: "find no fresh sign this time", under a card that met the same creature outright."""
    turns = range(1, 13)
    assert {hunt(_sim(), "creature:revenant", turn=turn).found for turn in turns} == {"creature:revenant"}
    # one nobody asked for is searched out, as ever
    assert {hunt(_sim(done=3), "creature:revenant", turn=turn).found for turn in turns} == {"creature:revenant", ""}
