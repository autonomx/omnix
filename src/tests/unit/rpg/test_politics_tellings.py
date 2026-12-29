"""Proclamations and battle tellings (docs/rpg/design/politics.md, section 24; build step 10): a passed decision and a
battle near the hero are moments; a telling of one is a proposal folded in after its claims are checked by subject,
refused when it gives the win to the loser, a decision that was not made, or a number; and one job a moment."""
from __future__ import annotations

import copy
from unittest.mock import patch

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime.law import today
from app.apps.rpg.rules.politics import tellings as T
from app.apps.rpg.session.turn.proposals import FOLD_IN_OWNERS
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _decided() -> dict:
    document = copy.deepcopy(_governed())
    day = today(_sim(document))
    decided = c.PolicyDecided(polity_id=COUNCIL, day=day, decision={"issue": "crime", "outcome": "passed",
                                                                    "proposal": "watch_up"},
                              legitimacy=60, next_sitting=day + 7)
    return reduce(document, [decided])[0]


def _battle(document: dict, winner: str, loser: str) -> dict:
    document = copy.deepcopy(document)
    day = today(_sim(document))
    _sim(document)["politics"].setdefault("wars", {})["war:x"] = {
        "a": winner, "b": loser, "state": "on", "won": {winner: 1, loser: 0},
        "last": {"day": day, "place": _town(document), "winner": winner}}
    _sim(document)["player_state"]["location_id"] = _town(document)
    return document


def test_a_passed_decision_where_the_hero_stands_is_a_moment() -> None:
    document = _decided()
    [moment] = T.moments(_sim(document))
    assert moment["kind"] == "proclamation" and moment["decided"] == "a larger watch"
    assert moment["polity"] == _polity(document)["name"]
    assert "votes" not in moment


def test_a_true_telling_is_kept_and_a_wrong_one_refused() -> None:
    document = _decided()
    [moment] = T.moments(_sim(document))
    told = T.fold_telling(document, {"moment": moment["id"], "text": "Hear ye! The council has decreed a larger watch."})
    assert not told.refused
    after = reduce(document, told.changes)[0]
    assert _sim(after)["politics"]["hero"]["tellings"][0]["text"].startswith("Hear ye!")
    wrong = T.fold_telling(document, {"moment": moment["id"], "text": "The council decreed a crackdown and a curfew."})
    assert "was not decided" in wrong.refused
    counted = T.fold_telling(document, {"moment": moment["id"], "text": "Hear ye: 40 more guards for a larger watch."})
    assert "number" in counted.refused
    assert T.fold_telling(document, {"moment": "decision:nothing", "text": "Hear ye."}).refused


def test_a_battle_telling_may_not_give_the_win_to_the_side_that_lost() -> None:
    document = _battle(_decided(), HAVEN, COUNCIL)
    battle = next(row for row in T.moments(_sim(document)) if row["kind"] == "battle")
    haven, council = battle["winner"], battle["loser"]
    assert not T.fold_telling(document, {"moment": battle["id"], "text": f"{haven} carried the field today."}).refused
    assert T.fold_telling(document, {"moment": battle["id"], "text": f"{council} won the day."}).refused
    assert T.fold_telling(document, {"moment": battle["id"], "text": f"{haven} was routed."}).refused


def test_each_moment_is_one_job_and_its_kind_has_an_owner() -> None:
    from app.apps.rpg.session.jobs import game_master_job as J

    assert FOLD_IN_OWNERS["politics_telling"].endswith("tellings:fold_telling")
    document = _battle(_decided(), HAVEN, COUNCIL)
    with patch.object(J, "enqueue_game_master") as enqueue:
        J.queue_tellings("session:1", document, 5)
    keys = sorted(call.kwargs["key"] for call in enqueue.call_args_list)
    assert len(keys) == 2 and all(key.startswith(f"{J.JOB_TYPE}:telling:session:1:") for key in keys)


