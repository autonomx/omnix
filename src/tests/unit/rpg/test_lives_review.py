"""What the review of the lives branch found (round 1): decisions read on the world as the last one left it, rows
that make room, a search that isn't begun again for one stay in the cells, the ways tried kept across a turn."""
from __future__ import annotations

from app.apps.rpg.foundation.state import aspirations_book as AB
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import social_book as SB
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import nature, turns
from app.apps.rpg.rules.social import meetings as M
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.social import together as T
from app.apps.rpg.rules.undertakings import bent
from app.apps.rpg.rules.undertakings import day as U
from app.apps.rpg.rules.undertakings.kinds import learn, search
from tests.unit.rpg.test_aspirations_changing import _learning_shop, _tried
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, _character, _wish
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import _held, _kin_away
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, _apply, _document, _sim
from tests.unit.rpg.test_undertakings_ordinary import _trouble

DAY = 1440


def test_two_pairs_at_one_meeting_never_both_claim_the_last_row(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(T, "_pick", lambda *_: "got_on")
    monkeypatch.setattr(T, "together", lambda *_a, **_k: True)
    monkeypatch.setattr(T, "encounters", lambda *_a, **_k: [])
    monkeypatch.setattr(M, "unavailable", lambda *_a: set())
    monkeypatch.setattr(SB, "PERSON_TIES_MOST", 1)
    row = {"id": "meet:5:x:0", "reason": "drink", "who": sorted([BRINDLE, ELARA, MIRI]), "at": SQUARE,
           "from": 5 * DAY + 19 * 60, "to": 5 * DAY + 20 * 60, "seen": "having a drink", "visited": ""}
    document = _apply(_document(), [c.MeetingsPlanned(day=5, meetings=[row])])
    came = T.came_of(_sim(document), 5)
    after = _apply(document, came)  # the second pair read the first's row: no refusal
    assert len(SB.rows_of(ties.rows(_sim(after)), BRINDLE)) == 1


def test_two_learn_settles_on_one_day_never_both_take_a_teacher_s_last_place(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(AB, "PUPILS_MOST", 1)
    document = _document()
    records = []
    for index, pupil in enumerate((ELARA, BRINDLE)):
        trouble = _trouble(pupil, "wants_out", tid=f"trouble:0:{index}")
        document = _apply(document, [c.TroubleBegan(trouble=trouble)])
        record = learn.begun(_sim(document), npc_id=pupil, trouble=trouble, settlement=SQUARE, day=1,
                             trade=("shopkeeping", [MIRI]), undertaking_id=f"undertaking:1:{index}")
        assert record is not None
        records.append(record)
        document = _apply(document, [c.UndertakingBegan(undertaking=record)])
    document = _apply(document, [c.StepTaken(undertaking_id=record["id"], step_id=step["step"], state="done",
                                             minute=step["from"]) for record in records for step in record["steps"]])
    settled = U.settle_day(_sim(document), 4)
    after = _apply(document, settled)
    assert sum(isinstance(change, c.LessonsAgreed) for change in settled) == 1
    assert len(_sim(after)["aspirations"]["lessons"]) == 1


def test_one_found_isn_t_searched_for_again_while_the_same_stay_lasts(monkeypatch) -> None:
    _kin_away(monkeypatch)
    document = _held()
    [missing] = search.lost(_sim(document), 3)
    assert missing.trouble["cause"] == {"from": "held", "until": 30}
    found = _apply(document, [missing, c.TroubleSettled(trouble_id=missing.trouble["id"], how="answered", day=6)])
    assert search.lost(_sim(found), 7) == []


def test_a_full_part_makes_room_with_a_dead_or_ended_row_and_else_writes_none(monkeypatch) -> None:
    monkeypatch.setattr(AB, "PEOPLE_MOST", 1)
    document = _apply(_document(), [_wish(MIRI, "learn_trade", {"trade": "smithing"}, state="given_up",
                                          turn="given_up")])
    assert A.room(_sim(document), MIRI) == ""  # their own row
    assert A.room(_sim(document), ELARA) == MIRI  # an ended one makes room
    taken = _wish(ELARA, "learn_trade", {"trade": "smithing"}, replaces=MIRI)
    assert A.room(_sim(document), BRINDLE, [taken]) is None  # once, for one of the pass
    _apply(document, [taken])
    pursued = _apply(_document(), [_wish(MIRI, "learn_trade", {"trade": "smithing"})])
    assert A.room(_sim(pursued), ELARA) is None


def test_the_ways_tried_go_with_them_to_a_new_aspiration_and_none_counts_as_its_own_failure(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, caution=2))
    twice = _learning_shop(tried=(_tried("npc:somebody", 10),))
    simulation = _sim(twice)
    turned = turns.failed(simulation, ELARA, nature.row_of(simulation, ELARA), _tried("npc:another", 20), 20)
    tried = _wish(ELARA, "learn_trade", {"trade": "shopkeeping"}, turn="tried", tried=_tried("npc:another", 20))
    after = _apply(twice, [tried, *turned])  # as after_undertaking writes it: the way tried, then the turn
    row = nature.row_of(_sim(after), ELARA)
    assert row["wants"] != "learn_trade" and {one["with"] for one in row["tried"]} >= {"npc:somebody", "npc:another"}
    assert row["since"] == 20 and not [one for one in turns.recent(row, 30) if one["day"] > row["since"]]
