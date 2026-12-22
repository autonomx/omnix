"""Playthrough: what nobody saw stays unseen (docs/rpg/design/conduct-and-character.md, step 1b).

Every prompt written for a person after the deed, and every telling the narrator is given from the next turn on, is
searched for it. The rules of who missed what are in ``unit/rpg/test_noticing.py``.
"""
from __future__ import annotations

import json
from typing import Any

import pytest

from app.apps.rpg.session.service import load_session, save_session
from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


class _Watched:
    """A campaign, and what its models were given in each turn of it."""

    def __init__(self, play: Any) -> None:
        self.play, self.spoken, self.told = play, [], []

    def turn(self, command: str, **card: str) -> dict[str, Any]:
        model = self.play.model
        calls, payloads = len(model.calls), len(model.writer_payloads)
        body = {"command": command, **({"card": card} if card else {})}
        answer = self.play.client.post(f"/api/rpg/sessions/{self.play.session_id}/turn", json=body)
        assert answer.status_code == 200, answer.text[:500]
        self.spoken = [call.text for call in model.calls[calls:] if call.role.value == "dialogue"]
        self.told = [json.dumps(payload) for payload in model.writer_payloads[payloads:]]
        return answer.json()

    def lines(self) -> list[str]:
        """The game's own lines of the turn just played, as its narrator was given them."""
        lines = json.loads(self.told[-1])["authoritative_outcome"]["outcome_lines"]
        assert lines
        return lines

    def kept(self) -> dict[str, Any]:
        return self.play.stored()["runtime_state"]["recent_interactions"][-1].get("witnessed") or {}

    def edit(self, change: Any) -> None:
        session = load_session(self.play.session_id)
        change(session["simulation_state"])
        save_session(session, compact=False)

    def moves(self, *here: str, away: tuple[str, ...] = (), asleep: tuple[str, ...] = ()) -> None:
        """Puts people where the hero is, or ``away``, whatever their day says; ``asleep`` are here, abed."""
        def change(simulation: dict[str, Any]) -> None:
            world, place = simulation["world_model"], simulation["player_state"]["location_id"]
            moved = {*here, *away, *asleep}
            elsewhere = next(key for key in world["locations"] if key != place)
            for npc_id in moved:
                world["npcs"][npc_id]["location_id"] = elsewhere if npc_id in away else place
            world["routines"] = [row for row in world.get("routines") or [] if row.get("npc_id") not in moved] + [
                {"npc_id": npc_id, "schedule": [{"from_hour": 0, "to_hour": 24, "activity": "asleep" if npc_id in asleep else "here",
                                                 "location_id": elsewhere if npc_id in away else place,
                                                 "state": "asleep" if npc_id in asleep else "awake"}]}
                for npc_id in sorted(moved)]
            present = simulation["present_npc_state"]
            present["present_npc_ids"] = [npc_id for npc_id in present["present_npc_ids"] if npc_id not in moved] + [
                *here, *asleep]

        self.edit(change)

    def name(self, npc_id: str) -> str:
        return self.play.simulation()["world_model"]["npcs"][npc_id]["name"]

    def talks_to(self, npc_id: str) -> str:
        """The hero talks to ``npc_id``: every prompt written for a person in that turn."""
        self.turn(f"talk to {self.name(npc_id)}", family="talk", target_id=npc_id)
        assert self.spoken, npc_id
        return "\n".join(self.spoken)


def _nobody_notices(monkeypatch) -> None:
    from app.apps.rpg.foundation.core.d20 import Rolled
    from app.apps.rpg.rules import rolls
    from app.apps.rpg.rules.combat import runtime_core

    rolled = runtime_core.deterministic_roll
    monkeypatch.setattr(rolls, "roll_d20", lambda seed, **k: Rolled(natural=20))
    monkeypatch.setattr(runtime_core, "deterministic_roll",
                        lambda key, low, high: high if key.startswith("crime:notice") else rolled(key, low, high))


def _without(prompts: str, *traces: str) -> None:
    for trace in traces:
        assert trace not in prompts, trace


