"""Another take of a turn's narration (docs/rpg/design/takes-inspector-pacing-settings.md, part 1; PostgreSQL)."""
from __future__ import annotations

import json
import threading
from dataclasses import replace
from typing import Any
from uuid import uuid4

import pytest

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough, new_starter_game
from tests.rpg.playthrough.scripted_model import ScriptedRoleModel, scripted_model_installed

pytestmark = POSTGRES
TALK = "I ask Bran about the village."


class _Storyteller(ScriptedRoleModel):
    """The scripted model, telling the same evidence in other words each time, held or failing on demand."""

    def __init__(self) -> None:
        super().__init__()
        self.tellings = 0
        self.fails: Exception | None = None
        self.say = ""  # words added to the next telling
        self.held = threading.Event()  # set while a telling may go on
        self.held.set()
        self.asked = threading.Event()

    def write_narrative(self, payload):
        self.asked.set()
        assert self.held.wait(30)
        if self.fails is not None:
            raise self.fails
        answer = super().write_narrative(payload)
        self.tellings += 1
        blocks = answer["blocks"]
        blocks[0]["text"] = f"{self.say or f'Moment {self.tellings}.'} {blocks[0]['text']}"
        return answer


@pytest.fixture
def play(monkeypatch):
    from app.apps.rpg.edge.api.feature_routes.rpg_narration_take_routes import register_rpg_narration_take_routes
    from tests.support.routers import include_router_registrar

    with scripted_model_installed(monkeypatch, _Storyteller()) as model:
        campaign = Playthrough(new_starter_game(seed=7))
        campaign.model = model
        include_router_registrar(campaign.client.app, register_rpg_narration_take_routes)
        yield campaign


def _headers(submission_id: str, *, stream: bool = True, style: str = "") -> dict[str, str]:
    return {"x-omnix-rpg-submission-id": submission_id, **({"x-omnix-rpg-turn-stream": "1"} if stream else {}),
            **({"x-omnix-rpg-narration-style": style} if style else {})}


def _events(play: Playthrough, submission_id: str) -> list[tuple[str, dict[str, Any]]]:
    found, name = [], ""
    with play.client.stream("GET", f"/api/rpg/sessions/{play.session_id}/submissions/{submission_id}/stream") as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                found.append((name, json.loads(line[6:])))
    return found


def _submit(play: Playthrough, command: str, submission_id: str, **how: Any) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": command},
                                headers=_headers(submission_id, **how))
    assert response.status_code == 200, response.text[:400]
    return response.json()


def _narrated(play: Playthrough, command: str, submission_id: str, *, style: str = "") -> dict[str, Any]:
    """A turn played on its stream, its narration finished: the last event's words, and the turn's interaction id."""
    _submit(play, command, submission_id, style=style)
    events = _events(play, submission_id)
    assert events[-1][0] == "narration.final", events
    committed = dict(events)["committed"]
    return {"turn_id": committed["interaction_id"], "revision": committed["revision"], **events[-1][1]}


def _takes_path(play: Playthrough, turn_id: str) -> str:
    return f"/api/rpg/sessions/{play.session_id}/turns/{turn_id}/takes"


def _ask(play: Playthrough, turn_id: str, style: str | None = None):
    return play.client.post(_takes_path(play, turn_id), json={"style": style} if style else {})


def _take(play: Playthrough, turn_id: str, style: str | None = None) -> tuple[str, dict[str, Any]]:
    """Ask for a take and follow it to its end: the stream's last event."""
    asked = _ask(play, turn_id, style)
    assert asked.status_code == 200, asked.text
    events = _events(play, asked.json()["submission_id"])
    assert events[0] == ("take.started", {"turn_id": turn_id, "take": asked.json()["take"], "style": style or ""})
    return events[-1]


def _choose(play: Playthrough, turn_id: str, take: int):
    return play.client.put(f"{_takes_path(play, turn_id)}/choice", json={"take": take})


def _rows(sql: str, *params: Any) -> list[tuple[Any, ...]]:
    with unit_of_work() as work:
        rows = work.connection.execute(sql, params).fetchall()
        work.rollback()
    return rows


def _count(table: str, play: Playthrough) -> int:
    return int(_rows(f"SELECT count(*) FROM {table} WHERE campaign_id = %s", play.session_id)[0][0])


def _shown(play: Playthrough, turn_id: str) -> str:
    """The turn's words as the play screen's session route gives them."""
    session = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"]
    row = next(row for row in session["runtime_state"]["recent_interactions"] if row.get("interaction_id") == turn_id)
    return row["visible_response"]["narration"]


