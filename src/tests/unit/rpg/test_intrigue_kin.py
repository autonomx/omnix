"""Kin told of what a guise did (stealth-and-intrigue.md, section 7, "Kin who hear of it"): the news names whom its teller
took the hero for, and becomes the hero's once it turns out."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.dialogue.disposition import state_of_mind
from app.apps.rpg.rules.family.news import QUEST_REGARD, RESCUE_REGARD, family_day, heard_memories, news_of
from app.apps.rpg.rules.intrigue.reading import read
from app.apps.rpg.rules.undertakings.view import reported

from .test_family_kin import HOUSE, _doc, _person, _simulation

LOOK, DAY = "look:covered:hood", 1440
ORL, BRYN, ADA, SAW = "npc:orl", "npc:bryn", "npc:ada", "npc:sew"


def _worn(*, seen: dict[str, str] | None = None, name: str = "") -> dict:
    """Ada's square, two bystanders awake, the hero in a hood."""
    people = {**copy.deepcopy(HOUSE), ORL: _person(ORL), SAW: _person(SAW)}
    people[BRYN]["location_id"] = "loc:far"
    sim = _simulation(people)
    sim["world_model"]["locations"] = {"loc:square": {"name": "Square"}, "loc:far": {"name": "Far"}}
    sim["player_state"] = {"location_id": "loc:square"}
    sim["present_npc_state"] = {"location_id": "loc:square", "present_npc_ids": [ORL, SAW, ADA]}
    made = [c.GuiseMade(look=LOOK, kind="covered", words="a stranger in a hood", hold="success", day=10),
            c.GuiseWorn(look=LOOK, name=name, minute=DAY * 10)]
    made += [c.GuiseLooked(npc_id=who, look=LOOK, seen=how, name=name, day=10)
             for who, how in (seen or {ORL: B.FOOLED, SAW: B.FOOLED}).items()]
    return reduce(_doc(sim), made)[0]


def _sim(doc: dict) -> dict:
    return doc["simulation_state"]


def _killed(doc: dict) -> tuple[dict, c.KinNewsSent]:
    dead = c.PersonFinished(npc_id=ADA, name="Ada")
    whom = read(_sim(doc))
    doc = reduce(doc, [dead])[0]
    made = news_of(_sim(doc), [dead], whom=whom)
    return reduce(doc, made)[0], made[0]


def _to(sent: c.KinNewsSent, who: str) -> dict:
    return next(row for row in sent.records if row["to"] == who)


def _landed(doc: dict, day: int = 0) -> tuple[dict, list, list]:
    day = day or max(row["due"] for row in _sim(doc)["family"]["news"].values())
    made, lines = family_day(_sim(doc), before=10 * DAY, after=day * DAY)
    doc = reduce(doc, made)[0]
    _sim(doc)["environment"]["absolute_minutes"] = day * DAY
    return doc, made, lines


def test_a_killing_seen_in_a_look_is_told_of_the_look() -> None:
    doc, sent = _killed(_worn())
    assert _to(sent, BRYN)["blamed"] is False and _to(sent, BRYN)["guise"] == {"look": LOOK, "name": ""}
    doc, made, _ = _landed(doc)
    assert not [one for one in made if one.type in ("regard_changed", "feud_sworn", "kin_news_named")]
    # grieving, and angry with whoever did it, not with the hero they meet barefaced
    assert state_of_mind(_sim(doc), BRYN) == "grieving, angry"
    bare = reduce(doc, [c.GuiseDropped(look=LOOK)])[0]
    assert state_of_mind(_sim(bare), BRYN) == "grieving"
    here = c.PresenceChanged(location_id="loc:far", present_npc_ids=(BRYN,))
    [memory, _] = heard_memories(_sim(doc), [here], revision=1)
    assert memory.text == "I heard a stranger in a hood killed Ada." and memory.subject == LOOK
    assert "hero" not in memory.text and memory.guise["look"] == LOOK


def test_one_who_knows_and_is_quiet_tells_of_the_look_and_one_who_knows_openly_of_the_hero() -> None:
    _, sent = _killed(_worn(seen={ORL: B.KNOWS}))
    assert _to(sent, BRYN)["guise"]["look"] == LOOK
    doc = _worn(seen={ORL: B.FOOLED})
    doc = reduce(doc, [c.GuiseLooked(npc_id=SAW, look=LOOK, seen=B.KNOWS, day=10, told=True)])[0]
    _, sent = _killed(doc)
    assert _to(sent, BRYN)["blamed"] is True and "guise" not in _to(sent, BRYN)


def test_nobody_saw_it_and_the_news_names_nobody() -> None:
    doc = _worn()
    _sim(doc)["present_npc_state"]["present_npc_ids"] = [ADA]
    _, sent = _killed(doc)
    assert _to(sent, BRYN)["blamed"] is False and "guise" not in _to(sent, BRYN)


def test_a_false_name_is_no_guise_for_a_killing() -> None:
    doc = reduce(_worn(), [c.GuiseDropped(look=LOOK),
                           c.TakenFor(npc_id=ORL, look=B.FACE, name="Tam", day=10)])[0]
    _, sent = _killed(doc)
    assert _to(sent, BRYN)["blamed"] is True


