"""What events make of people (docs/rpg/design/conduct-and-character.md, sections 6 and 7): what is noted of a turn, who
changes on a day and how rarely, what an author changes outright, and how who they are is read afterwards."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.character import author, day as D, events, now, table as T, telling
from app.apps.rpg.rules.dialogue import profiles as P
from app.apps.rpg.rules.undertakings import bent
from tests.unit.rpg.test_occupation import ELARA, ORIK, SQUARE, TOMAS
from tests.unit.rpg.test_story_quests import _document, _sim

DAY = 1440
PLAIN = {trait: 3 for trait in P.TRAITS}


def _apply(document: dict, changes: list) -> dict:
    return reduce(document, list(changes))[0]


def _world(day: int = 10, people_change: str = "usual", **temperament: int) -> dict:
    document = copy.deepcopy(_document())
    simulation = _sim(document)
    simulation["campaign_rules"]["settings"]["people_change"] = people_change
    simulation["environment"]["absolute_minutes"] = day * DAY + 600
    for npc in (ELARA, TOMAS, ORIK):
        simulation["world_model"]["npcs"][npc]["profile"] = {
            "temperament": {**PLAIN, **temperament}, "bio": "A person.", "leanings": {}}
    return document


def _noted(document: dict, *changes, before: dict | None = None, turn: str = "turn:1") -> c.CharacterNoted | None:
    made = events.noted(_sim(before or document), _sim(document), list(changes), turn_id=turn)
    assert len(made) <= 1
    return made[0] if made else None


def _kinds(note: c.CharacterNoted | None) -> list[tuple[str, str]]:
    return [(row["event"], row["person"]) for row in note.events] if note else []


def _event(event: str, person: str, *, on: int = 9, cause: str = "x", **more) -> dict:
    return {"id": f"{event}:{cause}:{person}", "person": person, "event": event, "cause": cause, "day": on,
            "learned": on, **more}


def _holding(document: dict, *rows: dict) -> dict:
    return _apply(document, [c.CharacterNoted(day=9, events=list(rows))])


def _always(monkeypatch, leaves: bool = True) -> None:
    monkeypatch.setattr(D, "_leaves_a_mark", lambda *_: leaves)


def _changed(made: list) -> list[tuple[str, str]]:
    return [(row.npc_id, row.because["event"]) for row in made if isinstance(row, c.CharacterChanged)]


def _news(document: dict, event: str = "killed", blamed: bool = True, tie: str = "parent") -> dict:
    _sim(document)["family"] = {**_sim(document).get("family", {}), "news": {"n:1": {
        "event": event, "about": TOMAS, "to": ELARA, "tie": tie, "blamed": blamed, "day": 8, "due": 10}}}
    return document


GRIEF = {"since": 10, "until": 40, "angry": True}


# -- what is noted --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("event", "blamed", "noted"), [("killed", True, T.KIN_KILLED), ("killed", False, T.KIN_DIED),
                                                        ("died", False, T.KIN_DIED)])
def test_a_death_is_noted_as_the_news_of_it_tells_it(event: str, blamed: bool, noted: str) -> None:
    note = _noted(_news(_world(), event, blamed), c.KinLearned(record_id="n:1", day=10, grief=GRIEF))
    [row] = note.events
    assert (row["event"], row["person"], row["of"], row["tie"], row["day"], row["learned"]) == (
        noted, ELARA, TOMAS, "child", 8, 10)


def test_news_that_never_reached_them_or_brought_no_grief_is_no_event() -> None:
    document = _news(_world())
    assert _noted(document, c.KinLearned(record_id="n:1", day=10)) is None
    assert _noted(document, c.KinLearned(record_id="n:1", day=10, delivered=False, grief=GRIEF)) is None


def test_an_event_is_noted_once_and_a_second_with_its_id_is_refused() -> None:
    document = _world()
    let_go = c.YieldedSettled(npc_id=ELARA)
    note = _noted(document, let_go, let_go)
    assert _kinds(note) == [(T.YIELDED, ELARA)]
    held = _apply(document, [note])
    assert _noted(held, let_go) is None
    with pytest.raises(ChangeRejected):
        _apply(held, [note])


def test_whoever_was_finished_or_taken_in_or_only_passes_through_is_not_let_go() -> None:
    document = _world()
    assert _noted(document, c.YieldedSettled(npc_id=ELARA, finished=True)) is None
    _sim(document)["world_model"]["npcs"][ELARA]["roams"] = True
    assert _noted(document, c.YieldedSettled(npc_id=ELARA)) is None


@pytest.mark.parametrize("mark", [{"settled": True}, {"stranger": True}, {"dead": True},
                                  {"born": {"day": 10 - 9 * 360, "exact": True}}])
def test_some_never_change(mark: dict) -> None:
    document = _world()
    _sim(document)["world_model"]["npcs"][ELARA].update(mark)
    assert _noted(document, c.YieldedSettled(npc_id=ELARA)) is None


def _act(kind: str = "theft", state: str = "unknown", band: str = "success", coins: int = 5, **more) -> dict:
    return {"id": "act:1", "kind": kind, "state": state, "band": band, "coins": coins, "victim": ELARA,
            "doers": [TOMAS], "place_id": SQUARE, "day": 10, "seen": [{"npc_id": ELARA}], **more}


def test_a_robbery_counts_when_its_victim_comes_to_know_of_it_and_only_once() -> None:
    document = _world()
    unknown = c.OtherActCommitted(act=_act())
    assert _kinds(_noted(document, unknown)) == []
    assert _kinds(_noted(document, c.OtherActCommitted(act=_act(state="reported")))) == [(T.ROBBED, ELARA)]
    after = _apply(document, [unknown])
    asked = c.OtherActMoved(act_id="act:1", done={ELARA: "asked"})
    reported = c.OtherActMoved(act_id="act:1", state="reported")
    assert _kinds(_noted(after, asked)) == _kinds(_noted(after, reported)) == [(T.ROBBED, ELARA)]
    known = _apply(document, [c.OtherActCommitted(act=_act(state="reported"))])
    assert _noted(known, asked) is None  # known of when the turn began


def test_a_sabotage_is_known_at_once_and_a_failed_act_is_none() -> None:
    document = _world()
    assert _kinds(_noted(document, c.OtherActCommitted(act=_act("sabotage", coins=0)))) == [(T.SPOILED, ELARA)]
    assert _noted(document, c.OtherActCommitted(act=_act("sabotage", band="failure"))) is None
    assert _kinds(_noted(document, c.OtherActCommitted(act=_act(state="reported", coins=0)))) == []


def test_a_wish_reached_or_given_up_is_noted_and_one_that_time_ended_is_not() -> None:
    document = _world()

    def moved(turn: str, state: str, **cause):
        return c.AspirationMoved(npc_id=ELARA, id="a:1", wants="trade", turn=turn, state=state, cause=cause, day=10)

    assert _kinds(_noted(document, moved("reached", "reached"))) == [(T.REACHED, ELARA)]
    assert _kinds(_noted(document, moved("given_up", "given_up"))) == [(T.GAVE_UP, ELARA)]
    assert _noted(document, moved("given_up", "given_up", passed=True)) is None


def test_a_quarrel_is_read_as_the_turn_began() -> None:
    before, after = _world(), _world()
    _sim(before)["undertakings"] = {"troubles": {"t:1": {"id": "t:1", "who": ELARA, "kind": "quarrel"},
                                                 "t:2": {"id": "t:2", "who": ELARA, "kind": "debt"}}}
    lapsed = [c.TroubleSettled(trouble_id=f"t:{n}", how="lapsed", day=10) for n in (1, 2)]
    assert _kinds(_noted(after, *lapsed, before=before)) == [(T.QUARREL, ELARA)]
    assert _noted(after, c.TroubleSettled(trouble_id="t:1", how="forgiven", day=10), before=before) is None


def test_nothing_is_noted_with_the_setting_off() -> None:
    assert _noted(_world(people_change="off"), c.YieldedSettled(npc_id=ELARA)) is None


# -- their own thefts -----------------------------------------------------------------------------------------------------

def _stole(number: int, on: int) -> c.OtherActCommitted:
    return c.OtherActCommitted(act={**_act(), "id": f"act:{number}", "day": on})


def _at(document: dict, day: int) -> dict:
    moved = copy.deepcopy(document)
    _sim(moved)["environment"]["absolute_minutes"] = day * DAY + 600
    return moved


def _crimes(document: dict) -> dict:
    return _sim(document).get("characters", {}).get("crimes", {}).get(TOMAS, {})


def _turn(document: dict, *changes) -> dict:
    note = _noted(document, *changes)
    return _apply(document, [note]) if note else document


def test_three_thefts_nobody_answered_for_make_one_event_and_are_used_up() -> None:
    document = _world()
    document = _turn(document, *(_stole(n, 10) for n in (1, 2, 3)))
    assert set(_crimes(document)["running"]) == {"act:1", "act:2", "act:3"}
    assert _crimes(_turn(_at(document, 39)))["running"]  # the thirty days aren't up
    document = _turn(_at(document, 40))
    assert _crimes(document) == {}
    assert [row["event"] for row in _sim(document)["characters"]["events"].values()] == [T.OWN_ACTS]


def test_an_arrest_strikes_off_the_theft_it_was_for_even_on_the_last_day() -> None:
    document = _turn(_world(), *(_stole(n, 10) for n in (1, 2, 3)))
    charged = c.OtherDoerMoved(act_id="act:2", npc_id=TOMAS, state="charged", day=40)
    document = _turn(_at(document, 40), charged)
    assert _crimes(document) == {"running": {}, "unanswered": 2}
    assert not _sim(document)["characters"].get("events")


def test_brought_in_alive_every_theft_still_running_goes() -> None:
    document = _turn(_world(), *(_stole(n, 10) for n in (1, 2)))
    assert _crimes(_turn(document, c.PersonDelivered(npc_id=TOMAS, law_id="law:x", alive=True))) == {}


def test_who_is_for_gain_already_turns_against_the_law() -> None:
    document = _holding(_world(), _event(T.OWN_ACTS, TOMAS))
    [change, _] = D.character_day(_sim(document), 10)
    assert (change.leaning, change.now) == ("gain", "for")
    _sim(document)["world_model"]["npcs"][TOMAS]["profile"]["leanings"] = {"gain": "for"}
    [change, _] = D.character_day(_sim(document), 10)
    assert (change.leaning, change.now) == ("law", "against")


# -- the day ---------------------------------------------------------------------------------------------------------------

def test_an_event_that_leaves_no_mark_is_looked_at_once(monkeypatch) -> None:
    _always(monkeypatch, False)
    document = _holding(_world(), _event(T.ROBBED, ELARA))
    made = D.character_day(_sim(document), 10)
    assert _changed(made) == [] and made[0].gone == [f"robbed:x:{ELARA}"]
    assert not _sim(_apply(document, made)).get("characters")


def test_the_graver_goes_first_and_the_rest_of_the_settlement_waits(monkeypatch) -> None:
    _always(monkeypatch)
    home = {npc: SQUARE for npc in (ELARA, TOMAS)}
    monkeypatch.setattr(now, "settlement_of", lambda _sim, npc: home.get(npc, ""))
    document = _holding(_world(), _event(T.QUARREL, ELARA, on=1), _event(T.KIN_DIED, TOMAS), _event(T.ROBBED, ORIK))
    made = D.character_day(_sim(document), 10)
    # Orik lives in no settlement: only their year holds
    assert sorted(_changed(made)) == sorted([(TOMAS, T.KIN_DIED), (ORIK, T.ROBBED)])
    document = _apply(document, made)
    assert _sim(document)["characters"]["events"][f"quarrel:x:{ELARA}"]["waits"] is True
    assert _changed(D.character_day(_sim(document), 11)) == []  # the same quarter
    monkeypatch.setattr(D, "_leaves_a_mark", lambda *_: False)  # one that waits isn't rolled for again
    assert _changed(D.character_day(_sim(document), 10 + 95)) == [(ELARA, T.QUARREL)]


def test_a_person_changes_once_in_a_year_and_one_event_waits_for_them(monkeypatch) -> None:
    _always(monkeypatch)
    monkeypatch.setattr(now, "settlement_of", lambda *_: "")
    document = _holding(_world(), _event(T.ROBBED, ELARA), _event(T.KIN_DIED, ELARA), _event(T.QUARREL, ELARA))
    made = D.character_day(_sim(document), 10)
    assert _changed(made) == [(ELARA, T.KIN_DIED)]
    document = _apply(document, made)
    assert set(_sim(document)["characters"]["events"]) == {f"robbed:x:{ELARA}"}  # the graver of the two left
    year = K.year_days(_sim(document))
    assert now.year_free(_sim(document), ELARA, 10 + year) and not now.year_free(_sim(document), ELARA, 9 + year)


def test_what_waits_is_dropped_after_180_days(monkeypatch) -> None:
    _always(monkeypatch)
    monkeypatch.setattr(now, "year_free", lambda *_: False)
    document = _holding(_world(), _event(T.ROBBED, ELARA))
    document = _apply(document, D.character_day(_sim(document), 10))
    assert D.character_day(_sim(document), 188) == []
    [note] = D.character_day(_sim(document), 189)
    assert note.gone == [f"robbed:x:{ELARA}"]


def test_what_would_change_nothing_uses_nothing(monkeypatch) -> None:
    _always(monkeypatch)
    document = _world(warmth=1, caution=5)  # neither of a death's two can move them
    document = _holding(document, _event(T.KIN_DIED, ELARA))
    made = D.character_day(_sim(document), 10)
    assert _changed(made) == [] and made[0].gone


def test_a_quarter_is_a_fourth_of_the_worlds_year_and_kept_with_it() -> None:
    simulation = _sim(_world())
    days = K.year_days(simulation)
    quarters = [now.quarter_of(simulation, day) for day in range(days)]
    assert len(set(quarters)) in (4, 5) and {quarter for _, quarter in quarters} == {0, 1, 2, 3}
    assert now.quarter_of(simulation, 0) != now.quarter_of(simulation, days)


def test_off_empties_what_was_held_and_keeps_what_has_changed(monkeypatch) -> None:
    document = _apply(_world(), [c.CharacterChanged(npc_id=ELARA, trait="warmth", was=3, now=2, day=9)])
    document = _holding(document, _event(T.ROBBED, ELARA))
    _sim(document)["campaign_rules"]["settings"]["people_change"] = "off"
    document = _apply(document, D.character_day(_sim(document), 10))
    assert not _sim(document)["characters"].get("events")
    assert P.profile_of(_sim(document), ELARA).trait("warmth") == 2


def test_how_often_an_event_leaves_a_mark() -> None:
    usual, rare = _sim(_world()), _sim(_world(people_change="rare"))

    def share(simulation: dict, **row) -> float:
        return sum(D._leaves_a_mark(simulation, f"e:{n}", row) for n in range(4000)) / 4000

    assert share(usual) == pytest.approx(0.25, abs=0.03) and share(usual, tie="child") == pytest.approx(0.5, abs=0.03)
    assert share(usual, tie="sibling") == pytest.approx(0.25, abs=0.03)
    assert share(rare) == pytest.approx(0.125, abs=0.03) and share(rare, tie="partner") == pytest.approx(0.25, abs=0.03)


# -- who they are now --------------------------------------------------------------------------------------------------------

def test_a_change_is_laid_over_the_profile_and_the_profile_is_left_alone() -> None:
    document = _world()
    held = copy.deepcopy(_sim(document)["world_model"]["npcs"][ELARA])
    _sim(document)["world_model"]["npcs"][ELARA]["profile"]["leanings"] = held["profile"]["leanings"] = {
        "law": "for", "honesty": "for", "loyalty": "for"}
    after = _sim(_apply(document, [
        c.CharacterChanged(npc_id=ELARA, trait="temper", was=3, now=4, day=9),
        c.CharacterChanged(npc_id=ELARA, leaning="mercy", was="", now="against", day=9)]))
    profile = P.profile_of(after, ELARA)
    assert profile.trait("temper") == 4
    assert profile.leanings == (("mercy", "against"), ("law", "for"), ("honesty", "for"))  # three at most
    assert after["world_model"]["npcs"][ELARA] == held
    assert P.at_first(after, ELARA).trait("temper") == 3


def test_a_leaning_never_turns_over_at_once_and_a_trait_keeps_within_its_bounds() -> None:
    profile = P.Profile(temperament={**PLAIN, "warmth": 1}, leanings=(("law", "for"),))
    assert now.result(profile, now.Move("law", stance="against")) == ("for", "")
    assert now.result(profile, now.Move("law", stance="for")) is None
    assert now.result(profile, now.Move("warmth", step=-1)) is None
    for wrong in ({"leaning": "law", "was": "for", "now": "against"}, {"trait": "warmth", "was": 5, "now": 6}):
        with pytest.raises(ChangeRejected):
            _apply(_world(), [c.CharacterChanged(npc_id=ELARA, **wrong)])


def test_someone_with_only_a_bent_changes_too_and_their_bent_stays_as_it_was() -> None:
    document = _world()
    del _sim(document)["world_model"]["npcs"][ELARA]["profile"]
    simulation = _sim(document)
    first = bent.bent_of(simulation, ELARA)
    trait = next(trait for trait in P.TRAITS if first.temperament[trait] < 5)
    change = now.made(simulation, ELARA, now.Move(trait, step=1), {"event": T.ROBBED}, 10)
    assert change.bent and change.now == first.temperament[trait] + 1
    after = _sim(_apply(document, [change]))
    assert P.profile_of(after, ELARA).trait(trait) == first.temperament[trait] + 1
    assert P.profile_of(after, ELARA).temperament == {**first.temperament, trait: first.temperament[trait] + 1}
    assert bent.bent_of(after, ELARA) == first and not after.get("undertakings", {}).get("bents")


# -- an author's word --------------------------------------------------------------------------------------------------------

def _authored(**effect) -> dict:
    document = _world()
    _sim(document)["world_model"]["fact_effects"] = [
        {"when": {"daughter_dead": True}, "character": {"npc": ELARA, **(effect or {"trait": "warmth", "delta": -1})}}]
    return document


def test_an_authors_effect_moves_them_once_while_its_condition_holds() -> None:
    from app.apps.rpg.rules.consequences import world_facts

    document = _authored()
    _sim(document)["world_model"]["npcs"][ELARA]["settled"] = True  # it's the author who speaks
    warmth: list[int] = []
    for turn in range(3):
        at_load = world_facts(_sim(document))
        if turn == 0:
            document = _apply(document, [c.FactSet(fact_id="daughter_dead", value=True)])
        document = _apply(document, author.written(_sim(document), at_load))
        warmth.append(P.profile_of(_sim(document), ELARA).trait("warmth"))
    assert warmth == [2, 2, 2]
    row = _sim(document)["characters"]
    assert "day" not in row["changed"][ELARA] and "quarters" not in row  # neither limit is used up
    assert author.written(_sim(document), None) == []  # no facts recorded at the load says nothing
    [again] = author.written(_sim(document), {})  # lapsed, and true again on a later turn: a new time
    assert again.now == 1


def test_two_effects_of_one_turn_see_each_other() -> None:
    document = _authored()
    _sim(document)["world_model"]["fact_effects"] *= 2
    document = _apply(document, [c.FactSet(fact_id="daughter_dead", value=True)])
    assert [change.now for change in author.written(_sim(document), {})] == [2, 1]


# -- how it is told ----------------------------------------------------------------------------------------------------------

def _told(*, spoken: bool = True, because: dict | None = None, **what) -> dict:
    return _sim(_apply(_world(), [c.CharacterChanged(
        npc_id=ELARA, because=because or {"event": T.KIN_DIED, "of": TOMAS, "tie": "child"}, day=9, spoken=spoken,
        **(what or {"trait": "warmth", "was": 3, "now": 2}))]))


def test_the_writer_is_told_in_words_and_never_the_leanings_name() -> None:
    simulation = _told()
    name = simulation["world_model"]["npcs"][TOMAS]["name"]
    line = telling.line(simulation, ELARA, [])
    assert line.startswith(f"Since their child {name} died they are slower to warm to anyone.") and "truer" in line
    line = telling.line(_told(leaning="mercy", was="", now="against", because={"event": T.ROBBED}), ELARA, [])
    assert "hard on those who do wrong" in line and "mercy" not in line


def test_a_reason_that_names_a_secret_stays_out_and_the_change_shows() -> None:
    simulation = _told()
    name = simulation["world_model"]["npcs"][TOMAS]["name"]
    line = telling.line(simulation, ELARA, [f"their child {name} died"])
    assert "slower to warm" in line and name not in line


def test_someone_the_hero_never_met_has_always_been_so() -> None:
    line = telling.line(_told(spoken=False), ELARA, [])
    assert line and "Since" not in line and "truer" not in line
    assert telling.line(_sim(_world()), ELARA, []) == ""


def test_the_card_says_so_once_the_hero_has_spoken_with_them_again() -> None:
    document = _apply(_world(), [c.CharacterChanged(npc_id=ELARA, trait="warmth", was=3, now=2, day=9, spoken=True)])
    assert telling.since(_sim(document), ELARA) == ""
    note = _noted(document, c.DialogueExchanged(npc_id=ELARA, player_line="Hello.", npc_line="Hm."))
    assert note.noticed == [ELARA]
    document = _apply(document, [note])
    assert telling.since(_sim(document), ELARA).startswith("Changed since ")
    assert _noted(document, c.DialogueExchanged(npc_id=ELARA, player_line="Hello.", npc_line="Hm.")) is None


# -- the turn that notes it ----------------------------------------------------------------------------------------------

def test_a_theft_of_the_heros_counts_when_its_victim_noticed_it() -> None:
    document = _world()

    def stole(*noticers: str, **more):
        return c.ActCommitted(**{"act_id": "act:h", "kind": "theft", "victim_id": ELARA, "value": 5, "day": 10,
                                 "decisions": [{"npc_id": npc, "decision": "report", "due": 0} for npc in noticers],
                                 **more})

    assert _kinds(_noted(document, stole(ELARA, TOMAS))) == [(T.ROBBED, ELARA)]
    assert _noted(document, stole(TOMAS)) is None
    assert _noted(document, stole(ELARA, outcome="failed")) is None


def test_out_of_the_cells_counts_once_a_day_and_only_when_nothing_holds_them() -> None:
    served = c.OtherDoerMoved(act_id="act:1", npc_id=TOMAS, state="served", day=10)
    document = _world()
    assert _kinds(_noted(document, served, served)) == [(T.CELLS, TOMAS)]
    _sim(document).setdefault("law", {})["delivered"] = {TOMAS: {"law_id": "law:1"}}
    assert _noted(document, served) is None


def test_the_turns_last_rule_reads_the_facts_the_load_recorded() -> None:
    from app.apps.rpg.session.turn.proposals import FoldRecord, fold_at_load, take_folded
    from app.apps.rpg.session.turn.consequences import _people_changed
    from app.apps.rpg.session.turn.turn_world import TurnWorld

    document = _authored(trait="warmth", delta=-1)
    fold_at_load("", document)
    at_load = take_folded().facts
    assert at_load is not None and take_folded().facts is None  # one record a turn
    assert not FoldRecord(facts=at_load)  # nothing folded in is still nothing
    after = _apply(document, [c.FactSet(fact_id="daughter_dead", value=True)])
    work = TurnWorld.of(after)
    made, _ = _people_changed(work, document, [], turn_id="turn:1", facts=at_load.first)
    assert [(change.npc_id, change.now) for change in made] == [(ELARA, 2)]
    assert P.profile_of(work.simulation, ELARA).trait("warmth") == 2
    assert _people_changed(TurnWorld.of(after), document, [], turn_id="turn:1", facts=None)[0] == []


# -- the authors' file ---------------------------------------------------------------------------------------------------

def test_the_worlds_form_names_the_same_traits_and_leanings_as_the_people() -> None:
    from typing import get_args

    from app.apps.rpg.genesis.worlds.world_play_sections import CharacterEffect

    fields = CharacterEffect.model_fields
    assert set(get_args(fields["trait"].annotation)) - {""} == set(P.TRAITS)
    assert set(get_args(fields["leaning"].annotation)) - {""} == set(P.LEANINGS)


@pytest.mark.parametrize("effect", [
    {"npc": ELARA}, {"npc": ELARA, "trait": "warmth"}, {"npc": ELARA, "trait": "warmth", "delta": 2},
    {"npc": ELARA, "trait": "warmth", "delta": 1, "leaning": "law", "stance": "for"},
    {"npc": ELARA, "leaning": "law"}, {"npc": ELARA, "leaning": "luck", "stance": "for"}])
def test_an_effect_is_one_step_of_one_thing(effect: dict) -> None:
    from pydantic import ValidationError

    from app.apps.rpg.genesis.worlds.world_play_sections import FactEffect

    with pytest.raises(ValidationError):
        FactEffect(when={"gate": "open"}, character=effect)


def test_an_effect_needs_its_condition_and_the_newest_file() -> None:
    from pydantic import ValidationError

    from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
    from app.apps.rpg.genesis.worlds.world_play_sections import FactEffect

    effect = {"npc": ELARA, "trait": "warmth", "delta": -1}
    with pytest.raises(ValidationError):
        FactEffect(character=effect)
    row = FactEffect(when={"gate": "open"}, character=effect).model_dump(mode="json", exclude_none=True)
    assert bundle_version({"canon": {"fact_effects": [row]}}) == 5
    assert bundle_version({"canon": {"fact_effects": [{"when": {"gate": "open"}, "character": "a baker"}]}}) == 2


# -- who writes it ---------------------------------------------------------------------------------------------------------

def test_each_part_of_the_record_is_written_by_one_change() -> None:
    from app.apps.rpg.foundation.state import character_book as B

    theft = c.CharacterTheft(npc_id=TOMAS, act_id="act:1", day=9)
    writes = [set(B.apply({}, change)) for change in (
        c.CharacterChanged(npc_id=ELARA, trait="warmth", was=3, now=2, day=9, uses=True, settlement=SQUARE, year=1,
                           quarter=0, swayed=True),
        c.CharacterNoted(day=9, events=[_event(T.ROBBED, ELARA)], thefts=[theft], noticed=[ELARA]),
        c.CompanionSaw(tallies=[c.CompanionTally(npc_id=TOMAS, scale="mercy", good=1)]))]
    assert writes == [{B.CHANGED, B.QUARTERS, B.SWAYED}, {B.EVENTS, B.CRIMES, B.NOTICED}, {B.SEEN}]


# -- where it is told ----------------------------------------------------------------------------------------------------

def test_what_has_become_of_them_reaches_their_line_their_small_talk_and_their_card() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import _like
    from app.apps.rpg.rules.chatter import how_they_speak
    from app.apps.rpg.rules.dialogue.plan import build_plan

    key = "what_has_become_of_them"
    plain, changed = _sim(_world()), _told()
    assert key not in build_plan(plain, ELARA, "Hello.", revision=1).context()
    assert key not in how_they_speak(plain, ELARA, TOMAS, [])
    assert "slower to warm" in build_plan(changed, ELARA, "Hello.", revision=1).context()[key]
    assert "slower to warm" in how_they_speak(changed, ELARA, TOMAS, [])[key]
    assert "changed" not in _like(changed, ELARA)["like"]  # not before the hero has spoken with them again
    noticed = _apply({**_world(), "simulation_state": changed}, [c.CharacterNoted(day=10, noticed=[ELARA])])
    assert _like(_sim(noticed), ELARA)["like"]["changed"].startswith("Changed since ")


def test_how_what_they_asked_came_out_is_truer_than_their_description() -> None:
    """The Vesper-9 playthrough: a week after her sister's account was settled, Ines told the hero of the debt as if
    no one had touched it. The facts their own finished quests set go to their lines."""
    from app.apps.rpg.rules.character.telling import line

    def told(status: str, giver: str = ELARA, known: bool = True) -> str:
        return line({**_sim(_world()),
                     "quest_state": {"quests": [{"quest_id": "quest:debt", "status": status, "giver_id": giver}]},
                     "world_facts": {"debt": {"value": "struck", "told": "The debt is struck off.", "known": known,
                                              "source": "quest:debt:tell", "value_order": 1}}}, ELARA, [])

    assert told("completed").startswith("The debt is struck off.") and "truer" in told("completed")
    assert told("active") == told("completed", giver=TOMAS) == told("completed", known=False) == ""
