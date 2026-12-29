"""World facts that wait (docs/rpg/design/delayed-consequences.md, step 1): written down by a deed, landing on their
own day, the newest deed winning; what the hero knows of a fact against what is so; what a landing leads to, tells and
leaves behind; and what a world may write. Whole turns are in the playthrough suite (test_later_facts.py there)."""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state import changes as c, facts_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.game_master import direction_call
from app.apps.rpg.rules import chronicle, consequences, later
from app.apps.rpg.rules.quest.story import public_change
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.rules.word import records, telling
from app.apps.rpg.foundation.state import word_book as words
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.consequence_steps import STEPS
from app.apps.rpg.session.turn.turn_world import facts_lead_on
from app.apps.rpg.session.turn.world_tick import world_tick
from app.apps.rpg.session.upgrades.empty_parts import EMPTY_PARTS

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
GROVE, VILLAGE, VALECOURT = ("location:aurelia:arrival-grove", "location:aurelia:starfall-village",
                             "location:aurelia:valecourt")
QUEST, STEP = "quest:barge", "quest:barge:sell"
LIORA, RHEA = "npc:liora-fen", "npc:captain-rhea-sunward"
CROWN = "faction:crown"
DAY = 1440


def _row(row_id: str, value="dear", days=7, *, fact: str = "bread", **more) -> dict:
    return {"id": row_id, "fact": fact, "value": value, "after_days": days, "told": f"Bread is {value}.",
            "told_at": [VILLAGE], "because": "You let the barge go.", **more}


def _document(sets: list[dict], effects: list[dict] = (), routines: list[dict] = ()) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = document["simulation_state"]["world_model"]
    world["quests"] = {QUEST: {"id": QUEST, "title": "The Barge", "steps": [
        {"id": "sell", "summary": "Decide", "any_of": [{"all_of": [{"talk": LIORA}], "sets": sets},
                                                       {"all_of": [{"talk": LIORA}], "sets": [
                                                           {"fact": "barge", "value": "through", "told": "It is through."}]}]}]}}
    world["fact_effects"], world["routines"] = list(effects), list(routines)
    world["groups"] = {CROWN: {"name": "The Crown"}}
    world["group_members"] = [{"group_id": CROWN, "members": ["npc:princess"]}]
    return document


def _fold(document: dict, changes: list) -> dict:
    return reduce(document, changes)[0]


def _deed(document: dict, way: int = 0) -> tuple[dict, list, list[str]]:
    made, lines = consequences.turn_facts(document["simulation_state"], [
        c.QuestStepCompleted(quest_id=QUEST, stage=1, step_id="sell", branch=way)])
    return _fold(document, made), made, lines


def _days(document: dict, days: int = 1, **more) -> tuple[dict, list, list[str]]:
    """The world's days, each its own turn of 24 hours, with the turn's last pass."""
    made, lines = [], []
    for _ in range(days):
        facts = later.FactPass(document["simulation_state"])
        changes, _, said = world_tick(document, minutes=DAY, turn_key="t", facts=facts, **more)
        document = _fold(document, changes)
        led, told = facts_lead_on(facts, document["simulation_state"])
        document = _fold(document, led)
        made, lines = [*made, *changes, *led], [*lines, *said, *told]
    return document, made, lines


def _fact(document: dict, fact: str = "bread") -> dict:
    return dict((document["simulation_state"].get("world_facts") or {}).get(fact) or {})


def _waiting(document: dict) -> list[str]:
    return [identity for identity, _ in later.rows_waiting(document["simulation_state"])]


def _set(document: dict, value, *, fact: str = "bread", source: str = "quest:other", known: bool = False,
         told: str = "") -> dict:
    return _fold(document, later.write(document["simulation_state"], fact, value, source=source, known=known,
                                       told=told)[0])


def _settled(made: list) -> list[tuple[str, str, str]]:
    return [(change.row_id, change.outcome, change.reason) for change in made if isinstance(change, c.LaterFactSettled)]


# -- waiting and landing --------------------------------------------------------------------------------------------


