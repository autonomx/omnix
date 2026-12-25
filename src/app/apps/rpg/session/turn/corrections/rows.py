"""Corrections of the rows the model wrote, before any of them is held to be a reading."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.ability_use import named_by_itself
from app.apps.rpg.session.turn.intent_decide import CLOSE
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled
from app.apps.rpg.session.turn.intent_prompt import TRUSTED
from app.apps.rpg.session.turn.intent_rows import _with_ids
from app.apps.rpg.session.turn.naming import words_of as _words


@correction("I talk to the Moth")
def ability_not_talk(line: Line) -> list[dict[str, Any]] | None:
    """An ability of the hero's own, named by itself, was said to the archivist standing by."""
    used = {entity.entity_id for entity in line.scene.entities if entity.kind == "ability"
            and any(_words(name) == _words(line.text).removeprefix("i ") for name in entity.names)}
    if len(used) != 1 or not line.rows or _s(line.rows[0].get("family")) != "talk":
        return None
    return [{"family": "ability", "target_id": used.pop(), "confidence": TRUSTED + CLOSE}]


@correction("I use Iron Grip")
def perk_by_name(line: Line) -> ModelReading | None:
    """A perk works of itself, and is no act: named as one, the rule says so."""
    if not line.rows or _s(line.rows[0].get("family")) != "ability":
        return None
    own = named_by_itself(line.document, line.text)
    return settled("ability", own, "ability", confidence=TRUSTED + CLOSE) if own else None


@correction("I speak to the warden")
def words_to_ids(line: Line) -> list[dict[str, Any]]:
    """What is meant by a word in place of an id; a growth choice is no thing of the scene, and stays as it is."""
    return [_with_ids(row, line.scene, line.text) if _s(row.get("target_id")) not in line.choices else row for row in line.rows]


__all__ = ["ability_not_talk", "perk_by_name", "words_to_ids"]
