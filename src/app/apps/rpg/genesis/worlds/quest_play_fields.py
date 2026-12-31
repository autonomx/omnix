"""A quest's play, between the canon's shape and the editor's (RQ-2.0): ``quest_play_of`` reads a canon quest row's
steps, ways and facts as the editor's ``QuestPlay`` shape; ``quest_canon_fields`` writes a ``QuestPlay`` back as the
canon keeps it. Split from ``world_play_sections``, which calls them.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.rules.quest.marks import way_marks

from .world_play_sections import _CONDITION_KINDS, FactWrite, QuestCondition, QuestPlay, _mapping, _rows


def _condition_play(condition: Mapping[str, Any]) -> dict[str, Any]:
    """A condition as the canon keeps it (``{"defeat": id, "count": 3}``) in the editor's shape."""
    kind = next((key for key in _CONDITION_KINDS if condition.get(key)), "")
    about = condition.get("about")
    return {"kind": kind, "subject": str(condition.get(kind) or ""),
            **({"about": [str(word) for word in (about if isinstance(about, (list, tuple)) else [about]) if word]}
               if about else {}),
            **({"count": condition["count"]} if condition.get("count") else {}),
            **({"target": str(condition["target"])} if condition.get("target") else {}),
            **({"value": condition["value"]} if kind == "fact" and "value" in condition else {}),
            **({"at_least": condition["at_least"]} if kind == "regard" and condition.get("at_least") else {}),
            **({"grade": str(condition["grade"])} if kind == "member" and condition.get("grade") else {})}


def _step_play(step: Mapping[str, Any]) -> dict[str, Any]:
    if _rows(step.get("any_of")):
        ways: list[Any] = [way if isinstance(way, (list, tuple)) or (isinstance(way, Mapping) and "all_of" in way) else [way]
                for way in _rows(step["any_of"])]
    else:
        ways = [_rows(step.get("all_of") or step.get("conditions"))]
    plays: list[Any] = []
    for way in ways:
        told, sets = "", []
        if isinstance(way, Mapping) and "all_of" in way:  # a way with its own telling, and the facts it leaves
            told, sets = str(way.get("told") or ""), _rows(way.get("sets"))
            way = _rows(way.get("all_of"))
        elif len(ways) == 1:
            told, sets = str(step.get("told") or ""), _rows(step.get("sets"))
        marks = (way_marks(step, len(plays)) if isinstance(ways[len(plays)], Mapping) or len(ways) == 1 else {})
        plays.append({"conditions": [_condition_play(_mapping(row)) for row in way], **({"told": told} if told else {}),
                      **({"sets": sets} if sets else {}), **marks})
    return {"id": step.get("id") or "", "summary": step.get("summary"), "ways": plays}


def quest_play_of(row: Mapping[str, Any]) -> dict[str, Any]:
    """A canon quest row's play fields in the editor's shape (``QuestPlay``)."""
    return {"id": row.get("id"),
            **{key: row[key] for key in ("giver_id", "deadline_hours", "sets", "requires", "forbids", "promises") if row.get(key)},
            "steps": [_step_play(_mapping(step)) for step in _rows(row.get("steps"))]}


def _condition_canon(condition: QuestCondition) -> dict[str, Any]:
    return {condition.kind: condition.subject, **({"about": list(condition.about)} if condition.about else {}),
            **({"count": condition.count} if condition.kind == "defeat" and condition.count > 1 else {}),
            **({"target": condition.target} if condition.kind in {"check", "give", "guise"} and condition.target else {}),
            **({"value": condition.value} if condition.kind == "fact" else {}),
            **({"at_least": condition.at_least} if condition.kind == "regard" else {}),
            **({"grade": condition.grade} if condition.kind == "member" and condition.grade else {})}


def quest_canon_fields(play: QuestPlay) -> dict[str, Any]:
    """A quest's play fields as the canon keeps them and ``rules/quest/progress.py`` reads them: a step of one way
    is ``all_of`` its conditions; of several, ``any_of`` them (each a condition, or a list that must all hold)."""
    steps = []
    for step in play.steps:
        ways = [[_condition_canon(condition) for condition in way.conditions] for way in step.ways]
        if len(ways) == 1:
            steps.append({"id": step.id, "summary": step.summary, "all_of": ways[0],
                          **({"told": step.ways[0].told} if step.ways[0].told else {}),
                          **({"sets": _facts(step.ways[0].sets)} if step.ways[0].sets else {}),
                          **step.ways[0].marks()})
            continue
        any_of: list[Any] = [
            {"all_of": way, **({"told": play_way.told} if play_way.told else {}),
             **({"sets": _facts(play_way.sets)} if play_way.sets else {}), **play_way.marks()}
            if play_way.told or play_way.sets or play_way.marks() else way[0] if len(way) == 1 else way
            for way, play_way in zip(ways, step.ways)]
        steps.append({"id": step.id, "summary": step.summary, "any_of": any_of})
    return {**({"steps": steps} if steps else {}), **({"giver_id": play.giver_id} if play.giver_id else {}),
            **({"deadline_hours": play.deadline_hours} if play.deadline_hours is not None else {}),
            **({"sets": _facts(play.sets)} if play.sets else {}),
            **{key: dict(getattr(play, key)) for key in ("requires", "forbids") if getattr(play, key)},
            **({"promises": [row.model_dump(mode="json") for row in play.promises]} if play.promises else {})}


def _facts(rows: tuple[FactWrite, ...]) -> list[dict[str, Any]]:
    return [row.model_dump(mode="json") for row in rows]


__all__ = ["quest_canon_fields", "quest_play_of"]