def test_a_row_waits_its_days_then_lands_with_its_word_and_what_it_leads_to() -> None:
    effect = {"when": {"bread": "dear"}, "standing": {"group": CROWN, "delta": -30}}
    document, made, lines = _deed(_document([_row("dear", hint="The baker counts sacks.")], [effect]))
    assert [type(change) for change in made] == [c.LaterFactSet] and lines == ["The baker counts sacks."]
    assert made[0].row_id == f"{STEP}#dear" and made[0].due == 7
    document, made, _ = _days(document, 6)
    assert not _fact(document) and _waiting(document) == [f"{STEP}#dear"]
    document, made, _ = _days(document)
    row = _fact(document)
    assert (row["value"], row["known"], row["order"], row["value_order"]) == ("dear", False, 1, 1)
    assert not _waiting(document) and _settled(made) == [(f"{STEP}#dear", "landed", "")]
    assert document["simulation_state"]["group_standing"] == {CROWN: -30}
    assert consequences.what_has_changed(document["simulation_state"]) == []  # told in the village; the hero is not
    word = words.word(document["simulation_state"], f"later:{STEP}#dear")
    assert word["text"] == "Bread is dear." and not words.heard(document["simulation_state"], word["id"])
    # its age is the talk's: "They are saying you killed... (yesterday)" dated a killing of six days ago to yesterday
    assert telling.line(document["simulation_state"], word, {"band": "here"}, settlement=VILLAGE, day=word["day"] + 1
                        ).startswith("Bread is dear (the talk began yesterday")
    assert "let the barge go" not in json.dumps([change.model_dump(mode="json") for change in made
                                                 if isinstance(change, c.WordMade)])


def test_the_draw_is_the_campaigns_and_each_rows_own() -> None:
    document = _document([_row("a", days=[1, 60]), _row("b", days=[1, 60], fact="rope")])
    first = [change.due for change in _deed(document)[1]]
    assert first == [change.due for change in _deed(document)[1]]
    assert first[0] != first[1] and all(1 <= due <= 60 for due in first)


def test_a_second_go_of_the_same_deed_makes_no_second_row_even_after_it_landed() -> None:
    document, made, _ = _deed(_document([_row("dear", days=1)]))
    assert _deed(document)[1] == []
    again = _fold(document, made)
    assert again["simulation_state"]["later_facts"] == document["simulation_state"]["later_facts"]
    document, _, _ = _days(document)
    assert _deed(document)[1] == [] and _waiting(_fold(document, made)) == []


def test_unless_stops_a_row_and_every_later_one_of_its_source_about_the_fact() -> None:
    sets = [_row("dear", unless={"barge": "through"}), _row("usual", "usual", 20), _row("cheap", "cheap", 40),
            _row("rope", "scarce", 9, fact="rope")]
    document = _set(_deed(_document(sets))[0], "through", fact="barge")
    document, made, _ = _days(document, 7)
    assert _settled(made)[0] == (f"{STEP}#dear", "dropped", "unless")
    assert {row[0] for row in _settled(made)} == {f"{STEP}#dear", f"{STEP}#usual", f"{STEP}#cheap"}
    assert _waiting(document) == [f"{STEP}#rope"] and not _fact(document)
    assert not any(isinstance(change, c.WordMade) and change.word["id"].startswith("later:") for change in made)


def test_unless_is_judged_only_as_the_day_begins() -> None:
    document, _, _ = _deed(_document([_row("dear", unless={"barge": "through"})]))
    document, _, _ = _days(_set(document, "through", fact="barge"), 5)
    document, _, _ = _days(_set(document, "sunk", fact="barge"), 2)
    assert _fact(document)["value"] == "dear"


def test_two_rows_due_on_one_day_the_older_lands_when_unless_stops_the_newer() -> None:
    document = _deed(_document([_row("dear", days=3)]))[0]
    newer = later.sort_rows(document["simulation_state"], [_row("cheap", "cheap", 3, unless={"barge": "through"})],
                            source="quest:other", known=True)[0]
    document = _set(_fold(document, newer), "through", fact="barge")
    document, made, _ = _days(document, 3)
    assert _settled(made) == [("quest:other#cheap", "dropped", "unless"), (f"{STEP}#dear", "landed", "")]
    assert _fact(document)["value"] == "dear"


