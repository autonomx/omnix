"""What leaves the server of the story threads (docs/rpg/design/main-story.md, "What the narrator is told" and
"Redaction"). Pure.

The ``arc`` section never leaves as it is stored: the player view carries ``stories``, a projection of the revealed
threads (their revealed parts, the force's word once the force is known, the public part of the record and the
choices they offer), and a turn's report carries the arc's changes by their type and ids only, but for a reveal and
a retitle, which tell what the hero has just learned. The loose ends, the ground's number, ``at_cap_since``,
``moves_fired``, ``dormant_until``, the candidates, the unrevealed throughline and any unrevealed thread stay in.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ArcActLinked,
    ArcCandidateKept,
    ArcCrossed,
    ArcDormant,
    ArcEnded,
    ArcFormed,
    ArcGroundChanged,
    ArcJobWanted,
    ArcRecorded,
    ArcSequelOffered,
    ArcStalled,
    ArcStarted,
    StateChange,
)
from app.apps.rpg.foundation.state import arc_book as _threads

_SHOWN_PARTS = ("premise", "question")


def public_record(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero saw happen (section 2): each act's title, scope, ways and ending (title and told), the moves as
    rumours, recurring people's lines, crossings and merges; never loose ends, facts, ground or a hidden truth."""
    shown = []
    for entry in map(_d, _l(row.get("record"))):
        kind = _s(entry.get("kind"))
        if kind in {"act", "woven"}:
            shown.append({key: entry[key] for key in ("kind", "act", "title", "scope", "ways", "status") if key in entry}
                         | {"ending": {key: _d(entry.get("ending")).get(key) for key in ("title", "told")}})
        elif kind == "move" and _s(entry.get("rumour")):
            shown.append({"kind": "move", "rumour": entry["rumour"]})
        elif kind == "interruption":  # the title of an act the hero was offered; one held unseen, unnamed
            shown.append({key: entry[key] for key in ("kind", "act", "quest_id")
                          if key in entry} | ({"title": entry["title"]} if entry.get("offered") and "title" in entry else {}))
        elif kind in {"person", "crossing", "merge"}:
            shown.append({key: value for key, value in entry.items() if key not in {"facts", "notes"}})
    return shown