def test_a_petition_with_nobody_here_to_take_it_is_answered_with_who_and_where() -> None:
    from app.apps.rpg.rules.politics import told

    document = copy.deepcopy(_governed())
    simulation = _sim(document)
    name = _polity(document)["name"]
    line = f"I petition {name} about the wolves."
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:mira"]}
    assert told.petition_elsewhere(simulation, line) == COUNCIL
    assert told.petition_elsewhere(simulation, "I ask Bran for an ale.") == ""
    lines = told.petition_told(simulation, COUNCIL)
    assert lines[0] == f"Nobody here can take a petition to {name}."
    assert "speaker of the council: someone you haven't met" in lines[1] and "Bran" not in lines[1]
    # somebody who holds an office here takes it: the act answers, not this
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:bran"]}
    assert told.petition_elsewhere(simulation, line) == ""


def test_who_lives_on_a_councils_ground_can_say_when_it_sits_and_who_sits_on_it() -> None:
    from app.apps.rpg.rules.politics import told

    simulation = _sim(copy.deepcopy(_governed()))
    known = told.sittings_known(simulation, "npc:mira", "When does the council sit?")
    assert known["council"] == "the Town Council" and "Bran" in known["is"]
    assert "Empty: councillor for the old families." in known["is"]
    seated = copy.deepcopy(simulation)
    for row in seated["politics"]["polities"].values():
        row["offices"] = {oid: office for oid, office in row["offices"].items() if office.get("holder")}
    assert "None of its offices stands empty." in told.sittings_known(seated, "npc:mira", "Are council seats empty?")["is"]
    assert told.sittings_known(simulation, "npc:mira", "Lovely weather.") == {}
    assert told.sittings_known(simulation, "npc:mira", "Have you decided what to cook?") == {}
    # A captain asked how the hero's vote sat with them knew of no vote; and "your vote" would be the captain's own.
    simulation = _sim(_decided())
    next(iter(simulation["politics"]["decisions"].values()))["votes"] = {"hero": "for"}
    for asked in ("How did my vote sit with you?", "What did the Town Council decide?"):
        known = told.sittings_known(simulation, "npc:mira", asked)["is"]
        assert "a larger watch" in known and "The hero's vote was for it." in known and "Your" not in known


def test_an_office_holder_tells_a_fellow_holder_what_is_before_the_sitting():
    """The Hollowmere playthrough: the hero, with a vote on the matter, asked a captain of the same council what was
    before it: "What's said on it stays with me until you give me a better reason than curiosity"."""
    from app.apps.rpg.rules.politics import told

    simulation = _sim(copy.deepcopy(_governed()))
    polity = next(iter(simulation["politics"]["polities"].values()))
    polity["matter"] = {"issue": "unrest", "proposal": "watch_up", "alternative": "ignore", "sitting": 3}
    holder = next(office["holder"] for office in polity["offices"].values() if office.get("holder"))
    asked = "What is before the sitting?"
    assert "Before the sitting is" not in told.sittings_known(simulation, holder, asked)["is"]
    polity["offices"]["hero_seat"] = {"title": "Councillor", "kind": "seat", "holder": "hero"}
    known = told.sittings_known(simulation, holder, asked)["is"]
    assert "a larger watch or leaving it be: no secret from the hero" in known
    assert "Before the sitting is" not in told.sittings_known(simulation, "npc:nobody", asked)["is"]


def test_a_levy_called_up_is_told_with_the_sitting_that_called_it() -> None:
    """A levy raised on the hero's own vote was in neither the council's telling nor its captain's, who said it would be
    settled at the next sitting."""
    from app.apps.rpg.rules.politics.told import sittings_known, sittings_told

    document = _decided()
    simulation = _sim(document)
    town, day = _town(document), today(simulation)
    simulation["player_state"]["location_id"] = town
    simulation["politics"]["forces"] = {
        "force:mine": {"polity": COUNCIL, "war": "", "at": town, "strength": 2, "ready": day + 2},
        "force:war": {"polity": COUNCIL, "war": "war:1", "at": town, "strength": 5, "ready": day},
        "force:theirs": {"polity": HAVEN, "war": "", "at": town, "strength": 7, "ready": day}}
    [levy] = [line for line in sittings_told(simulation, COUNCIL) if "levy" in line]
    assert levy.startswith("Its levy is 20 strong, at ") and levy.endswith(", and ready in 2 days.")
    simulation["politics"]["forces"]["force:mine"]["ready"] = day
    assert "ready" not in " ".join(sittings_told(simulation, COUNCIL))
    assert "is settled, and isn't voted on again" in sittings_known(simulation, "npc:x", "How did the sitting go?")["is"]