def test_the_newest_deed_wins_whenever_it_lands() -> None:
    document = _deed(_document([_row("dear", days=5)]))[0]
    newer = later.sort_rows(document["simulation_state"], [_row("cheap", "cheap", 3)], source="quest:other", known=True)[0]
    document, made, _ = _days(_fold(document, newer), 5)
    assert _settled(made) == [("quest:other#cheap", "landed", ""), (f"{STEP}#dear", "dropped", "a newer deed")]
    assert _fact(document)["value"] == "cheap"


@pytest.mark.parametrize("source", ["quest:other", "beat:npc:x:g:b", "arc:thread"])
def test_a_write_of_the_value_that_holds_moves_only_the_number_and_stops_an_older_deeds_row(source: str) -> None:
    document = _set(_document([_row("usual", "usual", 3)]), "dear", source="quest:first", told="Bread is dear.")
    before = _fact(document)
    document = _set(_deed(document)[0], "dear", source=source)
    after = _fact(document)
    assert after == {**before, "order": after["order"]} and after["order"] > before["order"]
    assert after["source"] == "quest:first"
    document, made, _ = _days(document, 3)
    assert _settled(made) == [(f"{STEP}#usual", "dropped", "a newer deed")] and _fact(document)["value"] == "dear"


def test_needs_alive_drops_a_row_whose_person_died() -> None:
    document = _deed(_document([_row("dear", days=2, needs_alive=RHEA)]))[0]
    document["simulation_state"]["world_model"]["npcs"][RHEA]["dead"] = True
    assert _settled(_days(document, 2)[1]) == [(f"{STEP}#dear", "dropped", "needs_alive")]
    alive = _deed(_document([_row("dear", days=2, needs_alive=RHEA)]))[0]
    assert _fact(_days(alive, 2)[0])["value"] == "dear"


def test_one_that_is_told_to_the_hero_is_known_on_its_day_with_its_cause() -> None:
    document = _deed(_document([_row("dear", days=2, told_at="hero")]))[0]
    knew = facts_book.facts_as_known(document["simulation_state"].get("world_facts"))
    document, made, lines = _days(document, 2)
    assert "Bread is dear." in lines
    assert consequences.what_has_changed(document["simulation_state"]) == ["Bread is dear. You let the barge go."]
    assert later.causes_learned(document["simulation_state"], knew) == ["You know why: You let the barge go."]
    assert not any(isinstance(change, c.WordMade) and change.word["id"].startswith("later:") for change in made)


def test_a_landing_told_where_the_hero_stands_is_heard_there_and_not_on_the_road() -> None:
    document = _deed(_document([_row("dear", days=1, told_at=[GROVE])]))[0]
    here, _, lines = _days(document)
    assert _fact(here)["known"] is True and "Bread is dear." in lines
    away, _, lines = _days(document, on_road=2 * DAY)
    assert _fact(away)["known"] is False and "Bread is dear." not in lines


def test_a_silent_row_lands_with_no_line_word_or_entry_and_leaves_what_the_hero_knew() -> None:
    silent = {"id": "dear", "fact": "bread", "value": "dear", "after_days": 1, "silent": True}
    document = _set(_document([silent]), "usual", known=True, told="Bread is a copper.")
    before = _deed(document)[0]
    document, made, lines = _days(before)
    assert _fact(document)["value"] == "dear" and _fact(document)["told"] == ""
    assert consequences.what_has_changed(document["simulation_state"]) == ["Bread is a copper."]
    assert not any("later:" in str(change.word["id"]) for change in made if isinstance(change, c.WordMade))
    assert not [row for row in chronicle.select(before["simulation_state"], document["simulation_state"], made,
                                                seen_taken=True) if "bread" in row["text"].lower()]


# -- what the hero knows ----------------------------------------------------------------------------------------------


def _hears(document: dict, word_id: str, day: int = 30) -> dict:
    simulation = document["simulation_state"]
    return _fold(document, records.hear(simulation, words.word(simulation, word_id), settlement=VILLAGE, day=day,
                                        how="asked")[0])


