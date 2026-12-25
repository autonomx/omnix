"""A person tells the hero how what they want goes on (docs/rpg/design/life-stories-next.md, section 3). Pure.

Only somebody the hero knows the wish of, by the rule that has them tell it at all (``aspirations/view.tells``). They
tell the newest step, and the ones before it the hero hasn't heard of in the same breath: found nobody, refused,
agreed, and so on to its end. What it waits for is told only where the hero knows of that trouble. When another wish
took the place of the one the hero knew, they say so and what it is now.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import AspirationLearned, StateChange
from app.apps.rpg.foundation.state.bond import own_trust as trust_of

AT_ONCE = 3  # steps put into words; what came before them is told by where it stands now
STEPS = {("found_nobody", "teacher"): "they found nobody to teach them",
         ("found_nobody", "pupil"): "they found nobody to teach", "found_nobody": "they found no way to it",
         "refused": "{other} said no",
         ("agreed", "teacher"): "{other} agreed to teach them", ("agreed", "pupil"): "{other} agreed to learn from them",
         "agreed": "they have the place for it", "halfway": "they are halfway through the lessons with {other}",
         "broken_off": "the lessons with {other} broke off", "held_up": "it has to wait until {trouble}",
         "set_aside": "they put it aside", "resumed": "they went back to it", "reached": "they have done it",
         "given_up": "they gave it up"}
WAITS = {"short": "they have the coin they are short of", "owes": "what they owe is paid",
         "wants_out": "they are out of the work they want to leave", "wronged": "the wrong done to them is put right",
         "missing": "they know where the one they miss is", "quarrel": "their quarrel is settled"}


def _knows_already(simulation: Mapping[str, Any], step: Mapping[str, Any]) -> bool:
    """Whether the hero had a hand in it, or knows what the plan it came from was for."""
    from app.apps.rpg.rules.life_stories.learning import facts

    return bool(step.get("hero")) or "why" in facts(simulation, _s(step.get("undertaking")))


def _words(simulation: Mapping[str, Any], step: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.undertakings.finding import person_name
    from app.apps.rpg.rules.undertakings.troubles import troubles

    how = _s(step.get("how"))
    text = STEPS.get((how, _s(step.get("need")))) or STEPS.get(how, "")
    other = person_name(simulation, _s(step.get("with"))) if step.get("with") else "someone"
    return text.format(other=other, trouble=WAITS.get(
        _s(_d(troubles(simulation).get(_s(step.get("trouble")))).get("kind")), "something else is settled"))


def goes_on(simulation: Mapping[str, Any], npc_id: str, day: int) -> tuple[list[StateChange], str]:
    """(what the hero comes to know, the words for it) of how their wish goes on, or ([], '')."""
    from app.apps.rpg.rules.aspirations import nature as N
    from app.apps.rpg.rules.aspirations import view
    from app.apps.rpg.rules.undertakings.need import known

    told, row = view.told_row(simulation, npc_id), N.row_of(simulation, npc_id)
    if not told or not row or trust_of(simulation, npc_id) < 0 or not view.tells(simulation, npc_id, row):
        return [], ""
    wish = _s(row.get("id"))
    if _s(told.get("aspiration")) != wish:
        if _s(row.get("state")) in B.ENDED:  # any other of theirs is newer than the one the hero knew
            return [], ""
        return ([AspirationLearned(npc_id=npc_id, aspiration_id=wish, how="told", day=day)],
                f"what they want now is {view.words(simulation, row)}")
    troubles = known(simulation)
    steps = [_d(one) for one in _l(row.get("steps")) if int(_d(one).get("n") or 0) > int(told.get("step") or 0)]
    steps = [one for one in steps if (one.get("how") != "held_up" or _s(one.get("trouble")) in troubles)
             and not _knows_already(simulation, one)]
    said = [text for text in (_words(simulation, one) for one in steps[-AT_ONCE:]) if text]
    if not said:
        return [], ""
    return ([AspirationLearned(npc_id=npc_id, aspiration_id=wish, how=B.STEP, step=int(steps[-1]["n"]), day=day)],
            f"they wanted {view.words(simulation, row)}, and {', then '.join(said)}")


__all__ = ["AT_ONCE", "goes_on"]