def _response_rows(play: Playthrough) -> list[tuple[Any, ...]]:
    """What must not change whatever takes are made: the canonical responses, deliveries and retirement records."""
    told = "SELECT response_id FROM omnix_rpg_narrative_responses WHERE campaign_id = %s"
    return [_rows(f"SELECT to_jsonb(kept)::text FROM {table} AS kept WHERE response_id IN ({told}) ORDER BY 1",
                  play.session_id)
            for table in ("omnix_rpg_narrative_responses", "omnix_rpg_narrative_deliveries",
                          "omnix_rpg_narrative_retirement_records")]


def test_a_turn_narrated_after_its_commit_is_answered_again_with_the_same_words(play) -> None:
    told = _narrated(play, "look around", "first")
    revision = play.revision()
    again = _submit(play, "look around", "first", stream=False)
    assert again["visible_response"]["narration"] == told["visible_response"]["narration"]
    assert play.revision() == revision
    _submit(play, "look around", "first")  # and on the stream, which a resubmission does not reopen
    assert play.revision() == revision


def test_a_take_tells_the_same_turn_in_other_words_and_the_chosen_one_is_the_turns(play) -> None:
    told = _narrated(play, "look around", "look")
    turn_id, first = told["turn_id"], told["visible_response"]["narration"]
    before, document = _response_rows(play), play.stored()
    asked_first = play.model.writer_payloads[-1]

    name, second = _take(play, turn_id)
    assert name == "take.final" and second["take"] == 2
    assert second["visible_response"]["narration"] != first
    assert second["response_id"] == f"take:{play.session_id}:{turn_id}:2"
    asked_again = play.model.writer_payloads[-1]
    evidence = [[record["evidence_id"] for record in beat["approved_evidence"]] for beat in asked_first["beats"]]
    assert [[record["evidence_id"] for record in beat["approved_evidence"]] for beat in asked_again["beats"]] == evidence
    assert asked_again == asked_first  # the same request whole, at the same style

    name, third = _take(play, turn_id, "brief")
    assert name == "take.final" and third["take"] == 3 and third["style"] == "brief"
    assert play.model.writer_payloads[-1] != asked_first
    view = play.client.get(_takes_path(play, turn_id)).json()
    assert (view["chosen"], view["left"], view["can_ask"]) == (1, 2, True)
    assert [row["take"] for row in view["takes"]] == [1, 2, 3]
    assert view["takes"][0]["visible_response"]["narration"] == first
    assert view["takes"][1]["visible_response"] == second["visible_response"]

    assert _shown(play, turn_id) == first  # a take changes nothing by being written
    assert _choose(play, turn_id, 2).json()["chosen"] == 2
    assert _shown(play, turn_id) == second["visible_response"]["narration"]
    assert _response_rows(play) == before and play.stored() == document  # neither the canon nor the campaign moved

    _narrated(play, "look at Mira", "next")
    told_so_far = json.dumps(play.model.writer_payloads[-1]["scene_so_far"])
    assert "Moment 2." in told_so_far and "Moment 1." not in told_so_far  # the narrator remembers the words shown
    assert _shown(play, turn_id) == second["visible_response"]["narration"]
    assert _rows("SELECT take FROM omnix_rpg_narration_takes WHERE campaign_id = %s", play.session_id) == [(2,)]


def test_the_scenes_turns_are_read_at_once_each_as_it_is_shown(play, monkeypatch) -> None:
    """A turn reads the turns before it on its own path: one read for the takes and the first tellings."""
    from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import PostgresRpgNarrationTakeRepository
    from app.apps.rpg.narration.chosen_response import chosen_responses
    from app.apps.rpg.narration.persistence.rpg_narrative_response_repository import PostgresRpgNarrativeResponseRepository
    from app.apps.rpg.session.scene_telling import scene_so_far

    look = _narrated(play, "look around", "look")["turn_id"]
    _take(play, look)
    assert _choose(play, look, 2).status_code == 200
    hearth = _narrated(play, "look at Mira", "hearth")["turn_id"]

    reads: list[list[str]] = []
    kept = PostgresRpgNarrationTakeRepository.shown

    def counted(self, context, campaign_id, turn_ids):
        reads.append(list(turn_ids))
        return kept(self, context, campaign_id, turn_ids)

    monkeypatch.setattr(PostgresRpgNarrationTakeRepository, "shown", counted)
    monkeypatch.setattr(PostgresRpgNarrativeResponseRepository, "get_for_turn", None)  # never one at a time
    shown = chosen_responses(play.session_id, [look, hearth, "turn:never_told"])
    assert set(shown) == {look, hearth}
    assert reads == [[look, hearth, "turn:never_told"]]  # the take chosen and the first telling, in one read

    told = scene_so_far(play.stored())
    assert len(reads) == 2
    assert "Moment 2." in told[-2] and "Moment 3." in told[-1] and "Moment 1." not in str(told)


