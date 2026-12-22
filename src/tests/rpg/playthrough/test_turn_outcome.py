"""The turn route returns the turn's TurnOutcome: what it changed, its narration, its timings and model calls (RQ-1.3)."""
from __future__ import annotations

import pytest

from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION
from app.apps.rpg.session.turn.world_tick import clock_minute
from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def _facts(document: dict) -> dict:
    from app.apps.rpg.foundation.state import CampaignStateView

    view = CampaignStateView(document)
    return {
        "purse": view.inventory.purse.total_copper if view.inventory.purse else None,
        "pack": sorted((item.item_id or item.name, item.quantity) for item in view.inventory.items),
        "ground": {place: sorted((item.item_id or item.name, item.quantity) for item in stacks)
                   for place, stacks in view.inventory.ground.items() if stacks},
        "hp": view.player.hp,
        "location": view.location.location_id,
        "present": view.npcs.present_npc_ids,
        "party": [companion.npc_id for companion in view.party.companions],
        "quests": {quest.quest_id: (quest.status, sorted(quest.visited_locations)) for quest in view.quests.quests},
        "needs": (view.survival.hunger, view.survival.thirst, view.survival.fatigue),
        "turns": view.time.turn_count,
    }


def test_each_turn_reports_its_outcome_and_the_changes_replay_its_facts(launch) -> None:
    from app.apps.rpg.foundation.state import parse_changes, reduce
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome
    from app.apps.rpg.narration.presentation.turn_response import RpgTurnResponse

    play = launch("aurelia")
    expected = {
        "look around": {"turn_counted"},
        "I ask Liora Fen to join my party as a companion.": {"companion_joined", "turn_counted"},
        "go to Starfall Village": {"location_changed", "presence_changed", "quest_step_completed"},  # its first step
        "I buy a Healing Potion from Brindle Gearwing.": {"purse_changed", "item_added"},
        "I drop one Lantern Bread on the ground.": {"item_dropped"},
        "I pick up the Lantern Bread.": {"item_picked_up"},
        "I ask Orik Stonewake what he thinks of the newcomers.": {"turn_counted"},
        "go to Skybridge Pass": {"location_changed", "local_map_entered"},  # where the wolves are met
        "I attack the Echo Wolf.": {"combat_advanced", "turn_counted"},  # the fight's section, as the turn leaves it
        "I end my turn.": {"combat_advanced", "turn_counted"},  # breaking away takes a whole turn (action-points.md)
        "I flee from the Echo Wolf.": {"combat_advanced", "turn_counted"},
    }
    for command, kinds in expected.items():
        before = play.stored()
        calls = len(play.model.calls)
        body = play.turn(command)
        RpgTurnResponse.model_validate(body)
        outcome = TurnOutcome.model_validate(body["outcome"])
        types = {change.type for change in outcome.applied_changes}
        assert kinds <= types, (command, types)
        assert outcome.kind == "player_text" and outcome.document_version == CURRENT_SCHEMA_VERSION
        assert outcome.revision == play.revision()
        # Every model call the turn made is counted, by kind; the total is those whose output it used (a reply
        # written beside the intent call and discarded is counted apart, EV-9).
        assert sum(outcome.model_calls.by_kind.values()) == len(play.model.calls) - calls, (command, outcome.model_calls)
        assert outcome.model_calls.total == len(play.model.calls) - calls - outcome.model_calls.by_kind.get(
            "parallel_reply", 0)
        assert "pipeline_before_encode_ms" in outcome.timings
        assert set(outcome.presentation.changed_sections) <= set(body["state"]["changed_domains"])
        assert body["state"]["changed"] is True  # every turn counts, so every turn changes the campaign
        # Reducing the reported changes onto the document before gives the facts the turn committed.
        replayed, _ = reduce(before, parse_changes([change.model_dump() for change in outcome.applied_changes]))
        assert _facts(replayed) == _facts(play.stored()), command

    play.clear_the_road()
    play.turn("go to Starfall Village")
    dialogue = play.turn("I ask Orik Stonewake what he thinks of the newcomers.")
    outcome = TurnOutcome.model_validate(dialogue["outcome"])
    assert outcome.model_calls.by_kind == {"provider": 2}  # the intent call reads it (EV-9), one short call answers
    assert "npc:orik-stonewake" in outcome.narration.speaker_ids
    look = TurnOutcome.model_validate(play.turn("look around")["outcome"])
    # The line read (EV-9) and the narrator's; a reply written beside the intent call in the conversation under way
    # with Orik is discarded, and counted apart.
    assert look.model_calls.total == 2 and look.model_calls.by_kind.get("parallel_reply", 0) <= 1
    assert look.narration.response_id


