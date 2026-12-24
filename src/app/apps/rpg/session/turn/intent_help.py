"""Food or a bed asked of family or a close friend ("Mother, could I have something to eat?"): the model reads it as
talk, or as buying, and nobody was ever fed by it (docs/rpg/improvements-after-vesper-9.md, 3). Read by
``session/turn/intent.py`` after the model."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state.kinship import HERO
from app.apps.rpg.rules.family import help as family_help
from app.apps.rpg.rules.family.kin import kin_of
from app.apps.rpg.rules.family.offered import asked_for, whom
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.naming import called, named_here, put_to_here


# What the model may have made of such a line. Another act it is sure of ("I go to the tavern and ask for a bed") stands.
_TAKEN_FOR = frozenset({"talk", "ask", "party", "check", "status", "clarify", "buy"})
_AT_THEIR_HOME = frozenset({"rest", "use_item", "provision", "wait"})  # in camp a bed asked for is the hero's own rest


def _asked_of(simulation: Mapping[str, Any], scene: SceneView, text: str) -> str:
    """Whom it is asked of: the one the line is put to or names, else the one of the tie it says ("Mother"), else
    whoever is talked with, else the only one here who is close enough to give it. Nobody when it names one who isn't here."""
    if named := put_to_here(scene, text) or called(scene, text):
        return named
    if named_all := named_here(scene, text):
        return named_all[0] if len(named_all) == 1 else ""
    if called(scene, text, here=False):
        return ""
    here = [entity.entity_id for entity in scene.of("person", here=True)]
    tie, other = whom(text)
    if tie:
        kin = kin_of(simulation, HERO)
        theirs = [npc_id for npc_id in here if _d(kin.get(npc_id)).get("word") == tie]
        return scene.focus_id if scene.focus_id in theirs else theirs[0] if len(theirs) == 1 else ""
    if other:
        return ""
    if scene.focus_id in here:
        return scene.focus_id
    close = [npc_id for npc_id in here if family_help.close_to(simulation, npc_id)]
    return close[0] if len(close) == 1 else ""


def help_asked(simulation: Mapping[str, Any], scene: SceneView, text: str, *, sure: float,
               readings: Sequence[IntentCandidate] = ()) -> IntentCandidate | None:
    """The request for food or a bed a line makes of somebody close, over what the model took it for (``readings``)."""
    what = asked_for(text)
    npc_id = _asked_of(simulation, scene, text) if what else ""
    if not npc_id or not family_help.close_to(simulation, npc_id) or family_help.sells_it(simulation, npc_id, what):
        return None
    read = next(iter(readings), None)
    if read is not None and read.confidence >= sure and read.family not in _TAKEN_FOR and not (
            read.family in _AT_THEIR_HOME and family_help.lives_here(simulation, npc_id)):
        return None
    return IntentCandidate(family="party", target_id=npc_id, target_kind="person", confidence=sure, reason="model_reading",
                           slots=ReadingSlots(kin="meal" if what == family_help.MEAL else "bed"))


__all__ = ["help_asked"]
