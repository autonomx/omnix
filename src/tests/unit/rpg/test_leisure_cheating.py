"""Cheating at a game for coin (docs/rpg/design/leisure.md, section 2.5 and scenario 10)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import leisure
from app.apps.rpg.rules.crime import cheat, notice as N, record as R, steal as S
from app.apps.rpg.session.turn.consequences import turn_consequences
from tests.unit.rpg.crafts_world import balanced
from tests.unit.rpg.leisure_world import HORN, ORIK, TOVA, at, gaming_city

LAW = "faction:t:watch"
AWAY = {"hero": 2, "other": 12}  # the hero loses, were the throws to decide


def _sim(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["simulation_state"]


def _table(monkeypatch: pytest.MonkeyPatch, *, band: str, noticed: tuple[str, ...] = (), decision: str = "report_later",
           minute: int = 14 * 60) -> dict[str, Any]:
    """The hero with 500 copper, Orik with 6 to lose and Tova looking on; the check, the eyes and what they do given."""
    doc = at(gaming_city(copper=500), minute)
    simulation = _sim(doc)
    simulation.setdefault("leisure", {}).setdefault("purses", {})[ORIK] = {
        "day": leisure.today(simulation), "had": 6, "left": 6}
    monkeypatch.setattr(leisure, "_throw", lambda _s, _k, _g, _t, side: AWAY[side])
    monkeypatch.setattr(leisure, "lead", lambda *_: leisure.Edge(0, ""))
    monkeypatch.setattr(S, "_check", lambda *_a, **_k: (band, [], [f"You try to steal (Orik): d20, {band}."], ()))
    monkeypatch.setattr(N, "notices_in", lambda *_a, **_k: list(noticed))
    monkeypatch.setattr(N, "decide_in", lambda *_a, **_k: decision)
    monkeypatch.setattr(cheat.L, "law_at", lambda *_: LAW)
    return doc


def _cheat(doc: dict[str, Any], money: str = "") -> leisure.Played:
    done = leisure.play(_sim(doc), ORIK, game_words="bones", money=money or leisure.said(_sim(doc), 2), cheat=True,
                        turn_key="7")
    assert not done.refused, done.lines
    return done


def _of(done: Any, kind: str) -> list[Any]:
    return [one for one in (done if isinstance(done, list) else done.changes) if one.type == kind]


def _after(doc: dict[str, Any], done: leisure.Played) -> tuple[dict[str, Any], list[Any]]:
    after, _ = reduce(doc, done.changes)
    return turn_consequences(at(after, (leisure.now(_sim(doc)) + done.minutes) % 1440), list(done.changes))[:2]


ROWS = [  # band, who noticed, the sitting's result, the coin, the act's outcome and value
    ("strong", (), "won", 2, ("done", 2)), ("success", (), "won", 2, ("done", 2)),
    ("success", (TOVA,), "won", 2, ("done", 2)),
    ("success", (ORIK,), "void", 0, ("failed", 0)), ("cost", (ORIK, TOVA), "void", 0, ("failed", 0)),
    ("failure", (ORIK, TOVA), "void", 0, ("failed", 0)),
    ("cost", (), "lost", -2, None), ("cost", (TOVA,), "lost", -2, ("failed", 0)),
]


@pytest.mark.parametrize("band,noticed,result,coin,act", ROWS)
def test_what_happened_decides_the_act(monkeypatch, band, noticed, result, coin, act) -> None:
    doc = _table(monkeypatch, band=band, noticed=noticed)
    done = _cheat(doc)
    [played] = _of(done, "game_played")
    assert (played.result, played.cheat) == (result, band)
    assert done.minutes == (10 if result == "void" else 60) and played.minute == leisure.now(_sim(doc)) + done.minutes
    assert sum(one.delta_copper for one in _of(done, "purse_changed")) == coin
    acts = _of(done, "act_committed")
    if act is None:
        assert not acts
    else:
        [one] = acts
        assert (one.kind, one.outcome, one.value) == ("cheat", *act)
        assert one.minute == played.minute and one.day == played.minute // 1440
        assert [row["npc_id"] for row in one.decisions] == list(noticed)
        assert sum(row["quantity"] for row in one.taken) == act[1]
    after, _ = _after(doc, done)
    assert balanced(after)
    assert _sim(after)["leisure"]["sittings"][ORIK]["cheated"] is True
    assert set(_sim(after)["leisure"].get("barred", {})) == set(noticed)


def test_who_noticed_remembers_what_they_saw(monkeypatch) -> None:
    def told(band: str, noticed: tuple[str, ...]) -> dict[str, tuple[str, str]]:
        doc = _table(monkeypatch, band=band, noticed=noticed)
        after, changes = _after(doc, _cheat(doc))
        assert {one.npc_id: one.delta for one in _of(changes, "regard_changed") if one.reason == "crime:cheat"} == {
            who: -10 if who == ORIK else -5 for who in noticed}
        return {one.npc_id: (one.event, one.text) for one in _of(changes, "memory_noted") if "cheat" in one.event}

    tried = ("tried_to_cheat", "I saw the hero try to cheat Orik at a game.")
    assert told("success", ()) == {}
    assert told("success", (TOVA,)) == {TOVA: ("cheated", "I saw the hero cheat Orik at a game.")}
    assert told("failure", (ORIK, TOVA)) == {ORIK: ("tried_to_cheat", "The hero tried to cheat me at a game."), TOVA: tried}
    assert told("cost", (TOVA,)) == {TOVA: tried}


@pytest.mark.parametrize("band,noticed,word,heard", [
    ("success", (), True, False), ("success", (TOVA,), True, True), ("failure", (ORIK, TOVA), False, False),
    ("cost", (TOVA,), False, False)])
def test_word_of_it_is_what_somebody_saw_done(monkeypatch, band, noticed, word, heard) -> None:
    doc = _table(monkeypatch, band=band, noticed=noticed)
    _, changes = _after(doc, _cheat(doc))
    made = [one for one in _of(changes, "word_made") if one.word.get("act") == "cheated"]
    assert bool(made) is word
    if word:
        assert bool(made[0].word.get("witnesses") or _of(changes, "word_transmitted")) is heard


def test_conduct_counts_a_lie_and_no_theft(monkeypatch) -> None:
    for band, noticed, counted in (("success", (), True), ("failure", (ORIK,), True), ("cost", (), False)):
        doc = _table(monkeypatch, band=band, noticed=noticed)
        _, changes = _after(doc, _cheat(doc))
        kinds = {deed.kind for one in changes if one.type == "conduct_moved" for deed in one.deeds}
        assert ("deceived" in kinds) is counted and not kinds & {"stole", "tried_to_steal"}


def test_the_fine_is_two_meals_and_twice_the_coin() -> None:
    simulation = _sim(gaming_city())
    whole, base = R.fine_of(simulation, LAW, "cheat", 3)
    assert whole - base == 6 and base > 0
    assert R.fine_of(simulation, LAW, "pickpocket", 0)[1] > base and R.SEVERITY["cheat"] == 1


def test_a_guard_at_the_table_arrests_and_a_hot_one_goes_for_the_hero(monkeypatch) -> None:
    arrested = _cheat(_table(monkeypatch, band="failure", noticed=(ORIK, TOVA), decision="arrest"))
    assert arrested.arrest == {"law_id": LAW, "npc_ids": [ORIK, TOVA]} and not arrested.attacker
    assert _of(arrested, "offence_identified")
    fought = _cheat(_table(monkeypatch, band="failure", noticed=(ORIK,), decision="attack"))
    assert fought.attacker == ORIK and not fought.arrest


def test_hush_money_of_a_late_sitting_is_due_by_the_end_of_the_new_day(monkeypatch) -> None:
    monkeypatch.setattr(leisure, "not_with", lambda *_: "")
    doc = _table(monkeypatch, band="success", noticed=(TOVA,), decision="hush", minute=23 * 60 + 20)
    done, day = _cheat(doc), leisure.today(_sim(doc))
    [act], [asked], [played] = _of(done, "act_committed"), _of(done, "hush_asked"), _of(done, "game_played")
    assert (act.day, act.minute % 1440, played.day) == (day + 1, 20, day)
    assert act.decisions[0]["due"] == (day + 2) * 1440 and asked.due_day == day + 1


def test_a_second_cheat_with_the_same_person_that_day_is_refused(monkeypatch) -> None:
    doc = _table(monkeypatch, band="success")
    after, _ = _after(doc, _cheat(doc))
    again = leisure.play(_sim(after), ORIK, game_words="bones", money=leisure.said(_sim(after), 1), cheat=True, turn_key="8")
    assert again.refused and "already tried" in again.lines[0] and not any(ask.get("cheat") for ask in again.asks)
    assert not leisure.play(_sim(after), ORIK, game_words="bones", money=leisure.said(_sim(after), 1)).refused


def test_there_is_nothing_to_win_by_cheating_for_nothing(monkeypatch) -> None:
    doc = _table(monkeypatch, band="success")
    done = leisure.play(_sim(doc), ORIK, game_words="bones", cheat=True, turn_key="7")
    assert done.refused and "nothing to win" in done.lines[0]
    assert [bool(ask.get("cheat")) for ask in done.asks] == [True, False]


def test_who_noticed_plays_no_more_for_a_month(monkeypatch) -> None:
    doc = _table(monkeypatch, band="success", noticed=(TOVA,))
    after, _ = _after(doc, _cheat(doc))
    assert leisure.not_with(_sim(after), TOVA) and not leisure.not_with(_sim(after), ORIK)
    assert leisure.not_with(_sim(at(after, 14 * 60, days=29)), TOVA)
    assert not leisure.not_with(_sim(at(after, 14 * 60, days=30)), TOVA)


def test_others_notice_as_often_by_night_as_by_day(monkeypatch) -> None:
    def seen(minute: int) -> list[tuple[str, ...]]:
        doc = at(gaming_city(copper=500), minute)
        monkeypatch.setattr(S, "_check", lambda *_a, **_k: ("cost", [], [], ()))
        monkeypatch.setattr(N, "present", lambda _s, victim: N.Present(victim=victim, awake=(ORIK, TOVA)))
        return [cheat.attempt(_sim(doc), ORIK, turn_key=f"k{n}").noticed for n in range(60)]

    assert seen(14 * 60) == seen(23 * 60)


def test_the_opponent_never_sees_a_strong_one_and_always_a_failure(monkeypatch) -> None:
    doc = gaming_city(copper=500)
    for band, sees in (("strong", False), ("failure", True)):
        monkeypatch.setattr(S, "_check", lambda *_a, _band=band, **_k: (_band, [], [], ()))
        assert all(cheat.attempt(_sim(doc), ORIK, turn_key=f"k{n}").caught is sees for n in range(40))


def test_the_check_is_a_pockets_and_leaves_the_days_try_at_the_purse() -> None:
    doc = gaming_city(copper=500)
    done = leisure.play(_sim(doc), ORIK, game_words="bones", money=leisure.said(_sim(doc), 1), cheat=True, turn_key="7")
    if done.refused:  # they brought nothing: the check itself is what is looked at
        pytest.fail(done.lines[0])
    assert done.rolls[0]["label"].startswith("Cheat") and not _of(done, "pocket_tried")
    assert any(line.startswith("You try to cheat") for line in done.lines)


def test_a_cheat_taken_back_and_tried_again_goes_the_same_way() -> None:
    doc = gaming_city(copper=500)

    def tried(turn: str) -> Any:
        return leisure.play(_sim(doc), ORIK, game_words="bones", money=leisure.said(_sim(doc), 1), cheat=True, turn_key=turn)

    first = tried("0")
    for turn in map(str, range(1, 30)):
        again = tried(turn)
        assert (again.lines, again.rolls, again.minutes) == (first.lines, first.rolls, first.minutes)


def test_in_disguise_the_act_is_the_looks(monkeypatch) -> None:
    from app.apps.rpg.rules.intrigue import marks

    guise = {"look": "a hood", "name": "Wren"}
    monkeypatch.setattr(marks, "marked", lambda _s, act: act.model_copy(update={"guise": guise}))
    [act] = _of(_cheat(_table(monkeypatch, band="success", noticed=(TOVA,))), "act_committed")
    assert act.guise == guise


def test_the_menu_keeps_cheating_apart(monkeypatch) -> None:
    from app.apps.rpg.edge.api.payloads.games_view import games_view

    doc = _table(monkeypatch, band="success")
    person = next(row for row in games_view(doc)["people"] if row["npc_id"] == ORIK)
    game = person["games"][0]
    assert all("cheat" not in row["card"]["slots"] or not row["card"]["slots"]["cheat"] for row in game["stakes"])
    assert game["cheats"] and all(row["card"]["slots"]["cheat"] is True and "cheat" in row["command"] for row in game["cheats"])
    after, _ = _after(doc, _cheat(doc))
    person = next(row for row in games_view(after)["people"] if row["npc_id"] == ORIK)
    assert person["games"][0]["stakes"] and not person["games"][0]["cheats"]


@pytest.mark.parametrize("text,refused", [
    ("Orik catches you palming a die.", True), ("Tova saw you cheat.", True), ("Orik accuses you of it.", True),
    ("Nobody saw you cheat.", False), ("Orik frowns at the dice and pays.", False),
    ("If anybody caught you cheating, it would go badly.", False)])
def test_a_cheat_nobody_noticed_is_not_told_as_seen(monkeypatch, text, refused) -> None:
    from app.apps.rpg.rules import leisure_claims as K

    doc = _table(monkeypatch, band="success")
    done, known = _cheat(doc), K.facts(_sim(doc))
    assert (K.SAYS[K.SEEN] in K.claimed(text, known, done.lines)) is refused
    seen = _cheat(_table(monkeypatch, band="failure", noticed=(ORIK,)))
    assert K.SAYS[K.SEEN] not in K.claimed(text, known, seen.lines)
    assert K.claimed("You win the game.", known, seen.lines) == [K.SAYS[K.WON]]


def test_the_place_is_where_they_sit(monkeypatch) -> None:
    [act] = _of(_cheat(_table(monkeypatch, band="failure", noticed=(ORIK,))), "act_committed")
    assert act.place_id == HORN and act.victim_id == ORIK
