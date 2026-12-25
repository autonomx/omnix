"""Getting there, step 2 (docs/rpg/design/npc-lives.md, sections 4, 5 and 6): lessons and their days, who will teach,
the next thing, the limits, reaching it, and whom a town can't lose."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.aspirations import day as D
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature, trades
from app.apps.rpg.rules.social import ties
from app.apps.rpg.rules.undertakings import bent, choose
from app.apps.rpg.rules.undertakings.bent import Bent
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, TOMAS, _apply, _balanced, _document, _sim
from app.apps.rpg.foundation.state.aspirations_book import lessons

DAY = 1440
ORIK, BRINDLE, GUILD = TOMAS, "npc:brindle-gearwing", "location:aurelia:wayfarer-guild"
WEEK = [0, 1, 2, 3, 4, 5]


def _character(**traits: int):
    return lambda *_: Bent({"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits})


def _ambitious(document: dict | None = None) -> dict:
    document = document or _document()
    document["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})["ambitions"] = "on"
    return document


def _lesson(teacher: str = ORIK, pupil: str = BRINDLE, trade: str = "masonry", days: int = 0, since: int = 1,
            weekdays: list | None = None) -> c.LessonsAgreed:
    return c.LessonsAgreed(lesson={"id": "lesson:x", "teacher": teacher, "pupil": pupil, "trade": trade, "at": GUILD,
                                   "hour": 19, "weekdays": weekdays or WEEK, "since": since, "days": days})


def _wish(npc: str, wants: str, of: dict, day: int = 1, **extra) -> c.AspirationMoved:
    return c.AspirationMoved(npc_id=npc, id=f"aspiration:{npc}:1", wants=wants, of=of, because={"nature": True},
                             day=day, **extra)


# -- lessons -------------------------------------------------------------------------------------------------------------

def test_a_lesson_holds_teacher_and_pupil_at_its_hour_on_its_days_and_nowhere_else() -> None:
    document = _apply(_document(), [_lesson()])
    on = 7 * DAY + 19 * 60 + 20  # day 7 is a Sunday in the week of seven (0): a lesson day
    held = routines.whereabouts(_sim(document), on, since=on - 30)
    assert (held[ORIK].location_id, held[ORIK].activity) == (GUILD, L.TEACHING)
    assert (held[BRINDLE].location_id, held[BRINDLE].activity) == (GUILD, L.LEARNING)
    off = 6 * DAY + 19 * 60 + 20  # day 6: not one of its days
    assert routines.whereabouts(_sim(document), off, since=off - 30)[BRINDLE].activity != L.LEARNING


def test_a_day_both_kept_is_counted_thirty_make_them_able_and_ninety_with_none_end_it() -> None:
    document = _apply(_document(), [_lesson()])
    first = L.counted(_sim(document), 8)  # the day that ended was 7, a lesson day
    assert [type(change).__name__ for change in first] == ["LessonsCounted"]
    nearly = _apply(_document(), [_lesson(days=29)])
    learned = L.counted(_sim(nearly), 8)
    assert [(ch.trade, ch.level) for ch in learned if isinstance(ch, c.TradeLevelMoved)] == [("masonry", "able")]
    assert [ch.why for ch in learned if isinstance(ch, c.LessonsEnded)] == ["learned"]
    after = _apply(nearly, learned)
    assert trades.able(_sim(after), BRINDLE, "masonry") and not lessons(_sim(after))
    idle = _apply(_document(), [_lesson(weekdays=[1, 2, 3])])
    assert [ch.why for ch in L.counted(_sim(idle), 98) if isinstance(ch, c.LessonsEnded)] == ["lapsed"]  # day 97: 6


def test_who_will_teach_never_one_below_zero_then_the_author_then_warmth_or_the_wish_to_pass_it_on(monkeypatch):
    document = _document()
    monkeypatch.setattr(bent, "character_of", _character(warmth=2))
    assert not L.will_teach(_sim(document), ORIK, BRINDLE, "masonry")
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    assert L.will_teach(_sim(document), ORIK, BRINDLE, "masonry")
    assert not L.will_teach(_sim(document), ORIK, BRINDLE, "smithing")  # not able in it
    cold = _apply(document, ties.moved(_sim(document), ORIK, BRINDLE, 0, "argued", 1, to=-1))
    assert not L.will_teach(_sim(cold), ORIK, BRINDLE, "masonry")
    document["simulation_state"]["world_model"]["npcs"][ORIK]["teaches"] = "nobody"
    assert not L.will_teach(_sim(document), ORIK, BRINDLE, "masonry")
    monkeypatch.setattr(bent, "character_of", _character(warmth=1))
    document["simulation_state"]["world_model"]["npcs"][ORIK]["teaches"] = "anyone"
    assert L.will_teach(_sim(document), ORIK, BRINDLE, "masonry")
    full = _apply(_document(), [_lesson(pupil=BRINDLE), _lesson(pupil=MIRI).model_copy(
        update={"lesson": {**_lesson(pupil=MIRI).lesson, "id": "lesson:y"}})])
    assert not L.will_teach(_sim(full), ORIK, ELARA, "masonry")  # two pupils already


# -- the next thing ------------------------------------------------------------------------------------------------------

def test_the_next_thing_is_the_first_still_missing_and_only_time_starts_nothing() -> None:
    simulation = _sim(_document())
    assert A.next_need(simulation, BRINDLE, {"wants": "learn_trade", "of": {"trade": "masonry"}}) == (
        "teacher", "learn", "masonry")
    taught = _sim(_apply(_document(), [_lesson()]))
    assert A.next_need(taught, BRINDLE, {"wants": "learn_trade", "of": {"trade": "masonry"}}) == ("", "", "")
    assert A.next_need(simulation, ELARA, {"wants": "own_place", "of": {"goods": "food"}}) == (
        "teacher", "learn", "shopkeeping")  # she can't keep a stall yet
    able = _sim(_apply(_document(), [c.TradeLevelMoved(npc_id=ELARA, trade="shopkeeping", level="able", day=1)]))
    assert A.next_need(able, ELARA, {"wants": "own_place", "of": {"goods": "food"}}) == ("pitch", "venture", "food")
    assert A.next_need(simulation, BRINDLE, {"wants": "own_place", "of": {"goods": "food"}}) == ("", "", "")
    assert A.next_need(simulation, ELARA, {"wants": "pass_it_on", "of": {"trade": "masonry"}})[0] == "pupil"


def test_someone_with_nothing_to_answer_begins_a_lesson_for_what_they_want_and_a_trouble_comes_first(monkeypatch):
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(nature, "nature", lambda *_: "learn_trade")
    document = _ambitious()
    fit = choose._candidates(_sim(document), SQUARE, [BRINDLE], 1, never=set(), recent={})
    [(_, npc, need, module, ways)] = fit
    assert npc == BRINDLE and module.KIND == "learn" and need["need"] == "teacher" and ways
    trouble = {"id": "trouble:0:t", "who": BRINDLE, "kind": "short", "about": "", "sum": 5,
               "cause": {"from": "ordinary"}, "since": 0}
    troubled = _apply(document, [c.TroubleBegan(trouble=trouble)])
    kinds = {module.KIND for *_, module, _ in choose._candidates(_sim(troubled), SQUARE, [BRINDLE], 1, never=set(),
                                                                  recent={})}
    assert "learn" not in kinds or all(row[2].get("aspiration") is None for row in choose._candidates(
        _sim(troubled), SQUARE, [BRINDLE], 1, never=set(), recent={}))
    off = _document()
    assert not [row for row in choose._candidates(_sim(off), SQUARE, [BRINDLE], 1, never=set(), recent={})
                if row[2].get("aspiration")]  # People's ambitions off: nothing begun for one


def test_a_lesson_begun_for_an_aspiration_writes_its_row_and_its_why(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    monkeypatch.setattr(nature, "nature", lambda *_: "learn_trade")
    monkeypatch.setattr(nature, "of_for", lambda *_a, **_k: {"trade": "masonry"})  # Orik's to teach
    document = _ambitious()
    [(_, _, need, module, ways)] = choose._candidates(_sim(document), SQUARE, [BRINDLE], 1, never=set(), recent={})
    assert ways == [("masonry", [ORIK])]
    record = module.begun(_sim(document), npc_id=BRINDLE, trouble=need, settlement=SQUARE, day=1, trade=ways[0],
                          undertaking_id="undertaking:1:0")
    assert record["why"] == {"aspiration": need["aspiration"], "need": "teacher"}
    acting = A.acting(_sim(document), need, "learn", SQUARE, 1)
    after = _apply(document, [c.UndertakingBegan(undertaking=record), *acting])
    row = nature.row_of(_sim(after), BRINDLE)
    assert row["wants"] == "learn_trade" and row["of"]["trade"] == ways[0][0]
    assert SQUARE not in _sim(after)["aspirations"]["turned"]  # a lesson isn't the town's turn; a venture would be


def test_a_town_turns_at_most_once_in_three_hundred_days_by_its_adults_and_never_oftener_than_five() -> None:
    simulation = _sim(_document())
    adults = A.adults(simulation, SQUARE)
    assert adults >= 1 and A.settlement_due(simulation, SQUARE, 1)
    turned = _apply(_document(), [_wish(BRINDLE, "own_place", {"goods": "food"}, day=10, turn="acting",
                                        settlement=SQUARE)])
    gap = max(5, -(-300 // adults))
    assert not A.settlement_due(_sim(turned), SQUARE, 10 + gap - 1) and A.settlement_due(_sim(turned), SQUARE, 10 + gap)


def test_the_only_healer_in_town_doesn_t_go_for_other_work() -> None:
    document = _document()
    document["simulation_state"]["world_model"]["npcs"][ELARA]["role"] = "village healer"
    assert A.essential_alone(_sim(document), ELARA, SQUARE)
    document["simulation_state"]["world_model"]["npcs"][MIRI]["role"] = "healer of the guild"
    assert not A.essential_alone(_sim(document), ELARA, SQUARE)  # somebody else does it


# -- reaching it ---------------------------------------------------------------------------------------------------------

def test_able_at_last_the_wish_is_reached_and_one_in_three_want_something_more(monkeypatch) -> None:
    document = _ambitious(_apply(_document(), [_wish(BRINDLE, "learn_trade", {"trade": "masonry"}),
                                               c.TradeLevelMoved(npc_id=BRINDLE, trade="masonry", level="able",
                                                                 why={"teacher": ORIK}, day=30)]))
    monkeypatch.setattr(nature, "roll", lambda *_a, **_k: type("R", (), {"randrange": lambda self, n: 0,
                                                                        "choices": lambda self, k, weights: [k[0]]})())
    changes = D.lives_day(_sim(document), 31)
    assert [(ch.turn, ch.state) for ch in changes][:1] == [("reached", "reached")]
    assert [ch.wants for ch in changes[1:]] in ([], ["better_work"], ["own_place"])
    after = _apply(document, changes)
    assert nature.row_of(_sim(after), BRINDLE)["past"][-1]["became"] in ("reached", "taken")


def test_a_death_leaves_what_they_wanted_unfulfilled_and_time_alone_is_no_peace_made() -> None:
    document = _apply(_document(), [_wish(ELARA, "make_peace", {"with": MIRI}), _wish(BRINDLE, "learn_trade",
                                                                                      {"trade": "masonry"})])
    document["simulation_state"]["world_model"]["npcs"][BRINDLE]["dead"] = True
    changes = {ch.npc_id: (ch.state, ch.cause) for ch in D.lives_day(_sim(document), 5)}
    assert changes[BRINDLE] == ("unfulfilled", {"died": True})
    assert changes[ELARA] == ("given_up", {"passed": True})  # both at 0 or warmer: nobody made it up


def test_a_way_that_failed_goes_into_tried_and_that_teacher_isn_t_asked_again(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    document = _ambitious(_apply(_document(), [_wish(BRINDLE, "learn_trade", {"trade": "masonry"})]))
    undertaking = {"id": "undertaking:1:0", "kind": "learn", "members": [{"npc_id": BRINDLE, "role": "leader"}],
                   "why": {"aspiration": f"aspiration:{BRINDLE}:1", "need": "teacher"},
                   "aim": {"trade": "masonry", "teacher": ORIK, "pupil": BRINDLE}}
    settled = [c.UndertakingSettled(undertaking_id="undertaking:1:0", result="failed", cause={"refused": ORIK}, day=4)]
    tried, *turned = D.after_undertaking(_sim(document), undertaking, settled, 4)
    assert tried.tried == {"need": "teacher", "with": ORIK, "cause": "refused", "day": 4,
                           "undertaking": "undertaking:1:0"}
    assert [ch.state for ch in turned] == ["given_up"]  # no teacher left, and a counter-keeper has no neighbour
    after = _apply(document, [tried, *turned])
    assert not [row for row in choose._candidates(_sim(after), SQUARE, [BRINDLE], 5, never=set(), recent={})
                if row[2].get("aspiration")]  # Orik was the only one able in masonry


@pytest.mark.slow
def test_a_hundred_days_with_ambitions_on_keep_every_coin_and_nothing_starts_from_nothing() -> None:
    from app.apps.rpg.session.turn.world_tick import world_tick

    document = _ambitious()
    began = []
    for index in range(100):
        changes, _, _ = world_tick(document, minutes=DAY, turn_key=f"t{index}")
        document = _apply(document, changes)
        began += [ch.undertaking for ch in changes if isinstance(ch, c.UndertakingBegan)]
        assert _balanced(document), index
    assert all(row["why"].get("trouble") or row["why"].get("aspiration") for row in began)
