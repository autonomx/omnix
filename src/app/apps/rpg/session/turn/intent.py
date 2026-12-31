"""Step 2 (evolution roadmap EV-9; RQ-3.2): the intent call reads every typed line.

One structured call returns ranked readings, each a family the pipeline runs and
what in the scene it is aimed at, with the typed slots the rules need (how many, how long, how to rest, the topics a
line asks a person about, the quest step it answers, and the rest of ``rules/intent/reading.ReadingSlots``); or, when
the line is unclear, the one question to ask. The planner keeps only what it can carry out: a family it runs, a target
that is really here of a kind that family takes, and each slot checked against the scene and the rules (an unknown
slot is dropped, never guessed). The best reading is planned; when two stay close, the turn asks which was meant; when
none is left, the line is asked about and no time passes (``unplayed.not_read``); an attempt no rule covers is a reading of its
own (``attempt``), and a second act in the line is marked beside them (``second_act.py``). With no model, or none in time,
there is no reading, and only the cards the game offers run (RQ-8.8).

Code looks at the player's words too, but only beside the model's reading: it mends one that misses what the line
plainly says. Those corrections are in ``corrections/``, listed in the order they are run (``corrections/order.py``); each
has a name (``intent_corrections.py``), and a line says which of them changed it.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.left_behind import turns_told
from app.apps.rpg.narration.world_data import world_prompt
from app.apps.rpg.rules.intent.reading import STATUS_TOPICS, SceneView
from app.apps.rpg.rules.undertakings.card import in_hand
from app.apps.rpg.session.turn.companion_orders import places_to_hold
from app.apps.rpg.session.turn.corrections import order
from app.apps.rpg.session.turn.intent_asked import standing
from app.apps.rpg.session.turn.intent_corrections import Corrections, named as with_names
from app.apps.rpg.session.turn.intent_decide import CLOSE, answered, beside_already, decide
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, corrected
from app.apps.rpg.session.turn.intent_lists import fed_first as fed_first
from app.apps.rpg.session.turn.intent_prompt import CHECK_KINDS as CHECK_KINDS, FAMILIES, TRUSTED, _HOLDS, _ORDERS_MEAN, _PLANS_PROMPT, _PROMPT
from app.apps.rpg.session.turn.intent_rows import _broken, _parse, valid_readings
from app.apps.rpg.session.turn.intent_scene import (
    SCENE_MOST as SCENE_MOST, _all_growth as _all_growth, _each_named as _each_named, _foes, _hero_rows, _level_choices,
    _scene_rows, choice_names,
)
from app.apps.rpg.foundation.state.party_book import ORDERS

logger = logging.getLogger(__name__)
INTENT_TIMEOUT_SECONDS = 10.0


def _just_asked(document: Mapping[str, Any]) -> dict[str, str]:
    """The question the game ended the last turn with, and the line it was about: "Which power do you want to learn:
    Ghosthand or Talk to the Moth?" was answered with "Talk to the Moth", which was read as a line of its own."""
    last = _d((turns_told(_d(_sections.runtime_state_of(document))) or [{}])[-1])
    question = _s(last.get("narration"))
    if last.get("action_type") != "clarification" or not question.endswith("?"):
        return {}
    return {"the_line_before": _s(last.get("player_input"))[:300], "question": question[:300]}


@model_call("intent")
def read_with_model(document: Mapping[str, Any], scene: SceneView, text: str) -> ModelReading:
    """The intent call's reading of ``text`` in ``scene``, with the second act the line has, if it marked one; no
    reading without a model, or past its time."""
    from app.apps.rpg.session.turn.second_act import with_second

    answers: list[str] = []
    fix = Corrections()
    first = _read(document, scene, text, answers, fix)
    decided = with_second(first, "".join(answers), scene, text, places_to_hold(document), _d(_sections.simulation_state_of(document)))
    fix((decided.reading, decided.between), "second_act", was=(first.reading, first.between))
    return with_names(decided, fix, document, scene, "".join(answers))


def _prompt(document: Mapping[str, Any], simulation: Mapping[str, Any], scene: SceneView, text: str, *, choices: list[str],
            places: Mapping[str, str], foes: list[str]) -> str:
    """The intent call's prompt: the scene and what the hero has at hand as data, and the player's line."""
    from app.apps.rpg.rules.wayside import under_way

    held, template = _hero_rows(simulation), _PROMPT
    if any(entity.kind == "undertaking" for entity in scene.entities):
        template = _PLANS_PROMPT
        held.update({"plans": plans} if (plans := in_hand(simulation)) else {})
    holds: Mapping[str, str] = _HOLDS if places else {}
    context: dict[str, Any] = {"FAMILIES": {family: meaning for family, (meaning, _) in FAMILIES.items()},
               "SCENE": _scene_rows(scene, text, fighting=bool(foes)),
               "STATUS_TOPICS": list(STATUS_TOPICS), "ORDERS": {**ORDERS, **_ORDERS_MEAN, **holds},
               **({"PLACES": places} if places else {}),
               **({"LEVEL_CHOICES": choices} if choices else {}),
               **({"CHOICE_NAMES": called} if (called := choice_names(document, choices)) else {}), **({"HERO": held} if held else {}),
               **({"fighting": foes} if foes else {}),
               **({"UNDER_WAY": " ".join(met)} if (met := under_way(simulation)) else {}),
               **({"talking_with": scene.focus_id} if scene.focus_id else {}),
               **({"JUST_ASKED": before} if (before := _just_asked(document)) else {}),
               "location": _s(_d(_sections.player_state_of(simulation)).get("location_id"))}
    return world_prompt(template, context, names={"v0": "player_input"}, v0=text[:500])


