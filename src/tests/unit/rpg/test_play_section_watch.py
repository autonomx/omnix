"""World Forge's draft of a watch and its cells (docs/rpg/design/stealth-and-intrigue.md, section 17; build step 7)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds import intrigue_checks
from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, _revision
from app.apps.rpg.genesis.worlds.play_section_generation import generate_play_sections
from app.apps.rpg.genesis.worlds.play_section_watch import draft_watch
from app.apps.rpg.genesis.worlds.world_play_sections import PlaySectionsDraft, parse_play_sections, with_play_sections
from app.apps.rpg.rules.crime import law
from app.apps.rpg.foundation.state.settlements import LAND

ROAD = "location:market-road:"
CANON = {"factions": [{"id": "faction:watch"}, {"id": "faction:gang"}]}


def _model(places: dict[str, str], people: dict[str, tuple[str, str]], **more: Any) -> dict[str, Any]:
    """``places``: each with its settlement; ``people``: role and place."""
    return {"locations": {place: {"name": place, LAND: {"settlement": town}} for place, town in places.items()},
            "npcs": {npc: {"name": npc, "role": role, "location_id": place} for npc, (role, place) in people.items()},
            **more}


def _drafted(model: dict[str, Any], **held: str) -> list[tuple[str, tuple[str, ...], str, str]]:
    groups = {npc: "faction:watch" for npc in model["npcs"]} | {f"npc:{key}": group for key, group in held.items()}
    return [(row["location_id"], tuple(row["npc_ids"]), row["group_id"], row["jail_id"])
            for row in draft_watch(CANON, model, groups)]


def test_a_town_has_one_row_and_its_cells_where_the_first_of_them_works() -> None:
    model = _model({"town": "town", "gate": "town", "inn": "town", "wild": ""},
                   {"npc:a": ("a guard at the gate", "gate"), "npc:b": ("Constable", "inn"), "npc:c": ("cook", "inn")})
    assert _drafted(model) == [("town", ("npc:a", "npc:b"), "faction:watch", "gate")]
    model["routines"] = [{"npc_id": "npc:a", "schedule": [
        {"location_id": "town", "kind": "home"}, {"location_id": "inn", "kind": "work"}]}]
    assert _drafted(model) == [("town", ("npc:a", "npc:b"), "faction:watch", "inn")]
    model["routines"][0]["schedule"][1]["location_id"] = "wild"  # works outside it: the cells stand in the town
    assert _drafted(model) == [("town", ("npc:a", "npc:b"), "faction:watch", "town")]


def test_a_district_has_a_row_for_each_place_they_guard_and_one_jail() -> None:
    model = _model({place: "ward" for place in "abcdefgh"}, {f"npc:{place}": ("patrol", place) for place in "bcdefg"})
    everybody = tuple(f"npc:{place}" for place in "bcdefg")
    assert _drafted(model) == [(place, everybody, "faction:watch", "b") for place in "bcdef"]  # its busiest, and four more
    assert law.row_for({**model, "watch": draft_watch(CANON, model, dict.fromkeys(everybody, "faction:watch"))}, "h") == {}


def test_the_group_with_most_guards_keeps_it_and_the_first_when_level() -> None:
    model = _model({"town": "town"}, {f"npc:{key}": ("guard", "town") for key in "abc"})
    assert _drafted(model, a="faction:gang")[0][1:3] == (("npc:b", "npc:c"), "faction:watch")
    assert _drafted(model, a="faction:gang", c="faction:none")[0][1:3] == (("npc:a",), "faction:gang")
    many = _model({"town": "town"}, {f"npc:{key}": ("guard", "town") for key in "abcdefghij"})
    assert len(_drafted(many)[0][1]) == 8


@pytest.mark.parametrize("role", ["warden of the gate engine", "guardian spirit", "watchmaker", "bodyguard", "cook"])
def test_only_a_guard_guards(role: str) -> None:
    assert _drafted(_model({"town": "town"}, {"npc:a": (role, "town")})) == []


def test_a_captain_guards_where_their_group_keeps_the_gates() -> None:
    """The Hollowmere playtest: the gates' own "Heartbeat Warden captain" was no guard, and the world had no law."""
    model = _model({"town": "town"}, {"npc:a": ("Heartbeat Warden captain", "town")})
    held = {"npc:a": "faction:watch"}

    def drafted(summary: str) -> list[tuple[str, ...]]:
        canon = {"factions": [{"id": "faction:watch", "summary": summary}]}
        return [tuple(row["npc_ids"]) for row in draft_watch(canon, model, held)]

    assert drafted("They hold the gates of the pit and arrest whoever slips past.") == [("npc:a",)]
    assert drafted("They crew the ferries and sing for the drowned.") == []
    model["npcs"]["npc:a"]["role"] = "warden of the gate engine"
    assert drafted("They hold the gates of the pit.") == []


def test_nobody_dead_in_no_group_or_outside_a_settlement_guards() -> None:
    dead = _model({"town": "town"}, {"npc:a": ("guard", "town")})
    dead["npcs"]["npc:a"]["dead"] = True
    assert _drafted(dead) == [] == _drafted(_model({"wild": ""}, {"npc:a": ("guard", "wild")}))
    assert _drafted(_model({"town": "town"}, {"npc:a": ("guard", "town")}), a="faction:none") == []


def _road(**canon: Any) -> SimpleNamespace:
    revision = _revision(STARTER)
    kept = {key: value for key, value in dict(revision.canon).items() if key != "watch"}
    return SimpleNamespace(canon={**kept, **canon}, topology=revision.topology, world_id="world:road", revision=1,
                           entity_manifest={})


def test_world_forge_drafts_the_market_road_a_watch_that_play_counts() -> None:
    revision = _road()
    draft = generate_play_sections(revision, genre="fantasy", world={"genre": "fantasy"})
    assert [(row["location_id"].removeprefix(ROAD), row["npc_ids"], row["court_id"]) for row in draft["watch"]] == [
        ("frost-haven", ["npc:bryn"], ""), ("market-square", ["npc:aldric"], "")]
    published = with_play_sections(revision.canon, PlaySectionsDraft.model_validate(draft))
    assert not [finding for finding in parse_play_sections(published)[1] if ":watch:" in finding]
    model = intrigue_checks.grounded_model(SimpleNamespace(**{**vars(revision), "canon": published}), {})
    assert model and all(law.stands_in(model, row, "jail_id") for row in model["watch"])


def test_a_written_watch_is_kept_and_a_world_whose_roads_cannot_be_drawn_gets_none(monkeypatch) -> None:
    own = {"location_id": f"{ROAD}rusty-flagon", "npc_ids": ["npc:bran"]}
    [kept] = generate_play_sections(_road(watch=[own]))["watch"]
    assert (kept["location_id"], kept["npc_ids"]) == (own["location_id"], ["npc:bran"])
    monkeypatch.setattr(intrigue_checks, "grounded_model", lambda revision, world: None)
    assert generate_play_sections(_road())["watch"] == []
