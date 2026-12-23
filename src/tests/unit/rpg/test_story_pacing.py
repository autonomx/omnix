"""The story's pace (takes-inspector-pacing-settings.md, part 3): what a turn is to it, when the game master is asked,
and the breath after a peak."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.game_master.direction_call import DIRECTED, trigger
from app.apps.rpg.rules import direction
from app.apps.rpg.rules.consequences import fold_complication, fold_fact
from app.apps.rpg.rules.rumours import fold_rumour
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
MEANING = c.FactSet(fact_id="x", value=True)
FIGHT_OVER = c.CombatEnded(outcome="fled")


def _document() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))


class Play:
    """Turns played on the rule alone: each counts itself, is paced, and asks the game master or not."""

    def __init__(self, document: dict, activity: str = "standard") -> None:
        self.document = document
        document["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})["world_activity"] = activity
        self.start = self.turns

    @property
    def simulation(self) -> dict[str, Any]:
        return self.document["simulation_state"]

    @property
    def turns(self) -> int:
        return int(self.document["state"].get("turn_count") or 0)

    @property
    def held(self) -> dict[str, Any]:
        return self.simulation["direction"]

    def turn(self, mechanic: str = "look", *applied: c.StateChange, refused: bool = False, counts: bool = True) -> str:
        if counts:
            self.document, _ = reduce(self.document, [c.TurnCounted(turn_count=self.turns + 1),
                                                       c.TurnPlayed(played_turns=self.turns + 1)])
        paced = direction.pace_tracked(self.simulation, turn_count=self.turns, mechanic=mechanic, refused=refused,
                                       applied=list(applied))
        assert len(paced) <= 1
        self.document, _ = reduce(self.document, paced)
        rows = [change.model_dump(mode="json") for change in (*applied, *paced)]
        return trigger({"turn_pipeline": {"changes": rows}}, self.document)


@pytest.fixture
def play() -> Play:
    return Play(_document())


def test_a_turn_is_meaningful_first_then_idle_then_neither_then_busy(play) -> None:
    for mechanic, refused, applied, run in (
        ("look", False, (), 1), ("wait", False, (), 2), ("trade", True, (), 3),  # a refused trade: nothing was done
        ("equip", False, (), 3), ("story_arc", False, (), 3), ("status", False, (), 3),
        ("growth_service", False, (), 0),  # it takes time
        ("learn_power", False, (), 0),
        ("clarify", False, (), 1), ("look", False, (MEANING,), 0), ("look", False, (), 1), ("talk", False, (), 0),
    ):
        play.turn(mechanic, *applied, refused=refused)
        assert play.held["idle_run"] == run, mechanic


@pytest.mark.parametrize(("activity", "turns"), [("quiet", 10), ("standard", 6), ("busy", 4)])
def test_a_run_of_idle_turns_asks_once_at_each_multiple_of_the_worlds_threshold(activity, turns) -> None:
    play = Play(_document(), activity)
    asked = [number for number in range(1, 2 * turns + 1) if play.turn("look")]
    assert asked == [turns, 2 * turns]


def test_play_that_is_going_somewhere_is_left_alone(play) -> None:
    assert not any(play.turn("talk") for _ in range(20))
    assert not any(play.turn("look") for _ in range(5))
    assert play.turn("trade") == "" and play.turn("look") == ""  # nine looks and a trade are no stall


def test_housekeeping_after_a_stall_does_not_ask_again(play) -> None:
    assert [play.turn("look") for _ in range(6)] == ["", "", "", "", "", "stall"]
    assert [play.turn(mechanic) for mechanic in ("equip", "drop", "status")] == ["", "", ""]
    assert play.held["idle_run"] == 6


def test_the_other_reasons_come_as_they_did(play) -> None:
    assert trigger({"turn_pipeline": {"kind": "world_tick", "changes": []}}, play.document) == "returned"
    assert trigger({"turn_pipeline": {"changes": [{"type": "location_changed"}]}}, play.document) == "scene_ended"
    assert trigger({"turn_pipeline": {"changes": [{"type": "direction_given"}]}}, play.document) == DIRECTED


def test_a_field_left_out_keeps_what_is_stored(play) -> None:
    play.turn("look")
    play.turn("fight", FIGHT_OVER)
    kept = {key: play.held[key] for key in ("idle_run", "last_peak_turn", "last_peak_kind")}
    assert kept == {"idle_run": 0, "last_peak_turn": play.turns, "last_peak_kind": "fight"}
    after, _ = reduce(play.document, [direction.counted(play.simulation, "fact")])
    assert {key: after["simulation_state"]["direction"][key] for key in kept} == kept


def test_what_is_a_peak_and_what_is_not() -> None:
    assert direction.peak([FIGHT_OVER]) == "fight"
    assert direction.peak([c.QuestStatusChanged(quest_id="q", status="completed")]) == "quest"
    assert direction.peak([c.QuestStatusChanged(quest_id="q", status="failed")]) == "quest"
    assert direction.peak([c.ArcEnded(thread_id="main", outcome="resolved")]) == "story"
    for change in (c.QuestStatusChanged(quest_id="q", status="failed", by_log=True),
                   c.QuestStatusChanged(quest_id="q", status="active"),
                   c.QuestStepCompleted(quest_id="q", step_id="s", stage=1), MEANING):
        assert direction.peak([change]) == ""


def _folds(play: Play) -> dict[str, str]:
    place = play.simulation["player_state"]["location_id"]
    return {"complication": fold_complication(play.document, {"told": "A storm rolls in over the grove."}).refused,
            "encounter": direction.allows(play.simulation, "encounter", turn=play.turns + 1),
            "rumour": fold_rumour(play.document, {"location_id": place, "told": "Boots in the night."}).refused,
            "fact": fold_fact(play.document, {"fact": "omen", "value": True, "told": "An omen."}).refused}


def test_the_three_turns_after_a_peak_hold_new_trouble_and_let_word_through(play) -> None:
    play.turn("fight", FIGHT_OVER)
    for _ in range(direction.BREATH_TURNS):  # the proposals folded in on P+1, P+2 and P+3
        assert _folds(play) == {"complication": direction.BREATH, "encounter": direction.BREATH, "rumour": "", "fact": ""}
        play.turn("equip")  # a housekeeping turn that counts uses one up
    assert not any(_folds(play).values())  # P+4


def test_a_turn_that_is_not_counted_leaves_the_window_and_a_new_peak_starts_one(play) -> None:
    play.turn("fight", FIGHT_OVER)
    for _ in range(5):
        play.turn("settings", counts=False)
    assert direction.breathing(play.simulation, play.turns + 1)
    play.turn("look")
    play.turn("fight", FIGHT_OVER)
    assert [direction.breathing(play.simulation, play.turns + ahead) for ahead in range(5)] == [
        False, True, True, True, False]


def test_only_a_wish_given_since_the_peak_passes_the_breath(play) -> None:
    def wish(text: str) -> str:
        noted = direction.give_direction(play.simulation, text, turn=play.turns + 1)
        play.document, _ = reduce(play.document, noted.changes)
        return noted.changes[0].direction_id

    before = wish("More fights on the road")
    play.turn("note_preference")
    play.turn("fight", FIGHT_OVER)
    since = wish("Another chase")
    told = {"told": "A storm rolls in over the grove."}
    assert fold_complication(play.document, {**told, "direction": before}).refused == direction.BREATH
    assert not fold_complication(play.document, {**told, "direction": since}).refused


def test_allows_needs_the_folding_turn_where_the_breath_applies(play) -> None:
    for kind in ("complication", "encounter"):
        with pytest.raises(ValueError, match="needs it"):
            direction.allows(play.simulation, kind)
    for kind in ("fact", "rumour", "quest", "move", "beat", "invention", "story"):
        assert direction.allows(play.simulation, kind) == ""


def test_pacing_says_what_the_moment_leans_to(play) -> None:
    quests = play.simulation.setdefault("quest_state", {})
    quests["quests"] = [{"quest_id": status, "status": status} for status in
                        ("available", "inactive", "awaiting_chapter", "held", "completed")]
    for _ in range(6):
        play.turn("look")
    told = direction.pacing(play.document, "stall")
    assert (told["reason"], told["idle_run"], told["wants"], told["on"]) == ("stall", 6, "opportunity", [])
    assert (told["since_peak"], told["last_peak"], told["breath"]) == (None, None, False)
    play.simulation["quest_state"]["quests"] += [{"quest_id": "q:road", "status": "active"},
                                                 {"quest_id": "q:old", "status": "active", "archived": True}]
    play.turn("fight", FIGHT_OVER)
    play.turn("look")
    told = direction.pacing(play.document, "scene_ended")
    assert (told["wants"], told["on"]) == ("pressure", ["q:road"])
    assert (told["since_peak"], told["last_peak"], told["breath"]) == (1, "fight", True)


def test_the_direction_call_is_told_its_pacing_as_data(play, monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.narration.game_master import direction_call

    sent: list[str] = []

    class Gateway:
        def generate(self, prompt, **_):
            sent.append(prompt)
            return '{"proposals": []}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: Gateway())
    monkeypatch.setattr("app.apps.rpg.foundation.persistence.rpg_proposal_repository.pending_proposals_of_kind",
                        lambda session_id, kind: [])
    assert direction_call.direct("s", play.document, "stall", revision=1)["reason"] == "play moved on"
    assert sent == []  # the job waited in the queue, and the hero has done something since
    play.turn("look")
    for why, reason in (("stall", "stall"), ("the hero arrived somewhere: a scene ended", "scene_ended")):
        assert direction_call.direct("s", play.document, why, revision=1)["reason"] == why
        told = json.loads(sent[-1].split("\nPACING: ", 1)[1].split("\nCONTEXT: ", 1)[0])
        assert told == direction.pacing(play.document, reason)


def test_the_upgrade_starts_at_no_run_and_no_peak() -> None:
    from app.apps.rpg.session.upgrades.pacing import upgrade_pacing

    document = _document()
    held = document["simulation_state"]["direction"]
    assert held["idle_run"] == 0 and "last_peak_turn" not in held
    held["idle_run"] = 4
    assert upgrade_pacing(document)["simulation_state"]["direction"]["idle_run"] == 4  # left alone
    assert upgrade_pacing({"simulation_state": {}}) == {"simulation_state": {"direction": {"idle_run": 0}}}
