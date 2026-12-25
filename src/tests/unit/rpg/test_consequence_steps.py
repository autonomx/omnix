"""What a turn leads to, as a declared list (``session/turn/consequence_steps.py``): its order, what each step says it
follows, and how each knows whom a person took the hero for (stealth-and-intrigue.md, section 7)."""
from __future__ import annotations

import ast
import inspect

from app.apps.rpg.session.turn import consequence_steps as C
from app.apps.rpg.session.turn.consequence_steps import STEPS

NAMES = [step.name for step in STEPS]


def test_every_step_stands_after_the_steps_it_says_it_follows() -> None:
    assert len(set(NAMES)) == len(NAMES)
    for at, step in enumerate(STEPS):
        assert set(step.after) <= set(NAMES[:at]), f"{step.name} has to come after {step.after}"


def test_why_a_fact_came_about_is_said_last() -> None:
    assert NAMES[-1] == "causes"


def _runs() -> dict[str, ast.Lambda]:
    """Each step's own function, as written."""
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(C)))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Step"]
    return {ast.literal_eval(call.args[0]): next(arg for arg in call.args if isinstance(arg, ast.Lambda)) for call in calls}


def test_a_step_that_says_it_is_handed_the_turn_s_reading_is() -> None:
    """A new step says how it knows whom they saw; one with people who only do something for the hero takes ``whom``."""
    runs = _runs()
    assert list(runs) == NAMES
    for step in STEPS:
        assert step.saw in {C.HANDED, C.MARKED, C.ASKS, C.NO_ONE}, step.name
        takes = any(isinstance(node, ast.Attribute) and node.attr == "whom" for node in ast.walk(runs[step.name]))
        assert takes or step.saw != C.HANDED, step.name
