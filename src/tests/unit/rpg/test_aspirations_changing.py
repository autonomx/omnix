"""Changing direction, step 3 (docs/rpg/design/npc-lives.md, sections 6 and 8): failing, neighbours, what happened to
someone, what it costs with others, and the hero's word."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.aspirations import day as D
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import nature, turns
from app.apps.rpg.rules.dialogue import plan
from app.apps.rpg.rules.intrigue import esteem
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import bent
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, ORIK, _ambitious, _character, _wish
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, _apply, _document, _sim

GUILD = "location:aurelia:wayfarer-guild"
SHOP = f"aspiration:{ELARA}:1"


def _tried(who: str, day: int) -> dict:
    return {"need": "teacher", "with": who, "cause": "refused", "day": day, "undertaking": f"undertaking:{day}:0"}


def _learning_shop(document: dict | None = None, tried: tuple = ()) -> dict:
    document = _apply(document or _document(), [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"})])
    return _apply(document, [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"}, turn="tried", tried=one)
                             for one in tried])


def _works_for(document: dict, npc: str, master: str) -> dict:
    row = {"what": "hand", "where": GUILD, "for": master, "hours": [8, 17], "since": 1, "undertaking": "",
           "replaces": [], "left": []}
    return _apply(document, [c.WorkChanged(npc_id=npc, row=row)])


class _Always:
    def randrange(self, n: int) -> int:
        return 0

    def choices(self, kinds, weights):
        return [kinds[0]]


# -- failing -------------------------------------------------------------------------------------------------------------

def test_one_way_failed_with_another_open_keeps_it_and_two_in_180_days_turn_the_cautious_aside(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, caution=4))
    document = _learning_shop()
    row = nature.row_of(_sim(document), ELARA)
    assert turns.failed(_sim(document), ELARA, row, _tried("npc:somebody", 10), 10) == []  # Orik and Brindle remain
    twice = _learning_shop(tried=(_tried("npc:somebody", 10),))
    [aside] = turns.failed(_sim(twice), ELARA, nature.row_of(_sim(twice), ELARA), _tried("npc:another", 20), 20)
    assert (aside.state, aside.until, aside.cause) == ("set_aside", 200, {"failed": "twice"})
    old = _learning_shop(tried=(_tried("npc:somebody", 1),))
    assert turns.failed(_sim(old), ELARA, nature.row_of(_sim(old), ELARA), _tried("npc:another", 190), 190) == []


def test_the_rest_take_a_neighbour_of_it_and_a_counter_keeper_has_none_so_sets_it_aside(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, caution=2))
    twice = _learning_shop(tried=(_tried("npc:somebody", 10),))
    [turned] = turns.failed(_sim(twice), ELARA, nature.row_of(_sim(twice), ELARA), _tried("npc:another", 20), 20)
    assert (turned.wants, turned.turn, turned.id) == ("better_work", "changed", f"aspiration:{ELARA}:2")
    after = _apply(twice, [turned])
    row = nature.row_of(_sim(after), ELARA)
    assert row["wants"] == "better_work" and [one["with"] for one in row["tried"]] == ["npc:somebody"] and "changed" in [p["became"] for p in row["past"]]
    monkeypatch.setattr(nature, "keeps_counter", lambda *_: True)
    [aside] = turns.failed(_sim(twice), ELARA, nature.row_of(_sim(twice), ELARA), _tried("npc:another", 20), 20)
    assert aside.state == "set_aside"


def test_a_refusal_more_than_180_days_old_may_be_asked_again() -> None:
    row = {"tried": [_tried(ORIK, 1)]}
    assert ("teacher", ORIK) in A.tried_with(row, 180)
    assert ("teacher", ORIK) not in A.tried_with(row, 181)


def test_no_way_left_or_the_other_dead_and_it_is_given_up(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, caution=4))
    monkeypatch.setattr(A, "ways", lambda *_a, **_k: [])  # nobody left who would teach her
    document = _learning_shop(tried=(_tried(ORIK, 10),))
    [gone] = turns.failed(_sim(document), ELARA, nature.row_of(_sim(document), ELARA), _tried(BRINDLE, 11), 11)
    assert (gone.state, gone.cause) == ("given_up", {"failed": "impossible"})
    peace = _apply(_document(), [_wish(ELARA, "make_peace", {"with": MIRI})])
    peace["simulation_state"]["world_model"]["npcs"][MIRI]["dead"] = True
    [ended] = [ch for ch in D.lives_day(_sim(peace), 5) if ch.npc_id == ELARA]
    assert (ended.state, ended.cause) == ("given_up", {"failed": "impossible"})


def test_one_seen_spoiling_their_way_is_held_to_it_and_a_refusal_is_nobody_s_wrong(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    document = _learning_shop()
    row = nature.row_of(_sim(document), ELARA)
    undertaking = {"id": "undertaking:9:0", "why": {"aspiration": SHOP, "need": "teacher"},
                   "hero": {"part": "taking_part", "did": [{"move": "spoil", "seen": True, "day": 9}]}}
    [wrong] = turns.failed(_sim(document), ELARA, row, _tried("npc:somebody", 9), 9, undertaking)
    assert isinstance(wrong, c.TroubleBegan) and (wrong.trouble["kind"], wrong.trouble["about"]) == ("wronged", "hero")
    unseen = {**undertaking, "hero": {"did": [{"move": "spoil", "day": 9}]}}
    assert turns.failed(_sim(document), ELARA, row, _tried("npc:somebody", 9), 9, unseen) == []


# -- what happened to them -----------------------------------------------------------------------------------------------

def test_a_quarrel_with_whoever_they_work_for_may_turn_them_to_work_away_from_them_once(monkeypatch) -> None:
    monkeypatch.setattr(nature, "roll", lambda *_a, **_k: _Always())
    document = _ambitious(_works_for(_document(), ELARA, BRINDLE))
    quarrel = {"id": "trouble:5:q", "who": ELARA, "kind": "quarrel", "about": BRINDLE, "sum": 0,
               "cause": {"from": "argued"}, "since": 5}
    fell_out = _apply(document, [c.TroubleBegan(trouble=quarrel)])
    [turned] = turns.events(_sim(fell_out), 6)
    assert (turned.wants, turned.of, turned.cause, turned.settlement) == (
        "better_work", {"way": "away_from", "from": BRINDLE}, {"from": "fell_out"}, SQUARE)
    after = _apply(fell_out, [turned])
    assert turns.events(_sim(after), 6) == []  # turned by it once
    off = _apply(_works_for(_document(), ELARA, BRINDLE), [c.TroubleBegan(trouble=quarrel)])
    assert turns.events(_sim(off), 6) == []  # People's ambitions off


def test_a_quarrel_that_ended_unmended_may_turn_them_to_making_peace(monkeypatch) -> None:
    monkeypatch.setattr(nature, "roll", lambda *_a, **_k: _Always())
    quarrel = {"id": "trouble:2:q", "who": ELARA, "kind": "quarrel", "about": MIRI, "sum": 0,
               "cause": {"from": "argued"}, "since": 2}
    document = _apply(_ambitious(), [c.TroubleBegan(trouble=quarrel),
                                     c.TroubleSettled(trouble_id="trouble:2:q", how="lapsed", day=40)])
    [turned] = turns.events(_sim(document), 40)
    assert (turned.wants, turned.of, turned.cause) == ("make_peace", {"with": MIRI}, {"from": "unmended"})


def test_a_death_in_the_family_may_draw_them_again_and_never_the_same(monkeypatch) -> None:
    monkeypatch.setattr(nature, "roll", lambda *_a, **_k: _Always())
    document = _apply(_ambitious(), [_wish(ELARA, "learn_trade", {"trade": "shopkeeping"})])
    document["simulation_state"].setdefault("family", {})["grief"] = {ELARA: {"since": 8, "until": 60, "for": MIRI}}
    changed = [ch for ch in turns.events(_sim(document), 8) if ch.npc_id == ELARA]
    assert all(ch.wants != "learn_trade" and ch.cause == {"from": "loss"} for ch in changed)


# -- what it costs with others -------------------------------------------------------------------------------------------

def test_a_teacher_at_odds_with_their_master_is_passed_over_by_the_loyal_and_costs_the_rest_a_step(monkeypatch):
    document = _works_for(_document(), ELARA, BRINDLE)
    document = _apply(document, ties.moved(_sim(document), BRINDLE, ORIK, 0, "argued", 1, to=-2))
    loyal = _apply(document, ties.moved(_sim(document), ELARA, BRINDLE, 0, "helped", 1, to=2))
    assert turns.rival_master(_sim(loyal), ELARA, ORIK) == BRINDLE
    monkeypatch.setattr(bent, "character_of", _character(caution=4))
    assert not turns.goes_to_rival(_sim(loyal), ELARA, ORIK)
    monkeypatch.setattr(bent, "character_of", _character(caution=2))
    assert turns.goes_to_rival(_sim(loyal), ELARA, ORIK)
    [cooled] = turns.master_cools(_sim(loyal), ELARA, ORIK, 30)
    assert (cooled.npc_id, cooled.other_id, cooled.warmth, cooled.why) == (
        BRINDLE, ELARA, ties.warmth(_sim(loyal), BRINDLE, ELARA) - 1, "went_to_rival")
    assert turns.rival_master(_sim(_works_for(_document(), ELARA, BRINDLE)), ELARA, ORIK) == ""


# -- the hero's word -----------------------------------------------------------------------------------------------------

def _told(document: dict) -> dict:
    return _apply(_learning_shop(document), [c.AspirationLearned(npc_id=ELARA, aspiration_id=SHOP, day=1)])


def test_the_hero_s_word_needs_one_they_know_of_and_their_trust_and_code_decides(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(caution=4))
    assert turns.word(_sim(_learning_shop()), ELARA, turns.DISCOURAGE, 5) == ("", [])  # not told of it
    document = _told(_document())
    monkeypatch.setattr(esteem, "trust_met", lambda *_: 0)
    assert turns.word(_sim(document), ELARA, turns.DISCOURAGE, 5)[1] == []
    monkeypatch.setattr(esteem, "trust_met", lambda *_: 30)
    said, changes = turns.word(_sim(document), ELARA, turns.DISCOURAGE, 5)
    assert said == "they agree to put it aside for now"
    assert [(type(ch).__name__, getattr(ch, "state", None)) for ch in changes] == [
        ("AspirationMoved", "set_aside"), ("AspirationLearned", None)]
    aside = _apply(document, changes)
    assert turns.word(_sim(aside), ELARA, turns.ENCOURAGE, 30) == ("they have heard what you think of it already", [])
    said, changes = turns.word(_sim(aside), ELARA, turns.ENCOURAGE, 96)
    assert said == "they take heart and mean to try again" and changes[0].turn == "resumed"
    monkeypatch.setattr(bent, "character_of", _character(caution=2))
    assert turns.word(_sim(document), ELARA, turns.DISCOURAGE, 5)[0] == "they hear you out, but their mind is made up"


def test_urging_and_dissuading_are_topics_only_for_an_aspiration_the_hero_knows() -> None:
    assert plan.URGE not in {topic for topic, _ in plan.speaker_topics(_sim(_learning_shop()), ELARA)}
    assert {plan.URGE, plan.DISSUADE} <= {topic for topic, _ in plan.speaker_topics(_sim(_told(_document())), ELARA)}