def test_two_blows_of_one_day_by_the_mask_and_the_hero_are_two_pieces_of_news() -> None:
    doc = _worn(seen={ADA: B.FOOLED})
    blow = c.RegardChanged(npc_id=ADA, name="Ada", delta=-10, reason="attacked")
    first = news_of(_sim(doc), [blow], whom=read(_sim(doc)))
    doc = reduce(doc, first)[0]
    assert news_of(_sim(doc), [blow], whom=read(_sim(doc))) == []
    doc = reduce(doc, [c.GuiseDropped(look=LOOK)])[0]
    second = news_of(_sim(doc), [blow], whom=read(_sim(doc)))
    ids = [_to(one, BRYN)["id"] for one in (*first, *second)]
    assert ids == [f"news:attacked:{ADA}:{BRYN}:10", f"news:attacked:{ADA}:{BRYN}:10:2"]
    assert not any(LOOK in one for one in ids)  # ids go to the browser


def test_news_turns_out_to_be_the_hero_s_once() -> None:
    doc, _ = _killed(_worn())
    doc, _, _ = _landed(doc)
    found = reduce(doc, [c.GuiseLooked(npc_id=BRYN, look=LOOK, seen=B.KNOWS, day=39, told=True)])[0]
    found, made, _ = _landed(found, 40)
    assert [one.type for one in made if one.type in ("kin_news_named", "regard_changed")] == [
        "kin_news_named", "regard_changed"]
    assert state_of_mind(_sim(found), BRYN) == "grieving, angry"
    assert not [one for one in _landed(found, 41)[1] if one.type in ("kin_news_named", "regard_changed")]
    here = c.PresenceChanged(location_id="loc:far", present_npc_ids=(BRYN,))
    [memory, _] = heard_memories(_sim(found), [here], revision=1)
    assert memory.subject == "hero" and memory.text == "I heard it was the hero who killed Ada."


def test_a_look_tied_where_they_live_before_it_lands_is_the_hero_s(monkeypatch) -> None:
    from app.apps.rpg.rules.word import reputation

    monkeypatch.setattr(reputation, "person_settlement", lambda sim, npc: "town:far" if npc == BRYN else "")
    doc, _ = _killed(_worn())
    doc = reduce(doc, [c.GuiseTied(look=LOOK, to="town:far", how="seen", day=11)])[0]
    _, made, _ = _landed(doc)
    kinds = [(one.type, getattr(one, "npc_id", "")) for one in made]
    assert ("regard_changed", BRYN) in kinds and "kin_news_named" in {kind for kind, _ in kinds}
    # the others live elsewhere and are none the wiser
    assert [who for kind, who in kinds if kind == "regard_changed"] == [BRYN]


def test_a_quest_done_as_tam_is_never_put_to_the_hero() -> None:
    doc = _worn(seen={}, name="")
    doc = reduce(doc, [c.GuiseDropped(look=LOOK), c.TakenFor(npc_id=ADA, look=B.FACE, name="Tam", day=10),
                       c.QuestOffered(quest_id="quest:x", npc_id=ADA, look={"look": B.FACE, "name": "Tam"},
                                      quest={"title": "Bread", "status": "active", "giver_id": ADA})])[0]
    done = c.QuestStatusChanged(quest_id="quest:x", status="completed")
    made = news_of(_sim(doc), [done], whom=read(_sim(doc)))
    assert _to(made[0], BRYN)["guise"] == {"look": B.FACE, "name": "Tam"}
    doc = reduce(doc, made)[0]
    doc, landed, _ = _landed(doc)
    assert not [one for one in landed if getattr(one, "delta", 0) == QUEST_REGARD]
    here = c.PresenceChanged(location_id="loc:far", present_npc_ids=(BRYN,))
    [memory, _] = heard_memories(_sim(doc), [here], revision=1)
    assert memory.text == "I heard Tam did Ada a good turn."


def test_kin_hear_of_a_rescue_from_the_one_freed_and_a_masked_one_is_never_the_hero_s() -> None:
    free = c.RegardChanged(npc_id=ADA, name="Ada", delta=20, reason="rescued")
    for how, blamed, regard in ((B.FOOLED, False, 0), (B.KNOWS, True, RESCUE_REGARD)):
        doc = _worn(seen={ADA: how})
        if blamed:
            doc = reduce(doc, [c.GuiseLooked(npc_id=ADA, look=LOOK, seen=how, day=10, told=True)])[0]
        made = news_of(_sim(doc), [free], whom=read(_sim(doc)))
        assert made and all((row["event"], row["blamed"]) == ("rescued", blamed) for row in made[0].records)
        landed, changes, _ = _landed(reduce(doc, made)[0])
        given = [(one.delta, one.reason) for one in changes if isinstance(one, c.RegardChanged)]
        assert bool(given) == blamed and all(one == (regard, "kin_rescued") for one in given)
        tied = reduce(landed, [c.GuiseTied(look=LOOK, to="loc:far", how="claim", day=20)])[0]
        later, _ = family_day(_sim(tied), before=30 * DAY, after=31 * DAY)
        assert not [one for one in later if isinstance(one, (c.RegardChanged, c.KinNewsNamed))]


def test_the_browser_is_told_nothing_of_any_of_it() -> None:
    doc, sent = _killed(_worn())
    doc, made, _ = _landed(doc)
    assert reported([sent, *made, c.KinNewsNamed(record_id="x", day=3)], before=doc, after=doc) == []
