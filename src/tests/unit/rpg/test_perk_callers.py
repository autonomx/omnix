"""Which rules let the hero's perks act on their check (docs/rpg/design/perks-and-styles.md, 4.2): the list of every
place that asks for one, each with its two answers, and what a whole turn at them comes to."""
from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.intrigue import claims, hiding
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn

from . import places_world as places
from .perk_kit import fall, gifted, row, simulation_of
from .test_building_arson import _in as _with_a_torch
from .test_crime_places import HOME, _at as _in_town
from .test_intrigue_captives import MIRA
from .test_intrigue_cells import TOWN, _held
from .test_intrigue_claims import _outside, say
from .test_intrigue_freeing import CROWN, ORIK as PRISONER, _cave, _coated, _jail, _unguarded
from .test_intrigue_hiding import there
from .test_wayside_encounters import FORD, _campaign, _met

RPG = Path(__file__).resolve().parents[3] / "app/apps/rpg"
BOTH, SECOND, QUICK, NEITHER = ("second_chance", "quick_work"), ("second_chance",), ("quick_work",), ()

# Every place that asks for a check, by its file and function. A new one is listed here with its answer: a rule that
# shows its own outcome takes no second chance (the die and the words would differ), and one whose time isn't the
# check's takes no quick work.
CALLERS: dict[str, tuple[str, ...]] = {
    "session/turn/acts/trying.py:rolled": BOTH,
    "session/turn/claiming.py:claimed": BOTH,
    "session/turn/hidden.py:arrive_hidden": BOTH,
    "rules/crime/locks.py:pick": BOTH,
    "rules/crime/cells_ways.py:break_in": BOTH,
    "rules/intrigue/hiding.py:hide": BOTH,
    "rules/intrigue/free_ways.py:_talked": BOTH,
    "rules/intrigue/free_ways.py:_in_their_dress": BOTH,
    "rules/intrigue/free_ways.py:_unlocked": BOTH,
    "rules/wayside.py:_try": BOTH,
    "rules/crime/steal.py:_check": SECOND,
    "rules/crime/trespass.py:entered": SECOND,
    "rules/crime/cells.py:escape": SECOND,
    "rules/crime/cells_ways.py:_talked": SECOND,
    "rules/word/tales.py:_check": SECOND,
    "rules/intrigue/following.py:follow": SECOND,
    "rules/intrigue/overhearing.py:hear": SECOND,
    "rules/undertakings/finding.py:listen": SECOND,
    "rules/undertakings/moves.py:_check": SECOND,
    "rules/crime/arson.py:burn": QUICK,
    "session/turn/travel_closed.py:crossed": SECOND,
    "rules/combat/ways_out.py:_avoid": NEITHER,
    "rules/nature/winning.py:attempted": NEITHER,
    "rules/crime/court_moves.py:_speak": NEITHER,
    "rules/crime/court_moves.py:_question": NEITHER,
    "rules/crime/others_court.py:speak": NEITHER,
    "rules/health/treat.py:_by_hand": NEITHER,
    "rules/intrigue/guise.py:_tried": NEITHER,
    "rules/powers/workings.py:finish": NEITHER,
    "rules/quest/settling.py:settle": NEITHER,
}


