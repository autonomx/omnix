"""Playthrough: a quest that is a question with layers under it (docs/rpg/design/deep-quests.md), Juno Rask's at Tidebreak
Docks, from its first answer to its last, through the production routes."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from app.apps.rpg.narration.narrative_engine import service as narrative_service
from app.apps.rpg.narration.narrative_engine.writer import StructuredNarrativeWriter
from app.apps.rpg.rules import checks
from tests.rehearsal.rpg.recording import recorded_writer
from tests.rpg.playthrough.campaigns import POSTGRES, Playthrough
from tests.rpg.playthrough.scripted_model import Role

pytestmark = POSTGRES
QUEST = "ent:quests:a-shift-nobody-worked"
JUNO, LOMAX, TARROW, SEFA, IMRE = (f"ent:actors:{name}" for name in
                                   ("juno-rask", "dell-lomax", "wil-tarrow", "sefa-hask", "imre"))


def asked(play: Playthrough) -> str:
    """The quest a playthrough is about: Juno's, unless it says another."""
    return getattr(play, "deep_quest", QUEST)


def card(play: Playthrough, line: str, family: str, target: str = "", **more: Any) -> dict[str, Any]:
    response = play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={
        "command": line, "card": {"family": family, "target_id": target, **more}})
    assert response.status_code == 200, response.text[:600]
    return response.json()


def matter(play: Playthrough, move: str, layer: str, ending: str = "") -> Any:
    """A button of the log's, pressed."""
    named = "|".join(part for part in (move, asked(play), layer, ending) if part)
    return play.client.post(f"/api/rpg/sessions/{play.session_id}/turn", json={"command": "Settle it.", "matter": {"matter_id": named}})


def quest(play: Playthrough) -> dict[str, Any]:
    return next(row for row in play.simulation()["quest_state"]["quests"] if row["quest_id"] == asked(play))


def layer(play: Playthrough, at: int) -> dict[str, Any]:
    return quest(play)["layers"][at]


def found(play: Playthrough, at: int) -> set[str]:
    return {clue["id"] for clue in layer(play, at)["clues"] if "found" in clue}


def ask(play: Playthrough, npc: str, at: str, kind: str = "ask") -> dict[str, Any]:
    return card(play, "What do you know about it?", "talk", npc, slots={"topics": [f"{kind}|{asked(play)}|{at}"]})


def shown(play: Playthrough) -> dict[str, Any]:
    return play.quests()["A Shift Nobody Worked"]


def dig(play: Playthrough, spot: str, at: int, clue: str) -> None:
    """Searches one spot until the roll is good enough: every try rolls again against the spot's own difficulty."""
    for _ in range(25):
        card(play, "I search it carefully.", "check", f"spot:tidebreak:{spot}", check="search")
        if clue in found(play, at):
            return
    raise AssertionError(f"{clue} was not found in {spot}")


def unsaid(play: Playthrough) -> dict[str, str]:
    """What nobody may be told yet, by where it stands: why a clue shows a part of the answer for good, and the rest
    until the hero has it."""
    out: dict[str, str] = {}
    for at, row in enumerate(quest(play)["layers"]):
        if row.get("answered_at") is None:
            out |= {f"{at}.parts.{key}": text for key, text in row["parts"].items()}
        for clue in row["clues"]:
            out |= {f"{at}.{clue['id']}.shows.{key}": text for key, text in (clue.get("shows") or {}).items()}
            if "found" not in clue:
                out |= {f"{at}.{clue['id']}.{key}": clue[key] for key in ("line", "log") if clue.get(key)}
        if row.get("answered_at") is None:
            out[f"{at}.answer"] = row["answer"]
        if not row.get("state"):
            out[f"{at}.question"] = row["question"]
    return {where: text for where, text in out.items() if len(text) > 24}


@contextmanager
def narrated_by(write: Any) -> Iterator[None]:
    """The scenes of the turns within are written by ``write``."""
    writer = narrative_service._production_writer
    narrative_service._production_writer = lambda: StructuredNarrativeWriter(
        recorded_writer(write), provider="scripted", model="scripted")
    try:
        yield
    finally:
        narrative_service._production_writer = writer