def _why(before: dict, after: dict) -> list[str]:
    """The causes a turn that made ``after`` of ``before`` tells the hero."""
    return later.causes_learned(after["simulation_state"], later.FactPass(before["simulation_state"]).knew)


def test_a_cause_is_told_when_the_hero_comes_to_know_the_fact_and_not_when_they_hear_of_it_again() -> None:
    document, word_id = _days(_deed(_document([_row("dear", days=1)]))[0])[0], f"later:{STEP}#dear"
    first = _hears(document, word_id)
    assert _why(document, first) == ["You know why: You let the barge go."]
    knew = later.FactPass(document["simulation_state"]).knew
    assert later.causes_learned(first["simulation_state"], knew, ["The rain eases."]) == [
        "Bread is dear. You know why: You let the barge go."]  # learned from talk nearby: the turn's lines don't say it
    assert later.causes_learned(first["simulation_state"], knew, ["Word comes: Bread is dear."]) == [
        "You know why: You let the barge go."]
    # The turn's other news doesn't come between the two (the Hollowmere playtest).
    causes = later.causes_learned(first["simulation_state"], knew, ["Bread is dear."])
    assert later.beside_their_news(["You sleep.", "Bread is dear.", "You pay a wage."], ["Word comes: war.", *causes]) == [
        ["You sleep.", "Bread is dear.", *causes, "You pay a wage."], ["Word comes: war."]]
    # Told as the world went on, before what the turn led to (a night's sleep): it was said twice, once more with its cause.
    turn = SimpleNamespace(now=first["simulation_state"], told=["Bread is dear."],
                           work=SimpleNamespace(facts=SimpleNamespace(knew=knew), lines=[]))
    assert next(step for step in STEPS if step.name == "causes").run(turn) == ([], ["You know why: You let the barge go."])
    # The same news from someone nearer, better told: heard again, and nothing new to know.
    again = _fold(first, [c.WordHeard(word_id=word_id, band="here", named=True, day=31, settlement=VALECOURT),
                          c.FactLearned(fact_id="bread", word_id=word_id)])
    assert _why(first, again) == []


def test_old_news_of_a_fact_the_hero_knows_better_tells_no_cause() -> None:
    document, word_id = _days(_deed(_document([_row("dear", days=1)]))[0])[0], f"later:{STEP}#dear"
    document = _fold(document, [c.FactSet(fact_id="bread", value="usual", source="quest:other", known=True,
                                          told="Bread is usual.", because="The charter ran out.")])
    assert _why(document, _hears(document, word_id)) == []
    assert _why(document, _set(document, "cheap")) == []  # changed again, and the hero has not heard


def _journal(document: dict) -> list[str]:
    return consequences.what_has_changed(document["simulation_state"])


def _landed(document: dict, value: str, row_id: str) -> dict:
    """A deed's row about bread, landed a day later, told in the village."""
    rows = [_row(row_id, value, 1, because="")]
    changes, _ = later.sort_rows(document["simulation_state"], rows, source="quest:deed", known=True)
    return _days(_fold(document, changes))[0]


def test_the_journal_keeps_what_the_hero_knew_until_word_of_the_change_comes() -> None:
    document = _set(_document([]), "dear", known=True, told="Bread is dear.")
    document = _landed(document, "usual", "back")
    assert _journal(document) == ["Bread is dear."] and _fact(document)["heard"]["value"] == "dear"
    document = _hears(document, "later:quest:deed#back")
    assert _journal(document) == ["Bread is usual."] and "heard" not in _fact(document)


def test_an_old_word_never_replaces_a_newer_one_and_a_word_still_true_teaches() -> None:
    document = _landed(_landed(_document([]), "dear", "up"), "usual", "down")
    newest_first = _hears(_hears(document, "later:quest:deed#down"), "later:quest:deed#up")
    assert _journal(newest_first) == ["Bread is usual."]
    oldest = _hears(document, "later:quest:deed#up")
    assert _journal(oldest) == ["Bread is dear."]  # what they were told, not what is so
    assert not facts_book.known_as_it_is(_fact(oldest))
    # `dear` holds again by a third deed: the first word of it does not make the hero know that
    again = _hears(_landed(document, "dear", "again"), "later:quest:deed#up")
    assert not facts_book.known_as_it_is(_fact(again))
    # a claim since the word was made changes nothing it says
    claimed = _hears(_set(_landed(_document([]), "dear", "up"), "dear", source="quest:claim"), "later:quest:deed#up")
    assert facts_book.known_as_it_is(_fact(claimed))


