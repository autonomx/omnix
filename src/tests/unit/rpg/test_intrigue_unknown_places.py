"""Where somebody is held is told only once the hero knows it (docs/rpg/design/stealth-and-intrigue.md, sections 15, 16):
every reader of where people are says the same whichever place holds them."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.dialogue import plan
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.session.turn.acts.play import not_here
from app.apps.rpg.session.turn.suggestions import suggestions

from tests.unit.rpg.test_crime_reach import _sim
from tests.unit.rpg.test_intrigue_captives import CAVE, KAEL, MILL, MIRA, _with_mira
from tests.unit.rpg.test_intrigue_held_by_world import _asked

RPG = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg"

# Every file that reads where people are, and why somebody held somewhere unknown isn't given away by it.
ASKS = {  # asks ``captives.unknown_place`` itself, or is handed it
    "rules/routines.py", "rules/dialogue/plan.py", "rules/powers/workings.py", "session/turn/acts/play.py",
    "session/turn/suggestions.py", "rules/intrigue/captives.py", "rules/quest/record.py", "rules/player/requests.py",
    "rules/dialogue/quests_told.py", "rules/places/clearing.py",
    "rules/dialogue/reach.py", "rules/quest/held.py"}
HERE = {  # only who is at the hero's own place, or at a place somebody already stands in
    "rules/ambient_talk_topics.py", "rules/arc/acts.py", "rules/crime/court_moves.py", "rules/crime/discover.py",
    "rules/crime/notice.py", "rules/crime/places.py", "rules/crime/reach.py", "rules/crime/scene.py",
    "rules/crime/trespass.py", "rules/crime/watch.py", "rules/dialogue/disposition.py",
    "rules/intrigue/following.py", "rules/undertakings/window.py", "session/turn/told.py", "world/map_people.py",
    "edge/api/feature_routes/rpg_npc_spatial_routes.py", "rules/word/brought.py",
    "session/turn/world_tick.py", "rules/health/asked.py",
    "rules/life_stories/learning.py",  # the keeper of the counter the hero stands at, living by their own day: nobody held is
    "rules/here_order.py",  # and in what order those at the hero's own place are named
    "rules/family/help.py",  # and whoever gives the hero a bed in the home they both stand in
    "rules/health/healers.py"}  # and healers: nobody held is one who could be asked
OWN = {  # the world's own days: who meets, learns, works and tells whom, nothing of it said with a place
    "rules/aspirations/day.py", "rules/aspirations/lessons.py", "rules/social/together.py",
    "rules/undertakings/doubts.py", "rules/undertakings/moves.py", "rules/undertakings/played.py",
    "rules/undertakings/steps.py", "rules/word/day.py",
    "rules/undertakings/peace.py",  # who came to talk it over, at an hour the hero named: nothing of where the other is
    "rules/places/condition.py"}  # and who gets out of a building that has just fallen
CREATURES = {"rules/ecology.py", "rules/exploration.py", "rules/combat/meetings.py"}  # the ecology's own, of beasts



def _taken(place: str, npc: str = MIRA, **more: object) -> dict:
    doc = _with_mira()
    row = {"since": 900, "by": "way:1", "why": "fled", **more}
    return reduce(doc, [c.CaptiveTaken(npc_id=npc, place_id=place, **row)])[0]  # type: ignore[arg-type]


def test_every_reader_of_where_people_are_was_looked_at() -> None:
    reads = {path.relative_to(RPG).as_posix() for path in RPG.rglob("*.py")
             if "whereabouts(" in path.read_text(encoding="utf-8")}
    assert reads == ASKS | HERE | OWN | CREATURES


@pytest.mark.parametrize(("npc", "why"), [(MIRA, "fled"), (KAEL, "authored")])
def test_no_reader_tells_one_place_from_another(npc: str, why: str) -> None:
    def told(place: str) -> list[object]:
        doc = _asked(_taken(place, npc, why=why))
        sim = _sim(doc)
        found = not_here(doc, sim, npc)
        assert found is not None
        view = player_session_view(doc)
        return [view, found.lines, plan._step_places(sim, _sections.world_model_of(sim), sim["quest_state"]["quests"][0]),
                suggestions(doc), captives.unknown_place(sim) - {"way:1"}]

    cave, mill = told(CAVE), told(MILL)
    # that they were carried off is said of the companion alone: nobody spoke to the hero of Kael
    assert cave == mill and cave[4] == {npc} and ("carried" in cave[1][0]) is (npc == MIRA)
    shown = [row["npc_id"] for row in cave[0].get("captives") or ()]  # type: ignore[attr-defined]
    assert shown == ([MIRA] if npc == MIRA else [])  # somebody nobody spoke of has no card


def test_the_turn_s_report_keeps_the_place_and_somebody_nobody_spoke_of() -> None:
    before, change = _with_mira(), c.CaptiveTaken(npc_id=MIRA, place_id=CAVE, by="way:1", since=900, why="fled")
    [sent] = reported([change], before=before, after=reduce(before, [change])[0])
    assert (sent.npc_id, sent.place_id) == (MIRA, "")
    other = change.model_copy(update={"npc_id": KAEL, "why": "authored"})
    assert reported([other], before=before, after=reduce(before, [other])[0]) == []
    held = reduce(before, [change])[0]
    told = c.CaptiveTold(npc_id=MIRA, place_id=CAVE, told_as="the north", known=False)
    [heard] = reported([told], before=held, after=reduce(held, [told])[0])
    assert (heard.place_id, heard.told_as) == ("", "the north")


def test_the_fight_is_shown_without_the_look_the_watch_wants() -> None:
    doc = _with_mira()
    fight = {"active": False, "guise": "look:1", "settled_look": {MIRA: {"by": "guise"}}, "round": 2}
    doc["simulation_state"]["combat_state"] = fight
    shown = player_session_view(doc)["simulation_state"]["combat_state"]
    assert shown == {"active": False, "round": 2}


def test_nobody_is_said_to_leave_for_where_they_are_held() -> None:
    doc = _taken(CAVE)
    where = routines.whereabouts(_sim(doc), routines.clock(_sim(doc)))
    world = _sections.world_model_of(_sim(doc))
    assert routines.comings_and_goings(world, [MIRA], [], where) == ["Mira leaves for The Glimmerdeep."]
    assert routines.comings_and_goings(world, [MIRA], [], where, captives.unknown_place(_sim(doc))) == []
