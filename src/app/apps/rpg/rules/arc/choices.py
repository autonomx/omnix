"""The player's own choices about a story thread, and its sequel (docs/rpg/design/main-story.md, 3 and 6). Pure.

A thread whose writing job has failed for 3 campaign days offers **Retry** and **Let it go**; an ended main thread
whose sequel is offered offers **Begin** and **Decline**. Each is a turn that takes no time (the ``story_arc``
mechanic, ``choose``). ``fold_sequel`` folds the game master's sequel (``gm_arc_sequel``): a hidden throughline and
a one-line offer written from what the hero already knows.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ArcFaded,
    ArcJobWanted,
    ArcRecorded,
    ArcSequelAnswered,
    ArcSequelOffered,
    ArcStalled,
    ArcStarted,
    StateChange,
)
from app.apps.rpg.rules.arc import threads as _threads

CHOICES = ("retry", "let_go", "begin", "decline")


@dataclass(frozen=True)
class Chosen:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False


def offered(row: Mapping[str, Any]) -> list[str]:
    """The choices a thread offers now."""
    if _s(row.get("status")) == "stalled" and int(row.get("failed_days") or 0) >= _threads.STALL_CHOICE_DAYS:
        return ["retry", "let_go"]
    sequel = _d(row.get("sequel"))
    if row.get("main") is True and sequel.get("offered") and not sequel.get("answered"):
        return ["begin", "decline"]
    return []


def sequel_id(simulation: Mapping[str, Any]) -> str:
    return f"main-{sum(1 for row in _threads.threads(simulation) if row.get('main') is True) + 1}"


def choose(simulation: Mapping[str, Any], thread_id: str, choice: str, *, revision: int) -> Chosen:
    """A choice the thread offers, as a turn; any other is refused, with no turn taken."""
    from app.apps.rpg.rules.routines import clock

    row = _threads.thread(simulation, thread_id)
    if row is None or choice not in offered(row):
        return Chosen(lines=["That story offers no such choice now."], refused=True)
    now, title = clock(simulation), _s(row.get("title")) or "The story"
    if choice == "retry":
        wanted = _d(row.get("wanted"))
        job = "start" if "start" in wanted else "act"
        act = int(_d(wanted.get(job)).get("act") or _threads.act_number(row) + 1)
        # One failure short of the choice, so a second press cannot set aside what is being written: it is offered
        # again if this try fails too.
        return Chosen([ArcJobWanted(thread_id=thread_id, job=job, act=act, revision=revision, minute=now),  # type: ignore[arg-type]
                       ArcStalled(thread_id=thread_id, failed_days=_threads.STALL_CHOICE_DAYS - 1, minute=now,
                                  refused=_s(row.get("refused")))],
                      ["The game master takes up the story again."])
    if choice == "let_go":
        return Chosen([ArcRecorded(thread_id=thread_id, entry={"kind": "faded", "reason": "let_go", "minute": now}),
                       ArcFaded(thread_id=thread_id, reason="let_go")], [f"You let {title} go."])
    if choice == "decline":
        return Chosen([ArcSequelAnswered(thread_id=thread_id, answer="decline")], ["The story rests where it ended."])
    sequel = _d(_d(row.get("sequel")).get("throughline"))
    new_id = sequel_id(simulation)
    throughline = {**{key: value for key, value in sequel.items() if key != "notes"},
                   "began_at": _s(row.get("scope")) or "personal",
                   "epic_facts": list(_d(row.get("throughline")).get("epic_facts") or [])}
    return Chosen([ArcSequelAnswered(thread_id=thread_id, answer="begin"),
                   ArcStarted(thread_id=new_id, source="sequel",
                              thread={"main": True, "throughline": throughline, "follows": thread_id,
                                      "started_minute": now, "notes": list(sequel.get("notes") or [])}),
                   ArcJobWanted(thread_id=new_id, job="act", act=1, revision=revision, minute=now)],
                  ["A new story begins."])


def fold_sequel(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """The sequel to an ended main thread (``gm_arc_sequel``, section 6): a full throughline, hidden as any is, and
    an offer that names nothing the hero does not know."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.arc.acts import check_throughline
    from app.apps.rpg.rules.quest import story as _story

    simulation = _d(_sections.simulation_state_of(document))
    row = _threads.thread(simulation, _s(payload.get("thread_id")))
    wanted = _d(_d((row or {}).get("wanted")).get("sequel"))
    revision = int(payload.get("revision") if payload.get("revision") is not None else -1)
    if row is None or not wanted or revision != int(wanted.get("revision") or 0) or _d(row.get("sequel")).get("offered"):
        return refused("no ended main story waits for its sequel, or it was asked for in another timeline")
    offer = _story._text(payload.get("offer"), 300)
    try:
        throughline = check_throughline(simulation, _d(payload.get("throughline")))
        if not offer:
            raise _story._Refused("a sequel has its offer")
        # Neither the new story's names nor what the hero never learned of the one that ended.
        unrevealed = [throughline["title"], *_threads.force_names(simulation, {"throughline": throughline}),
                      *_threads.unrevealed_names(simulation, row)]
        if _threads.names_in(offer, unrevealed):
            raise _story._Refused("the offer names what the hero does not know")
        _story._secret_free(_story._Package(document, f"sequel:{_s(row['id'])}"), [offer, *_story._texts(throughline)])
    except _story._Refused as exc:
        return refused(str(exc))
    except (TypeError, ValueError, ArithmeticError) as exc:
        return refused(f"unreadable: {type(exc).__name__}")
    notes = [_story._text(note, 300) for note in payload.get("notes") or () if _s(note)][:3]
    return Folded([ArcSequelOffered(thread_id=_s(row["id"]), offer=offer, sequel={**throughline, "notes": notes})])


__all__ = ["CHOICES", "Chosen", "choose", "fold_sequel", "offered", "sequel_id"]
