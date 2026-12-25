"""Playthrough: the shipped worlds' old stories (docs/rpg/design/finds-and-old-stories.md, section 11, step 2), each put
together from what was left behind until the hero knows what happened, through the production routes."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from app.apps.rpg.rules import consequences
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
    hidden, told = "location:market-road:under-the-meal-floor", "gave it to the families there"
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
    told = "nobody left to write them but himself"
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


def ask(play: Playthrough, npc: str, *topics: str) -> dict[str, Any]:
    return deep.card(play, "Ask about it.", "talk", npc, slots={"topics": list(topics)})


def tell(play: Playthrough, npc: str, story: str) -> dict[str, Any]:
    """The button on somebody's menu that tells them, as the browser posts it."""
    row = next(row for person in session(play)["here"]["talk_to"] if person["id"] == npc for row in person.get("tell", [])
               if row["name"] == story)
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": row["command"], "card": row["card"]})
    assert response.status_code == 200, response.text[:600]
    return response.json()


def regard(play: Playthrough, npc: str) -> int:
    return int(play.simulation().get("relationship_state", {}).get(npc, {}).get("trust") or 0)


def test_sixty_one_coats_of_vesper_9(launch, unnamed) -> None:
    """Somebody who knows a piece gives it; what it was told of is read later, and changes nothing."""
    play = launch("vesper")
    dex, station, mile = "ent:actors:dex-marlowe", "ent:places:black-rain-station", "ent:places:dead-mile"
    told = "something breathing beside them"
    if play.location() != station:
        go(play, "Black Rain Station", station)
    ask(play, dex, "dex-marlowe-platform")
    assert pieces(play) == {"board"}
    unnamed(play, "HOW COME", "IT IS COLD", told)
    before = story(play)
    assert "HOW COME" in str(read(play, "the evacuation board on the eastbound platform"))
    assert story(play) == before, "a piece had already is had once"
    go(play, "the Dead Mile", mile)
    search(play, "spot:dead-mile:folded-coats", lambda: "coats" in pieces(play))
    unnamed(play, told)
    search(play, "spot:dead-mile:service-hatch", lambda: "hatch" in pieces(play))
    assert told in str(shown(play))
    go(play, "Black Rain Station", station)
    before = regard(play, dex)
    assert "leaves it out on the stairs" in str(tell(play, dex, "Sixty-one coats"))
    assert regard(play, dex) > before
    assert not any(person.get("tell") for person in session(play)["here"]["talk_to"] if person["id"] == dex), "once"


def test_the_fifth_name_of_the_market_road(launch, unnamed) -> None:
    """Knowing what became of somebody opens a quest, once; whoever it concerns is told once."""
    play = launch("starter")
    quarry, tomas, quest = "location:market-road:old-quarry", "npc:tomas", "Where the Ladder Comes Out"
    go(play, "the Old Quarry", quarry)
    read(play, "the stone set up at the head of the track")
    search(play, "spot:market-road:hoist-ropes", lambda: "ropes" in pieces(play))
    assert pieces(play) == {"stone", "ropes"} and quest not in play.quests()
    assert quest not in str(session(play))
    search(play, "spot:market-road:fifth-heap", lambda: "cap" in pieces(play))
    assert play.quests()[quest]["status"] == "available"
    row, = shown(play)
    assert row["quest"] == quest and "told" in row
    go(play, "the Market Square", "location:market-road:market-square")
    before = regard(play, tomas)
    assert "asks you where the ladder comes out" in str(tell(play, tomas, row["name"]))
    after = play.simulation()
    assert regard(play, tomas) == before + 6 and play.quests()[quest]["status"] == "available"
    again = deep.card(play, "Tell Tomas about his father.", "talk", tomas,
                      slots={"topics": ["tell:story:market-road:the-fifth-name"]})
    assert "asks you where the ladder comes out" not in str(again.get("narration", ""))
    assert play.simulation()["relationship_state"] == after["relationship_state"], "a second telling moves nothing"


def test_the_keeper_who_slept_on_the_market_road(launch, unnamed) -> None:
    """A sword picked up before anybody knew whose it was: the same sword, with a name, once the story is known."""
    play = launch("starter")
    haven, hollow = "location:market-road:frost-haven", "location:market-road:frostpine-hollow"
    go(play, "Frost Haven", haven)
    read(play, "the names cut into the wall of the keep")
    assert pieces(play) == {"roll"}
    go(play, "Frostpine Hollow", hollow)
    search(play, "spot:market-road:empty-hut", lambda: "carts" in pieces(play) or "Unsent Letter" in readable(play))
    if "carts" not in pieces(play):
        read(play, "Unsent Letter")
    play.turn("take the Notched Old Sword")
    assert "Notched Old Sword" in play.inventory()
    unnamed(play, "Hanne Orr's Sword")
    search(play, "spot:market-road:burnt-ring", lambda: "fire" in pieces(play))
    assert "Hanne Orr's Sword" in play.inventory() and "Notched Old Sword" not in play.inventory()
    assert "split kindling with it" in str(play.public()["player"]["inventory"])
    go(play, "Frost Haven", haven)
    tell(play, "npc:bryn", shown(play)[0]["name"])
    assert "filled in" in str(consequences.place_lines(play.simulation(), haven)), "the wall says so from then on"
