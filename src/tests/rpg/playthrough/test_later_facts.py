"""Playthrough: world facts that wait (docs/rpg/design/delayed-consequences.md, section 10, scenarios 10, 11, 12, 19,
26 and 38, and every row of section 3's table of turns). Each is played as whole turns, committed and loaded again:
the likely fault is one system seeing a turn's new facts while another sees the old ones."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.session.turn.proposals import record_proposals
from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

GROVE, VILLAGE = "location:aurelia:arrival-grove", "location:aurelia:starfall-village"
LIORA, ORIK = "npc:liora-fen", "npc:orik-stonewake"
CROWN, GUILD = "faction:meridian-crown", "faction:wayfarers-guild"
QUEST, STEP = "quest:first-night-in-aurelia", "quest:first-night-in-aurelia:village"
CLOSED = "quest:the-memory-that-burned"
PRESSURE = "pressure:echo-beasts"
DAY = 1440
WHY = "You let the barge go."
LATE = 23 * 60 + 55  # five to midnight
# no thirst and no meetings: a journey of weeks is a journey, and only what a test puts in the world acts
CALM = {"hunger": "off", "thirst": "off", "fatigue": "off", "going_without": "off", "road_encounters": "off",
        "camp_encounters": "off", "others_fights": "off", "traveller_encounters": "off", "situation_encounters": "off",
        "special_encounters": "off"}
GIVE, REFUSED = "I give the Lantern Bread to Liora Fen.", "I sell my Waterskin to Liora Fen."  # the second takes ten minutes


def _row(row_id: str, value="dear", days=1, *, fact: str = "bread", **more) -> dict:
    return {"id": row_id, "fact": fact, "value": value, "after_days": days, "told": f"The {fact} is {value}.",
            "told_at": [VILLAGE], "because": WHY, **more}


def _standing(fact: str, value, delta: int, group: str = CROWN) -> dict:
    return {"when": {fact: value}, "standing": {"group": group, "delta": delta}}


def _world(play, *, given=(), reached=(), effects=(), beats=(), levers=(), minute: int | None = None,
           road: str = "") -> None:
    """The stored campaign with this test's world in it: what a gift to Liora sets, what reaching the village sets, the
    effects, Orik's beats and a pressure's levers, and the clock. Only these act: the world's own beats are out."""
    from app.apps.rpg.session.service import load_session, save_session

    session = load_session(play.session_id)
    simulation = session["simulation_state"]
    world = simulation["world_model"]
    rules = simulation["campaign_rules"]
    rules["settings"] = {**(rules.get("settings") or {}), **CALM}
    if given:
        world["deed_facts"] = [{"id": "bread-given", "deed": "gave", "who": LIORA, "sets": list(given)}]
    if reached:
        for quest in (world["quests"][QUEST], next(row for row in simulation["quest_state"]["quests"]
                                                   if row["quest_id"] == QUEST)):
            quest["steps"][0]["sets"] = list(reached)
    if effects:
        world["fact_effects"] = list(effects)
    for routine in world["routines"]:
        routine["goals"] = [] if routine["npc_id"] != ORIK else [
            {"goal_id": f"goal-{at}", "summary": "sell bread", "priority": 1, "topics": [], "location_id": "",
             "beats": [beat]} for at, beat in enumerate(beats)]
    if levers:
        pressure = next(row for row in simulation["causal_world_runtime"]["pressure_plan"]["pressures"]
                        if row["pressure_id"] == PRESSURE)
        pressure["levers"] = list(levers)
    if road:
        next(row for row in world["routes"] if {row["from"], row["to"]} == {GROVE, VILLAGE})["travel_time"] = road
    if minute is not None:
        simulation["environment"]["absolute_minutes"] = minute
    save_session(session, compact=False)


def _beat(beat_id: str, *sets: dict, **more) -> dict:
    return {"id": beat_id, "chance": 1, "when": {}, "sets": list(sets), "told_at": [VILLAGE], "rumour": "", "move": None,
            "visited": "", "after_day": 0, **more}


def _changes(answer: dict, *kinds: str) -> list[dict]:
    return [change for change in answer["outcome"]["applied_changes"] if change["type"] in kinds]


def _travels(play, monkeypatch) -> dict:
    """The road taken, with every change the turn made: an answer of several days is too long, and is sent without."""
    from app.apps.rpg.session.turn import run

    real, whole = run._reported, []

    def kept(changes):
        whole[:] = [change for change in real(changes)]
        return whole[:]

    with monkeypatch.context() as patched:
        patched.setattr(run, "_reported", kept)
        answer = play.turn("go to Starfall Village")
    assert play.location() == VILLAGE, answer["visible_response"]["plain_text"]
    return {"outcome": {"applied_changes": [
        change for change in whole if change["type"] not in ("later_fact_set", "later_fact_settled")]}}


