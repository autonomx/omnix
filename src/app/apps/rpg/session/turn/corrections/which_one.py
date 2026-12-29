"""Corrections of whom or what a line means, when the words it uses fit two or more ("the guard", with one at the gate and
one in the next town): code narrows them, by who and what is here, whom the hero talks with, and what was just named. Two
people here still left are asked between, and so are two things when the act can't be taken back
(docs/rpg/design/after-hollowmere-plan.md, 1b)."""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.left_behind import turns_told
from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity
from app.apps.rpg.session.turn.intent_line import Line, ModelReading, correction, settled
from app.apps.rpg.session.turn.naming import words_of

_KINDS = frozenset({"person", "item"})
_CANT_BE_TAKEN_BACK = frozenset({"give", "drop", "sell"})
# Acts put to one person here; whom a line is about, or leaves unsaid, is for the reading to say.
_PUT_TO_ONE = frozenset({"talk", "give", "attack", "party", "sell", "pay", "steal", "stealth", "treat", "check", "lend"})
_ANY_OF_THEM = re.compile(r"(?:\b(?:an?|any|some|another|one of the|either|every|each|all(?: the)?|both(?: the)?|two|three)) $")


def _bare(name: str) -> str:
    return re.sub(r"^(?:an?|the) ", "", words_of(name))


def _named(line: Line) -> Iterator[tuple[str, list[SceneEntity]]]:
    """Each name the line says, longest first, with all it is a name of; a name inside a longer one is not said by itself
    ("the iron dagger" names no other dagger), and one said of any of them names none."""
    fits: dict[str, list[SceneEntity]] = {}
    for entity in line.scene.entities:
        if entity.kind in _KINDS:
            for name in {_bare(name) for name in entity.names}:
                if name and f" {name} " in line.said:
                    fits.setdefault(name, []).append(entity)
    left = line.said
    for name in sorted(fits, key=lambda one: (-len(one), one)):
        at = left.find(f" {name} ")
        if at < 0:
            continue
        if _ANY_OF_THEM.search(left[: at + 1]) is None:
            yield name, fits[name]
        left = left.replace(f" {name} ", " | ")


def _just_named(line: Line, among: list[SceneEntity]) -> list[SceneEntity]:
    """Those of them the last turn named in full, in the player's words or the game's."""
    rows = turns_told(_d(_sections.runtime_state_of(line.document)))
    last = _d(rows[-1]) if rows else {}
    told = f" {words_of(' '.join([_s(last.get('player_input')), _s(last.get('summary')), *map(_s, _l(last.get('outcome_lines')))]))} "
    return [entity for entity in among if entity.names and f" {_bare(entity.names[0])} " in told]


def _nearest(line: Line, among: list[SceneEntity]) -> list[SceneEntity]:
    """Those of them the line can mean: here or carried before the rest, then whom the hero talks with, then the one just
    named. Things alike by name are one."""
    here = [entity for entity in among if entity.here] or among
    focus = [entity for entity in here if entity.entity_id == line.scene.focus_id]
    if focus:
        return focus
    just = _just_named(line, here) if len(here) > 1 else []
    kept = just if len(just) == 1 else here
    return list({_bare(entity.names[0]): entity for entity in reversed(kept)}.values())[::-1]


def _meant_by(line: Line, target_id: str | None) -> list[SceneEntity]:
    """The ones the line can mean by the name it gives ``target_id``; none when it isn't named by one that fits another."""
    for _, among in _named(line):
        ids = {entity.entity_id for entity in among}
        if len(ids) > 1 and target_id in ids:
            return _nearest(line, among)
    return []


def _with(reading: IntentCandidate, second: bool, entity: SceneEntity) -> IntentCandidate:
    return replace(reading, second_target_id=entity.entity_id) if second \
        else replace(reading, target_id=entity.entity_id, target_kind=entity.kind)


@correction("I greet the guard")
def nearest_meant(line: Line) -> ModelReading | None:
    """The guard of another town was greeted with one standing here, and of two here the model picked one and said nothing."""
    reading = line.decided.reading
    if reading is None or reading.asks:
        return None
    changed = reading
    for second, target in ((False, reading.target_id), (True, reading.second_target_id)):
        meant = _meant_by(line, target)
        if not meant or not meant[0].here:
            continue
        if len(meant) == 1:
            changed = changed if meant[0].entity_id == target else _with(changed, second, meant[0])
        elif meant[0].kind == "person" and (second or reading.family in _PUT_TO_ONE) or \
                meant[0].kind == "item" and reading.family in _CANT_BE_TAKEN_BACK:
            first = sorted(meant, key=lambda entity: entity.entity_id != target)[:3]
            return replace(line.decided, reading=None, between=tuple(_with(changed, second, entity) for entity in first))
    return replace(line.decided, reading=changed) if changed != reading else None


@correction("Which guard do you mean?")
def one_left(line: Line) -> ModelReading | None:
    """It was asked which of two was meant, when only one of them is here, was being talked with, or had just been named."""
    if line.about not in _PUT_TO_ONE | {"drop", "equip", "use_item", "look"} or line.about == "check":
        return None
    for _, among in _named(line):
        if len({entity.entity_id for entity in among}) > 1 and len(meant := _nearest(line, among)) == 1 and meant[0].here:
            one: Any = meant[0]
            if (one.kind == "person") is (line.about not in {"drop", "equip", "use_item", "sell", "give"}) or line.about == "look":
                return settled(line.about, one.entity_id, one.kind)
    return None


__all__ = ["nearest_meant", "one_left"]