@pytest.fixture
def quiet(recorded_model_calls):
    """Fails when a prompt sent so far, or what the browser reads, holds what the hero hasn't found."""
    read = 0

    def check(play: Playthrough) -> None:
        nonlocal read
        records = list(recorded_model_calls.records)
        sent = {f"{row.kind} prompt": str(row.request) for row in records[read:]}
        read = len(records)
        sent["session"] = str(play.public())
        for where, text in unsaid(play).items():
            for door, held in sent.items():
                assert text not in held, f"{where} in the {door}"
    return check


def first_layer(play: Playthrough) -> None:
    ask(play, LOMAX, "hand")
    ask(play, TARROW, "hand")
    dig(play, "crane-four-cab", 0, "receipt")
    assert layer(play, 0)["state"] == "answered"


def second_layer(play: Playthrough) -> None:
    assert matter(play, "follow", "hand").status_code == 200
    ask(play, LOMAX, "shift")
    dig(play, "union-shed", 1, "barge-book")
    assert layer(play, 1)["state"] == "answered"


def test_the_whole_of_it_settled_a_layer_at_a_time(launch, quiet) -> None:
    play = launch("vesper", opening="black-rain-rising")
    asked = shown(play)
    assert [row["state"] for row in asked["questions"]] == ["open"] and asked["objective"] == asked["questions"][0]["question"]
    quiet(play)

    carried = play.inventory().get("Union Meal Chit", 0)  # the opening's own pack may hold one
    first_layer(play)
    quiet(play)
    assert shown(play)["questions"][0]["answer"], "the log says what the hero knows"
    settled = matter(play, "settle", "hand", "close")
    assert settled.status_code == 200, settled.text[:300]
    assert quest(play)["status"] == "completed" and play.inventory().get("Union Meal Chit", 0) == carried + 1
    assert len(shown(play)["questions"]) == 1 and shown(play)["questions"][0]["loose_end"]["line"], "and that it isn't all"
    quiet(play)
    chits = play.inventory()["Union Meal Chit"]

    second_layer(play)
    assert quest(play)["status"] == "active" and len(shown(play)["questions"]) == 2
    quiet(play)
    settled = matter(play, "settle", "shift", "run-him-off")
    assert settled.status_code == 200, settled.text[:300]
    assert quest(play)["status"] == "completed" and play.inventory()["Union Meal Chit"] == chits, "paid in full once"
    quiet(play)

    assert matter(play, "follow", "shift").status_code == 200
    assert "Imre" not in " ".join(play.present()), "he went when he was told to"
    dig(play, "union-shed", 2, "claims-ledger")
    dig(play, "crane-four-control-box", 2, "override")
    card(play, "I search the locker.", "check", "spot:tidebreak:juno-locker", check="search")
    mitten = "legacy:item-childs-red-mitten"
    card(play, "I look closely at the mitten.", "look", mitten)
    assert "page-in-the-mitten" in found(play, 2)
    ask(play, JUNO, "claim")
    assert layer(play, 2)["state"] == "answered"
    quiet(play)
    settled = matter(play, "settle", "claim", "without-her")
    assert settled.status_code == 200, settled.text[:300]
    last = quest(play)
    assert last["status"] == "completed" and last["bottom"] and [row["state"] for row in last["layers"]] == ["settled"] * 3
    assert "bottom" not in str(shown(play)).casefold()
    assert shown(play)["status"] == "completed"
    again = matter(play, "settle", "claim", "without-her")
    assert again.status_code != 200 or quest(play) == last, "what is settled stays so"


def test_a_question_answered_and_left_stays_as_it_was(launch, quiet) -> None:
    play = launch("vesper", opening="black-rain-rising")
    carried = play.inventory().get("Union Meal Chit", 0)
    first_layer(play)
    refused = matter(play, "settle", "shift", "run-him-off")
    assert refused.status_code in (400, 409, 422) and "shift" not in refused.text, "a layer nobody has opened isn't named"
    assert matter(play, "settle", "hand", "his-own").status_code == 200
    row = quest(play)
    assert row["status"] == "completed" and not row.get("paid"), "and nothing is owed for it"
    assert play.inventory().get("Union Meal Chit", 0) == carried
    quiet(play)
    for line in ("I wait an hour.", "I look around."):
        play.turn(line)
    assert quest(play)["status"] == "completed" and len(shown(play)["questions"]) == 1, "nothing but the hero takes it up"


