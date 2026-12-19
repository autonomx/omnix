"""Playthrough: the people around the hero talk among themselves (docs/rpg/design/ambient-talk.md)."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def test_the_people_of_a_citys_venue_are_overheard(launch) -> None:
    """Vesper-9's club is a venue of a district, which the atlas keeps as a site: it is a room, as a tavern is."""
    play = launch("vesper")
    play.turn("go to The Undertone")
    for _ in range(8):
        strip = play.client.get(f"/api/rpg/sessions/{play.session_id}/talk-lines").json()["around_you"]
        if strip.get("threads"):
            break
        play.turn("wait an hour")
    assert strip["shown"] and strip["threads"], "no one talked in eight hours"
    thread = strip["threads"][0]
    assert len(thread["speakers"]) == 2 and thread["gist"] and thread["place_name"] == "The Undertone"
