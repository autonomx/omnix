"""Playthrough: the shipped worlds' old stories (docs/rpg/design/finds-and-old-stories.md, section 11, step 2), each put
together from what was left behind until the hero knows what happened, through the production routes."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from tests.rpg.playthrough import test_deep_quest as deep
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough

pytestmark = POSTGRES


def story(play: Playthrough) -> dict[str, Any]:
    """The world's one old story as the campaign keeps it: what of it was found, and when it was told."""
    kept = play.simulation().get("finds", {}).get("stories", {})
    return next(iter(kept.values()), {})


def pieces(play: Playthrough) -> set[str]:
    return set(story(play).get("pieces", {}))


def session(play: Playthrough) -> dict[str, Any]:
    """All the play screen reads of a campaign."""
    response = play.client.get(f"/api/rpg/sessions/{play.session_id}")
    assert response.status_code == 200, response.text[:300]
    return response.json()["session"]


def shown(play: Playthrough) -> list[dict[str, Any]]:
    return session(play).get("old_stories", [])


def readable(play: Playthrough) -> dict[str, dict[str, Any]]:
    return {row["name"]: row for row in session(play)["here"].get("readable", [])}


def go(play: Playthrough, where: str, place_id: str) -> None:
    for _ in range(6):
        play.turn(f"go to {where}")
        play.clear_the_road()
        if play.location() == place_id:
            return
    raise AssertionError(f"the hero never came to {where}: {play.location()}")


def search(play: Playthrough, spot: str, done: Callable[[], bool]) -> None:
    for _ in range(25):
        if done():
            return
        deep.card(play, "I search it carefully.", "check", spot, check="search")
    assert done(), f"nothing came of {spot}"


def explore(play: Playthrough, place_id: str) -> None:
    """Looks round for something hidden until the place is found: every try rolls again."""
    for _ in range(25):
        play.turn("search the area for anything hidden")
        play.clear_the_road()
        if place_id in play.simulation()["exploration"]["found"]:
            return
    raise AssertionError(f"{place_id} was never found")


def read(play: Playthrough, name: str) -> dict[str, Any]:
    row = readable(play)[name]
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": row["command"], "card": row["card"]})
    assert response.status_code == 200, response.text[:600]
    return response.json()


@pytest.fixture
def unnamed(recorded_model_calls):
    """Fails when the browser's view or a prompt sent so far holds one of these words."""
    def check(play: Playthrough, *words: str) -> None:
        held = {"the session": str(session(play))} | {
            f"{row.kind} prompt": str(row.request) for row in recorded_model_calls.records}
        for word in words:
            for where, text in held.items():
                assert word not in text, f"{word!r} is in {where}"
    return check


def test_the_last_miller_of_the_market_road(launch, unnamed) -> None:
    play = launch("starter")
    road, mill = "location:market-road:northern-road", "location:market-road:old-mill"
    hidden, told = "location:market-road:under-the-meal-floor", "never stole the town's seed corn"
    go(play, "the Northern Road", road)
    assert not shown(play)
    unnamed(play, "WE ATE", "NO CHARGE", "under-the-meal-floor", "Under the Meal Floor", told)
    words = read(play, "the letters low on the broken milestone")
    assert "WE ATE" in str(words) and pieces(play) == {"stone"}
    row, = shown(play)
    assert row["name"] and "told" not in row and "eleven hands" in str(row["pieces"])

    go(play, "the Old Mill", mill)
    unnamed(play, "NO CHARGE", "under-the-meal-floor", "Under the Meal Floor", told)
    explore(play, hidden)
    go(play, "the Room under the Meal Floor", hidden)
    search(play, "spot:market-road:bowl-pegs", lambda: "room" in pieces(play))
    row, = shown(play)
    assert told in str(row) and story(play).get("known_at") is not None, "a stone and a room are enough"
    assert "forty sacks of the town's seed corn after" not in str(row), "a piece nobody found isn't shown"


def test_nine_lanterns_of_vesper_9(launch, unnamed) -> None:
    play = launch("vesper")
    street, chapel, loft = (f"ent:places:{name}" for name in ("lantern-street", "null-chapel", "cobblers-loft"))
    told = "because you don't hang one for the living"
    unnamed(play, "Cobbler's Loft", "cobblers-loft", "nine bare hooks", told)
    go(play, "the Null Chapel", chapel)
    search(play, "spot:null-chapel:shoe-rack", lambda: "Cobbler's Ledger" in readable(play))
    read(play, "Cobbler's Ledger")
    assert pieces(play) == {"names"} and not any("told" in row for row in shown(play))
    unnamed(play, "Cobbler's Loft", "cobblers-loft", told)
    go(play, "Lantern Street", street)
    read(play, "the enamel plate over the cobbler's door")
    assert pieces(play) == {"names", "hooks"} and told in str(shown(play))
    unnamed(play, "Cobbler's Loft", "cobblers-loft")
    explore(play, loft)
    go(play, "the Cobbler's Loft", loft)
    search(play, "spot:cobblers-loft:wrapped-lanterns", lambda: "lanterns" in pieces(play))
    assert "Each has a shoe tag" in str(shown(play)), "a story already told keeps what is found later"


def test_two_winters_of_letters_in_aurelia(launch, unnamed) -> None:
    play = launch("aurelia")
    village, guild, room = (f"location:aurelia:{name}" for name in ("starfall-village", "wayfarer-guild", "sorting-room"))
    told = "wrote to their families himself"
    unnamed(play, "TWO WINTERS", "Mrs Dorrit", "sorting-room", "Sorting Room", told)
    read(play, "the names cut in the oldest trunk")
    assert pieces(play) == {"tree"}
    go(play, "Starfall Village", village)
    search(play, "spot:aurelia:post-box", lambda: "Carrier's Copybook" in readable(play))
    assert "Mrs Dorrit" in str(read(play, "Carrier's Copybook"))
    assert pieces(play) == {"tree", "copybook"} and not any("told" in row for row in shown(play))
    go(play, "the Wayfarers' Guild", guild)
    unnamed(play, "sorting-room", "Sorting Room", told)
    explore(play, room)
    go(play, "the Sorting Room", room)
    search(play, "spot:aurelia:pigeonholes", lambda: "notices" in pieces(play))
    assert told in str(shown(play)) and len(pieces(play)) == 3