def test_a_claim_by_the_hero_teaches_what_they_had_not_heard_and_counts_its_word_as_heard() -> None:
    document = _landed(_document([]), "dear", "up")
    before = document["simulation_state"]
    changes, lines = later.write(before, "bread", "dear", source=QUEST, told="You see why bread is dear.")
    document = _fold(document, changes)
    assert lines == ["Bread is dear."] and _journal(document) == ["Bread is dear."]
    assert words.heard(document["simulation_state"], "later:quest:deed#up")
    assert later.write(document["simulation_state"], "bread", "dear", source=QUEST, told="Again.")[1] == []


def test_a_claim_after_an_unheard_change_makes_the_hero_know_it_and_fires_nothing() -> None:
    effect = {"when": {"guild": "hostile"}, "standing": {"group": CROWN, "delta": -30}}
    document = _document([], [effect])
    document = _set(document, "friendly", fact="guild", known=True, told="The guild likes you.")
    document = _set(document, "hostile", fact="guild")  # silently
    assert _journal(document) == ["The guild likes you."]
    facts = later.FactPass(document["simulation_state"])
    changes, lines = later.write(document["simulation_state"], "guild", "hostile", source=QUEST, told="The guild hates you.")
    document = _fold(document, changes)
    facts.note(changes)
    assert lines == ["The guild hates you."] == _journal(document)
    assert facts_lead_on(facts, document["simulation_state"]) == ([], [])


def test_a_landings_word_is_kept_while_it_is_still_true_and_unheard() -> None:
    document = _landed(_landed(_landed(_document([]), "usual", "one"), "dear", "two"), "usual", "three")
    document, _, _ = _days(document, 95)
    left = [word_id for word_id in words.words(document["simulation_state"]) if word_id.startswith("later:")]
    assert left == ["later:quest:deed#three"]


# -- the day's order ---------------------------------------------------------------------------------------------------


def _beat(beat_id: str, **more) -> dict:
    return {"id": beat_id, "chance": 1.0, "told_at": [VILLAGE], "rumour": f"Word of {beat_id}.", **more}


def _goal(npc: str, beats: list[dict]) -> dict:
    return {"npc_id": npc, "goals": [{"goal_id": "g", "summary": "something", "beats": beats}]}


def test_two_beats_that_change_one_fact_on_one_day_both_count() -> None:
    effects = [{"when": {"mood": "angry"}, "standing": {"group": CROWN, "delta": -30}},
               {"when": {"mood": "calm"}, "standing": {"group": CROWN, "delta": 10}}]
    routines = [_goal(RHEA, [_beat("stirs", sets=[{"fact": "mood", "value": "angry"}])]),
                _goal(LIORA, [_beat("soothes", sets=[{"fact": "mood", "value": "calm"}])])]
    document, made, _ = _days(_document([], effects, routines))
    assert [change.value for change in made if isinstance(change, c.FactSet)] == ["angry", "calm"]
    assert [change.delta for change in made if isinstance(change, c.StandingChanged)] == [-30, 10]
    assert _fact(document, "mood")["value"] == "calm"


def _in_one_pass(document: dict, *values: str, known: bool = False, fact: str = "mood", told: str = ""
                 ) -> tuple[dict, list, list[str]]:
    """The values written one after another with a single pass at the end, as in a turn's deeds."""
    facts = later.FactPass(document["simulation_state"])
    for value in values:
        made, _ = later.write(document["simulation_state"], fact, value, source=QUEST, known=known, told=told)
        document = _fold(document, made)
        facts.note(made)
    led, lines = facts_lead_on(facts, document["simulation_state"])
    document = _fold(document, led)
    facts.note(led)
    assert facts_lead_on(facts, document["simulation_state"]) == ([], [])  # once
    return document, led, lines


def _standings(made: list) -> list[int]:
    return [change.delta for change in made if isinstance(change, c.StandingChanged)]