def _asks() -> dict[str, tuple[str, ...]]:
    """Every call of the rules' ``check`` in the RPG's code, by file and outermost function."""
    found: dict[str, tuple[str, ...]] = {}
    for path in sorted(RPG.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "check" not in text:
            continue
        tree = ast.parse(text)
        brought = {alias.asname or alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                   and (node.module or "").endswith("rules.checks") for alias in node.names if alias.name == "check"}
        for outer in tree.body:
            if not isinstance(outer, (ast.FunctionDef, ast.ClassDef)):
                continue
            for call in (node for node in ast.walk(outer) if isinstance(node, ast.Call)):
                said = ast.unparse(call.func)
                if said in brought or said == "checks.check":
                    lets = tuple(name for name in BOTH if any(word.arg == name and ast.unparse(word.value) == "True"
                                                              for word in call.keywords))
                    found[f"{path.relative_to(RPG).as_posix()}:{outer.name}"] = lets
    return found


def test_every_place_that_asks_for_a_check_says_which_perks_may_act() -> None:
    assert _asks() == CALLERS


# -- a whole turn at each that lets quick work act (scenario 9) --------------------------------------------------------
def _turn(document: dict[str, Any], mechanic: str, target: str = "", **more: Any) -> Resolution:
    done = resolve_turn(PlannedAction(mechanic=mechanic, target_id=target, ticks=0, **more), document, "I do.")  # type: ignore[arg-type]
    assert done is not None and not done.refused, done and done.lines
    return done


def _chest() -> dict[str, Any]:
    from app.apps.rpg.foundation.state.reducer import reduce

    document = _held()
    simulation_of(document)["law"]["held"] = [{"item_id": "item:lamp", "name": "Lamp", "quantity": 1, "held_by": TOWN}]
    document, _ = reduce(document, [c.Released(law_id=TOWN, served=False)])
    simulation_of(document)["environment"]["absolute_minutes"] = 26 * 60
    return document


AT: dict[str, tuple[Callable[[], dict[str, Any]], Callable[[dict[str, Any]], Resolution]]] = {
    "a plain check": (lambda: _campaign(), lambda doc: _turn(doc, "check", reason="search")),
    "a claim": (_outside, lambda doc: say(doc, claims.BELONG)[0]),
    "a lock": (lambda: _in_town(hour=10), lambda doc: _turn(doc, "check", HOME, reason="pick_lock")),
    "the evidence chest": (_chest, lambda doc: _turn(doc, "law", f"law:evidence:{TOWN}", reason=f"evidence:{TOWN}")),
    "hiding": (there, lambda doc: _turn(doc, "stealth", hiding.HIDE)),
    "talking a captive free": (_cave, lambda doc: _turn(doc, "stealth", f"free:speak|{MIRA}")),
    "a prisoner's lock": (lambda: _jail(present=(PRISONER,)), lambda doc: _turn(doc, "stealth", f"free:lock|{PRISONER}")),
    "the watch's coat": (_jail, lambda doc: _turn(doc, "stealth", f"free:dress|{PRISONER}")),
    "the road": (lambda: _met(_campaign(), FORD)[0], lambda doc: _turn(doc, "wayside", reason="try")),
    "a fire": (_with_a_torch, lambda doc: _turn(doc, "burn", places.SMITHY)),
}


def _ready(monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    if where == "the watch's coat":
        _coated(monkeypatch, CROWN)
    if where == "a prisoner's lock":
        _unguarded(monkeypatch)
    if where == "hiding":  # what those awake there see is their own look, not the check's
        monkeypatch.setattr(hiding.N, "notices", lambda *args, **more: [])


def _time(done: Resolution) -> int:
    return sum(change.minutes for change in done.changes if isinstance(change, c.TimeAdvanced))


def _rolls(done: Resolution) -> list[c.CheckResolved]:
    return [change for change in done.changes if isinstance(change, c.CheckResolved)]


@pytest.mark.parametrize("where", AT)
def test_a_strong_success_at_once_leaves_the_clock_where_it_was(monkeypatch: pytest.MonkeyPatch, where: str) -> None:
    make, act = AT[where]
    _ready(monkeypatch, where)
    fall(monkeypatch, 18)
    plain = act(gifted(make(), lift=12))
    assert (_time(plain), plain.minutes) == (10, 10) and not _rolls(plain)[0].perks
    quick = act(gifted(make(), row("quick_work"), lift=12))
    assert (_time(quick), quick.minutes) == (0, 0), quick.lines
    [rolled] = _rolls(quick)
    assert rolled.band == "strong" and [perk["keeps"] for perk in rolled.perks] == ["quick_work"]
    assert "with no time lost (Quick Work)" in " ".join(quick.lines)


# -- and a second chance there tells one consequence (scenario 7) --------------------------------------------------------
@pytest.mark.parametrize(("where", "came", "failed"), [
    ("a lock", "gives. It takes longer than it should.", "holds, and the scrape of it carries"),
    ("the evidence chest", "The evidence chest opens", "The lock of the evidence chest holds"),
    ("hiding", "hidden", "nowhere here that hides you"),
    ("a prisoner's lock", "is out of the cell", "stays shut"),
    ("the road", "You find your footing and cross.", "The current takes you."),
])
def test_a_second_chance_is_named_and_only_its_own_result_is_told(monkeypatch: pytest.MonkeyPatch, where: str, came: str,
                                                                 failed: str) -> None:
    make, act = AT[where]
    _ready(monkeypatch, where)
    fall(monkeypatch, 2)
    lost = " ".join(act(gifted(make())).lines)
    assert failed in lost and came not in lost
    done = act(gifted(make(), row("second_chance")))
    said = " ".join(done.lines)
    [rolled] = _rolls(done)
    assert (rolled.first_band, rolled.band) == ("failure", "cost")
    assert came in said and failed not in said
    assert "a failure that Second Chance turns into a success at a cost." in said
    assert sum(isinstance(change, c.PerkUsed) for change in done.changes) == 1
