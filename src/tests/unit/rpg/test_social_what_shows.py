"""What shows of people's social life (docs/rpg/design/social-life.md, sections 4, 6 and 8; build step 4): the robbed
are called on first, people at odds keep out of each other's way, a private thing is overheard, and the person's card
says whom they know as the hero knows it."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.rules import ambient_talk, meeting_places, occupation, routines
from app.apps.rpg.rules.social import meetings as M
from app.apps.rpg.rules.social import telling, ties
from app.apps.rpg.rules.social.view import heard_of, who_they_know
from app.apps.rpg.rules.undertakings import bent, choose
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_social_telling import _character, _friends
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

DAY = 1440


def _robbed(document: dict, day: int = 5) -> dict:
    trouble = {"id": f"trouble:{day}:{ELARA}:act:1", "who": ELARA, "kind": "wronged", "about": "", "sum": 0,
               "cause": {"from": "act", "act": "act:1"}, "since": day}
    return _apply(document, [c.TroubleBegan(trouble=trouble)])


def test_someone_just_robbed_is_called_on_first_by_a_friend(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character())
    document = _friends(_document(), (ORIK, ELARA), (ELARA, ORIK))
    simulation = _sim(_robbed(document))
    assert M.robbed(simulation, [ELARA, ORIK, MIRI], 6) == [ELARA]
    assert M.robbed(simulation, [ELARA], 7) == []  # the day after next, they have been seen to
    monkeypatch.setattr(choose, "active", lambda _s: {SQUARE: True})
    home = routines.hero_location(simulation)
    monkeypatch.setattr(ties, "_home", lambda _s, npc: home if npc == ELARA else "")
    monkeypatch.setattr(meeting_places, "open_for", lambda *_: True)
    monkeypatch.setattr(meeting_places, "in_reach", lambda *_: True)
    [change] = M.plan(simulation, 5)
    first = change.meetings[0]
    assert (first["reason"], first["visited"], first["at"]) == ("call", ELARA, home) and ELARA in first["who"]


def _at_odds(document: dict) -> dict:
    for one, other in ((ELARA, TOMAS), (TOMAS, ELARA)):
        document = _apply(document, ties.moved(_sim(document), one, other, 0, "x", 0, to=-3))
    return document


def test_the_one_who_likes_the_other_less_goes_elsewhere_in_their_free_hours(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character())
    document = _at_odds(_document())
    document = _apply(document, ties.moved(_sim(document), TOMAS, ELARA, 0, "x", 0, to=-2))  # Elara likes him less
    rounds = {ELARA: [{"location_id": "place:inn", "from_hour": 18, "to_hour": 21, "activity": "at the inn"},
                      {"location_id": "place:shrine", "from_hour": 21, "to_hour": 22, "activity": "at the shrine"}],
              TOMAS: [{"location_id": "place:inn", "from_hour": 19, "to_hour": 22, "activity": "at the inn"}]}
    monkeypatch.setattr(routines, "days_of", lambda _s: rounds)
    monkeypatch.setattr(occupation, "free_hours", lambda _s, npc: list(range(17, 23)))
    monkeypatch.setattr(meeting_places, "open_for", lambda *_: True)
    from app.apps.rpg.rules.undertakings import people as P

    assert M.keep_away(_sim(document), 5, set()) == []  # no settlement of theirs is active: nobody is kept apart
    monkeypatch.setattr(choose, "active", lambda simulation: list(P.residents(simulation)))
    [row] = M.keep_away(_sim(document), 5, set())
    assert row["who"] == [ELARA] and row["at"] == "place:shrine"
    assert (row["from"], row["to"]) == (5 * DAY + 19 * 60, 5 * DAY + 21 * 60)  # while both would be at the inn
    after = _sim(_apply(document, [c.MeetingsPlanned(day=5, meetings=[], away=[row])]))
    assert M.held_at(after, 5 * DAY + 20 * 60)[ELARA].location_id == "place:shrine"
    assert M.keep_away(_sim(document), 5, {ELARA}) == []  # one away, held or with the hero isn't moved
    at_home = {npc: [{"location_id": routines.HOME, "from_hour": 18, "to_hour": 22, "activity": "at home"},
                     {"location_id": "place:shrine", "from_hour": 22, "to_hour": 23}] for npc in (ELARA, TOMAS)}
    monkeypatch.setattr(routines, "days_of", lambda _s: at_home)
    assert M.keep_away(_sim(document), 5, set()) == []  # each at their own home, not at one place
    monkeypatch.setattr(routines, "days_of", lambda _s: rounds)
    monkeypatch.setattr(occupation, "free_hours", lambda _s, npc: [])
    assert M.keep_away(_sim(document), 5, set()) == []  # nobody leaves work over a dislike


def _hero_heard(document: dict, row: dict) -> dict:
    return _apply(document, [c.PrivateHeard(npc_id=B.HERO, heard=row, day=6)])


def test_a_private_thing_is_overheard_once_and_said_as_code_writes_it(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    simulation = _sim(_robbed(_document()))
    names = ambient_talk.names_of(simulation)
    item = next(item for item in telling.worth(simulation, ELARA, ORIK, 6) if item["what"] == "wronged")
    assert telling.statement(item, names) == f"{names[ELARA]} holds a wrong against someone"
    assert telling.statement({**item, "knows": []}, names) == ""  # the name dropped out: nothing to say
    here = SimpleNamespace(locals=[ELARA, ORIK], present={ELARA, ORIK}, minute=6 * DAY + 600)
    [topic] = ambient_talk.private_topics(simulation, here)
    assert topic.pair[0] in (ELARA, ORIK) and topic.must_say
    told, change = ambient_talk._hearing(simulation, topic, topic.pair[0], revision=3)[0]
    assert change.npc_id == B.HERO and change.heard["overheard"] is True
    # The one told learns it too, as told and not overheard (Q-737), and is never told it again
    assert told.npc_id == topic.pair[1] and "overheard" not in told.heard and told.heard["sure"] == "told"
    real = telling._room
    with monkeypatch.context() as full:  # one with no room for it keeps nothing; the hero still overhears
        full.setattr(telling, "_room", lambda s, who, row: real(s, who, row) if who == B.HERO else (False, []))
        [only] = ambient_talk._hearing(simulation, topic, topic.pair[0], revision=3)[0]
    assert only.npc_id == B.HERO
    after = _sim(_apply(_robbed(_document()), [told, change]))
    assert not [item for item in telling.worth(after, *topic.pair, 7) if item["about"] == told.heard["about"]]
    assert ambient_talk.private_topics(after, here) == [] or ambient_talk.private_topics(after, here)[0].key != topic.key
    [line] = heard_of(after, ELARA)
    assert line["text"].endswith("holds a wrong against someone.") and line["how"].startswith("you overheard")


def test_ones_own_trouble_is_said_in_the_first_person_and_reported_in_the_third(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    simulation = _sim(_robbed(_document()))
    names = ambient_talk.names_of(simulation)
    item = next(item for item in telling.worth(simulation, ELARA, ORIK, 6) if item["what"] == "wronged")
    assert telling.statement(item, names, by=ELARA) == "someone has done me wrong"
    assert telling.statement(item, names, by=ORIK) == f"{names[ELARA]} holds a wrong against someone"
    assert telling.statement({**item, "knows": []}, names, by=ELARA) == ""  # nothing known: nothing to say
    quarrel = {"what": "fallen_out", "about": B.key(ELARA, TOMAS), "subject": TOMAS, "knows": ["name"]}
    assert telling.statement(quarrel, names, by=ELARA) == f"{names[TOMAS]} and I have fallen out"
    assert telling.statement(quarrel, names, by=TOMAS) == f"{names[ELARA]} and I have fallen out"
    here = SimpleNamespace(locals=[ELARA, ORIK], present={ELARA, ORIK}, minute=6 * DAY + 600)
    [topic] = ambient_talk.private_topics(simulation, here)
    lead, other = topic.pair
    assert lead == ELARA and topic.must_say == "someone has done me wrong"
    said = ambient_talk._gist(topic, names, lead, other)
    assert f"{names[ELARA]} holds a wrong against someone" in said and " me " not in said


def test_the_card_says_whom_they_know_only_as_the_hero_knows_it(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character())
    document = _at_odds(_document())
    simulation = _sim(document)
    assert who_they_know(simulation, ELARA) == []  # nothing heard, nobody met
    row = {"id": "heard:x", "about": B.key(ELARA, TOMAS), "what": "fallen_out", "subject": TOMAS, "from": MIRI,
           "first": MIRI, "sure": "told", "day": 6, "knows": ["name"]}
    [card] = who_they_know(_sim(_hero_heard(document, row)), ELARA)
    names = ambient_talk.names_of(simulation)
    assert card == {"npc_id": TOMAS, "name": names[TOMAS], "how": "fallen out", "known": f"{names[MIRI]} told you"}


def test_nobody_is_told_their_own_quarrel_at_second_hand(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    row = {"id": "heard:q", "about": B.key(ELARA, TOMAS), "what": "fallen_out", "subject": TOMAS, "from": ORIK,
           "first": ORIK, "sure": "told", "day": 6, "knows": ["name"]}
    document = _friends(_apply(_document(), [c.PrivateHeard(npc_id=MIRI, heard=row, day=6)]), (MIRI, ELARA),
                        (MIRI, TOMAS), (MIRI, ORIK))
    simulation = _sim(document)
    for listener in (ELARA, TOMAS):  # both sides of it, the subject and the other
        assert not [item for item in telling.worth(simulation, MIRI, listener, 7) if item["what"] == "fallen_out"]


def test_a_private_thing_is_never_said_of_someone_in_earshot(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(candour=5))
    simulation = _sim(_robbed(_document()))
    near = SimpleNamespace(locals=[ORIK, MIRI], present={ORIK, MIRI, ELARA}, minute=6 * DAY + 600)
    away = SimpleNamespace(locals=[ORIK, MIRI], present={ORIK, MIRI}, minute=6 * DAY + 600)
    monkeypatch.setattr(telling, "_own", lambda _s, teller, _d: [] if teller != ORIK else [
        {"about": "trouble:5:x", "what": "wronged", "subject": ELARA, "need": 1, "knows": ["name"], "sure": "told"}])
    assert all(ELARA not in topic.subjects for topic in ambient_talk.private_topics(simulation, near))
    assert [topic.subjects for topic in ambient_talk.private_topics(simulation, away)] == [frozenset({ELARA})]


def test_the_card_tells_no_seen_tie_of_someone_the_hero_never_met(monkeypatch) -> None:
    from app.apps.rpg.rules.social import view

    monkeypatch.setattr(view, "_met", lambda _s: {TOMAS})
    monkeypatch.setattr(ties, "seen_how", lambda _s, _one, _other: "they live under one roof")
    assert who_they_know(_sim(_document()), ELARA) == []