def test_a_fact_that_changes_and_changes_back_between_two_passes_leads_to_both() -> None:
    effects = [{"when": {"mood": "angry"}, "standing": {"group": CROWN, "delta": -30}, "told": "They glare."},
               {"when": {"mood": "calm"}, "standing": {"group": CROWN, "delta": 10}, "told": "They nod."}]
    calm = _set(_document([], effects), "calm", fact="mood")
    document, made, lines = _in_one_pass(calm, "angry", "calm")
    assert _standings(made) == [-30, 10] and lines == []  # the hero knows of neither
    assert document["simulation_state"]["group_standing"] == {CROWN: -20}
    _, made, lines = _in_one_pass(calm, "angry", "calm", known=True)
    assert _standings(made) == [-30, 10]
    assert [line for line in lines if line.startswith("They")] == ["They glare.", "They nod."]
    assert _standings(_in_one_pass(calm, "angry", "calm", "angry")[1]) == [-30, 10, -30]
    assert _standings(_in_one_pass(calm, "angry", "angry")[1]) == [-30]  # written again, changed once


def test_a_copied_pass_knows_what_the_hero_knew() -> None:
    """A turn that may be played again plays on a copy of the pass (disease-and-medicine.md, 3): what the hero knew of
    a fact before the turn changed it goes with it."""
    effects = [{"when": {"mood": "angry", "gate": "shut"}, "standing": {"group": CROWN, "delta": -30},
                "told": "They glare over the wall."}]
    document = _set(_set(_document([], effects), "shut", fact="gate", known=True), "calm", fact="mood", known=True)
    told = []
    for facts in (whole := later.FactPass(document["simulation_state"]), whole.copy()):
        played = document
        for fact, value in (("mood", "angry"), ("mood", "calm"), ("gate", "open")):
            made, _ = later.write(played["simulation_state"], fact, value, source=QUEST, known=True)
            played = _fold(played, made)
            facts.note(made)
        told.append(facts_lead_on(facts, played["simulation_state"])[1])
    assert "They glare over the wall." in told[0] and told[1] == told[0]


def test_a_quest_opened_by_the_first_value_is_closed_by_the_second() -> None:
    effects = [{"when": {"mood": "angry"}, "quest": {"opens": "quest:amends"}},
               {"when": {"mood": "calm"}, "quest": {"closes": "quest:amends"}}]
    document = _document([], effects)
    document["simulation_state"]["world_model"]["quests"]["quest:amends"] = {
        "id": "quest:amends", "title": "Amends", "status": "available",
        "steps": [{"id": "ask", "summary": "Ask", "any_of": [{"all_of": [{"talk": LIORA}]}]}]}
    document = _set(document, "calm", fact="mood")
    alone = _in_one_pass(_in_one_pass(document, "angry")[0], "calm")[0]
    together, made, _ = _in_one_pass(document, "angry", "calm")
    assert [type(change) for change in made] == [c.QuestOffered, c.QuestStatusChanged]
    status = [consequences._logged(end["simulation_state"])["quest:amends"]["status"] for end in (together, alone)]
    assert status == ["failed", "failed"]


def test_a_lever_is_pulled_by_each_change_of_its_fact() -> None:
    calm = _set(_document([]), "calm", fact="mood")
    calm["simulation_state"]["causal_world_runtime"] = {"pressure_plan": {"pressures": [
        {"pressure_id": name, "name": name, "region_id": "",
         "levers": [{"action": action, "effect": "raise", "amount": 10}]}
        for name, action in (("p:any", "fact:mood"), ("p:angry", "fact:mood=angry"))]}}
    pulled: list[dict] = []

    def pull(runtime, pulls, cause):
        pulled.append(dict(pulls))
        return runtime, None

    facts, document = later.FactPass(calm["simulation_state"]), calm
    for value in ("angry", "calm"):
        made, _ = later.write(document["simulation_state"], "mood", value, source=QUEST, known=False)
        document = _fold(document, made)
        facts.note(made)
    facts.run(document["simulation_state"], pull=pull, fold=lambda world, changes: world)
    assert [set(pulls) for pulls in pulled] == [{"p:any", "p:angry"}, {"p:any"}]


