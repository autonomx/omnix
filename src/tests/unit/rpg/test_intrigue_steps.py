"""The steps after the action, each asking whom a person took the hero for before it has them do something they would only
do for the hero (stealth-and-intrigue.md, section 7)."""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.family import funerals
from app.apps.rpg.rules.intrigue import as_seen as A
from app.apps.rpg.rules.intrigue import quests as Q
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import THE_HERO, read
from app.apps.rpg.rules.party import join as joining
from app.apps.rpg.rules.people_memory import SAW_KILLING
from app.apps.rpg.rules.quest import progress as quests
from app.apps.rpg.rules.undertakings.view import reported

from .test_crime_reach import ALDRIC, SQUARE, TOMAS, TOWN, _at, _sim
from .test_intrigue_law import LOOK, _case, _hooded
from .test_party_joining import SELLER, _applied, _profile, _simulation

RUN = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg" / "session" / "turn" / "consequences.py"
STEP = {"id": "s1", "all_of": [{"talk": TOMAS}], "joins": TOMAS}
# Each step of ``turn_consequences`` by how it answers "whom did they take the hero for" (section 7).
ASKS = {"recruits_met", "quest_progress", "story_turn", "ask_consequences", "join_consequences", "undertakings_told",
        "confided", "undertakings_warned", "romance_consequences", "family_consequences", "minding"}  # handed the turn's reading
MARKED = {"settle_wayside", "captives_turn", "let_go", "arc_turn", "crime_consequences", "names_heard", "taboos_broken", "witnessed",
          "belief_judging", "lever_pulls", "personal_stories"}  # what they write is marked as it was seen
READS_ITSELF = {"law_turn", "guise_tied", "broker_outcomes", "word_deeds", "asked_to_uncover", "guise_ends", "hiding_ends",
                "conversations", "broker_visits", "pressure_offers", "haul_offers", "shortage_offers", "order_turn",
                "resistance_turn"}
NOBODY = {"moved_on", "turn_facts", "facts_lead_on", "epilogue", "credit_turn", "property_turn", "belief_course",
          "party_deeds", "company", "conduct_moved", "causes_learned", "layer_turn", "opening", "judged", "asking", "bottoms",
          "aftermath", "told_of_trades", "time_held", "finds_turn"}  # the hero's own, or those who know them


def _masked(seen: str = B.FOOLED, told: bool = False) -> dict:
    doc = _hooded(_at(SQUARE, 10 * 60, (TOMAS, ALDRIC)), seen=seen, who=(TOMAS,))
    return reduce(doc, [c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen=seen, day=1, told=True)])[0] if told else doc


def _steps() -> list[str]:
    tree = ast.parse(RUN.read_text("utf-8"))
    body = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "turn_consequences")
    loop = next(node for node in ast.walk(body) if isinstance(node, ast.For) and isinstance(node.iter, ast.Tuple))
    found = []
    for step in loop.iter.elts:
        if isinstance(step, ast.Lambda):
            calls = [node.func.id for node in ast.walk(step) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name)]
            step_name = next(name for name in calls if name not in ("dict", "list", "pull_levers"))
        else:
            step_name = step.id
        found.append(step_name)
    return found


def test_every_step_after_the_action_says_how_it_knows_whom_they_saw() -> None:
    answered = [*ASKS, *MARKED, *READS_ITSELF, *NOBODY]
    assert sorted(_steps()) == sorted(answered), "a new step says whom it asks (section 7)"
    source = RUN.read_text("utf-8")
    for name in ASKS:
        call = source[source.index(f"{name}(simulation"):]
        assert "whom" in call[:call.index("\n                 #")].split("lambda", 1)[0], name


def test_whom_they_take_the_hero_for_is_asked_of_the_turn_s_reading() -> None:
    sim = _sim(_masked())
    whom = read(sim)
    assert Q.takes_for_another(sim, TOMAS, whom) and Q.takes_for_another(sim, TOMAS)
    assert not Q.takes_for_another(sim, "", whom)
    bare = _sim(reduce(_masked(), [c.GuiseDropped(look=LOOK), c.TakenFor(npc_id=TOMAS, gone=True)])[0])
    assert not Q.takes_for_another(bare, TOMAS)
    assert Q.takes_for_another(bare, TOMAS, whom) is False  # the hero goes as themself now
    assert not Q.takes_for_another(_sim(_masked(B.KNOWS)), TOMAS)


def test_a_way_whose_person_would_come_waits_for_the_hero() -> None:
    sim = _sim(_masked())
    assert Q.stays(sim, STEP, 0) == TOMAS and "They only know a stranger in a hood" in Q.won_t_come(sim, TOMAS)
    assert Q.stays(_sim(_masked(B.KNOWS)), STEP, 0) == ""
    quest = {"quest_id": "quest:x", "title": "Fetch", "status": "active", "giver_id": ALDRIC, "steps": [STEP]}
    talked = c.DialogueExchanged(npc_id=TOMAS, player_line="Come with me.", npc_line="No.")
    out = {}
    for seen in (B.FOOLED, B.KNOWS):
        doc = _masked(seen)
        _sim(doc)["quest_state"] = {"quests": [quest]}
        made, lines = quests.quest_progress(_sim(doc), [talked], lambda quest: ([], []), read(_sim(doc)))
        out[seen] = made
        assert any("would come with somebody they knew" in line for line in lines) is (seen == B.FOOLED)
    assert not out[B.FOOLED] and out[B.KNOWS]