def _standings(answer: dict) -> list[tuple[str, int]]:
    return [(change["group_id"], change["delta"]) for change in _changes(answer, "standing_changed")]


def _pulls(answer: dict) -> list[float]:
    """What the facts did to the pressure this turn, one a pull (the pressure's own days are no change of this kind)."""
    return [move["severity_after"] - move["severity_before"] for change in _changes(answer, "pressures_moved") for move in change["moves"]
            if move["pressure_id"] == PRESSURE]


def _set(answer: dict) -> list[str]:
    """The facts the turn set. What waits is never in an answer (only the campaign has it: ``_waits``), nor is the value
    of a fact the hero does not know."""
    assert not _changes(answer, "later_fact_set", "later_fact_settled")
    assert all(change["value"] == "" for change in _changes(answer, "fact_set") if not change["known"])
    return [change["fact_id"] for change in _changes(answer, "fact_set")]


def _fact(play, fact: str = "bread"):
    return (play.simulation().get("world_facts") or {}).get(fact) or {}


def _waits(play) -> list[str]:
    return sorted((play.simulation().get("later_facts") or {}).get("rows") or {})


def _regard(play, group: str = CROWN) -> int:
    return int((play.simulation().get("group_standing") or {}).get(group) or 0)


def _said(play) -> list[str]:
    return play.public().get("what_has_changed") or []


def _away(play, submission: str) -> dict:
    """Two hours pass with the player away: ``run_world_tick_turn``."""
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/resume", json={"elapsed_seconds": 60},
                                headers={"x-omnix-rpg-submission-id": submission})
    assert response.status_code == 200, response.text[:300]
    return response.json()


def _rewind(play) -> dict:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert response.status_code == 200, response.text[:300]
    return response.json()


def _bring(play, at: int = 0) -> None:
    """The game master brings Orik's beat ``at`` forward: the next turn folds it in as it loads."""
    proposal = Proposal(proposal_id=f"proposal:{at}:{play.revision()}", kind="gm_beat", source="game_master",
                        after_revision=play.revision(), reason="a test's word",
                        payload={"npc_id": ORIK, "goal_id": f"goal-{at}"})
    assert record_proposals(play.session_id, [proposal]) == 1


EFFECTS = [_standing("bread", "dear", -30), {"when": {"bread": "dear"}, "quest": {"opens": CLOSED}}]
LEVERS = [{"action": "fact:bread=dear", "amount": 5.0, "effect": "raise"}]


# -- the day a fact lands, in every kind of turn --------------------------------------------------------------------


@pytest.mark.parametrize("way", ["worked", "refused", "away"])
def test_a_fact_lands_with_all_it_leads_to_whatever_the_turn_was(launch, way) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear")], effects=EFFECTS, levers=LEVERS, minute=LATE)
    given = play.turn(GIVE)
    assert not _set(given) and _waits(play) == ["deed:bread-given#dear"] and not _fact(play)
    before = play.simulation()["quest_state"]["quests"]
    assert CLOSED not in [row["quest_id"] for row in before]
    if way == "away":
        _away(play, "away-1")
    else:
        answer = play.turn("wait an hour" if way == "worked" else REFUSED)
        assert answer["outcome"]["presentation"]["refused"] is (way == "refused")
        assert _set(answer) == ["bread"]
        assert _standings(answer) == [(CROWN, -30)] and _pulls(answer) == [5.0]
    held = _fact(play)
    assert (held["value"], held["known"]) == ("dear", False) and _waits(play) == []
    assert _regard(play) == -30
    assert CLOSED in [row["quest_id"] for row in play.simulation()["quest_state"]["quests"]]
    assert not any("bread" in line for line in _said(play))  # told in the village, and the hero is in the grove
    for number in range(2):  # the turns after it find nothing changed
        _away(play, f"after-{number}") if way == "away" else play.turn("look around")
    assert _regard(play) == -30


def test_nothing_done_in_the_world_brings_what_the_load_folded_in_to_its_end(launch) -> None:
    """The second row of the table with no time passed: a look is no deed, and the folded fact still leads somewhere."""
    play = launch("aurelia")
    _world(play, effects=EFFECTS, levers=LEVERS, beats=[_beat("baker", {"fact": "bread", "value": "dear"})])
    _bring(play)
    answer = play.turn("I attack Orik Stonewake.")  # not here: refused, in no time
    assert answer["outcome"]["presentation"]["refused"] is True
    assert _standings(answer) == [(CROWN, -30)] and _pulls(answer) == [5.0]
    assert _fact(play)["value"] == "dear" and _regard(play) == -30
    play.turn("look around")
    assert _regard(play) == -30


