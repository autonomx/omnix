"""Courtship (docs/rpg/design/lives-that-change.md, section 2): the way there for a pair World lives chose."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.rules.family import lives
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import choose
from app.apps.rpg.rules.undertakings.kinds import courtship, talk
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import _steps, _talked
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _document, _sim

PAIR = {"id": f"kin:lives:{ELARA}:{MIRI}:10", "kind": "partner", "a": ELARA, "b": MIRI, "state": "couple", "since": 10}


def _paired(monkeypatch) -> dict:
    monkeypatch.setattr(lives, "on", lambda *_: True)
    document = _document()
    document["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})["social"] = "on"
    return _apply(document, [c.KinTied(tie=PAIR)])


def test_a_pair_world_lives_chose_may_court_once_in_the_season_after(monkeypatch) -> None:
    document = _paired(monkeypatch)
    [(row, ways)] = courtship.candidates(_sim(document), ELARA, SQUARE, 20)
    assert (row["who"], row["about"], ways) == (ELARA, MIRI, [("meet", [MIRI])])
    assert talk.why_of(row) == {"life": "courtship", "with": MIRI}
    assert courtship.candidates(_sim(document), MIRI, SQUARE, 20) == []  # the lower id leads
    assert courtship.candidates(_sim(document), ELARA, SQUARE, 101) == []  # past the season
    monkeypatch.setattr(lives, "on", lambda *_: False)
    assert courtship.candidates(_sim(document), ELARA, SQUARE, 20) == []  # World lives off: none
    assert "courtship" in choose.KINDS


def test_courting_warms_both_and_cold_kin_mind_or_it_goes_badly(monkeypatch) -> None:
    document = _paired(monkeypatch)
    document = _apply(document, ties.moved(_sim(document), TOMAS, MIRI, 0, "argued", 1, to=-1))
    monkeypatch.setattr(kinship, "close_kin", lambda _s, person: {TOMAS: "sibling"} if person == ELARA else {})
    monkeypatch.setattr(talk, "talks", _steps)
    [(row, ways)] = courtship.candidates(_sim(document), ELARA, SQUARE, 20)
    record = courtship.begun(_sim(document), npc_id=ELARA, trouble=row, settlement=SQUARE, day=20, trade=ways[0],
                             undertaking_id="undertaking:20:0")
    assert record["why"] == {"life": "courtship", "with": MIRI} and len(record["steps"]) == 2
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    warmer = courtship.settled(_sim(document), _talked(record), 25)
    moved = [ch for ch in warmer if isinstance(ch, c.TieMoved)]
    assert {(ch.npc_id, ch.other_id) for ch in moved if ch.warmth is not None} == {(ELARA, MIRI), (MIRI, ELARA)}
    assert any(ch.kept == "courting" for ch in moved)
    [quarrel] = [ch.trouble for ch in warmer if isinstance(ch, c.TroubleBegan)]
    assert (quarrel["who"], quarrel["kind"], quarrel["about"]) == (TOMAS, "quarrel", MIRI)
    after = _apply(document, [c.UndertakingBegan(undertaking=record), *warmer])
    assert courtship.candidates(_sim(after), ELARA, SQUARE, 30) == []  # courted once
    monkeypatch.setattr(talk, "roll", lambda *_: 99)
    hurt = courtship.settled(_sim(document), _talked(record), 25)
    assert hurt[-2].cause == {"hurt": MIRI} and not any(ch.kept for ch in hurt if isinstance(ch, c.TieMoved))