def test_facts_that_each_change_once_are_one_moment_whatever_their_order() -> None:
    before = {"mood": {"value": "calm"}, "bread": {"value": "usual"}}
    now = {"mood": {"value": "angry"}, "bread": {"value": "dear"}}
    wrote = [c.FactSet(fact_id="mood", value="angry"), c.FactSet(fact_id="bread", value="dear")]
    for since in (wrote, wrote[::-1]):
        moments = later._moments(before, since, now, {}, {"mood": True})
        assert [(moment.facts, moment.changes) for moment in moments] == [(now, since)]


def test_what_a_word_of_the_same_turn_told_was_known_before_the_fact_changed_again() -> None:
    calm, angry = ({"mood": {"value": value}} for value in ("calm", "angry"))
    since = [c.FactSet(fact_id="mood", value="angry", known=False), c.WordMade(word={"id": "word:angry"}),
             c.FactLearned(fact_id="mood", word_id="word:angry"), c.FactSet(fact_id="mood", value="calm", known=False)]
    first, last = later._moments(calm, since, calm, {}, {"mood": False})
    assert first.facts == angry and first.known(["mood"]) and not last.known(["mood"])
    old = [since[0], c.FactLearned(fact_id="mood", word_id="word:older"), since[3]]
    assert not later._moments(calm, old, calm, {}, {"mood": False})[0].known(["mood"])


def test_an_effect_with_one_condition_from_a_landing_and_one_from_a_beat_fires_once() -> None:
    effects = [{"when": {"bread": "dear", "mood": "angry"}, "standing": {"group": CROWN, "delta": -30}}]
    routines = [_goal(RHEA, [_beat("stirs", sets=[{"fact": "mood", "value": "angry"}])])]
    document = _deed(_document([_row("dear", days=1)], effects, routines))[0]
    document, made, _ = _days(document, 3)
    assert [change.delta for change in made if isinstance(change, c.StandingChanged)] == [-30]


def test_a_beats_word_tells_what_it_set_now_and_never_what_waits() -> None:
    routines = [_goal(RHEA, [_beat("stirs", sets=[{"fact": "mood", "value": "angry", "told": "They are angry."},
                                                  _row("dear", days=2)])])]
    document, made, _ = _days(_document([], [], routines))
    address = f"beat:{RHEA}:g:stirs"
    assert _waiting(document) == [f"{address}#dear"]
    assert [entry["fact"] for entry in words.word(document["simulation_state"], address)["facts"]] == ["mood"]
    document = _hears(_days(document, 2)[0], address)
    assert _fact(document, "mood")["known"] is True and _fact(document)["known"] is False


# -- the chronicle -----------------------------------------------------------------------------------------------------


def test_a_landing_is_a_row_under_its_day_with_its_cause_once_and_a_claim_makes_none() -> None:
    before = _deed(_document([_row("dear", days=1), _row("rope", "scarce", 2, fact="rope", told_at="hero")]))[0]
    after, made, _ = _days(before)
    rows = [row for row in chronicle.select(before["simulation_state"], after["simulation_state"], made, seen_taken=True)
            if row["text"].startswith("Bread")]
    assert [(row["text"], row["cause"], row["word_id"]) for row in rows] == [
        ("Bread is dear.", "You let the barge go.", f"later:{STEP}#dear")]
    then, made, _ = _days(after)
    rows = [row for row in chronicle.select(after["simulation_state"], then["simulation_state"], made, seen_taken=True)
            if row.get("cause")]
    assert [(row["text"], row["word_id"]) for row in rows] == [("Bread is scarce.", "")]  # told to the hero: no word
    held = _set(_deed(_document([_row("dear", days=1)]))[0], "dear", source="quest:first", told="It was dear already.")
    held["simulation_state"]["later_facts"]["rows"][f"{STEP}#dear"]["order"] = 99  # the newer deed's, claiming
    done, made, _ = _days(held)
    assert _settled(made)[0][1] == "claimed"
    assert not [row for row in chronicle.select(held["simulation_state"], done["simulation_state"], made, seen_taken=True)
                if row.get("cause")]


# -- who may write one -------------------------------------------------------------------------------------------------


