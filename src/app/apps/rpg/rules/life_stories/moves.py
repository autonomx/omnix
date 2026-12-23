"""Who may move somebody a story holds (docs/rpg/design/life-stories.md, "Who may move them"; Q-992, Q-995). Pure.

Everyone a story thread that isn't over has named, and the person a life story follows, are sent away only by what is
theirs: their own thread, another's act that names them in a crossing, a quest that needs them, a step their author
wrote for them, and a fact of the world that comes about. The game master, of its own accord, and the force of another
thread never move them. One function answers, asked when a move is written, at the one place each kind comes through.

It is not done through ``direction.protected``, which also shields its people from arrest, leads and meetings.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any, Literal

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.life_stories.switch import on

By = Literal["game_master", "force", "act", "written"]


def followed(simulation: Mapping[str, Any]) -> str:
    """The person the open life story follows, or ""."""
    return _s(_d(_d(_d(_sections.quest_state_of(simulation)).get("life_stories")).get("open")).get("npc_id"))


def held_by(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """The threads that aren't over and have named somebody."""
    from app.apps.rpg.rules.arc import threads

    return {_s(row.get("id")) for row in threads.unresolved(simulation) if npc_id in threads.cast_of(row)}


def refused(simulation: Mapping[str, Any], npc_id: str, by: By, *, threads: Collection[str] = (),
            needed: Collection[str] = ()) -> str:
    """Why this may not move them, or "" when it may. ``threads`` is whose act or force it is (and the one an act
    merges); ``needed`` is whom a crossing of that act names, or whom the quest that moves them needs itself."""
    if not on():
        return ""
    holders = held_by(simulation, npc_id)
    if holders & set(threads) or npc_id in set(needed):
        return ""
    if holders:
        return {"game_master": "a story has a hold on them, and only what is theirs moves them",
                "force": "a force never moves the people of another story",
                "act": f"{npc_id} is another story's: only a crossing that names them moves them",
                "written": f"{npc_id} is a story thread's: only a story that needs them itself moves them"}[by]
    if by != "act" and npc_id == followed(simulation):
        return "their own life is being followed, and nothing sends them away in the middle of it"
    return ""


def kept(simulation: Mapping[str, Any], by: By, *, threads: Collection[str] = ()) -> set[str]:
    """Everyone this may not move, to tell a writer beforehand. The refusal is what counts."""
    from app.apps.rpg.rules.arc import threads as _threads

    if not on():
        return set()
    held = {person for row in _threads.unresolved(simulation) for person in _threads.cast_of(row)}
    return {npc for npc in held | {followed(simulation)} if npc and refused(simulation, npc, by, threads=threads)}


def moved_by(goals: Sequence[Any] = (), effects: Sequence[Mapping[str, Any]] = ()) -> list[str]:
    """Whom a package moves: by a step of a goal it gives, or by an effect of one of its facts."""
    stepping = [_s(goal.npc_id) for goal in goals
                if any(isinstance(_d(beat).get("move"), Mapping) for beat in _l(_d(goal.goal).get("beats")))]
    sent = [_s(_d(effect["whereabouts"]).get("npc")) for effect in effects
            if isinstance(effect.get("whereabouts"), Mapping)]
    return list(dict.fromkeys(npc for npc in [*stepping, *sent] if npc))


def of_package(simulation: Mapping[str, Any], by: By, moved: Sequence[str], *, threads: Collection[str] = (),
               needed: Collection[str] = ()) -> str:
    """The first reason a package may not move one of those it moves, or ""."""
    return next((why for npc in moved if (why := refused(simulation, npc, by, threads=threads, needed=needed))), "")


__all__ = ["By", "followed", "held_by", "kept", "moved_by", "of_package", "refused"]
