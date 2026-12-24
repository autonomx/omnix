"""Food or a bed asked of family or a close friend ("Mother, could I have something to eat?"): the model reads it as
talk, or as buying, and nobody was ever fed by it (docs/rpg/improvements-after-vesper-9.md, 3). Read by
``session/turn/intent.py`` after the model."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.family import help as family_help
from app.apps.rpg.rules.family.offered import asked_for
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.naming import called, named_here, put_to_here


def _asked_of(simulation: Mapping[str, Any], scene: SceneView, text: str) -> str:
    """Whom it is asked of: the one the line is put to or names, else whoever is talked with, else the only one here
    who is close enough to give it."""
    if named := put_to_here(scene, text) or called(scene, text):
        return named
    if named_all := named_here(scene, text):
        return named_all[0] if len(named_all) == 1 else ""
    here = [entity.entity_id for entity in scene.of("person", here=True)]
    if scene.focus_id in here:
        return scene.focus_id
    close = [npc_id for npc_id in here if family_help.close_to(simulation, npc_id)]
    return close[0] if len(close) == 1 else ""


def help_asked(simulation: Mapping[str, Any], scene: SceneView, text: str, *, sure: float) -> IntentCandidate | None:
    what = asked_for(text)
    npc_id = _asked_of(simulation, scene, text) if what else ""
    if not npc_id or not family_help.close_to(simulation, npc_id) or family_help.sells_it(simulation, npc_id, what):
        return None
    return IntentCandidate(family="party", target_id=npc_id, target_kind="person", confidence=sure, reason="model_reading",
                           slots=ReadingSlots(kin="meal" if what == family_help.MEAL else "bed"))


__all__ = ["help_asked"]
