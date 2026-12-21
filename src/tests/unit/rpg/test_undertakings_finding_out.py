"""Finding out, undertakings step 6 (docs/rpg/design/undertakings.md, sections 5 and 16): ``search`` for someone missing
and ``investigate`` a wrong with no known doer."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship
from app.apps.rpg.rules.undertakings import choose
from app.apps.rpg.rules.undertakings.kinds import investigate, search, talk
from app.apps.rpg.rules.word import reputation
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _act, _apply, _document, _sim

DAY = 1440
VALECOURT = "location:aurelia:valecourt"


def _held(document: dict | None = None, **extra) -> dict:
    return _apply(document or _document(), [
        c.OtherActCommitted(act=_act(seen=[{"npc_id": MIRI, "decision": "quiet", "due": 0, "knows": {TOMAS: "name"}}],
                                     **extra)),
        c.OtherDoerMoved(act_id="act:a", npc_id=TOMAS, state="held", place_id=SQUARE, until=30, day=2)])


def _kin_away(monkeypatch, where: str = VALECOURT) -> None:
    monkeypatch.setattr(kinship, "close_kin", lambda _s, person: {ELARA: "sibling"} if person == TOMAS else {})
    monkeypatch.setattr(reputation, "person_settlement", lambda _s, npc: where if npc == ELARA else SQUARE)


def _talked(record: dict) -> dict:
    return {**record, "steps": [{**step, "state": "done"} for step in record["steps"]]}


def _steps(_simulation, pairs, _settlement, day):
    return [{"step": f"s{n}", "does": "ask_about", "who": who, "with": other, "from": (day + n) * DAY + 600,
             "to": (day + n) * DAY + 660, "at": place} for n, (who, other, place) in enumerate(pairs, start=1)]


def test_kin_in_another_settlement_miss_one_held_and_it_is_settled_when_they_are_free(monkeypatch) -> None:
    _kin_away(monkeypatch)
    document = _held()
    [missing] = search.lost(_sim(document), 3)
    assert (missing.trouble["who"], missing.trouble["kind"], missing.trouble["about"]) == (ELARA, "missing", TOMAS)
    assert search.lost(_sim(_apply(document, [missing])), 4) == []  # once
    _kin_away(monkeypatch, where=SQUARE)
    assert search.lost(_sim(document), 3) == []  # in the same settlement, they know
    _kin_away(monkeypatch)
    free = _apply(document, [missing, c.OtherDoerMoved(act_id="act:a", npc_id=TOMAS, state="served", day=31)])
    assert [(ch.how, ch.trouble_id) for ch in search.lost(_sim(free), 31)] == [("lapsed", missing.trouble["id"])]


def test_a_search_asks_who_saw_them_taken_and_is_found_when_one_tells(monkeypatch) -> None:
    _kin_away(monkeypatch)
    document = _held()
    [missing] = search.lost(_sim(document), 3)
    document = _apply(document, [missing])
    assert search.who_could_know(_sim(document), TOMAS)[0] == MIRI
    monkeypatch.setattr(talk, "talks", _steps)
    record = search.begun(_sim(document), npc_id=ELARA, trouble=missing.trouble, settlement=VALECOURT, day=3,
                          trade=("ask", []), undertaking_id="undertaking:3:0")
    assert record["aim"]["for"] == TOMAS and record["aim"]["asked"][0] == MIRI
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    changes = search.settled(_sim(document), _talked(record), 6)
    assert changes[0].how == "answered" and changes[1].cause == {"found": TOMAS, "told_by": MIRI}
    monkeypatch.setattr(talk, "roll", lambda *_: 99)
    assert search.settled(_sim(document), _talked(record), 6)[0].cause == {"given_up": True}


def test_search_and_investigate_are_kinds_of_their_own() -> None:
    assert {"search", "investigate"} <= set(choose.KINDS)
    from app.apps.rpg.foundation.state.undertakings_book import KINDS

    assert {"search", "investigate"} <= set(KINDS)


def _wronged() -> dict:
    return {"id": "trouble:2:w", "who": ELARA, "kind": "wronged", "sum": 0, "cause": {"from": "act", "act": "act:a"},
            "since": 2}


def test_investigating_asks_whom_the_watch_would_and_a_named_doer_is_known_and_told(monkeypatch) -> None:
    document = _apply(_document(), [c.OtherActCommitted(act=_act(seen=[
        {"npc_id": MIRI, "decision": "quiet", "due": 0, "knows": {TOMAS: "name"}}])), c.TroubleBegan(trouble=_wronged())])
    trouble = {**_wronged(), "state": "open"}
    assert investigate.takes(_sim(document), trouble) and not investigate.takes(_sim(document), {
        **trouble, "about": "hero"})
    monkeypatch.setattr(talk, "talks", _steps)
    record = investigate.begun(_sim(document), npc_id=ELARA, trouble=trouble, settlement=SQUARE, day=3,
                               trade=("ask", []), undertaking_id="undertaking:3:1")
    assert record["aim"] == {"act": "act:a", "asked": [MIRI]}
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    changes = investigate.settled(_sim(document), _talked(record), 6)
    known = [ch for ch in changes if isinstance(ch, c.TroubleBegan)][0].trouble
    assert (known["kind"], known["about"], known["who"]) == ("wronged", TOMAS, ELARA)
    [told] = [ch for ch in changes if isinstance(ch, c.OtherActMoved)]
    assert told.evidence[0]["finder"] == ELARA and told.evidence[0]["found"] is True
    assert _apply(document, [c.UndertakingBegan(undertaking=record), *changes])  # the reducer takes all of it
    monkeypatch.setattr(talk, "roll", lambda *_: 99)
    assert investigate.settled(_sim(document), _talked(record), 6)[0].cause == {"no_one_knew": True}
