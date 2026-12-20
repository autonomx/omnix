"""Joining small talk (docs/rpg/design/npc-chatter.md, 6): the lines the player was shown, read before the turn begins.

The browser says which conversation and how many of its lines it showed; the server reads those lines, and only those,
since an answer to words the player never saw would make no sense. They go with the turn's stored command, so a replay
hands them back (``lines``) and never looks for the conversation, which is kept only a while.
"""
from __future__ import annotations

from collections.abc import Mapping
from contextvars import ContextVar
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

OVER = "That conversation is over."
_OVERHEARD: ContextVar[dict[str, Any]] = ContextVar("RPG_OVERHEARD", default={})


def overheard() -> dict[str, Any]:
    """The small talk this turn joins, ``{"id", "speakers": [{"npc_id", "name"}], "lines": [{"npc_id", "name",
    "text"}]}``; {} on any other turn."""
    return _OVERHEARD.get()


def let_go() -> None:
    _OVERHEARD.set({})


def join(session: Mapping[str, Any], session_id: str, asked: Mapping[str, Any]) -> tuple[str, str]:
    """The turn joins the small talk ``asked`` names: (why it can't, the one who spoke last, whom the hero speaks to).
    ``asked`` is ``{"id", "shown"}`` from the play screen, or what an earlier run of the turn recorded."""
    let_go()
    if not asked:
        return "", ""
    simulation = _d(_sections.simulation_state_of(session))
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return "Not in the middle of a fight.", ""
    talk = dict(asked) if isinstance(asked.get("lines"), list) else _read(session_id, asked)
    lines = [{key: _s(_d(line).get(key)) for key in ("npc_id", "name", "text")} for line in _l(talk.get("lines"))]
    speakers = [{key: _s(_d(person).get(key)) for key in ("npc_id", "name")} for person in _l(talk.get("speakers"))]
    if not lines or not speakers:
        return OVER, ""
    if not all(_still_here(simulation, person["npc_id"]) for person in speakers):
        return "One of them is no longer there to talk to.", ""
    _OVERHEARD.set({"id": int(talk.get("id") or 0), "speakers": speakers, "lines": lines})
    return "", lines[-1]["npc_id"]


def _still_here(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """With the hero, awake and not held: who may talk in passing may still be talked to."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.ambient_talk import people_here

    present = _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))
    return npc_id in present and npc_id in people_here(
        simulation, routines.hero_location(simulation), routines.clock(simulation), hearing="room", addressee="").pool


def _read(session_id: str, asked: Mapping[str, Any]) -> dict[str, Any]:
    """The first ``shown`` lines of a kept conversation, each with its speaker's name; {} when it isn't kept."""
    from app.apps.rpg.session.chatter import kept_conversation

    talk = kept_conversation(session_id, int(asked.get("id") or 0))
    return {**talk, "lines": talk["lines"][: max(1, int(asked.get("shown") or 1))]} if talk else {}


__all__ = ["OVER", "join", "let_go", "overheard"]
