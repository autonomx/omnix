"""More crime, undertakings step 6 (docs/rpg/design/undertakings.md, sections 5 and 16): ``sabotage`` of a wronger's
place and ``blackmail`` of a doer someone saw and kept quiet about."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.crime import others
from app.apps.rpg.rules.undertakings import choose
from app.apps.rpg.rules.undertakings.bent import Bent
from app.apps.rpg.rules.undertakings.kinds import blackmail, sabotage, talk
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import _steps, _talked
from tests.unit.rpg.test_undertakings_law import (
    DAY,
    ELARA,
    GROVE,
    GUILD,
    MIRI,
    TOMAS,
    _act,
    _apply,
    _balanced,
    _document,
    _lived,
    _sim,
)

GRUDGE = {"id": "trouble:0:g", "who": TOMAS, "kind": "wronged", "about": MIRI, "sum": 0,
          "cause": {"from": "investigate", "act": "act:x", "depth": 1}, "since": 0}
DEBT = {"id": "trouble:0:o", "who": ELARA, "kind": "owes", "about": MIRI, "sum": 10, "cause": {"from": "ordinary"},
        "since": 0}


def _sabotage() -> dict:
    row = {"id": "undertaking:1:0", "kind": "sabotage", "settlement": SQUARE, "since": 1,
           "members": [{"npc_id": TOMAS, "role": "leader"}], "why": {"trouble": GRUDGE["id"]},
           "aim": {"place": GUILD, "against": MIRI}, "steps": [],
           "window": {"at": GUILD, "from": 2 * DAY + 22 * 60, "to": 2 * DAY + 24 * 60, "ways": {}},
           "pot": "pot:undertaking:1:0"}
    return _apply(_document(), [c.TroubleBegan(trouble=GRUDGE), c.UndertakingBegan(undertaking=row)])


def test_sabotage_answers_a_wrong_against_a_named_person_at_their_own_place_only() -> None:
    simulation = _sim(_document())
    assert sabotage.takes(simulation, GRUDGE) and not sabotage.takes(simulation, {**GRUDGE, "about": "hero"})
    assert sabotage.begun(simulation, npc_id=TOMAS, trouble={**GRUDGE, "about": ELARA}, settlement=SQUARE, day=1,
                          trade=(GUILD, []), undertaking_id="undertaking:1:0") is None  # the guild isn't hers
    assert {"sabotage", "blackmail"} <= set(choose.KINDS)


def test_sabotage_unseen_takes_nothing_the_owner_finds_it_and_the_wrong_is_answered(monkeypatch) -> None:
    monkeypatch.setattr(others, "_band", lambda *_, **__: ("success", 15))
    document = _sabotage()
    for npc in (MIRI, "npc:seraphine-valecourt"):
        document["simulation_state"]["npc_index"].setdefault(npc, {})["location_id"] = GROVE
    document, changes = _lived(document, 4)
    [act] = [change.act for change in changes if isinstance(change, c.OtherActCommitted)]
    assert act["kind"] == "sabotage" and act["coins"] == 0
    assert not [change for change in changes if isinstance(change, c.StrongboxTaken)]
    assert any(isinstance(change, c.TroubleBegan) and change.trouble["who"] == MIRI
               and change.trouble["kind"] == "wronged" for change in changes)
    assert any(isinstance(change, c.TroubleSettled) and change.trouble_id == GRUDGE["id"] for change in changes)
    assert _balanced(document)


def _witnessed() -> dict:
    seen = [{"npc_id": ELARA, "decision": "hush", "due": 0, "knows": {TOMAS: "name"}}]
    return _apply(_document(), [c.OtherActCommitted(act=_act(seen=seen)), c.TroubleBegan(trouble=DEBT)])


def test_blackmail_needs_something_really_known_of_a_free_doer(monkeypatch) -> None:
    monkeypatch.setattr("app.apps.rpg.rules.settings.crime_among_people", lambda *_: True)
    document = _witnessed()
    assert blackmail.means(_sim(document), ELARA, SQUARE) == [("act:a", [TOMAS])]
    assert blackmail.means(_sim(document), MIRI, SQUARE) == []
    held = _apply(document, [c.OtherDoerMoved(act_id="act:a", npc_id=TOMAS, state="held", place_id=SQUARE, until=9,
                                              day=2)])
    assert blackmail.means(_sim(held), ELARA, SQUARE) == []


def test_blackmail_is_paid_refused_or_reported_by_the_doer_s_character(monkeypatch) -> None:
    document = _witnessed()
    monkeypatch.setattr(talk, "talks", _steps)
    record = blackmail.begun(_sim(document), npc_id=ELARA, trouble={**DEBT, "state": "open"}, settlement=SQUARE,
                             day=3, trade=("act:a", [TOMAS]), undertaking_id="undertaking:3:0")
    assert record["aim"] == {"act": "act:a", "from": TOMAS, "sum": 10}
    done = _talked(record)
    monkeypatch.setattr(talk, "character", lambda _s, npc: Bent(
        {"warmth": 3, "caution": 4, "greed": 2, "candour": 2, "temper": 2}))
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    paid = blackmail.settled(_sim(document), done, 6)
    assert paid[-2].result == "worked"
    after = _apply(document, [c.UndertakingBegan(undertaking=record), *paid])
    assert _balanced(after)
    monkeypatch.setattr(talk, "roll", lambda *_: 99)
    assert blackmail.settled(_sim(document), done, 6)[0].cause == {"refused": TOMAS}
    monkeypatch.setattr(talk, "character", lambda _s, npc: Bent(
        {"warmth": 3, "caution": 3, "greed": 3, "candour": 5, "temper": 2}))
    reported = blackmail.settled(_sim(document), done, 6)
    threat = [ch.act for ch in reported if isinstance(ch, c.OtherActCommitted)]
    assert reported[-2].cause == {"reported": TOMAS}
    assert all(act["kind"] == "threat" and act["doers"] == [ELARA] for act in threat)