@pytest.mark.parametrize("world", ["starter", "vesper"])
def test_the_outcome_is_reported_in_every_world(launch, world) -> None:
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome

    from tests.rpg.playthrough.campaigns import blade_skill

    play = launch(world)
    skill_id, skill_name = blade_skill(world)
    outcome = TurnOutcome.model_validate(play.turn(f"Practice {skill_name.lower()} with a careful training drill.")["outcome"])
    progressed = [change for change in outcome.applied_changes if change.type == "skill_progressed"]
    assert [(change.skill_id, change.xp) for change in progressed] == [(skill_id, 5)]


@pytest.mark.parametrize("world", ["aurelia", "starter", "vesper"])
def test_look_and_wait_run_on_the_turn_pipeline(launch, world, monkeypatch) -> None:
    """RQ-1.4: look and wait are planned, resolved to changes, reduced and ticked on the pipeline; the changes the
    turn reports are all it changed in the campaign's facts, and the world's causal clock ticks with the hours they
    cross (time.md)."""
    from app.apps.rpg.foundation.state import parse_changes, reduce
    from app.apps.rpg.foundation.state.witnesses import shown_journal
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome

    play = launch(world)
    for command in ("look around", "wait", "where am I?"):
        before = play.stored()
        outcome = TurnOutcome.model_validate(play.turn(command)["outcome"])
        types = [change.type for change in outcome.applied_changes]
        assert outcome.planned_action == ("wait" if command == "wait" else "look"), (command, outcome)
        # The starter town places the hero first; what the last response named folds in at the load (EV-12).
        placed = [kind for kind in types if kind not in {"location_changed", "entry_met"}]
        assert placed[:2] == ["turn_counted", "time_advanced"] and types[-1] == "journal_written", types
        assert "world_ticked" in types, types  # the clock moves with the turn's minutes
        replayed, _ = reduce(before, parse_changes([change.model_dump() for change in outcome.applied_changes]))
        after = play.stored()
        assert _facts(replayed) == _facts(after), command
        [ticked] = [change for change in outcome.applied_changes if change.type == "world_ticked"]
        assert not ticked.simulation  # the outcome names what the tick replaced; the turn's patch carries it
        assert "environment" in ticked.summary["sections"]
        hours = [clock_minute(row) // 60 for row in (before, after)]
        crossed = hours[0] != hours[1]
        assert ("causal_world_runtime" in ticked.summary["sections"]) == (crossed and world in {"aurelia", "starter"})
        # Who was there and who noticed what is not for the player: the outcome leaves it out, the turn's patch has it.
        journal = after["runtime_state"]["player_journal"]
        assert replayed["runtime_state"]["player_journal"] == shown_journal(journal), command



def test_the_campaign_reaches_the_browser_without_the_worlds_secrets(launch) -> None:
    """A person's secrets, the campaign bible and the world model stay on the server (RQ-2.2, RQ-8)."""
    play = launch("aurelia")
    play.turn("look around")
    stored = play.stored()
    liora = stored["simulation_state"]["world_model"]["npcs"]["npc:liora-fen"]
    assert liora["secrets"] and liora["speech_style"]  # dialogue has them
    shown = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"]
    text = str(shown)
    assert all(secret not in text for secret in liora["secrets"])
    assert "world_model" not in shown["simulation_state"] and "campaign_bible" not in shown["state"]
    assert "setup_payload" not in shown and shown["simulation_state"]["player_state"]


def test_each_turn_offers_what_to_do_next_and_a_question_its_answers(launch) -> None:
    """RQ-7.3: the outcome carries suggestions from the scene, and when the game asks, the choices that answer."""
    play = launch("starter", opening="tavern_rumor")  # Bran and Mira in the Rusty Flagon; the rumour leads (Q-118)
    looked = play.turn("look around")["outcome"]["presentation"]
    labels = [row["label"] for row in looked["suggestions"]]
    # The story's menu first (what the quests ask, at most eight), then the scene's (at most six), every road out and
    # the cards always on offer (EV-9, Q-128): each a card with its reading. The quest's step asks the hero to talk to
    # them, so each is asked about it (the people here are no cards of their own since 2026-12-06).
    assert labels[:2] == ["Ask Bran about Rumor at the Rusty Flagon", "Ask Mira about Rumor at the Rusty Flagon"]
    assert [row["action"]["slots"]["step"] for row in looked["suggestions"][:2]] == [
        "quest:market-road:tavern-rumor|ask|0", "quest:market-road:tavern-rumor|ask|1"]
    groups = [row.get("group") for row in looked["suggestions"]]
    assert groups.count("story") <= 8 and "Go to Market Square" in labels
    assert labels[-3:] == ["Rest", "Wait", "Status"]
    assert len([label for label, group in zip(labels[:-3], groups[:-3]) if group == "more"]) <= 6
    assert all(row["action"]["family"] for row in looked["suggestions"])
    assert looked["choices"] == []
    asked = play.turn("I attack")["outcome"]["presentation"]  # "Who or what do you want to attack?"
    assert [(row["label"], row["command"]) for row in asked["choices"]] == [
        ("Bran", "I attack Bran."), ("Mira", "I attack Mira.")], asked
    assert [row["action"]["target_id"] for row in asked["choices"]] == ["npc:bran", "npc:mira"]  # cards


def test_a_line_goes_to_the_person_the_player_picked(launch) -> None:
    """2026-12-06: the play screen names the people here instead of offering "Talk to" cards; a typed line goes to
    the one picked (``addressee``), unless it names someone else."""
    from tests.rpg.playthrough.scripted_model import Role

    play = launch("starter")  # Bran and Mira in the Rusty Flagon
    here = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"]["here"]
    assert [{"id": row["id"], "name": row["name"]} for row in here["talk_to"]] == [{"id": "npc:bran", "name": "Bran"},
                                                                                {"id": "npc:mira", "name": "Mira"}]
    assert all(row["look"]["outfit"] for row in here["talk_to"])  # each drawn as they look (looks.md)
    remark = {"readings": [{"family": "talk", "confidence": 0.9}]}  # talk, to no one the line names
    play.model.answer(Role.INTENT, remark)
    play.model.answer(Role.DIALOGUE, ("Mira", "Quiet night, for once."))
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                                json={"command": "Quiet tonight, isn't it?", "addressee": "npc:mira"})
    assert response.status_code == 200, response.text[:500]
    assert play.stored()["runtime_state"]["dialogue_focus"]["target_id"] == "npc:mira"
    gone = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",  # no one here by that id: as if unpicked
                            json={"command": "Quiet tonight, isn't it?", "addressee": "npc:nobody"})
    assert gone.status_code == 200, gone.text[:500]


