"""A world's own games and its festivals' contests (docs/rpg/design/leisure.md, section 6): what a world may say of
them, what a release refuses, what the editor keeps, and what World Forge makes of what its stage named."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_belief import culture_contract, forged_belief
from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.forge.world_forge_leisure import forged_games, game_id, games_contract
from app.apps.rpg.genesis.worlds.providers import world_forge_foundation as provider
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import (
    PlaySectionsDraft,
    parse_play_sections,
    play_section_findings,
    play_sections_document,
    with_play_sections,
)

HARBOR = "loc:harbor"
BONES = {"id": "bones", "name": "bones", "kind": "chance"}
STONES = {"id": "six_stones", "name": "six stones", "kind": "skill", "attribute": "wisdom"}
ARCHERY = {"id": "archery", "name": "archery", "kind": "body", "attribute": "dexterity", "weapon": "bow"}
THINGS = [{"id": "item:cup", "name": "Silver Cup", "type": "curio"},
          {"id": "item:bale", "name": "Bale", "type": "goods", "kind": "goods"}]


def _canon(contest: Any = None, games: Any = (BONES, STONES, ARCHERY)) -> dict[str, Any]:
    day = {"name": "Thaw", "day_of_year": 80, **({} if contest is None else {"contest": contest})}
    return {"games": list(games), "items": THINGS, "locations": [{"id": HARBOR, "name": "Harbor"}],
            "belief": {"creeds": [], "cultures": [{"id": "coast", "name": "Coastfolk", "festivals": [day]}],
                       "places": {HARBOR: {"creeds": {}, "culture": "coast"}}}}


def _findings(canon: dict[str, Any]) -> list[str]:
    return [finding for finding in play_section_findings(canon, location_ids={HARBOR}, region_ids=set())
            if ":games" in finding or "contest" in finding or ":belief" in finding]


def test_a_world_says_what_its_people_play_and_what_its_fair_is_held_for() -> None:
    canon = _canon({"game": "archery", "prize": "item:cup"})
    assert _findings(canon) == []
    sections, _ = parse_play_sections(canon)
    assert [row.kept() for row in sections.games] == [BONES, STONES, ARCHERY] and "games" in sections.authored


@pytest.mark.parametrize("row", [
    {**BONES, "kind": "luck"}, {**STONES, "attribute": "wit"}, {**BONES, "attribute": "wisdom"},
    {key: value for key, value in STONES.items() if key != "attribute"}, {**STONES, "id": ""}, {**STONES, "odds": 3}])
def test_a_game_of_no_known_kind_or_attribute_is_refused(row: dict[str, Any]) -> None:
    [finding] = _findings(_canon(games=(row,)))
    assert finding.startswith("play_section_invalid:games[0]:")


@pytest.mark.parametrize(("contest", "why"), [
    ({"game": "bones"}, "contest_of_chance"), ({"game": "quoits"}, "contest_of_no_game"),
    ([{"game": "archery"}, {"game": "six_stones"}], "contest_unreadable"), ({"prize": "item:cup"}, "contest_unreadable"),
    ({"game": "archery", "prize": "item:bale"}, "contest_prize"), ({"game": "archery", "prize": "goods:cloth"}, "contest_prize"),
    ({"game": "archery", "prize": "item:nothing"}, "contest_prize")])
def test_a_contest_is_one_of_the_worlds_own_games_and_its_prize_a_thing(contest: Any, why: str) -> None:
    [finding] = _findings(_canon(contest))
    assert finding.startswith(f"play_section_{why}:belief:coast.Thaw")


def test_a_game_is_listed_once_and_played_where_the_world_has_a_place() -> None:
    twice = _canon(games=(ARCHERY, {**ARCHERY, "id": "archery2", "name": "Archery"}, {**BONES, "places": [HARBOR, "loc:moon"]}))
    assert _findings(twice) == ["play_section_game_twice:games:archery", "play_section_unknown_place:games:loc:moon"]
    many = tuple({**BONES, "id": f"g{at}", "name": f"g{at}"} for at in range(13))
    assert _findings(_canon(games=many)) == ["play_section_invalid:games:more_than_12"]


def test_the_editor_keeps_a_worlds_games_and_an_older_draft_leaves_them() -> None:
    canon = _canon({"game": "archery"})
    document = play_sections_document(canon)
    assert document["games"] == [BONES, STONES, ARCHERY]
    again = with_play_sections(canon, PlaySectionsDraft.model_validate(document))
    assert again["games"] == canon["games"] and again["belief"] == canon["belief"]
    older = PlaySectionsDraft.model_validate({key: value for key, value in document.items() if key != "games"})
    assert with_play_sections(canon, older)["games"] == canon["games"]
    assert "games" not in with_play_sections(canon, PlaySectionsDraft.model_validate({**document, "games": []}))


def test_a_bundle_of_a_world_with_games_or_a_contest_is_refused_by_an_older_install() -> None:
    bare = {"canon": _canon(games=())}
    assert bundle_version(bare) == 2
    assert bundle_version({"canon": _canon()}) == 6 == bundle_version({"canon": _canon({"game": "archery"}, games=())})
    assert bundle_version({"canon": {"games": [{"title": "On games", "text": "They play a lot."}]}}) == 2


# --- World Forge ----------------------------------------------------------------------------------------------------

def _culture(culture_id: str, games: Any, *festivals: dict[str, Any]) -> dict[str, Any]:
    return {"id": culture_id, "kind": "culture", "name": culture_id.title(), "games": games,
            "culture": {"festivals": list(festivals), "regions": [HARBOR]}}


def _named(name: str, kind: str = "chance", **more: Any) -> dict[str, Any]:
    return {"name": name, "kind": kind, **more}


def _forged(*cultures: dict[str, Any], **more: Any) -> dict[str, Any]:
    canon = {"entities": {row["id"]: row for row in cultures}, "locations": [{"id": HARBOR, "name": "Harbor"}],
             "items": THINGS, **more}
    return forged_games(forged_belief(canon, {}))


def _contests(canon: dict[str, Any]) -> list[str]:
    return [day.get("contest", {}).get("game", "") for row in canon["belief"]["cultures"] for day in row["festivals"]]


def test_only_the_ordinary_life_stage_is_told_of_games() -> None:
    def required(topic: str) -> dict[str, Any]:
        node = CampaignTopicNode(topic_id=topic, title=topic, category=topic)
        return provider._payload(node, seed=1, campaign_context={}, dependency_topics={})["required_output"]

    assert required("cultures")["entity_games"] == games_contract() and "entity_games" not in required("factions")
    assert "contest" in culture_contract()["shape"]["festivals"]


def test_publication_keeps_five_games_and_gives_every_festival_a_contest() -> None:
    coast = _culture("coast", [_named("Bones"), _named("Reed Flutes", "skill", attribute="charm"),
                               _named("Six Stones", "skill", attribute="wisdom")],
                     {"name": "Thaw", "day_of_year": 80, "contest": "Boat Pull"},
                     {"name": "Ember", "day_of_year": 200, "contest": {"game": "six stones"}})
    hills = _culture("hills", [_named("Knuckles"), _named("The Tall Throw", "body", attribute="strength", weapon="Spear"),
                               _named("Odds"), _named("Evens"), _named("Bones"), "wrestling"],
                     {"name": "First Snow", "day_of_year": 300}, {"name": "High Sun", "day_of_year": 170, "contest": "bones"})
    forged = _forged(coast, hills)
    assert [game["id"] for game in forged["games"]] == ["six_stones", "bones", "knuckles", "the_tall_throw", "odds"]
    assert forged["games"][3] == {"id": "the_tall_throw", "name": "The Tall Throw", "kind": "body",
                                  "attribute": "strength", "weapon": "spear"}
    # what isn't there or is chance alone gives way to the people's own first game that can be held
    assert _contests(forged) == ["six_stones", "six_stones", "the_tall_throw", "the_tall_throw"]
    assert play_section_findings(forged, location_ids={HARBOR}, region_ids=set()) == ()


def test_a_people_with_nothing_to_hold_takes_the_worlds_and_a_world_with_none_holds_none() -> None:
    thaw = {"name": "Thaw", "day_of_year": 80, "contest": "bones"}
    reeds = _culture("reeds", [_named("Bones")], thaw)
    assert _contests(_forged(reeds, _culture("salt", [_named("Quoits", "body", attribute="dexterity")]))) == ["quoits"]
    alone = _forged(reeds)
    assert _contests(alone) == [""] and alone["games"] == [BONES | {"name": "Bones"}]
    bare = _forged(_culture("reeds", [], thaw))
    assert _contests(bare) == [""] and "games" not in bare


def test_games_the_canon_already_lists_stand() -> None:
    forged = _forged(_culture("coast", [_named("Odds")], {"name": "Thaw", "day_of_year": 80}), games=[BONES, ARCHERY])
    assert forged["games"] == [BONES, ARCHERY] and _contests(forged) == ["archery"]
    assert game_id("The Miller's  Wheel!") == "the_miller_s_wheel"
