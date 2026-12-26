"""What people tell each other (docs/rpg/design/social-life.md, section 6, build step 3)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.rules.social import telling, ties
from app.apps.rpg.rules.undertakings.bent import Bent
from tests.unit.rpg.test_undertakings_finding import DEBT, U, _begun
from tests.unit.rpg.test_undertakings_law import ELARA, GUILD, MIRI, ORIK, TOMAS, _apply, _sim
from app.apps.rpg.foundation.state.social_book import heard_by, leads

DAY = 1440


def _character(**traits: int):
    return lambda *_: Bent({"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits})


def _friends(document: dict, *pairs: tuple[str, str], to: int = 2) -> dict:
    for one, other in pairs:
        document = _apply(document, ties.moved(_sim(document), one, other, 0, "x", 0, to=to))
    return document


def _seen(document: dict, by: str) -> dict:
    """``by`` saw a step of U done: its leader looking the place over."""
    row = document["simulation_state"]["undertakings"]["live"][U]
    leader = row["members"][0]["npc_id"]
    row["steps"] = [{"step": "s1", "does": "look_over", "who": leader, "at": GUILD, "from": 3 * DAY + 600,
                     "to": 3 * DAY + 660, "state": "done", "seen_by": [by]}]
    return document


def test_what_one_saw_the_next_was_told_and_the_third_only_hears_they_say(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character())
    document = _begun(members=(ORIK,))
    first, second, third = TOMAS, ELARA, "npc:brindle-gearwing"
    document = _friends(_seen(document, first), (first, second), (second, third))
    [one] = telling.told(_sim(document), first, second, 6, "a")  # scenario 5
    assert (one.heard["sure"], one.heard["first"], one.heard["from"]) == ("told", first, first)
    assert set(one.heard["knows"]) == set(telling.DETAILS)
    document = _apply(document, [one])
    [two] = telling.told(_sim(document), second, third, 7, "b")
    assert (two.heard["sure"], two.heard["from"], two.heard["first"]) == ("they_say", second, first)
    assert set(two.heard["knows"]) <= set(telling.DETAILS)  # a detail may drop out, nothing is made up
    stranger = "npc:captain-rhea-sunward"
    assert all(not heard_by(_sim(_apply(document, [two])), npc) for npc in (stranger, MIRI))


def test_nobody_tells_a_stranger_unless_candid_and_the_cautious_wait_for_a_friend(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    document = _seen(_begun(members=(ORIK,)), TOMAS)
    monkeypatch.setattr(bent, "character_of", _character())
    if ties.warmth(_sim(document), TOMAS, ELARA) < 1:
        assert telling.told(_sim(document), TOMAS, ELARA, 6, "a") == []
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    assert telling.tells_to(_sim(document), TOMAS, ELARA) >= 1
    monkeypatch.setattr(bent, "character_of", _character(candour=5, caution=5))
    assert telling.tells_to(_sim(_friends(document, (TOMAS, ELARA), to=1)), TOMAS, ELARA) == 0


def test_nothing_about_a_close_friend_kin_or_their_own_plan_is_passed_on(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character())
    document = _begun(members=(ORIK,))
    doer = ORIK  # the leader, whose step was seen
    document = _friends(_seen(document, TOMAS), (TOMAS, ELARA), (TOMAS, doer), to=3)
    assert all(item["what"] != "seen" for item in telling.worth(_sim(document), TOMAS, ELARA, 6))  # a close friend
    member = _friends(_seen(_begun(members=(ORIK,)), ORIK), (ORIK, ELARA))
    assert all(item["what"] != "seen" for item in telling.worth(_sim(member), ORIK, ELARA, 6))


def test_a_trouble_is_told_only_as_its_shares_allow(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character())
    owner, other = DEBT["who"], MIRI
    document = _friends(_begun(), (owner, other), to=1)
    assert not [item for item in telling.worth(_sim(document), owner, other, 6) if item["about"] == DEBT["id"]]
    close = _friends(_begun(), (owner, other), to=2)
    assert [item["what"] for item in telling.worth(_sim(close), owner, other, 6) if item["about"] == DEBT["id"]] \
        == ["owes"]  # when_trusted: a friend (scenario 18's terms)
    never = _begun()
    never["simulation_state"]["undertakings"]["troubles"][DEBT["id"]]["cause"]["shares"] = "never"
    assert not telling.worth(_sim(_friends(never, (owner, other), to=3)), owner, other, 6)


def test_the_watch_is_sent_back_along_the_way_the_word_came_and_hearsay_is_never_evidence(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character())
    document = _begun(members=(ORIK,))
    first, second, third = TOMAS, ELARA, "npc:brindle-gearwing"
    document = _friends(_seen(document, first), (first, second), (second, third))
    document = _apply(document, telling.told(_sim(document), first, second, 6, "a"))
    document = _apply(document, telling.told(_sim(document), second, third, 7, "b"))
    pieces = leads(_sim(document), U, [])
    assert {piece["source"] for piece in pieces} == {second, third} and all(not piece["points"] for piece in pieces)
    after_third = leads(_sim(document), U, [third])  # scenario 6: asked the third, sent to the second
    assert after_third[0]["source"] == second and next(
        piece for piece in pieces if piece["source"] == third)["next"] == second


def test_a_private_thing_is_forgotten_after_a_month_or_once_the_matter_is_settled(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent

    monkeypatch.setattr(bent, "character_of", _character())
    document = _friends(_seen(_begun(members=(ORIK,)), TOMAS), (TOMAS, ELARA))
    document = _apply(document, telling.told(_sim(document), TOMAS, ELARA, 6, "a"))
    assert telling.forgotten(_sim(document), 6 + telling.KEPT_DAYS - 1) == []
    [gone] = telling.forgotten(_sim(document), 6 + telling.KEPT_DAYS)
    assert gone.npc_id == ELARA and len(gone.dropped) == 1
    ended = _apply(document, [c.UndertakingSettled(undertaking_id=U, result="dropped", cause={"x": 1}, day=7),
                              c.UndertakingEnded(undertaking_id=U, day=7)])
    assert telling.forgotten(_sim(ended), 8)  # the plan is no longer on record


def test_a_person_keeps_six_and_a_settled_matter_makes_room_first() -> None:
    import pytest

    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce

    document = _begun()
    rows = [{"id": f"heard:x{index}", "about": f"trouble:none:{index}", "what": "owes", "sure": "they_say",
             "day": index} for index in range(B.HEARD_MOST)]
    document = _apply(document, [c.PrivateHeard(npc_id=ELARA, heard=row, day=1) for row in rows])
    with pytest.raises(ChangeRejected):
        reduce(document, [c.PrivateHeard(npc_id=ELARA, heard={**rows[0], "id": "heard:new"}, day=2)])
    ok, dropped = telling._room(_sim(document), ELARA, "heard:new")
    assert ok and dropped == ["heard:x0"]  # all settled (no such trouble on record): the oldest they_say


def test_another_persons_private_thing_is_never_reported_and_the_heros_is(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import view

    document = _begun()
    row = {"id": "heard:x", "about": DEBT["id"], "what": "owes", "sure": "told", "day": 1}
    theirs = [c.PrivateHeard(npc_id=ELARA, heard=row, day=1)]
    assert view.reported(theirs, before=document, after=_apply(document, theirs)) == []
    mine = [c.PrivateHeard(npc_id="hero", heard=row, day=1)]
    assert [change.type for change in view.reported(mine, before=document, after=_apply(document, mine))] == [
        "private_heard"]
