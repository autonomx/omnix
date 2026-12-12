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