def _asked_of_the_model(gateway: Any, prompt: str) -> str | None:
    """The model's answer; none when it fails, or takes too long twice."""
    options = {"temperature": 0.0, "max_tokens": 500, "chat_template_kwargs": {"enable_thinking": False}}
    for again in (True, False):
        try:
            return _s(gateway.generate(prompt, timeout_s=INTENT_TIMEOUT_SECONDS, provider_options=options))
        except Exception as error:
            logger.warning("rpg_turn_intent_failed", exc_info=True)
            # One slow call isn't a storyteller gone: asked once more ("I pay them the 6 credits" came to nothing).
            if not again or "timeout" not in type(error).__name__.lower():
                return None
    return None


def _read(document: Mapping[str, Any], scene: SceneView, text: str, answers: list[str], fix: Corrections) -> ModelReading:
    """The reading decided on; the model's answer itself is left in ``answers``, and the name of each correction made
    to it in ``fix``."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.session.turn.second_act import home_already

    gateway = build_app_llm_gateway()
    if gateway is None:
        return ModelReading(unavailable=True)
    simulation = _d(_sections.simulation_state_of(document))
    choices, places, foes = _level_choices(simulation, document), places_to_hold(document), _foes(simulation)
    raw = _asked_of_the_model(gateway, _prompt(document, simulation, scene, text, choices=choices, places=places, foes=foes))
    if raw is None:
        return ModelReading(unavailable=True)
    raw = home_already(raw, simulation, scene, text)
    answers.append(raw)
    rows, question, about = _parse(raw)
    line = Line(document, simulation, scene, text, choices, foes, rows, question, about)
    if settled := corrected(line, order.ROWS, fix, on="rows"):
        return settled
    written = line.rows
    corrected(line, order.NAMES, fix, on="rows")
    line.readings, line.rows = valid_readings(line.rows, scene, choices=choices, places=places), written
    return _corrected(line, fix) or _not_understood(line, raw)


def _corrected(line: Line, fix: Corrections) -> ModelReading | None:
    """What the line's readings come to with each correction made in its place (``corrections/order.py``); none when
    nothing was decided and nothing is to be asked."""
    if settled := corrected(line, order.READ, fix):
        return settled
    if line.readings or line.question:
        attach_outcome("accepted")
    else:
        attach_outcome("refused" if line.rows else "malformed", "no reading the scene holds" if line.rows else "no reading")
    corrected(line, order.TOGETHER, fix)
    # Asked or supposed, not done: an answer, the hero's standing, or a look at something here; a question about a
    # place elsewhere ("what is the pass like?") is no look at it, and no deed is done. The line asks when its best
    # reading does: a lower one that would do the deed is not done either.
    line.asks = line.first is not None and line.first.asks
    if settled := corrected(line, order.ASKED, fix):
        return settled
    line.asked = tuple(reading for reading in line.readings if reading.asks or line.asks)
    if settled := corrected(line, order.MEANT, fix):
        return settled
    line.readings = standing(line.readings, line.here, line_asks=line.asks)
    line.decided = corrected(line, order.ONE_DEAL, fix) or _first_of(line, fix)
    line.decided = corrected(line, order.OF_TWO, fix) or line.decided
    if settled := corrected(line, order.DECIDED, fix):
        return settled
    if not line.decided.undecided:
        return line.decided
    if settled := corrected(line, order.UNDECIDED, fix):
        return settled
    if line.question:
        return corrected(line, order.ASKED_BACK, fix) or ModelReading(question=line.question, question_about=line.about)
    return corrected(line, order.UNREAD, fix)


def _first_of(line: Line, fix: Corrections) -> ModelReading:
    """What is decided of several readings, put in the order they are done in for that alone."""
    ordered = replace(line)
    corrected(ordered, order.FIRST, fix)
    return decide(ordered.readings)


def _not_understood(line: Line, raw: str) -> ModelReading:
    """Nothing to plan and nothing to ask: what of the line was missing, for what is told of it."""
    row = line.rows[0] if line.rows else {}
    if not line.readings and _s(row.get("family")) == "give" and not _s(row.get("target_id")):
        return ModelReading(nothing_to_give=True)  # told as a free action, food no one had was laid out and offered
    if line.asked or row.get("asks") is True:  # "could I sell my dagger somewhere?" was told none is carried
        return ModelReading(broken=_broken(raw), missing="ask")
    missing = _s(row.get("family")) if not line.readings else ""
    return ModelReading(broken=_broken(raw), missing=missing if missing in FAMILIES else "")


__all__ = ["CLOSE", "FAMILIES", "TRUSTED", "ModelReading", "answered", "beside_already", "decide", "read_with_model", "valid_readings"]