def test_what_the_load_folds_in_and_the_heros_deed_undoes_still_leads_to_both(launch) -> None:
    """No midnight, so one pass at the end: the fact is dear as the turn loads and usual again by the gift."""
    play = launch("aurelia")
    _world(play, effects=[*EFFECTS, _standing("bread", "usual", 10), {"when": {"bread": "usual"}, "quest": {"closes": CLOSED}}],
           levers=[*LEVERS, {"action": "fact:bread=usual", "amount": 3.0, "effect": "lower"}],
           beats=[_beat("baker", {"fact": "bread", "value": "dear"})],
           given=[{"fact": "bread", "value": "usual", "told": "Bread costs what it did."}])
    _bring(play)
    answer = play.turn(GIVE)
    assert _set(answer) == ["bread", "bread"]
    assert _standings(answer) == [(CROWN, -30), (CROWN, 10)] and _pulls(answer) == [5.0, -3.0]
    assert _fact(play)["value"] == "usual" and _regard(play) == -20
    assert [row["status"] for row in play.simulation()["quest_state"]["quests"] if row["quest_id"] == CLOSED] == ["failed"]
    play.turn("look around")
    assert _regard(play) == -20


# -- 10, 11, 12: turns that run over midnights ----------------------------------------------------------------------


def test_a_deed_at_the_end_of_a_turn_past_midnight_comes_too_late(launch) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear", unless={"barge": "through"})], effects=[_standing("bread", "dear", -30)],
           reached=[{"fact": "barge", "value": "through", "told": "The barge is through."}])
    play.turn(GIVE)
    _world(play, minute=LATE)
    answer = play.turn("go to Starfall Village")
    assert play.location() == VILLAGE
    assert _set(answer) == ["bread", "barge"]
    assert _fact(play)["value"] == "dear" and _fact(play, "barge")["value"] == "through" and _regard(play) == -30


def test_a_deed_in_time_stops_the_fact(launch) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear", unless={"barge": "through"})], effects=[_standing("bread", "dear", -30)],
           reached=[{"fact": "barge", "value": "through", "told": "The barge is through."}])
    play.turn(GIVE)
    play.turn("go to Starfall Village")
    _world(play, minute=LATE)
    assert _waits(play) == ["deed:bread-given#dear"]
    answer = play.turn("wait an hour")
    assert not _set(answer) and _waits(play) == []  # its day came, and it was dropped
    assert not _fact(play) and _regard(play) == 0


def test_a_journey_crosses_the_day_it_falls_and_the_day_it_rises(launch, monkeypatch) -> None:
    """Four weeks in the note; five days here, since a journey's ticks take longer the more of them there are."""
    play = launch("aurelia")
    _world(play, given=[_row("dear", days=2), _row("usual", "usual", 4)], road="5 days",
           effects=[_standing("bread", "dear", -30), _standing("bread", "usual", 10)],
           levers=[*LEVERS, {"action": "fact:bread=usual", "amount": 3.0, "effect": "lower"}])
    play.turn(GIVE)
    answer = _travels(play, monkeypatch)
    assert _standings(answer) == [(CROWN, -30), (CROWN, 10)] and _regard(play) == -20
    assert _pulls(answer) == [5.0, -3.0]
    order = [change.get("fact_id") or change["delta"] for change in _changes(answer, "standing_changed", "fact_set")]
    assert order == ["bread", -30, "bread", 10]  # each on its own day, before the next


def test_one_effect_of_a_landing_and_a_beat_on_the_way_fires_once(launch, monkeypatch) -> None:
    play = launch("aurelia")
    both = {"when": {"bread": "dear", "guild": "angry"}, "standing": {"group": CROWN, "delta": -30}}
    _world(play, given=[_row("dear", days=2)], road="4 days", levers=[{"action": "fact:guild", "amount": 5.0, "effect": "raise"}],
           effects=[both, _standing("mill", "shut", -5, GUILD), _standing("ferry", "sunk", -7, GUILD)],
           beats=[_beat("anger", {"fact": "guild", "value": "angry"}, after_day=3),
                  _beat("mill", {"fact": "mill", "value": "shut"}, after_day=3),
                  _beat("ferry", {"fact": "ferry", "value": "sunk"}, after_day=3)])
    play.turn(GIVE)
    answer = _travels(play, monkeypatch)
    assert sorted(_standings(answer)) == [(CROWN, -30), (GUILD, -7), (GUILD, -5)]
    assert _pulls(answer) == [5.0] and _regard(play) == -30