# F3 over the latency harness's turn mix (RQ-6.1), as EV-9 restated it: a typed turn makes one intent call; the turns
# the game decides make no other; no turn uses more than two, besides narration's one revision. (The "four in five
# make at most one" share is dropped: every typed turn reads its line.)
F3_MIX = (("look around", None), ("Liora, where am I?", None), ("check my inventory", 1), ("wait", 1),
          ("Check my quests", 1), ("go to Starfall Village", None), ("buy a healing potion", None),
          ("go to Skybridge Pass", None), ("attack the echo wolf", None), ("I end my turn.", None),
          ("I flee from the Echo Wolf.", None))


def test_the_turn_mix_keeps_its_model_call_budget(launch) -> None:
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome

    play = launch("aurelia")
    totals: dict[str, int] = {}
    for command, budget in F3_MIX:
        outcome = TurnOutcome.model_validate(play.turn(command)["outcome"])
        totals[command] = outcome.model_calls.total
        if budget is not None:
            assert outcome.model_calls.total <= budget, (command, outcome.model_calls)
    assert max(totals.values()) <= 2, totals


def test_a_campaign_opened_again_offers_what_its_last_turn_did(launch) -> None:
    """The turn's offers live in the open page only: the session read carries the same, so a reload keeps the menus,
    and its cards are played, not refused as an older turn's."""
    play = launch("vesper")

    def read() -> list[dict]:
        return play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["suggestions"]

    assert {row["group"] for row in read()} >= {"go", "more"}  # before any turn
    offered = play.turn("look around")["outcome"]["presentation"]["suggestions"]
    assert read() == offered
    wait = next(row for row in read() if row["action"].get("family") == "wait")
    played = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn",
                              json={"command": wait["command"], "card": wait["action"]})
    assert played.status_code == 200, played.text[:300]