def test_a_resubmitted_turn_shows_the_take_chosen_and_proposes_what_its_first_telling_linked(play) -> None:
    told = _narrated(play, "look around", "look")
    turn_id = told["turn_id"]
    _, second = _take(play, turn_id)
    assert _choose(play, turn_id, 2).status_code == 200
    kept = _rows("SELECT linked_entry_ids FROM omnix_rpg_narration_take_requests WHERE campaign_id = %s",
                 play.session_id)[0][0]
    proposed = _rows("SELECT proposal_id FROM omnix_rpg_proposals WHERE campaign_id = %s ORDER BY 1", play.session_id)
    again = _submit(play, "look around", "look", stream=False)
    assert again["visible_response"]["narration"] == second["visible_response"]["narration"]
    linked = {span["entry_id"] for span in again["visible_response"]["links"]["narration"]}
    assert linked <= set(kept)
    assert _rows("SELECT proposal_id FROM omnix_rpg_proposals WHERE campaign_id = %s ORDER BY 1",
                 play.session_id) == proposed
    _narrated(play, "wait here and look", "next")  # fixed, the request gone: the choice's row keeps the set
    again = _submit(play, "look around", "look", stream=False)
    assert again["visible_response"]["narration"] == second["visible_response"]["narration"]
    assert _rows("SELECT linked_entry_ids FROM omnix_rpg_narration_choice WHERE campaign_id = %s AND turn_id = %s",
                 play.session_id, turn_id)[0][0] == kept


def test_a_take_links_only_what_the_first_telling_linked_and_proposes_nothing(play) -> None:
    told = _narrated(play, "look around", "look")
    turn_id = told["turn_id"]
    proposed = _rows("SELECT proposal_id FROM omnix_rpg_proposals WHERE campaign_id = %s ORDER BY 1", play.session_id)
    from app.apps.rpg.narration.lore_links import linkable

    entries = linkable(play.stored()["simulation_state"])
    kept = {span["entry_id"] for span in told["visible_response"]["links"]["narration"]}
    entry_id, row = next((key, row) for key, row in sorted(entries.items())
                         if key not in kept and row["names"][0][:1].isupper() and row["family"] == "place")
    play.model.say = f"Somewhere lies {row['names'][0]}."
    name, take = _take(play, turn_id)
    if name == "take.final":  # the claim check may refuse the name; what it lets through is plain text
        words = take["visible_response"]
        assert row["names"][0] in words["narration"]
        assert entry_id not in {span["entry_id"] for span in words["links"]["narration"]}
    assert _rows("SELECT proposal_id FROM omnix_rpg_proposals WHERE campaign_id = %s ORDER BY 1",
                 play.session_id) == proposed


@pytest.mark.parametrize("style", ["brief", "immersive"])
def test_a_turn_told_in_a_style_is_told_again_vivid_from_the_modes_own_profile(play, style) -> None:
    told = _narrated(play, "look around", "look", style=style)
    sent, default = _rows("""SELECT request_jsonb->>'presentation_profile', default_profile_jsonb
                               FROM omnix_rpg_narration_take_requests WHERE campaign_id = %s""", play.session_id)[0]
    assert (sent, default) == ({"brief": "fast", "immersive": "cinematic"}[style], "immersive")
    name, _ = _take(play, told["turn_id"], "vivid")
    assert name == "take.final"
    profile = _rows("""SELECT response_jsonb->'metadata'->>'profile' FROM omnix_rpg_narration_takes
                        WHERE campaign_id = %s""", play.session_id)[0][0]
    assert profile == "immersive"