def test_two_beats_that_change_one_fact_on_one_day_both_count_in_turn(launch) -> None:
    play = launch("aurelia")
    _world(play, minute=LATE, levers=[{"action": "fact:guild", "amount": 5.0, "effect": "raise"}],
           effects=[_standing("guild", "angry", -30), _standing("guild", "calm", 10)],
           beats=[_beat("anger", {"fact": "guild", "value": "angry"}), _beat("calm", {"fact": "guild", "value": "calm"})])
    answer = play.turn("wait an hour")
    assert _standings(answer) == [(CROWN, -30), (CROWN, 10)] and _pulls(answer) == [5.0, 5.0]
    assert _fact(play, "guild")["value"] == "calm" and _regard(play) == -20


@pytest.mark.parametrize("command", ["wait an hour", REFUSED])
def test_a_fact_folded_in_as_a_turn_over_midnight_begins_pulls_once(launch, command) -> None:
    play = launch("aurelia")
    _world(play, minute=LATE, effects=[_standing("bread", "dear", -30)], levers=LEVERS,
           beats=[_beat("baker", {"fact": "bread", "value": "dear"})])
    _bring(play)
    answer = play.turn(command)
    assert play.simulation()["environment"]["absolute_minutes"] >= DAY
    assert _pulls(answer) == [5.0] and _standings(answer) == [(CROWN, -30)] and _regard(play) == -30


# -- 19: turns not committed, refused, and with the player away -----------------------------------------------------


def test_a_turn_that_is_not_committed_lands_nothing_and_the_next_one_does_it_all(launch, monkeypatch) -> None:
    from app.apps.rpg.foundation.persistence.foreground_submission_repository import (
        PostgresForegroundSubmissionRepository,
    )

    play = launch("aurelia")
    _world(play, given=[_row("dear")], effects=EFFECTS, minute=LATE,
           beats=[_beat("ferry", {"fact": "ferry", "value": "sunk"}, after_day=0, chance=0)])
    play.turn(GIVE)
    _bring(play)
    before, revision = play.stored_row_state()["simulation_state"], play.revision()

    def fails(*_args, **_kwargs):
        raise RuntimeError("the database went away")

    with monkeypatch.context() as patched:
        patched.setattr(PostgresForegroundSubmissionRepository, "complete", fails)
        with pytest.raises(RuntimeError):
            play.turn("wait an hour")
    after = play.stored_row_state()["simulation_state"]
    assert play.revision() == revision and after == before  # the row waits, and no number was used
    answer = play.turn("wait an hour")
    assert _set(answer) == ["ferry", "bread"] and _standings(answer) == [(CROWN, -30)]
    assert _waits(play) == []  # the proposal waited too
    assert _fact(play)["order"] == before["later_facts"]["rows"]["deed:bread-given#dear"]["order"]


@pytest.mark.parametrize("way", ["refused", "away"])
def test_folded_landed_and_the_beats_all_lead_on_once_without_the_heros_doing(launch, way) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear")], minute=LATE,
           beats=[_beat("ferry", {"fact": "ferry", "value": "sunk"}), _beat("anger", {"fact": "guild", "value": "angry"})],
           effects=[_standing("bread", "dear", -30), _standing("guild", "angry", -5), _standing("ferry", "sunk", -7)])
    play.turn(GIVE)
    _bring(play)
    if way == "refused":
        assert _standings(play.turn(REFUSED)) == [(CROWN, -30), (CROWN, -7), (CROWN, -5)]
    else:
        _away(play, "away-1")
    assert _regard(play) == -42
    assert {fact: _fact(play, fact)["value"] for fact in ("bread", "guild", "ferry")} == {
        "bread": "dear", "guild": "angry", "ferry": "sunk"}
    _away(play, "away-2")
    assert _regard(play) == -42


# -- 26: on the road when it lands ----------------------------------------------------------------------------------


def test_what_lands_on_the_road_is_heard_from_someone_there(launch) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear", days=3), _row("hero", "sunk", 3, fact="ferry", told_at="hero")], road="4 days",
           beats=[_beat("mill", {"fact": "mill", "value": "shut"}, after_day=3, rumour="The mill has shut.")])
    play.turn(GIVE)
    answer = play.turn("go to Starfall Village")
    said = answer["visible_response"]["plain_text"]
    assert play.location() == VILLAGE and "The ferry is sunk." in said
    assert "The bread is dear." not in said and "mill has shut" not in said
    assert _fact(play)["known"] is False and _fact(play, "ferry")["known"] is True
    assert _fact(play, "mill")["known"] is False
    assert [line for line in _said(play) if line.startswith("The ")] == [f"The ferry is sunk. {WHY}"]
    assert _asked(play, f"The bread is dear. {WHY}") and _fact(play)["known"] is True


