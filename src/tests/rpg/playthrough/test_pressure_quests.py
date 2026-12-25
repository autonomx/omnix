"""Playthrough: a pressure running high raises a side quest, and doing it pushes the pressure back (RQ-5.4;
docs/rpg/design/quests.md). Aurelia's author makes the March roads dangerous from the start (Echo beasts, severity 62,
play-sections.json). The Wayfarers' Guild serves Starfall March, so the hunt is its request: on its board, taken there,
reported to its registrar, Miri Kestrel (guilds-and-fixers.md, 7 and 8)."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES
ROADS = "pressure:echo-beasts"
TITLE = "Echo beasts on the March roads"
LISTING = "Hunt: Echo beasts on the March roads (3 Echo Wolves)"
FIRST = "broker:pressure:pressure:echo-beasts:1"
REGISTRAR = "npc:miri-kestrel"
PASS = "location:aurelia:skybridge-pass"


def _quest(play, quest_id: str = FIRST) -> dict:
    return next(quest for quest in play.public()["quests"] if quest.get("quest_id") == quest_id)


def _severity(play) -> float:
    cells = play.simulation()["causal_world_runtime"]["state"]["cells"]
    return float(cells[ROADS]["values"]["pressure_severity"])


def _board(play) -> list[str]:
    from app.apps.rpg.rules.brokers.view import brokers_view

    return [job["title"] for card in brokers_view(play.simulation()) for job in card["board"]["jobs"] if not job["taken"]]


def _no_sickness(play) -> None:
    """What wolves' bites and beatings leave (disease-and-medicine.md) would make eight hunts about medicine."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    session["simulation_state"]["campaign_rules"]["settings"]["sickness"] = "off"
    save_session(session, compact=False)


def test_a_side_quest_from_a_pressure_is_offered_done_and_eases_it(launch) -> None:
    play = launch("aurelia")
    _no_sickness(play)
    play.turn("look around")
    play.turn("go to Starfall Village")
    assert not any(row["title"] == TITLE for row in play.public()["quests"])  # the guild's request, not the captain's
    play.turn("go to the Wayfarers' Guild")
    assert LISTING in _board(play)
    play.turn(f"I take the request: {LISTING}.")
    quest = _quest(play)
    assert quest["status"] == "active" and quest["offered_by"] == REGISTRAR, quest
    hunt = quest["steps"][0]["all_of"][0]
    assert quest["objective"] == "Defeat 3 Echo Wolves" and hunt == {"defeat": "creature:echo-wolf", "count": 3}  # fits
    assert quest["broker"]["source"] == "pressure" and LISTING not in _board(play)
    assert [row["quest_id"] for row in play.public()["quests"] if row["title"] == TITLE] == [FIRST]  # one at a time

    play.turn("go to Skybridge Pass")  # wolves are met on the road, where no one lives (encounters.md)
    for _ in range(8):  # a wolf may get away (encounters.md): hunt until three have fallen
        if play.hp() < 50:  # hurt, or beaten and carried off: a night's sleep, then back to the pass
            play.turn("I make camp and sleep for the night.")
        if play.location() != PASS:
            play.turn("go to Skybridge Pass")
        before, felled = _severity(play), (_quest(play).get("progress") or {}).get("counts", {}).get("creature:echo-wolf", 0)
        play.turn("I attack the Echo Wolf.")
        play.fight_on()
        if play.combat().get("ended_reason") == "enemy_side_defeated":
            assert _severity(play) < before + 8  # the wolf felled pushed the danger back (the clock adds a little)
        if (_quest(play).get("progress") or {}).get("stage") == 1:
            break
        assert felled <= 3
    quest = _quest(play)
    assert (quest.get("progress") or {}).get("stage") == 1, (quest, play.location(), play.hp())
    assert quest["objective"] == "Report to the guild registrar of the Wayfarers' Guild", quest

    play.turn("go to Starfall Village")
    play.turn("I drink from my Waterskin.")
    play.turn("I wait until morning.")  # the registrar keeps the registry from seven to seven
    play.turn("go to the Wayfarers' Guild")
    assert REGISTRAR in play.present()
    purse = play.purse()
    play.turn(f"I report on {TITLE}.")
    assert _quest(play)["status"] == "completed"
    assert play.purse() == purse + 80  # 10 silver, less the guild's cut from one not registered with it
    assert "The Wayfarers' Guild keeps 2 silver of it." in play.model.told()
    assert not any(row["quest_id"] == FIRST.replace(":1", ":2") for row in play.public()["quests"])  # a day apart
    # A day from when it ended, not from when it was offered (the playtest: paid for one, asked for the next at once).
    clock = play.simulation()["environment"]["absolute_minutes"]
    assert _quest(play)["ended_at_minute"] == clock
