"""Other people's hearings (stealth-and-intrigue.md, section 13): the third day after they were taken, by the evidence the
watch has, and the word of a hero who saw them do it."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import checks, routines
from app.apps.rpg.rules.crime import dealings, others, others_court
from app.apps.rpg.rules.crime import law as L

from .test_undertakings_law import DAY, ELARA, ORIK, TOMAS, _act, _apply, _at, _document, _sim

LAW = "faction:faction:meridian-crown"
TAKEN = 3
HEARD = TAKEN + others_court.WAIT


def _bench(document: dict, judge: str = ELARA) -> dict:
    for row in _sim(document)["world_model"]["watch"]:
        if L.law_of_row(row) == LAW:
            row.update({"court_id": row["location_id"], "judge_id": judge})
    return document


def _piece(who: str, kind: str = "witness", how: str = "name") -> dict[str, Any]:
    return {"kind": kind, "source": who, "points": {TOMAS: how}, "day": 2, "found": True}


def _taken(*evidence: dict[str, Any], **extra: Any) -> dict:
    """Tomas in the cells since the third day for a theft, his hearing set where the law has a court."""
    act = _act(evidence=list(evidence), **extra)
    document = _apply(_bench(_document()), [c.OtherActCommitted(act=act)])
    held = others._held(_sim(document), others.acts(_sim(document))["act:a"], TOMAS, TAKEN)
    return _at(_apply(document, [held]), TAKEN * DAY + 600)


def _doer(document: dict) -> dict[str, Any]:
    return others.acts(_sim(document))["act:a"]["doers"][TOMAS]


def _points(document: dict) -> int:
    return others_court.against(_sim(document), others.acts(_sim(document))["act:a"], TOMAS)


def _read(document: dict, monkeypatch: pytest.MonkeyPatch, defence: int = 0) -> dict:
    monkeypatch.setattr(others_court, "_defence", lambda *args: defence)
    later = _at(document, (HEARD + 1) * DAY + 60)
    return _apply(later, others_court.findings(_sim(later), HEARD + 1))


def _heard(document: dict) -> dict:
    """The hour of the hearing, the hero in the room."""
    act = others.acts(_sim(document))["act:a"]
    court = others_court.C.sits(_sim(document), LAW, near=act["place_id"])
    document = _apply(_at(document, HEARD * DAY + others_court.C.HOUR + 30),
                      [c.LocationChanged(location_id=court.place_id, location_name="Court")])
    return document


def test_somebody_taken_is_heard_on_the_third_day_where_the_law_has_a_court() -> None:
    document = _taken(_piece(ORIK))
    assert _doer(document)["hearing"] == HEARD
    assert not others_court.findings(_sim(document), HEARD)
    there = _heard(document)
    sitting = others_court.attending(_sim(there), HEARD * DAY + others_court.C.HOUR + 30)
    assert set(sitting) == {ELARA, TOMAS}
    where = routines.whereabouts(_sim(there), HEARD * DAY + others_court.C.HOUR + 30)
    assert where[ELARA].location_id == sitting[ELARA] and where[TOMAS].location_id == sitting[TOMAS]
    plain = _apply(_document(), [c.OtherActCommitted(act=_act())])
    for row in _sim(plain)["world_model"]["watch"]:
        row.pop("court_id", None)
    assert others._held(_sim(plain), _act(), TOMAS, TAKEN).hearing == 0  # no court: their days, as before


@pytest.mark.parametrize(("evidence", "extra", "points"), [
    ((_piece(ORIK),), {}, 2),
    ((_piece(ORIK), _piece(ELARA)), {}, 3),
    ((_piece(ORIK), _piece(ORIK, "seen_before", "face")), {}, 3),
    ((_piece("", "tool"),), {}, 3),
    ((_piece(ORIK),), {"seen": [{"npc_id": ORIK, "decision": "arrest", "due": 0}]}, 6),
    ((_piece("hero", "told"),), {}, 1),
])
def test_the_points_come_from_what_the_watch_has(evidence: tuple, extra: dict, points: int) -> None:
    assert _points(_taken(*evidence, **extra)) == points


def test_not_proved_goes_home_the_lesser_part_is_half_and_proved_is_all_their_days(monkeypatch) -> None:
    document = _taken(_piece(ORIK))
    until = _doer(document)["until"]
    free = _doer(_read(document, monkeypatch, -1))
    assert free["state"] == "acquitted"
    lesser = _doer(_read(document, monkeypatch, 0))
    assert lesser["state"] == "held" and lesser["found"] == "lesser"
    assert lesser["until"] == max(HEARD + 1, until - others.stay_days("theft") // 2)
    proved = _doer(_read(document, monkeypatch, 1))
    assert proved["found"] == "proved" and proved["until"] == until
    gone = _read(document, monkeypatch, -1)
    assert routines.whereabouts(_sim(gone), (HEARD + 1) * DAY + 720)[TOMAS].activity != others.HELD
    assert not others_court.findings(_sim(gone), HEARD + 2) and not others_court.findings(
        _sim(_read(document, monkeypatch, 1)), HEARD + 2)


def test_only_a_hero_who_saw_it_with_their_own_face_may_speak_and_once() -> None:
    assert not others_court.choices(_sim(_heard(_taken(_piece(ORIK)))))
    document = _heard(_taken(_piece(ORIK), hero_saw=True))
    [against, lie] = [key for key, _ in others_court.choices(_sim(document))]
    assert against.startswith(others_court.SPEAK_AGAINST) and lie.startswith(others_court.SPEAK_FOR)
    masked = _apply(document, [
        c.GuiseMade(look="look:covered:hood", kind="covered", words="a stranger in a hood", items=["hood"],
                    hold="strong", day=HEARD, minute=1),
        c.GuiseWorn(look="look:covered:hood", minute=1)])
    assert not others_court.choices(_sim(masked))
    done = dealings.deal(_sim(document), f"law:{against}", turn_key="t")
    assert not done.refused
    document = _apply(document, done.changes)
    assert _doer(document)["spoke"] == "against" and not others_court.choices(_sim(document))


@pytest.mark.parametrize(("band", "spoke", "perjury"), [
    ("success", "for", False), ("cost", "nothing", False), ("failure", "nothing", True)])
def test_a_lie_for_somebody_is_believed_or_is_perjury_at_once(monkeypatch, band: str, spoke: str, perjury: bool) -> None:
    document = _heard(_taken(_piece(ORIK), hero_saw=True))
    monkeypatch.setattr(checks, "check", lambda *args, **kwargs: checks.CheckOutcome(
        changes=[], lines=[], minutes=0, band=band, record={}, rolls=()))
    key = next(key for key, _ in others_court.choices(_sim(document)) if key.startswith(others_court.SPEAK_FOR))
    changes, lines, _ = others_court.speak(_sim(document), key, turn_key="t")
    after = _apply(document, changes)
    assert _doer(after)["spoke"] == spoke
    assert [row["kind"] for row in L.open_offences(_sim(after), LAW)] == (["perjury"] if perjury else [])
    if band == "success":
        assert _doer(_read(after, monkeypatch))["state"] == "acquitted"


def test_a_court_lost_before_the_day_leaves_them_their_days(monkeypatch) -> None:
    document = _taken(_piece(ORIK))
    for row in _sim(document)["world_model"]["watch"]:
        row.pop("court_id", None)
    assert _doer(_read(document, monkeypatch, -2))["found"] == "proved"


def test_a_judge_who_is_in_the_cells_themself_hears_nobody() -> None:
    document = _bench(_taken(_piece(ORIK)), judge=TOMAS)
    [row] = [row for row in _sim(document)["world_model"]["watch"] if row.get("court_id")][:1]
    assert others_court.C.judge_of(_sim(document), row) == ""