def _asked(play, line: str, *, turns: int = 12) -> bool:
    """The people here asked for news, a turn each, until one tells it."""
    for number in range(turns):
        people = play.simulation()["world_model"]["npcs"]
        here = [people[npc]["name"] for npc in play.present() if npc in people]
        if not here:
            play.turn("wait an hour")
            continue
        play.turn(f"ask {here[number % len(here)]} for any news")
        if line in _said(play):
            return True
    raise AssertionError(f"no one told it in {turns} turns: {_said(play)}")


def test_the_hero_is_told_why_and_nobody_they_speak_to_is(launch) -> None:
    from app.apps.rpg.rules.dialogue.scene import scene_context
    from app.apps.rpg.session.scene_telling import scene_so_far
    from app.apps.rpg.session.service import load_session

    play = launch("aurelia")
    _world(play, given=[_row("bread", told_at="hero")], minute=LATE)
    play.turn(GIVE)
    answer = play.turn("I wait for an hour.")
    assert f"You know why: {WHY}" in answer["visible_response"]["plain_text"]
    session = load_session(play.session_id)
    today = session["runtime_state"]["player_journal"]["entries"][-1]
    assert WHY in " ".join(today["results"])  # the hero's own record has it
    told = [row["text"] for row in today["happened"]]
    assert "The bread is dear." in " ".join(told) and WHY not in " ".join(told)
    scene = scene_context(session["simulation_state"], session["runtime_state"], LIORA)
    assert scene["just_happened"] and WHY not in str(scene)
    assert WHY in str(scene_so_far(session)) and WHY not in str(scene_so_far(session, to_a_person=True))


def test_nobody_is_told_why_from_the_recap_of_time_away_either(launch) -> None:
    from app.apps.rpg.session.scene_telling import scene_so_far
    from app.apps.rpg.session.service import load_session

    play = launch("aurelia")
    _world(play, given=[_row("bread", told_at="hero")], minute=LATE)
    play.turn(GIVE)
    _away(play, "away-over-midnight")
    session = load_session(play.session_id)
    assert _fact(play)["known"] is True and WHY in str(scene_so_far(session))  # the recap says why, to the hero
    assert WHY not in str(scene_so_far(session, to_a_person=True))


def test_word_of_a_fact_that_still_holds_is_heard_ninety_days_later(launch) -> None:
    play = launch("aurelia")
    _world(play, given=[_row("dear")], minute=LATE)
    play.turn(GIVE)
    play.turn("wait an hour")
    assert _fact(play)["value"] == "dear"
    _world(play, minute=91 * DAY + 600)  # and nothing tells the hero, in the wild, for ninety days
    play.turn("go to Starfall Village")
    assert play.location() == VILLAGE and _fact(play)["known"] is False
    assert _asked(play, f"The bread is dear. {WHY}") and _fact(play)["known"] is True


# -- 38: undone -----------------------------------------------------------------------------------------------------


def test_undoing_the_turn_puts_back_the_standing_the_quest_and_the_pressure_once(launch) -> None:
    def shown() -> tuple:
        simulation = play.simulation()
        runtime = simulation["causal_world_runtime"]
        return (_regard(play), sorted(row["quest_id"] for row in simulation["quest_state"]["quests"]),
                runtime["pressure_plan"]["pressures"], runtime.get("pressure_severities"), _waits(play), _fact(play))

    play = launch("aurelia")
    _world(play, given=[_row("dear")], effects=EFFECTS, levers=LEVERS, minute=LATE)
    play.turn(GIVE)
    before = shown()
    assert before[4] == ["deed:bread-given#dear"]
    play.turn("wait an hour")
    landed = shown()
    assert landed[0] == -30 and landed[4] == [] and landed[5]["value"] == "dear" and landed != before
    undone = _rewind(play)
    assert shown() == before
    restored = [change for change in (undone.get("outcome") or {}).get("applied_changes") or ()
                if change["type"] == "revision_restored"]
    assert restored and not any(change.get("document") for change in restored)  # not the earlier game
    refused = play.turn("I attack Orik Stonewake.")  # a turn in no time: it is still five to midnight
    assert shown() == before and not _standings(refused) and not _pulls(refused)
    again = play.turn("wait an hour")  # and it lands again, as it did
    assert _standings(again) == [(CROWN, -30)] and _pulls(again) == [5.0] and shown()[5] == landed[5]
