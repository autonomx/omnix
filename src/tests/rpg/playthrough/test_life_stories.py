"""Playthrough: a life story through the pipeline (docs/rpg/design/life-stories.md, section 4). The player follows
somebody by a button, the committed turn asks for the first chapter, the job stores what the model tells as a proposal,
and the next turn folds it in and says that it can be read. Following nobody is a button too."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.session.jobs import game_master_job as job
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough
from tests.rpg.playthrough.scripted_model import Role
from tests.unit.rpg.story_arc_campaign import _apply

pytestmark = POSTGRES
BRAN = "npc:bran"
SHORT = "trouble:0:npc:bran:road"
TOLD: dict[str, Any] = {
    "title": "Coin Short at the Flagon", "text": "Bran is short of coin. It is still open, and you know of it.",
    "concern": "getting by while he is short of coin", "goal": "", "turns_on": "O1"}
FINE: dict[str, Any] = {"problems": []}


@pytest.fixture
def play(launch) -> Playthrough:
    """The Market Road, where the road has left Bran short of coin and he has told the hero so."""
    from app.apps.rpg.session.service import load_session, save_session

    play = launch("starter")
    play.turn("look around")
    document = _apply(load_session(play.session_id), [
        c.QuestStatusChanged(quest_id="quest:market-road:cellar-rats", status="completed"),
        c.TroubleBegan(trouble={"id": SHORT, "who": BRAN, "kind": "short", "about": "", "sum": 100, "since": 0,
                                "cause": {"from": "ordinary"}}),
        c.PrivateHeard(npc_id="hero", day=0, heard={
            "id": f"private:{SHORT}", "about": SHORT, "what": "short", "subject": BRAN, "from": BRAN, "first": BRAN,
            "sure": "told", "day": 0, "knows": ["name"]})])
    save_session(document, compact=False)
    return play


def choose(play: Playthrough, move: str) -> Any:
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": "Their story.", "life_story": {"move": move, "npc_id": BRAN}})


def asked(play: Playthrough, monkeypatch) -> list[str]:
    """What the committed campaign asks to be written, by the queue the turn itself uses."""
    whys: list[str] = []
    monkeypatch.setattr(job, "enqueue_game_master", lambda _session, _revision, why, **_: whys.append(why))
    job.queue_life_stories(play.session_id, play.stored(), play.revision())
    return whys


def run(play: Playthrough, why: str) -> dict[str, Any]:
    from types import SimpleNamespace

    given = job.RpgGameMasterJobInput(session_id=play.session_id, revision=play.revision(), why=why)
    return job.run_game_master_job(SimpleNamespace(input=given, attempt=1)).output_refs[0]


def card(play: Playthrough) -> dict[str, Any]:
    """The first story's card, as the play screen is sent it."""
    sent = play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"]
    return sent["life_stories"]["stories"][0]


def test_a_story_is_followed_told_and_read(play, monkeypatch) -> None:
    followed = choose(play, "follow")
    assert followed.status_code == 200 and "You follow the story of" in followed.text, followed.text[:600]
    [why] = asked(play, monkeypatch)
    assert why.startswith("life:1:")
    assert card(play)["state"] == "open" and card(play)["chapters"][0]["writing"], card(play)
    play.model.queue(Role.GAME_MASTER, TOLD, FINE)
    done = run(play, why)
    assert done["proposed"] == 1, done
    assert not run(play, why)["proposed"], "an answer that waits for its turn isn't asked for again"

    turn = play.turn("wait for an hour")
    assert "The first chapter of the story of" in str(turn)
    told = card(play)["chapters"][0]
    assert (told["title"], told["text"]) == (TOLD["title"], TOLD["text"]) and "writing" not in told
    assert not asked(play, monkeypatch)

    left = choose(play, "stop")
    assert left.status_code == 200 and "You stop following" in left.text
    assert card(play)["state"] == "aside" and card(play)["chapters"][0]["text"] == TOLD["text"]


def test_a_chapter_the_model_cant_tell_is_asked_for_again(play, monkeypatch) -> None:
    assert choose(play, "follow").status_code == 200
    [why] = asked(play, monkeypatch)
    play.model.queue(Role.GAME_MASTER, *({**TOLD, "text": "Bran is short. You must pay."},) * 3)
    assert len(run(play, why)["dropped"]) == 3
    turn = play.turn("wait for an hour")
    assert "first chapter" not in str(turn) and "You must pay" not in str(play.stored())
    assert card(play)["chapters"][0]["writing"] and asked(play, monkeypatch) == [why]