def test_a_turn_whose_words_were_committed_and_an_older_turn_are_refused(play) -> None:
    told = _narrated(play, "look around", "look")
    waited = _submit(play, "wait", "wait")
    turn_id = waited["outcome"]["interaction_id"] if "interaction_id" in waited["outcome"] else \
        dict(_events(play, "wait"))["committed"]["interaction_id"]
    refused = _ask(play, turn_id)
    assert refused.status_code == 409 and refused.json()["detail"]["error"] == "rpg_take_words_of_record"
    assert play.client.get(_takes_path(play, turn_id)).json()["can_ask"] is False
    old = _ask(play, told["turn_id"])
    assert old.status_code == 409 and old.json()["detail"]["error"] == "rpg_take_story_moved_on"
    late = _choose(play, told["turn_id"], 1)
    assert late.status_code == 409 and late.json()["detail"]["error"] == "rpg_take_story_moved_on"
    assert _rows("SELECT take, fixed_at IS NOT NULL FROM omnix_rpg_narration_choice WHERE campaign_id = %s",
                 play.session_id) == [(1, True)]


def test_a_turn_can_be_told_five_times_and_a_failed_take_changes_nothing(play) -> None:
    turn_id = _narrated(play, "look around", "look")["turn_id"]
    assert _take(play, turn_id)[0] == "take.final"
    assert _choose(play, turn_id, 2).status_code == 200
    play.model.fails = RuntimeError("the storyteller is down")
    name, refused = _take(play, turn_id)
    assert name == "take.refused" and refused["reason"] == "storyteller_failed" and refused["message"]
    play.model.fails = None
    assert _choose(play, turn_id, 3).json()["detail"]["error"] == "rpg_take_take_not_ready"
    assert _take(play, turn_id)[0] == "take.final"
    assert _take(play, turn_id)[0] == "take.final"
    sixth = _ask(play, turn_id)
    assert sixth.status_code == 409 and sixth.json()["detail"]["error"] == "rpg_take_no_takes_left"
    view = play.client.get(_takes_path(play, turn_id)).json()
    assert view["chosen"] == 2 and [row["status"] for row in view["takes"]] == ["ready", "ready", "failed", "ready", "ready"]


def test_a_take_is_refused_while_the_first_telling_or_another_take_is_being_written(play) -> None:
    play.model.held.clear()
    play.model.asked.clear()
    _submit(play, "look around", "look")
    assert play.model.asked.wait(30)
    turn_id = str(_rows("""SELECT event_jsonb->>'interaction_id' FROM omnix_rpg_interactions WHERE campaign_id = %s
                           ORDER BY state_revision DESC LIMIT 1""", play.session_id)[0][0])
    assert _ask(play, turn_id).json()["detail"]["error"] == "rpg_take_narration_not_finished"
    play.model.held.set()
    _events(play, "look")
    play.model.held.clear()
    asked = _ask(play, turn_id)
    assert asked.status_code == 200
    assert _ask(play, turn_id).json()["detail"]["error"] == "rpg_take_take_being_written"
    play.model.held.set()
    assert _events(play, asked.json()["submission_id"])[-1][0] == "take.final"


def test_a_take_the_next_turn_overtakes_stores_nothing_and_says_so(play) -> None:
    turn_id = _narrated(play, "look around", "look")["turn_id"]
    play.model.held.clear()
    asked = _ask(play, turn_id).json()
    _submit(play, "wait", "wait")  # commits with its own words, and the take's row goes with the commit
    play.model.held.set()
    name, refused = _events(play, asked["submission_id"])[-1]
    assert name == "take.refused" and refused["reason"] == "take_came_late"
    assert _count("omnix_rpg_narration_takes", play) == 0
    assert _count("omnix_rpg_narration_take_usage", play) == 1  # the call was made, and counts


def test_a_take_finishing_while_a_turn_runs_is_late_and_no_choice_is_made_then(play) -> None:
    from app.apps.rpg.session.persistence.turn_order import campaign_turn

    turn_id = _narrated(play, "look around", "look")["turn_id"]
    assert _take(play, turn_id)[0] == "take.final"
    play.model.held.clear()
    asked = _ask(play, turn_id).json()
    with campaign_turn(play.session_id):  # a turn holds the campaign, as one running or waiting does
        play.model.held.set()
        name, refused = _events(play, asked["submission_id"])[-1]
        assert name == "take.refused" and refused["reason"] == "take_came_late"
        assert _ask(play, turn_id).json()["detail"]["error"] == "rpg_take_turn_in_progress"
        assert _choose(play, turn_id, 2).json()["detail"]["error"] == "rpg_take_turn_in_progress"
    assert _choose(play, turn_id, 3).json()["detail"]["error"] == "rpg_take_take_not_ready"  # late: never shown
    assert _choose(play, turn_id, 2).status_code == 200