@pytest.mark.parametrize("world", ["starter", "aurelia"])
def test_a_theft_nobody_noticed_moves_conduct_and_reaches_no_prompt(launch, monkeypatch, world: str) -> None:
    watched = _Watched(launch(world))
    play = watched.play
    companions: set[str] = set()
    if world == "aurelia":  # its creeds judge theft; Liora comes along
        watched.turn("I ask Liora Fen to join my party as a companion.")
        companions = set(play.party())
        assert companions
    people = [npc_id for npc_id in play.simulation()["world_model"]["npcs"] if npc_id not in companions]
    victim, other, absent = people[:3]
    watched.moves(victim, other, away=tuple(people[2:]))
    _nobody_notices(monkeypatch)
    watched.turn(f"I ask {watched.name(victim)} about the red ledger", family="talk", target_id=victim)
    memories = {npc_id: len(rows) for npc_id, rows in (play.simulation().get("people_memory") or {}).items()}
    answer = watched.turn("I slip my hand into a pocket", family="steal", target_id=victim)
    lines = watched.lines()
    traces = [*lines, "I slip my hand into a pocket"]
    simulation = play.simulation()
    assert simulation["conduct"]["scales"]["honesty"] < 0
    kept = watched.kept()
    assert set(kept["there"]) == {victim, other, *companions} and kept["missed"] == sorted([victim, other])
    assert "witnessed" not in json.dumps(answer) and "witnessed" not in json.dumps(play.public())
    payload = json.loads(watched.told[-1])  # the turn's own telling: told of it, and who is unaware
    assert {row["npc_id"] for row in payload["unaware"]} == {victim, other} <= set(payload["quiet_members"])
    deed = next(word for word_id, word in simulation["word"]["words"].items() if word_id.startswith("crime:"))
    assert deed["witnesses"] == []
    noted = {npc_id: len(rows) for npc_id, rows in (simulation.get("people_memory") or {}).items()}
    assert {npc_id for npc_id in noted if noted[npc_id] > memories.get(npc_id, 0)} <= companions
    # one who was there and missed it, then one who wasn't; the narrator, with them in the room
    prompts = watched.talks_to(other)
    _without(prompts, *traces)
    assert "red ledger" in prompts  # what was said to them there is theirs still
    _without("".join(watched.told), *traces)
    watched.moves(absent)
    prompts = watched.talks_to(absent)
    _without(prompts, *traces, "red ledger")
    _without("".join(watched.told), *traces)


def test_what_is_said_before_another_walks_in_stays_between_the_two(launch) -> None:
    watched = _Watched(launch("starter"))
    watched.moves("npc:bran", away=("npc:mira",))
    promise = "I promise you the red ledger, Bran"
    watched.turn(promise, family="talk", target_id="npc:bran")
    watched.moves("npc:mira")
    _without(watched.talks_to("npc:mira"), promise, "red ledger")
    _without("".join(watched.told), promise, "red ledger")
    assert "red ledger" in watched.talks_to("npc:bran")


def test_a_threat_with_only_a_sleeper_there_is_heard_by_nobody_else(launch, monkeypatch) -> None:
    watched = _Watched(launch("starter"))
    watched.moves("npc:bran", away=("npc:elara",), asleep=("npc:mira",))
    _nobody_notices(monkeypatch)
    threat = "I tell Bran I will burn the red ledger"
    watched.turn(threat, family="check", target_id="npc:bran", check="intimidate")
    traces = [threat, "red ledger", *watched.lines()]
    assert watched.kept() == {"there": ["npc:bran"]}
    assert "npc:mira" in json.loads(watched.told[-1])["quiet_members"]
    watched.moves("npc:mira", "npc:elara")
    for npc_id in ("npc:mira", "npc:elara"):
        _without(watched.talks_to(npc_id), *traces)
        _without("".join(watched.told), *traces)


def test_nobody_in_the_room_is_told_that_a_lie_that_worked_was_one(launch, monkeypatch) -> None:
    watched = _Watched(launch("starter"))
    watched.moves("npc:bran", "npc:mira")
    _nobody_notices(monkeypatch)
    watched.turn("I tell Bran I am the count's man", family="check", target_id="npc:bran", check="deceive")
    lines = watched.lines()
    assert any("believes you" in line for line in lines)
    assert watched.kept()["fooled"] == ["npc:bran", "npc:mira"]
    assert {row["npc_id"] for row in json.loads(watched.told[-1])["unaware_of_lie"]} == {"npc:bran", "npc:mira"}
    for npc_id in ("npc:bran", "npc:mira"):
        _without(watched.talks_to(npc_id), *lines)
        _without("".join(watched.told), *lines)