def _player_record(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The public record as the player sees it: a crossing or merge with a thread still hidden left out, so a revealed
    card never betrays a hidden thread; a recurring person who is the unrevealed force, or its leader, left out; and
    what a crossing changed (fact names among it) kept in."""
    hidden = {_s(other.get("id")) for other in _threads.threads(simulation) if not _threads.is_shown(other)}
    force = _d(_d(row.get("throughline")).get("force"))
    unspoken = [] if "force" in _threads.revealed(row) else _threads.force_names(simulation, row)
    shown = []
    for entry in public_record(row):
        kind = _s(entry.get("kind"))
        if kind == "person" and unspoken and (_s(entry.get("person")) == _s(force.get("id"))
                                              or _threads.names_in(_s(entry.get("name")), unspoken)):
            continue  # the force (or its leader) met again stays off the card until the force is revealed
        if kind == "crossing":
            if hidden & {_s(thread) for thread in _l(entry.get("threads"))}:
                continue
            entry = {key: value for key, value in entry.items() if key != "changes"}
        elif kind == "merge" and _s(entry.get("from")) in hidden:
            continue
        shown.append(entry)
    return shown


def card(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A revealed thread's card under Stories (section 4)."""
    from app.apps.rpg.rules.arc.choices import offered

    throughline, known = _d(row.get("throughline")), _threads.revealed(row)
    status = _s(row.get("status"))
    shown: dict[str, Any] = {
        "id": _s(row.get("id")), "main": row.get("main") is True,
        "status": "running" if status in {"forming", "dormant"} else status,
        "title": _s(row.get("title")) or (_s(throughline.get("title")) if "title" in known else ""),
        **({"link": _s(row.get("link"))} if _s(row.get("link")) else {}),
        **{part: _s(throughline.get(part)) for part in _SHOWN_PARTS if part in known and _s(throughline.get(part))},
        "record": _player_record(simulation, row), "choices": offered(row)}
    if _l(row.get("title_history")):
        shown["title_history"] = [_s(title) for title in _l(row.get("title_history")) if _s(title)]
    if "force" in known:
        shown["force"] = {"name": _s(_d(throughline.get("force")).get("name")),
                          "word": _threads.ground_word(int(row.get("ground") or 0))}
    if status in {"resolved", "lost"}:
        shown["ending"] = _s(row.get("ending"))
    shown.update(_offer(row))
    if status == "faded":
        shown["faded"] = _s(row.get("faded"))
    return shown


def _offer(row: Mapping[str, Any]) -> dict[str, Any]:
    """A sequel's one-line offer while it waits for Begin or Decline (section 6): written from what the hero knows."""
    sequel = _d(row.get("sequel"))
    return {"offer": _s(sequel.get("offered"))} if _s(sequel.get("offered")) and not sequel.get("answered") else {}


def _waiting(row: Mapping[str, Any]) -> dict[str, Any]:
    """A hidden thread that offers a choice (Retry and Let it go, or a sequel's Begin and Decline): only that a story
    waits on the game master, and nothing more of it (section 3)."""
    from app.apps.rpg.rules.arc.choices import offered

    return {"id": _s(row.get("id")), "main": row.get("main") is True, "status": "waiting", "waiting": True,
            "title": "", "record": [], "choices": offered(row), **_offer(row)}


def stories_view(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The player's Stories: each revealed thread's card, the main thread first, and a bare "a story waits" for a
    hidden thread that offers a choice, so no choice is out of the player's reach; no candidate."""
    from app.apps.rpg.rules.arc.choices import offered

    rows = sorted(_threads.threads(simulation), key=lambda row: row.get("main") is not True)
    return [card(simulation, row) if _threads.is_shown(row) else _waiting(row)
            for row in rows if _threads.is_shown(row) or offered(row)]


def narrator_lines(simulation: Mapping[str, Any]) -> list[str]:
    """What the narrator is told of the story threads ("What the narrator is told"): for each unresolved thread the
    hero has seen, the parts revealed so far and, once the force is known, its name and word; one sentence group a thread,
    the main thread first. Built from the player's own card, so the narrator learns nothing the player cannot read:
    no thread before its link, no unrevealed part, no loose ends, ground number or hidden aims. The current act
    reaches the narrator as its story quest's stage, and a force's move as the rumour it was folded as."""
    lines = []
    for row in sorted(_threads.unresolved(simulation), key=lambda row: row.get("main") is not True):
        if not _threads.is_shown(row):  # nothing of a thread before its link; ended threads are left out above
            continue
        shown = card(simulation, row)
        kind = "main story" if shown.get("main") else "story"
        head = f'The hero\'s {kind} "{shown["title"]}"' if _s(shown.get("title")) else f"The hero's {kind}"
        parts = [head + ":"]
        parts += [f"{_s(shown[key]).rstrip('.')}." for key in ("link", "premise") if _s(shown.get(key))]
        if _s(shown.get("question")):
            parts.append(f"Its question: {_s(shown['question'])}")
        force = _d(shown.get("force"))
        if _s(force.get("name")):
            parts.append(f"Behind it: {_s(force['name'])}, {_s(force.get('word')).lower() or 'quiet'} now.")
        lines.append(" ".join(parts))
    return lines


def public_arc_change(change: StateChange) -> StateChange:
    """An arc change as a turn's report may carry it: by type and ids only (``ArcRevealed`` and ``ArcRetitled`` as
    they are, and the rest of the plain ones, which carry no private text)."""
    if isinstance(change, ArcStarted):
        return change.model_copy(update={"thread": {}})
    if isinstance(change, ArcFormed):
        return change.model_copy(update={"throughline": {}, "notes": []})
    if isinstance(change, ArcActLinked):
        return change.model_copy(update={"notes": [], "title": "", "cast": [], "places": [], "scope": "personal",
                                         "finale": False, "replaces": False})
    if isinstance(change, ArcGroundChanged):
        return change.model_copy(update={"delta": 0, "reason": "", "fired": [], "at_cap_since": None,
                                         "clock": False})
    if isinstance(change, ArcRecorded):
        return change.model_copy(update={"entry": {"kind": _s(change.entry.get("kind"))}})
    if isinstance(change, ArcCrossed):
        return change.model_copy(update={"through": "", "changes": []})
    if isinstance(change, ArcCandidateKept):
        return change.model_copy(update={"candidate": {}})
    if isinstance(change, ArcDormant):
        return change.model_copy(update={"until": {}})
    if isinstance(change, ArcEnded):
        return change.model_copy(update={"ending": ""})
    if isinstance(change, ArcSequelOffered):
        return change.model_copy(update={"sequel": {}})
    if isinstance(change, ArcJobWanted):
        return change.model_copy(update={"quest_id": "", "act": 0})  # a move's act is the ground it fired at
    if isinstance(change, ArcStalled):
        return change.model_copy(update={"refused": ""})  # the checks' reasons name hidden titles and entries
    return change


__all__ = ["card", "narrator_lines", "public_arc_change", "public_record", "stories_view"]