def test_every_spot_searched_and_the_mitten_stolen_on_the_first_day(launch, quiet, monkeypatch) -> None:
    play = launch("vesper", opening="black-rain-rising")
    for spot in ("union-shed", "crane-four-control-box", "juno-locker"):
        card(play, "I search it carefully.", "check", f"spot:tidebreak:{spot}", check="search")
    assert not found(play, 1) and not found(play, 2), "nobody has asked those questions"
    mitten = "legacy:item-childs-red-mitten"
    card(play, "I look closely at the mitten.", "look", mitten)
    with monkeypatch.context() as patched:  # and nobody sees
        patched.setattr(checks, "band_of", lambda margin, natural: "strong")
        card(play, "I take it.", "steal", mitten)
    carried = next(name for name in play.inventory() if "mitten" in name.casefold())
    quiet(play)
    assert "clue" not in str(play.public()["player"]["inventory"]), "nor does the pack say that it matters"

    first_layer(play)
    assert matter(play, "settle", "hand", "close").status_code == 200
    second_layer(play)
    assert matter(play, "settle", "shift", "run-him-off").status_code == 200
    assert matter(play, "follow", "shift").status_code == 200
    thing = next(row for row in play.public()["player"]["inventory"] if row["name"] == carried)
    card(play, "I look at the mitten again.", "look", thing.get("item_id") or thing["id"])
    assert "page-in-the-mitten" in found(play, 2), "whatever its id is now"
    quiet(play)


def test_set_aside_and_taken_up_again(launch, quiet) -> None:
    play = launch("vesper", opening="black-rain-rising")

    def log(action: str) -> None:
        card(play, f"{action} A Shift Nobody Worked", "quest", QUEST, slots={"quest_action": action})

    log("inactive")
    ask(play, LOMAX, "hand")
    assert found(play, 0) == {"his-account"} and quest(play)["status"] == "inactive", "learned, and still set aside"
    quiet(play)
    log("active")
    assert quest(play)["status"] == "active" and shown(play)["questions"][0]["clues"][0]["from"] == "Dell Lomax"


def test_following_up_what_nobody_put_there_costs_nothing(launch, quiet, recorded_model_calls) -> None:
    """Section 6, 3: the narrator is told to give it a dull reason, and nothing in the game takes it for a clue."""
    play = launch("vesper", opening="black-rain-rising")
    ask(play, LOMAX, "hand")
    log, pack = shown(play), play.inventory()

    def minutes_of(line: str) -> int:
        before = play.simulation()["environment"]["absolute_minutes"]
        play.turn(line)
        return play.simulation()["environment"]["absolute_minutes"] - before

    plain = minutes_of("I look around.")
    read = len(recorded_model_calls.records)
    for line in ("I look closer at the scratches on the railing.", "I examine the mark on the shed door."):
        assert minutes_of(line) <= plain, "no longer than any other look"
    told = " ".join(str(row.request) for row in list(recorded_model_calls.records)[read:])
    assert "exactly what it looks like" in told and "scratches on the railing" in told
    assert shown(play) == log and play.inventory() == pack
    assert len(quest(play)["layers"]) == 3 and found(play, 0) == {"his-account"}
    quiet(play)


def test_a_scene_the_narrator_tells_is_read_before_it_is_shown(launch) -> None:
    """Q-848, through the turn itself: read while a question of Juno's is on, and what is odd in it is not shown."""
    play = launch("vesper", opening="black-rain-rising")
    extra = "A fresh scratch runs across the door."
    write = play.model.write_narrative

    def with_a_scratch(payload: dict[str, Any]) -> dict[str, Any]:
        answer = write(payload)
        answer["blocks"][-1]["text"] += f" {extra}"
        return answer

    def looked(odd: list[str]) -> tuple[str, list[str]]:
        play.model.answer(Role.AUDIT, {"odd": odd})
        before = len(play.model.calls)
        with narrated_by(with_a_scratch):
            body = play.turn("I look around.")
        return body["visible_response"]["plain_text"], play.model.roles(before)

    told, roles = looked([])
    assert extra in told and roles.count("audit") == 1 and roles.count("narration") == 1
    told, roles = looked([extra])
    assert told.strip() and extra not in told, "left out when it is written twice"
    assert roles.count("narration") == 2 and roles.count("audit") == 2


def test_a_scene_of_no_deep_quest_is_not_read(launch) -> None:
    play = launch("aurelia")
    play.turn("I look around.")
    assert "narration" in play.model.roles() and "audit" not in play.model.roles()