def test_an_outcome_that_waits_or_that_stops_one_is_its_authors() -> None:
    document = _document([_row("dear", unless={"barge": "through"})],
                         routines=[_goal(RHEA, [_beat("stirs", sets=[_row("mood", "angry", 3, fact="mood")])])])
    assert all(consequences.authored_outcome(document["simulation_state"], fact) for fact in ("bread", "barge", "mood"))
    refused = consequences.fold_fact(document, {"fact": "mood", "value": "calm", "told": "They are calm."})
    assert "author" in refused.refused


def test_an_inventions_facts_hold_from_now() -> None:
    from app.apps.rpg.rules.inventions import fold_invention

    refused = fold_invention(_document([]), {"family": "person", "name": "Old Tam", "description": "A carter.",
                                             "sets": [_row("late")]})
    assert "after_days" in refused.refused


# -- what leaves the server, and older campaigns ----------------------------------------------------------------------


def _report(changes: list, before: dict, after: dict) -> str:
    return json.dumps([public_change(change).model_dump(mode="json")
                       for change in reported(changes, before=before, after=after)])


def test_a_report_holds_nothing_of_what_waits_or_of_what_landed_unheard() -> None:
    effect = {"when": {"bread": "dear"}, "standing": {"group": CROWN, "delta": -30}}
    before = _document([_row("dear", days=2)], [effect])
    after, made, _ = _deed(before)
    waiting = _report(made, before, after)
    landed, changes, _ = _days(after, 2)
    report = _report(changes, after, landed)
    assert not any(line in text for text in (waiting, report) for line in ("Bread is dear", "the barge go", "#dear"))
    assert '"delta": -30' in report and '"source": "bread"' not in report  # the number moves, the reason waits
    # Nor does what the world does with that word later on: passed on, dropped, or in a caravan's cargo.
    word_id = f"later:{STEP}#dear"
    gone = json.loads(json.dumps(landed))
    del gone["simulation_state"]["word"]["words"][word_id]
    cargo = {"origin": VILLAGE, "words": [{"word": word_id}, {"word": "death:npc:a"}]}
    report = _report([c.WordTransmitted(word_id=word_id, transmission={"kind": "release"}),
                      c.WordTransmitted(word_id="death:npc:a", transmission={"kind": "release"}),
                      c.WordDropped(word_ids=[word_id]), c.WordDropped(word_ids=["death:npc:b", word_id]),
                      c.WordCaravansRead(through=3, taken={"caravan:1": cargo}),
                      c.DeedCounted(source="deed:bread-given", deed="gave", npc_id=LIORA)], landed, gone)
    assert "later:" not in report and "bread-given" not in report
    assert report.count("death:npc:a") == 2 and report.count("death:npc:b") == 1 and report.count("word_dropped") == 1
    here = _deed(_document([_row("dear", days=2, told_at=[GROVE])], [effect]))[0]
    landed, changes, _ = _days(here, 2)
    assert "Bread is dear" in _report(changes, here, landed)


def test_the_game_master_is_never_shown_what_an_author_left_waiting() -> None:
    document = _deed(_document([_row("dear")]))[0]
    shown = json.dumps(direction_call._state(document), default=str)
    assert not any(line in shown for line in ("Bread is dear", "the barge go", "#dear"))


def test_a_campaign_from_before_gets_the_empty_part_once_and_keeps_its_facts() -> None:
    document = _set(_document([]), "dear", known=True, told="Bread is dear.")
    simulation = document["simulation_state"]
    del simulation["later_facts"]
    old = {"value": "dear", "source": "quest:other", "day": 1, "known": True, "told": "Bread is dear."}
    simulation["world_facts"]["bread"] = dict(old)
    EMPTY_PARTS[69](document)
    assert simulation["later_facts"] == {} and simulation["world_facts"]["bread"] == old
    assert _journal(document) == ["Bread is dear."]
    simulation["later_facts"] = {"order": 4}
    assert EMPTY_PARTS[69](document)["simulation_state"]["later_facts"] == {"order": 4}
    assert _fact(_landed(document, "usual", "back"))["value"] == "usual"  # any deed of now is newer than one with no number