def test_a_crashed_take_gives_way_once_its_lease_runs_out(play) -> None:
    turn_id = _narrated(play, "look around", "look")["turn_id"]
    with unit_of_work() as work:
        context = current_tenant()
        taken = work.rpg_narration_takes.reserve(context, campaign_id=play.session_id, turn_id=turn_id, style="")
        assert taken["take"] == 2
        work.commit()
    assert _ask(play, turn_id).json()["detail"]["error"] == "rpg_take_take_being_written"
    with unit_of_work() as work:
        work.connection.execute("""UPDATE omnix_rpg_narration_takes SET lease_until = CURRENT_TIMESTAMP - interval '1 s'
                                    WHERE campaign_id = %s""", (play.session_id,))
        work.commit()
    assert play.client.get(_takes_path(play, turn_id)).json()["takes"][1]["status"] == "failed"
    name, take = _take(play, turn_id)
    assert name == "take.final" and take["take"] == 3


def test_two_requests_for_the_last_number_leave_one_writing(play) -> None:
    turn_id = _narrated(play, "look around", "look")["turn_id"]
    for _ in range(3):
        assert _take(play, turn_id)[0] == "take.final"
    play.model.held.clear()
    answers: list[Any] = []
    askers = [threading.Thread(target=lambda: answers.append(_ask(play, turn_id))) for _ in range(2)]
    for asker in askers:
        asker.start()
    for asker in askers:
        asker.join(30)
    play.model.held.set()
    assert sorted(answer.status_code for answer in answers) == [200, 409]
    asked = next(answer.json() for answer in answers if answer.status_code == 200)
    assert asked["take"] == 5 and _events(play, asked["submission_id"])[-1][0] == "take.final"


def test_a_telling_finished_after_the_next_commit_is_not_kept(play) -> None:
    from app.apps.rpg.session.first_telling import FirstTelling
    from app.apps.rpg.session.narration_takes import keep_first_telling
    from app.apps.rpg.narration.narrative_engine import PresentationProfile, TurnPresentationRequest

    told = _narrated(play, "look around", "look")
    _submit(play, "wait", "wait")
    request = TurnPresentationRequest(request_id="r", turn_id=told["turn_id"], campaign_id=play.session_id,
                                      player_input="look")
    assert keep_first_telling(FirstTelling(request, PresentationProfile.IMMERSIVE, ()), {"metadata": {}},
                              session_id=play.session_id, turn_id=told["turn_id"], revision=told["revision"],
                              linked_entry_ids=()) is False
    assert _count("omnix_rpg_narration_take_requests", play) == 0


def test_a_choice_racing_the_next_turn_is_made_before_it_or_refused(play) -> None:
    turn_id = _narrated(play, "look around", "look")["turn_id"]
    assert _take(play, turn_id)[0] == "take.final"
    answers: list[Any] = []
    chooser = threading.Thread(target=lambda: answers.append(_choose(play, turn_id, 2)))
    player = threading.Thread(target=lambda: _submit(play, "wait", "wait"))
    player.start()
    chooser.start()
    player.join(60)
    chooser.join(60)
    fixed = _rows("SELECT take, fixed_at IS NOT NULL FROM omnix_rpg_narration_choice WHERE campaign_id = %s",
                  play.session_id)
    assert fixed == [(2 if answers[0].status_code == 200 else 1, True)]


def test_takes_count_toward_the_hours_budget_after_their_rows_are_gone(play, monkeypatch) -> None:
    from app.apps.rpg.session import turn_budget

    turn_id = _narrated(play, "look around", "look")["turn_id"]
    assert _take(play, turn_id)[0] == "take.final"
    _submit(play, "wait", "wait")
    owner = _rows("SELECT owner_user_id FROM omnix_rpg_campaigns WHERE id = %s", play.session_id)[0][0]
    assert _rows("SELECT owner_id FROM omnix_rpg_narration_take_usage WHERE campaign_id = %s",
                 play.session_id) == [(owner,)]
    someone = replace(current_tenant(), user_id=f"user:takes-{uuid4().hex}")  # whose count nothing else moves
    with unit_of_work() as work:
        work.connection.execute("UPDATE omnix_rpg_narration_take_usage SET owner_id = %s WHERE campaign_id = %s",
                                (someone.user_id, play.session_id))
        used, oldest = work.rpg.recent_turns_by_owner(someone, window_seconds=3600)
        work.rollback()
    assert used == 1 and oldest is not None
    monkeypatch.setenv(turn_budget.TURNS_PER_HOUR_ENV, "1")
    monkeypatch.setattr(turn_budget, "is_install_owner", lambda context: False)
    latest = _rows("""SELECT event_jsonb->>'interaction_id' FROM omnix_rpg_interactions WHERE campaign_id = %s
                      ORDER BY state_revision DESC LIMIT 1""", play.session_id)[0][0]
    over = _ask(play, latest)
    assert over.status_code == 429 and over.json()["detail"]["error"] == "rpg_turn_budget_exceeded"