def test_nobody_joins_somebody_they_take_for_a_stranger_and_the_ask_waits() -> None:
    simulation = _simulation(profiles={SELLER: {**_profile(caution=4), "favour_item": "item:lantern"}})
    asked = joining.join(simulation, SELLER, revision=4)
    if not any(isinstance(one, c.AskMade) for one in asked.changes):
        from app.apps.rpg.rules.people_memory import witnessed

        given = _applied(simulation, witnessed(simulation, [c.ItemRemoved(item_id="item:other", to_npc=SELLER)],
                                               revision=5))
        simulation, asked = given, joining.join(given, SELLER, revision=6)
    opened = _applied(simulation, asked.changes)
    masked = _applied(opened, [
        c.GuiseMade(look=LOOK, kind="covered", words="a stranger in a hood", hold="strong", day=0, minute=1),
        c.GuiseWorn(look=LOOK, name="", minute=1), c.GuiseLooked(npc_id=SELLER, look=LOOK, seen=B.FOOLED, day=0)])
    gift = [c.ItemRemoved(item_id="item:lantern", to_npc=SELLER)]
    assert joining.recruits_met(masked, gift, read(masked)) == ([], [])
    knows = _applied(masked, [c.GuiseLooked(npc_id=SELLER, look=LOOK, seen=B.KNOWS, day=0)])
    made, _ = joining.recruits_met(knows, gift, read(knows))
    # coming along lets the hero see that they knew
    assert isinstance(made[0], c.GuiseLooked) and made[0].told and any(isinstance(one, c.CompanionJoined) for one in made)


def test_a_quest_taken_up_keeps_how_the_hero_went_to_its_giver() -> None:
    assert Q.taken_in(_sim(_masked()), TOMAS) == {"look": LOOK, "name": ""}
    assert Q.taken_in(_sim(_masked(B.KNOWS)), TOMAS)["look"] == LOOK  # a look, whatever they made of it
    assert Q.taken_in(_sim(_at(SQUARE, 600, (TOMAS,))), TOMAS) == {}  # and nothing where nothing was ever worn
    bare = reduce(_masked(), [c.GuiseDropped(look=LOOK)])[0]
    assert Q.taken_in(_sim(bare), TOMAS) == {"look": B.HERO}


def test_a_killing_in_a_look_is_the_hero_s_once_somebody_who_saw_it_knows() -> None:
    victim, people = "npc:ada", {"npc:ada", TOMAS}
    dead = c.PersonFinished(npc_id=victim, name="Ada")
    saw = c.MemoryNoted(npc_id=TOMAS, memory_id="m:kill", kind="saw", subject=victim, event=SAW_KILLING,
                        text="I saw a stranger in a hood kill Ada.", guise={"look": LOOK, "name": ""})
    doc = reduce(_masked(), [saw])[0]
    assert not Q.killed_by_the_hero(_sim(doc), people, [dead])
    found = c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen=B.KNOWS, day=2, told=True)
    doc = reduce(doc, [found])[0]
    assert Q.killed_by_the_hero(_sim(doc), people, [found])
    assert not Q.killed_by_the_hero(_sim(doc), people, [])  # asked only as something changes
    assert Q.killed_by_the_hero(_sim(_at(SQUARE, 600, (TOMAS,))), people, [dead])  # a bare face, as ever


def test_a_killing_a_law_puts_to_the_hero_is_theirs() -> None:
    from app.apps.rpg.rules.crime import law as L

    doc = _case(_masked(), kind="killing", value=0)
    [incident] = L.cases(_sim(doc), TOWN)
    named = c.OffenceIdentified(law_id=TOWN, incident_id=incident, how="named")
    assert Q.killed_by_the_hero(_sim(doc), {TOMAS}, [named]) and not Q.killed_by_the_hero(_sim(doc), {ALDRIC}, [named])


def test_a_funeral_is_attended_as_oneself(monkeypatch) -> None:
    sim = _sim(_masked())
    assert "your own face" in funerals._as_themself(sim, "death:x")
    tam = reduce(_masked(), [c.GuiseDropped(look=LOOK), c.TakenFor(npc_id=TOMAS, look=B.FACE, name="Tam", day=1)])[0]
    monkeypatch.setattr(funerals, "_records", lambda sim, death: [("news:x", {"to": TOMAS})])
    assert "only knows Tam" in funerals._as_themself(_sim(tam), "death:x")
    monkeypatch.setattr(funerals, "_records", lambda sim, death: [])
    assert funerals._as_themself(_sim(tam), "death:x") == ""


def test_a_step_that_has_them_show_it_is_not_written_out_twice() -> None:
    doc = _masked(B.KNOWS)
    sim = _sim(reduce(doc, [c.RegardChanged(npc_id=TOMAS, delta=-7, reason="attacked", guise={"look": LOOK}, held=True)])[0])
    held = S.held(sim, TOMAS)
    whom = read(sim)
    first = A.show_first(sim, TOMAS, whom)
    assert held and whom.of(sim, TOMAS) == THE_HERO
    made = A.as_seen(sim, first, whom)
    assert [one.delta for one in made if isinstance(one, c.RegardChanged)] == [held]


def _kinds(changes: list[Any]) -> list[str]:
    return [one.type for one in changes]


def test_the_browser_is_told_of_an_act_and_a_name_without_who_was_fooled() -> None:
    doc = _masked()
    act = c.ActCommitted(act_id="act:x", law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=TOMAS, value=3, day=1,
                         outcome="done", present=[TOMAS], decisions=[{"npc_id": TOMAS, "will": "report"}],
                         guise={"look": LOOK, "name": ""})
    named = c.OffenceIdentified(law_id=TOWN, incident_id="i:x", how="tied")
    known = c.IncidentKnown(law_id=TOWN, incident_id="i:x", kind="theft", day=1)
    sent = reported([act, named, known], before=doc, after=doc)
    assert _kinds(sent) == ["act_committed", "offence_identified"]
    assert (sent[0].present, sent[0].decisions, sent[0].guise, sent[1].how) == ([], [], {}, "witness")
