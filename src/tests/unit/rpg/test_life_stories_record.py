"""The life stories' own record (docs/rpg/design/life-stories.md, section 4): what opens one, what belongs to it, when a
chapter comes, what it leaves for later and how much is kept. The tried cases 5, 6, 7, 9, 10 and 11 of its section 10."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.economy import credit
from app.apps.rpg.rules.life_stories import chapters, events, opening, record, ties, who
from app.apps.rpg.rules.undertakings import giving
from tests.unit.rpg.test_undertakings_ending import _plan
from tests.unit.rpg.test_undertakings_law import DEBT, ELARA, MIRI, ORIK, TOMAS, _apply, _document, _sim

U = "undertaking:1:0"
OWES = DEBT["id"]
ALL = {ELARA, MIRI, ORIK, TOMAS}


@pytest.fixture(autouse=True)
def _everybody_reached(monkeypatch) -> None:
    monkeypatch.setattr(who, "reached", lambda simulation: set(ALL))
    monkeypatch.setattr(opening, "may", lambda simulation: set(ALL))
    monkeypatch.setattr(giving, "_here", lambda simulation: set(ALL))
    monkeypatch.setattr(credit, "_present", lambda simulation: sorted(ALL))


class Lives:
    """A campaign and the record beside it, moved on together a turn at a time."""

    def __init__(self, *changes) -> None:
        self.document, self.book, self.day = _document(), B.part_of({}), 1
        self.turn(c.PurseChanged(delta_copper=5000, reason="found", counterparty="outside"), *changes, on=1)

    @property
    def sim(self) -> dict:
        return _sim(self.document)

    def turn(self, *changes, on: int = 0, **chosen) -> dict:
        self.day = on or self.day
        before = self.document
        before["simulation_state"].setdefault("environment", {})["absolute_minutes"] = self.day * 1440 + 600
        self.document = _apply(before, list(changes))
        raw = copy.deepcopy(self.book)
        kept = record.kept_after(raw, _sim(before), self.sim, changes, day=self.day, **chosen)
        assert raw == self.book  # what it is given is only read
        self.book = kept
        return self.book

    @property
    def open(self) -> dict:
        return self.book[B.OPEN]

    @property
    def told(self) -> list[list[tuple[str, str]]]:
        return [[(one["kind"], one["how"]) for one in row["told"]] for row in self.open["chapters"]]


def _trouble(npc: str = TOMAS, *, of: str = OWES, kind: str = "owes", about: str = ELARA, total: int = 40, since: int = 1,
             **cause) -> c.TroubleBegan:
    return c.TroubleBegan(trouble={"id": of, "who": npc, "kind": kind, "about": about, "sum": total, "since": since,
                                   "cause": cause or {"from": "ordinary"}})


def _heard(of: str = OWES, npc: str = TOMAS, kind: str = "owes", on: int = 1, instead: tuple[str, ...] = ()
           ) -> c.PrivateHeard:
    return c.PrivateHeard(npc_id="hero", day=on, dropped=[f"private:{one}" for one in instead], heard={"id": f"private:{of}", "about": of, "what": kind, "subject": npc,
                                                        "from": npc, "first": npc, "sure": "told", "day": on,
                                                        "knows": ["name"]})


def _begun(uid: str = U, npc: str = TOMAS, of: str = OWES, kind: str = "raise_coin") -> c.UndertakingBegan:
    return c.UndertakingBegan(undertaking={**_plan(kind, who=npc, why={"trouble": of}), "id": uid, "pot": f"pot:{uid}"})


def _hears(uid: str = U, on: int = 2, fact: str = "who", value: str = TOMAS) -> c.UndertakingLearned:
    return c.UndertakingLearned(undertaking_id=uid, fact=fact, value=value, how="told", source=TOMAS, day=on)


def _fails(uid: str = U, on: int = 3, how: str = "failed", **cause) -> c.UndertakingSettled:
    return c.UndertakingSettled(undertaking_id=uid, result=how, cause=cause or {"out_of_time": True}, day=on)


def _following(*more) -> Lives:
    """Tomas owes Elara, the hero has heard and follows him."""
    lives = Lives(_trouble(), _heard(), *more)
    lives.turn(follow=TOMAS)
    assert lives.open["npc_id"] == TOMAS
    return lives


# -- opening ------------------------------------------------------------------------------------------------------------

def test_following_opens_on_what_the_hero_knows_and_the_first_chapter_is_how_things_stand() -> None:
    lives = Lives(_trouble())
    assert not lives.turn(follow=TOMAS)[B.OPEN]  # nobody has told them of anything
    lives.turn(_heard())
    assert not lives.open  # hearing of it isn't enough by itself
    story = lives.turn(follow=TOMAS)[B.OPEN]
    assert (story["opened"]["kind"], story["opened"]["id"], story["people"]) == ("trouble", OWES, [ELARA])
    [first] = story["chapters"]
    assert (first["n"], first["kind"], first["told"]) == (1, "first", [])
    assert [one["id"] for one in first["open"]] == [OWES]


def test_a_meaningful_part_opens_one_and_listening_does_not() -> None:
    lives = Lives(_trouble(), _heard(), _begun())
    lives.turn(c.HeroPartChanged(undertaking_id=U, part="none", by=TOMAS, day=2, did={"move": "listen"}), on=2)
    assert not lives.open and not lives.book[B.DEEDS]
    lives.turn(c.HeroPartChanged(undertaking_id=U, part="taking_part", by=TOMAS, day=2, did={"move": "help", "step": "s1"}))
    assert lives.open["npc_id"] == TOMAS and lives.open["opened"]["by"] == "deed"
    assert [(row["move"], row["side"]) for row in lives.open["opened"]["deeds"]] == [("help", "for")]


def test_what_is_settled_in_the_same_moment_opens_nothing_and_a_loan_that_covers_it_leaves_a_debt() -> None:
    lives = Lives(_trouble(), _heard())
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="40 copper").changes)
    assert not lives.open and [row["move"] for row in lives.book[B.DEEDS][TOMAS]] == ["gift"]
    lives = Lives(_trouble(total=30), _heard())
    lives.document["simulation_state"].setdefault("relationship_state", {})[TOMAS] = {"trust": 80}
    lives.turn(*giving.move(lives.sim, "lend_for", trouble_id=OWES, target=TOMAS, turn_key="t1", money="30 copper"
                            ).changes)
    assert lives.open["opened"]["kind"] == "debt" and lives.open["opened"]["row"]["trouble"] == OWES
    assert {("trouble_over", "answered"), ("loan", "made")} == set(lives.told[0])  # by their own coin, and they know it
    assert [one["what"] for one in lives.open["chapters"][0]["open"]] == ["debt"]


def _three(lives: Lives, order: list[str]) -> dict:
    return lives.turn(*(c.TroubleEased(trouble_id=f"trouble:1:{npc}:0", coins=5, by="hero", day=1,
                                       cause={"kind": "gift", "id": f"gift:{npc}"}) for npc in order))


@pytest.mark.parametrize("order", [[ELARA, TOMAS, ORIK], [ORIK, TOMAS, ELARA], [TOMAS, ORIK, ELARA]])
def test_of_three_in_one_turn_the_last_is_chosen_and_again_after_a_save(order) -> None:
    made = [_trouble(npc, of=f"trouble:1:{npc}:0", kind="short", about="") for npc in sorted(order)]
    heard = [_heard(f"trouble:1:{npc}:0", npc, "short") for npc in sorted(order)]
    lives = Lives(*made, *heard)
    saved = Lives()
    saved.document, saved.book = json.loads(json.dumps(lives.document, sort_keys=True)), json.loads(
        json.dumps(lives.book, sort_keys=True))
    first, again = _three(lives, order), _three(saved, order)
    assert first[B.OPEN]["npc_id"] == order[-1] and first == again
    assert set(first[B.DEEDS]) == set(order)
    lives.turn(on=2, stop=True)
    assert not lives.turn(on=3)[B.OPEN]  # no story opens later on the others out of old news


# -- what belongs, and what brings a chapter on ----------------------------------------------------------------------------

def test_quiet_days_a_plan_begun_and_part_of_the_coin_bring_none_and_one_piece_of_news_brings_one() -> None:
    lives = _following()
    for day in range(2, 52):
        lives.turn(on=day)
    lives.turn(_begun(), _hears(on=52, fact="why", value=OWES), on=52)
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="5 copper").changes,
               on=53)
    lives.turn(on=56)
    assert len(lives.open["chapters"]) == 1 and [one["kind"] for one in lives.open["events"]] == ["coin"]
    lives.turn(_fails(on=57), on=57)
    assert lives.told[1:] == [[("coin", "gift:" + OWES + ":t1"), ("plan", "failed")]]  # and the coin is told with it
    for day in range(58, 70):
        lives.turn(on=day)
    assert len(lives.open["chapters"]) == 2 and lives.open["events"] == []


def test_news_the_hero_has_not_heard_brings_none_until_they_do_and_is_told_with_what_they_know() -> None:
    lives = _following(_begun())
    lives.turn(_fails(on=3), on=3)
    lives.turn(on=20)
    assert len(lives.open["chapters"]) == 1 and [one["id"] for one in lives.open["events"]] == [f"plan:{U}:failed:3"]
    lives.turn(_hears(on=21), on=21)
    [event] = lives.open["chapters"][1]["told"]
    assert (event["how"], event["day"], event["learned"], event["knows"]) == (
        "failed", 3, {"day": 21, "how": "card"}, ["who"])
    assert "ids" not in event


def test_two_days_lie_between_two_chapters() -> None:
    lives = _following(_begun(), _hears(on=1))
    lives.turn(_fails(on=2), on=2)
    assert len(lives.open["chapters"]) == 1
    lives.turn(on=3)
    assert len(lives.open["chapters"]) == 2


def test_of_two_linked_events_the_one_not_heard_of_is_neither_told_nor_lost() -> None:
    lives = _following(_begun(), _hears(on=1))
    lives.turn(_fails(on=4), _trouble(TOMAS, of="trouble:4:x", kind="wronged", since=4, **{"from": "quarrel",
                                                                                           "undertaking": U}), on=4)
    assert lives.told[1] == [("plan", "failed")]
    assert [one["id"] for one in lives.open["events"]] == ["trouble_new:trouble:4:x:wronged:4"]
    lives.turn(on=20)
    assert len(lives.open["chapters"]) == 2
    lives.turn(_heard("trouble:4:x", TOMAS, "wronged", 21), on=21)
    assert lives.told[2] == [("trouble_new", "wronged")]
    assert lives.open["chapters"][2]["open"][0]["id"] == "trouble:4:x"  # what the last turn brought comes first


def test_only_what_the_ids_tie_belongs_and_two_things_with_no_link_make_two_chapters() -> None:
    lives = _following(_begun(), _hears(on=1), _trouble(MIRI, of="trouble:1:m", kind="short", about=""),
                       _begun("undertaking:1:1", MIRI, "trouble:1:m"), _hears("undertaking:1:1", 1, value=MIRI))
    lives.turn(_fails("undertaking:1:1", 3), on=3)
    assert lives.open["events"] == [] and len(lives.open["chapters"]) == 1  # hers is a story of its own
    lives.turn(_fails(on=4), c.CharacterChanged(npc_id=TOMAS, trait="warmth", was=3, now=2, day=4, because={
        "event": "robbed", "cause": "act:elsewhere", "of": ""}), on=4)
    assert lives.told[1:] == [[("plan", "failed")]]
    assert all(one["kind"] != "character" for one in lives.open["events"])


def test_a_road_ties_nothing_and_a_new_trouble_like_the_first_does() -> None:
    lives = Lives(_trouble(kind="short", about=""), _heard(kind="short"))
    lives.turn(follow=TOMAS)
    road = {"kind": "road", "id": "way:1"}
    lives.turn(c.TroubleSettled(trouble_id=OWES, how="answered", day=5, cause=road),
               _trouble(MIRI, of="trouble:5:m", kind="short", about="", since=5), on=5)
    assert [one["kind"] for one in lives.open["events"]] == ["trouble_over"]
    lives.turn(_trouble(of="trouble:9:t", kind="short", about="", since=9), on=9)
    assert [one["of"] for one in lives.open["events"]] == [OWES, "trouble:9:t"]


# -- the four uses of the hero's coin ---------------------------------------------------------------------------------------

def test_four_uses_of_the_hero_s_coin_leave_four_records_tied_to_the_same_trouble() -> None:
    seen = {}
    for name, coins in (("gift", 30), ("gift", 10), ("lend_for", 30), ("lend_for", 10)):
        lives = Lives(_trouble(total=30), _heard())
        lives.turn(follow=TOMAS)
        lives.document["simulation_state"].setdefault("relationship_state", {})[TOMAS] = {"trust": 80}
        made = giving.move(lives.sim, name, trouble_id=OWES, target=TOMAS, turn_key="t1", money=f"{coins} copper")
        lives.turn(*made.changes, on=4)
        story = lives.open or lives.book[B.OVER][-1]
        rows = story["chapters"][1]["told"] if lives.open and len(story["chapters"]) > 1 else \
            story["events"] or story["last"]["told"]
        seen[name, coins] = [(row["kind"], row["how"].split(":")[0], row["hero"].get("coins")) for row in rows]
        assert OWES in story["ids"]
    assert seen == {("gift", 30): [("trouble_over", "answered", 30)], ("gift", 10): [("coin", "gift", 10)],
                    ("lend_for", 30): [("loan", "made", 30), ("trouble_over", "answered", 30)],
                    ("lend_for", 10): [("loan", "made", 10)]}


# -- the end --------------------------------------------------------------------------------------------------------------

def test_it_is_over_with_the_news_that_nothing_is_open_and_does_not_open_on_the_same_again() -> None:
    lives = _following()
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="40 copper").changes,
               on=4)
    assert not lives.open
    [over] = lives.book[B.OVER]
    assert (over["end"], over["last"]["end"], over["chapters_told"]) == ("settled", "settled", 2)
    lives.turn(_trouble(of="trouble:9:t", kind="short", about="", since=9), _heard("trouble:9:t", kind="short", on=9),
               on=9)
    assert not lives.turn(on=10, follow=TOMAS)[B.OPEN]  # something else, and only after a while
    assert lives.turn(on=64, follow=TOMAS)[B.OPEN]["opened"]["id"] == "trouble:9:t"


def test_the_fifth_chapter_ends_it_and_only_new_news_of_it_lets_it_open_again() -> None:
    lives = _following()
    for turn in range(4):
        uid, day = f"undertaking:{turn}:7", 3 + 3 * turn
        lives.turn(_begun(uid), _hears(uid, day), _fails(uid, day), c.UndertakingEnded(undertaking_id=uid, day=day),
                   on=day)
    [over] = lives.book[B.OVER]
    assert not lives.open and (over["end"], over["last"]["n"]) == ("fifth", 5)
    assert not lives.turn(on=300, follow=TOMAS)[B.OPEN]
    lives.turn(_begun("undertaking:9:9"), _hears("undertaking:9:9", 301), _fails("undertaking:9:9", 301), on=301)
    assert lives.book[B.OVER][0]["again"]
    story = lives.turn(on=302, follow=TOMAS)[B.OPEN]
    assert story["opened"]["id"] == OWES and lives.told == [[("plan", "failed")]]
    assert lives.book[B.OVER] == []


def test_somebody_who_dies_or_leaves_ends_it_once_the_hero_knows() -> None:
    lives = _following()
    lives.turn(c.HomeMoved(npc_id=TOMAS, settlement="loc:elsewhere", from_settlement="loc:here", day=5, cause={}), on=5)
    assert lives.open and lives.turn(on=20)[B.OPEN]
    lives.turn(c.ChangesSeen(settlement="loc:here", day=21, seen=[{"npc_id": TOMAS, "what": "moved", "since": 5}]), on=21)
    assert lives.book[B.OVER][-1]["end"] == "moved"
    assert [one["learned"]["how"] for one in lives.book[B.OVER][-1]["last"]["told"]] == ["saw"]


def test_one_that_nothing_is_open_in_and_the_hero_never_heard_the_end_of_closes_after_a_month_and_tells_nothing() -> None:
    lives = _following()
    lives.turn(c.TroubleSettled(trouble_id=OWES, how="paid", day=5), on=5)
    lives.turn(on=34)
    assert lives.open
    lives.turn(on=35)
    last = lives.book[B.OVER][-1]["last"]
    assert (last["kind"], last["end"], last["told"], last["open"]) == ("closing", "quiet", [], [])


# -- aside, coming back, and what is kept ------------------------------------------------------------------------------------

def test_following_somebody_else_puts_it_aside_and_it_goes_on_from_there_with_what_was_learned() -> None:
    lives = _following(_begun(), _hears(on=1), _trouble(ORIK, of="trouble:1:o", kind="short", about=""),
                       _heard("trouble:1:o", ORIK, "short"))
    lives.turn(on=3, follow=ORIK)
    assert lives.open["npc_id"] == ORIK and [row["npc_id"] for row in lives.book[B.ASIDE]] == [TOMAS]
    lives.turn(_fails(on=5), on=5)
    assert len(lives.book[B.ASIDE][0]["chapters"]) == 1
    lives.turn(on=9, follow=TOMAS)
    assert lives.told == [[], [("plan", "failed")]] and [row["npc_id"] for row in lives.book[B.ASIDE]] == [ORIK]
    lives.turn(on=10, stop=True)
    assert not lives.open and len(lives.book[B.ASIDE]) == 2


def test_the_older_news_of_one_put_aside_is_folded_and_loses_no_deed() -> None:
    lives = _following()
    lives.turn(on=2, stop=True)
    for turn in range(5):
        uid, day = f"undertaking:{turn}:7", 3 + turn
        lives.turn(_begun(uid), _hears(uid, day), c.HeroPartChanged(undertaking_id=uid, part="taking_part", by=TOMAS,
                   day=day, did={"move": "turn"}), _fails(uid, day, "stopped", turned=TOMAS),
                   c.UndertakingEnded(undertaking_id=uid, day=day), on=day)
        if not lives.book[B.OPEN]:
            continue
        lives.turn(stop=True)  # what the hero does with him takes it up again
    [story] = lives.book[B.ASIDE]
    told = [one for row in story["chapters"] for one in row["told"]]
    plans = [one for event in [*told, *story["events"]] for one in event.get("parts") or [event] if one["kind"] == "plan"]
    assert len({one["of"] for one in plans}) == 5 and all(one["hero"]["caused"] == "turned" for one in plans)
    assert sum(event["kind"] != "fold" for event in story["events"]) <= B.UNTOLD_ASIDE


def test_moving_twice_while_the_hero_is_away_marks_only_what_they_were_shown() -> None:
    lives = _following()
    for day, start, to in ((5, "loc:here", "loc:one"), (9, "loc:one", "loc:two"), ):
        lives.turn(c.HomeMoved(npc_id=ELARA, settlement=to, from_settlement=start, day=day, cause={}), on=day)
    lives.turn(c.ChangesSeen(settlement="loc:here", day=30, seen=[{"npc_id": ELARA, "what": "moved", "since": 5}]), on=30)
    assert [(one["kind"], one["day"], one.get("to")) for one in lives.open["chapters"][1]["told"]] == [("home", 5, None)]
    assert [(one["kind"], one["day"]) for one in lives.open["events"]] == [("home", 9)]
    assert not lives.open["events"][0].get("learned")


def test_the_first_and_the_latest_of_what_was_not_heard_are_kept_and_one_let_go_comes_back_when_it_is_seen() -> None:
    lives = _following()
    for day in (5, 9, 14, 19):
        lives.turn(c.HomeMoved(npc_id=ELARA, settlement=f"loc:{day}", from_settlement="loc:x", day=day, cause={}), on=day)
    first, latest = lives.open["events"]
    assert (first["day"], latest["day"]) == (5, 19) and f"home:{ELARA}:moved:9" in latest["led"]
    lives.turn(c.ChangesSeen(settlement="loc:9", day=40, seen=[{"npc_id": ELARA, "what": "moved", "since": 14}]), on=40)
    [event] = lives.open["chapters"][1]["told"]
    assert (event["day"], event["learned"]["day"], event["cause"], event.get("to")) == (14, 40, {}, None)
    assert [one["day"] for one in lives.open["events"]] == [5, 19]


def test_a_story_of_years_keeps_only_so_much_of_what_nobody_told_the_hero() -> None:
    lives = _following()
    for day in range(2, 900, 6):
        of = f"trouble:{day}:{TOMAS}:0"
        lives.turn(_trouble(of=of, since=day), c.TroubleSettled(trouble_id=of, how="paid", day=day), on=day)
    assert len(lives.open["events"]) == B.UNHEARD_MOST and len(lives.open["chapters"]) == 1
    assert len(lives.open["ids"]) < 40 and len(json.dumps(lives.book)) < 40_000


@pytest.mark.parametrize("people", [4, 12])
def test_years_of_following_one_after_another_stay_under_the_limits_and_nothing_learned_is_lost(monkeypatch, people) -> None:
    met = [*sorted(ALL), *(f"npc:made-up-{one}" for one in range(people - len(ALL)))]
    monkeypatch.setattr(opening, "may", lambda simulation: set(met))
    lives = Lives()
    did: set[str] = set()
    told: set[str] = set()
    last = "nothing"

    def _note() -> None:
        for story in [*B.stories(lives.book), *lives.book[B.OVER]]:
            for row in [*story.get("chapters", []), story.get("last") or {}]:
                told.update(part["of"] for event in row.get("told", []) for part in event.get("parts") or [event])

    for day in range(2, 1000, 3):
        npc = met[day // 3 % people]
        of, uid = f"trouble:{day}:{npc}:0", f"undertaking:{day}:0"
        lives.turn(_trouble(npc, of=of, kind="short", about="", since=day), _heard(of, npc, "short", day, (last,)), on=day)
        _note()
        lives.turn(follow=npc)
        _note()
        lives.turn(_begun(uid, npc, of), _hears(uid, day, value=npc), _fails(uid, day), c.UndertakingEnded(
            undertaking_id=uid, day=day), c.TroubleSettled(trouble_id=of, how="paid", day=day), on=day + 1)
        if any(uid == event["of"] for story in B.stories(lives.book) for event in story["events"]):
            did.add(uid)
        last = of
        _note()
        assert len(lives.book[B.ASIDE]) <= B.ASIDE_MOST and len(lives.book[B.OVER]) <= B.OVER_MOST
        assert all(len(rows) <= B.DEEDS_EACH for rows in lives.book[B.DEEDS].values())
        for story in lives.book[B.ASIDE]:
            assert sum(bool(one.get("learned")) for one in story["events"]) <= B.UNTOLD_ASIDE + 1
    waiting = {part["of"] for story in B.stories(lives.book) for event in story["events"]
               for part in event.get("parts") or [event]}
    assert did and did <= told | waiting
    assert len(json.dumps(lives.book)) < 200_000


def test_groups_join_what_shares_a_cause_one_through_another() -> None:
    made = [events.event("plan", of, "failed", day, [TOMAS], ids, {}) for day, (of, ids) in enumerate(
        (("a", ["a", "x"]), ("b", ["b", "y"]), ("c", ["c", "x", "z"]), ("d", ["d", "z"])))]
    assert [[one["of"] for one in rows] for rows in ties.groups(made)] == [["a", "c", "d"], ["b"]]


def test_what_a_chapter_keeps_says_no_cause_the_hero_has_not_learned() -> None:
    made = events.event("home", ELARA, "moved", 4, [ELARA], [], {"kind": "plan", "id": "undertaking:9:9"})
    assert chapters.told_of(made)["cause"] == {} and chapters.told_of({**made, "cause_known": True})["cause"]


# -- a story about a wish (Q-1010) --------------------------------------------------------------------------------------------

WISH = f"aspiration:{TOMAS}:1"


def _wishing() -> Lives:
    """The hero knows what Tomas wants, and follows him for it."""
    lives = Lives(c.AspirationMoved(npc_id=TOMAS, id=WISH, wants="learn_trade", of={"trade": "smithing"},
                                    because={"author": "goal:1"}, turn="taken", day=1),
                  c.AspirationLearned(npc_id=TOMAS, aspiration_id=WISH, how="told", day=1))
    lives.turn(follow=TOMAS)
    assert lives.open["opened"]["kind"] == "wish"
    return lives


def test_a_wish_that_has_stood_still_for_a_month_takes_in_the_trouble_the_hero_hears_of() -> None:
    lives = _wishing()
    lives.turn(_trouble(since=10), on=10)
    lives.turn(_heard(on=12), on=12)
    lives.turn(on=30)
    assert len(lives.open["chapters"]) == 1 and OWES not in lives.open["ids"]
    lives.turn(on=31)
    assert lives.told[1:] == [[("trouble_new", "owes")]] and OWES in lives.open["ids"]
    assert [one["what"] for one in lives.open["chapters"][1]["open"]] == ["trouble", "wish"]
    lives.turn(on=90)
    assert len(lives.open["chapters"]) == 2  # taken in once
    lives.turn(_begun(), _hears(on=91), _fails(on=91), on=91)
    assert lives.told[2] == [("plan", "failed")]  # and what comes of it is the story's


def test_what_the_hero_does_about_another_trouble_of_theirs_brings_it_in_at_once() -> None:
    lives = _wishing()
    lives.turn(_trouble(since=10), _heard(on=10), on=10)
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="15 copper").changes,
               on=12)
    assert lives.told[1:] == [[("trouble_new", "owes"), ("coin", lives.open["chapters"][1]["told"][1]["how"])]]
    assert lives.open["chapters"][1]["told"][1]["sum"] == 15 and OWES in lives.open["ids"]
    lives = _wishing()  # and what covers it whole, with the trouble over the same day
    lives.turn(_trouble(since=10), _heard(on=10), on=10)
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="40 copper").changes,
               on=12)
    assert lives.told[1:] == [[("trouble_new", "owes"), ("trouble_over", "answered")]]
    lives = _wishing()  # a story put aside keeps it for when it is taken up
    lives.turn(_trouble(since=10), _heard(on=10), stop=True, on=10)
    lives.turn(*giving.move(lives.sim, "gift", trouble_id=OWES, target=TOMAS, turn_key="t1", money="15 copper").changes,
               on=12, opens=False)
    assert [one["kind"] for one in lives.book[B.ASIDE][0]["events"]] == ["trouble_new", "coin"]


def test_it_takes_in_nothing_the_hero_has_not_heard_and_a_story_about_a_trouble_takes_in_nothing() -> None:
    lives = _wishing()
    lives.turn(_trouble(since=10), on=10)
    lives.turn(on=80)
    assert len(lives.open["chapters"]) == 1
    lives = _following()
    lives.turn(_trouble(of="trouble:5:t", kind="wronged", about=ORIK, since=5),
               _heard("trouble:5:t", kind="wronged", on=5), on=5)
    lives.turn(on=80)
    assert len(lives.open["chapters"]) == 1
