"""Food or a bed asked of family or a close friend ("Mother, could I have something to eat?"): the model reads it as
talk, or as buying, and nobody was ever fed by it (docs/rpg/improvements-after-vesper-9.md, 3). Read by
``session/turn/intent.py`` after the model."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import HERO
from app.apps.rpg.rules.family import help as family_help
from app.apps.rpg.foundation.state.kin import kin_of
from app.apps.rpg.rules.family.offered import asked_for, whom
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneView
from app.apps.rpg.session.turn.naming import called, named_here, put_to_here


# What the model may have made of such a line. Another act it is sure of ("I go to the tavern and ask for a bed") stands.
_TAKEN_FOR = frozenset({"talk", "ask", "party", "check", "status", "clarify", "buy"})
_AT_THEIR_HOME = frozenset({"rest", "use_item", "provision", "wait"})  # in camp a bed asked for is the hero's own rest
_WITH_THEM = re.compile(r"\b(?:with|you|your|her|his|their|offer)\b", re.IGNORECASE)  # "I eat her meal", and not one of the hero's own


def _asked_of(simulation: Mapping[str, Any], scene: SceneView, text: str) -> tuple[str, bool]:
    """Whom it is asked of, and whether the line itself says so: the one it is put to or names, else the one of the tie
    it says ("Mother"), else whoever is talked with, else the only one here who is close enough to give it. Nobody when
    it names one who isn't here."""
    if named := put_to_here(scene, text) or called(scene, text):
        return named, True
    if named_all := named_here(scene, text):
        return (named_all[0] if len(named_all) == 1 else ""), True
    if called(scene, text, here=False):
        return "", True
    here = [entity.entity_id for entity in scene.of("person", here=True)]
    tie, other = whom(text)
    if tie:
        kin = kin_of(simulation, HERO)
        theirs = [npc_id for npc_id in here if _d(kin.get(npc_id)).get("word") == tie]
        return (str(scene.focus_id) if scene.focus_id in theirs else theirs[0] if len(theirs) == 1 else ""), True
    if other:
        return "", True
    if scene.focus_id in here:
        return str(scene.focus_id), False
    close = [npc_id for npc_id in here if family_help.close_to(simulation, npc_id)]
    return (close[0] if len(close) == 1 else ""), False


def _meant_for_another(simulation: Mapping[str, Any], scene: SceneView, read: IntentCandidate, npc_id: str, what: str) -> bool:
    """Whether the model's reading puts a line that names nobody to somebody else here: said to them, or a meal or a bed
    of theirs that the purse covers. "Could I have a meal, please?" at an inn was answered by the brother standing by. The
    one the hero talks with is asked first where they live, and so could give it."""
    if read.family == "buy":
        offers = _d(_sections.world_model_of(simulation).get("offers"))
        on_sale = {entity.entity_id for entity in scene.of("offer", here=True)}  # a stall sells too, and is nobody
        here = {entity.entity_id for entity in scene.of("person", here=True)} | {
            seller for seller, rows in offers.items() if any(_d(row).get("offer_id") in on_sale for row in _l(rows))}
        sellers = {seller for seller, rows in offers.items() if any(_d(row).get("offer_id") == read.target_id for row in _l(rows))}
        if not read.target_id:  # a meal bought of nobody in particular: of whoever sells one here
            sellers = {read.second_target_id} if read.second_target_id else here
        return not (scene.focus_id == npc_id and family_help.lives_here(simulation, npc_id)) and any(
            family_help.sells_it(simulation, seller, what) for seller in sellers | {read.second_target_id or read.target_id or ""} - {npc_id})
    entity = scene.entity(read.target_id or "")
    return entity is not None and entity.kind == "person" and bool(entity.here) and entity.entity_id != npc_id


def help_asked(simulation: Mapping[str, Any], scene: SceneView, text: str, *, sure: float,
               readings: Sequence[IntentCandidate] = ()) -> IntentCandidate | None:
    """The request for food or a bed a line makes of somebody close, over what the model took it for (``readings``)."""
    what = asked_for(text)
    npc_id, said = _asked_of(simulation, scene, text) if what else ("", False)
    if not npc_id or not family_help.close_to(simulation, npc_id) or family_help.sells_it(simulation, npc_id, what):
        return None
    read = next(iter(readings), None)
    if read is not None and read.confidence >= sure:
        if read.family not in _TAKEN_FOR and not (read.family in _AT_THEIR_HOME and family_help.lives_here(simulation, npc_id)):
            return None
        if read.family == "use_item" and read.target_id and not said and not _WITH_THEM.search(text):
            return None
        if not said and _meant_for_another(simulation, scene, read, npc_id, what):
            return None
    return IntentCandidate(family="party", target_id=npc_id, target_kind="person", confidence=sure, reason="model_reading",
                           slots=ReadingSlots(kin="meal" if what == family_help.MEAL else "bed"))


__all__ = ["help_asked"]