def test_a_moved_campaign_keeps_the_take_it_shows(play) -> None:
    from app.apps.rpg.session.persistence.campaign_transfer import export_campaign, import_campaign

    turn_id = _narrated(play, "look around", "look")["turn_id"]
    _, second = _take(play, turn_id)
    assert _choose(play, turn_id, 2).status_code == 200
    package = json.loads(json.dumps(export_campaign(play.session_id)))
    assert [(row["turn_id"], row["take"]) for row in package["transfer"]["narration_takes"]] == [(turn_id, 2)]
    with unit_of_work() as work:
        work.connection.execute("DELETE FROM omnix_rpg_campaigns WHERE id = %s", (play.session_id,))
        work.commit()
    import_campaign(package)
    assert _shown(play, turn_id) == second["visible_response"]["narration"]
    refused = _ask(play, turn_id)
    assert refused.status_code == 409


def _undo(play: Playthrough) -> None:
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200, undone.text[:300]


def test_undo_after_a_take_goes_back_a_turn_and_every_turn_keeps_the_take_it_shows(play) -> None:
    first = _narrated(play, "look around", "look")["turn_id"]
    _, chosen = _take(play, first)
    assert _choose(play, first, 2).status_code == 200
    before = play.turn_count()
    second = _narrated(play, "look at Mira", "next")["turn_id"]
    _, again = _take(play, second)
    assert _choose(play, second, 2).status_code == 200
    _undo(play)
    assert play.turn_count() == before  # the turn before the one told again, as any undo
    assert _shown(play, first) == chosen["visible_response"]["narration"]
    assert _shown(play, second) == again["visible_response"]["narration"]  # the turn undone stays in the history
    assert _choose(play, second, 1).json()["detail"]["error"] == "rpg_take_story_moved_on"
    assert _rows("SELECT turn_id, take, fixed_at IS NOT NULL FROM omnix_rpg_narration_choice WHERE campaign_id = %s"
                 " ORDER BY revision", play.session_id) == [(first, 2, True), (second, 2, True)]


def test_a_turn_a_person_answered_cannot_be_told_again(play) -> None:
    _submit(play, TALK, "talk")
    committed = dict(_events(play, "talk"))["committed"]
    assert play.model.tellings == 0
    refused = _ask(play, committed["interaction_id"])
    assert refused.status_code == 409 and refused.json()["detail"]["error"] == "rpg_take_words_of_record"


def test_compaction_takes_the_words_of_the_turns_it_folds_and_no_others(play, monkeypatch) -> None:
    from app.apps.rpg import declarations
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    tellings = []
    for at, command in enumerate(("look around", "look at Mira", "look at Bran", "look outside"), start=1):
        told = _narrated(play, command, f"look-{at}")
        assert _take(play, told["turn_id"])[0] == "take.final"
        assert _choose(play, told["turn_id"], 2).status_code == 200
        tellings.append(told)
    head, base = play.revision(), tellings[1]["revision"]
    monkeypatch.setattr(declarations, "COMPACTION_KEEPS_REVISIONS", head - base)
    monkeypatch.setattr(declarations, "COMPACT_CAMPAIGNS_ABOVE_REVISIONS", head - 1)
    stored = play.stored()
    with unit_of_work() as work:
        work.rpg.keep_snapshot(current_tenant(), campaign_id=play.session_id, revision=base, state=stored,
                               engine_version="test", schema_version="test")
        work.commit()
    with system_scope("retention"), default_database().transaction() as connection:
        declarations._compact_long_campaigns(connection, 0, 1000)
    kept = [told["turn_id"] for told in tellings if told["revision"] > base]
    assert len(kept) == 2
    for table in ("omnix_rpg_narrative_responses", "omnix_rpg_narration_takes", "omnix_rpg_narration_choice"):
        found = {row[0] for row in _rows(f"SELECT turn_id FROM {table} WHERE campaign_id = %s", play.session_id)}
        assert found == set(kept), table
    assert _count("omnix_rpg_narration_take_requests", play) == 1