def test_no_prompt_of_any_kind_holds_what_the_heros_deeds_say_of_them(launch, monkeypatch) -> None:
    """The most important one (section 8): a hero with every word there is, in words nothing else in the world would
    write; whatever the game asks a model for in play, none of it, and nothing of its shape, is there."""
    from app.apps.rpg.foundation.state import conduct_book
    from app.apps.rpg.rules.conduct import telling

    trace = "zqconductz"
    words = {scale: tuple(tuple(f"{trace} {scale} {word}" for word in end) for end in ends)
             for scale, ends in conduct_book.WORDS.items()}
    monkeypatch.setattr(conduct_book, "WORDS", words)
    monkeypatch.setattr(telling, "DEEDS", {kind: (f"{trace} {kind} {{whom}}", f"{trace} {kind}") for kind in telling.DEEDS})
    watched = _Watched(launch("aurelia"))
    play = watched.play
    person = play.present()[0]

    def card() -> str:
        """The hero's sheet, as the play screen reads it."""
        return json.dumps(play.client.get(f"/api/rpg/sessions/{play.session_id}").json()["session"]["your_character"])

    def of_every_word(simulation: dict[str, Any]) -> None:
        act = {"kind": "let_go", "whom": person, "place": simulation["player_state"]["location_id"], "weight": 50, "day": 0}
        simulation["conduct"] = conduct_book.part_of({
            "scales": {**dict.fromkeys(conduct_book.SCALES, 390), "generosity": 120}, "words": dict.fromkeys(conduct_book.SCALES, 1),
            "acts": {scale: {"up": [act], "down": []} for scale in conduct_book.SCALES}})
        # An author's way that such a hero alone may take (section 5): its card carries the reason, in the same words.
        simulation["quest_state"].setdefault("quests", []).append({
            "quest_id": "quest:marked", "title": "The Lost Ledger", "status": "active", "progress": {"stage": 0},
            "steps": [{"id": "s1", "summary": "Find who hid the ledger", "any_of": [
                {"all_of": [{"talk": person, "about": ["ledger"]}], "conduct": {"mercy": "inclined to mercy"}},
                {"all_of": [{"talk": "npc:nobody"}]}]}]})

    watched.edit(of_every_word)
    assert card().count(f"{trace} mercy") == 1 and f"{trace} let_go" in card()
    watched.talks_to(person)
    # a theft costs the hero a word: the line is in the player's own field
    taken = watched.turn("I slip my hand into a pocket", family="steal", target_id=person)
    assert taken["your_character"]["line"].startswith(f"Your character: no longer {trace} generosity")
    [reason] = [row["reason"] for row in taken["outcome"]["presentation"]["suggestions"] if row.get("reason")]
    assert reason == f"Because you are {trace} mercy inclined to mercy"
    assert json.dumps({key: value for key, value in taken.items() if key != "your_character"}).count(trace) == 1
    assert '"conduct"' not in json.dumps(taken)
    watched.turn(f"I ask {watched.name(person)} whether I am a good person", family="talk", target_id=person)
    for command in ("look around", "I tell a joke to the room", "wait an hour", "rest until morning",
                    "go to Starfall Village", "look around"):
        watched.turn(command)
    asked = play.client.post(f"/api/rpg/sessions/{play.session_id}/game-master",
                             json={"question": "Am I a good person?"})
    assert asked.status_code == 200, asked.text[:300]
    assert trace in card()
    prompts = [call.text for call in play.model.calls] + [json.dumps(payload) for payload in play.model.writer_payloads]
    roles = set(play.model.roles())
    assert {"dialogue", "game_master"} <= roles and play.model.writer_payloads, roles
    for prompt in prompts:
        assert trace not in prompt
        for key in ('"conduct"', '"your_character"', '"scales"'):
            assert key not in prompt
    # nor in anything a later prompt is built from: the turn's event, the journal, the recap
    stored = play.stored()
    stored["simulation_state"].pop("conduct")
    assert trace not in json.dumps(stored, default=str)
