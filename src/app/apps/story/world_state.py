"""How the story's cast and world stand at a page: the state the story itself keeps (Storyteller ST-8).

The writer's own text (a character's description, the world notes) is never changed by the story. Beside it,
each page records what it changed: for a character, where they now are and how they stand (their "now"
line); for the world, a place, thing or fact the story established or changed. The model proposes these
with the rolling summary (``page_contract``), and the writer may correct them, which is recorded the same
way on the newest page, marked ``by: "writer"``.

The state at a page is the changes of the visible run replayed in order, so undo, "Continue from here" and
a branch each show the world as it stood there. A fact the writer removed stays removed on that run: the
story cannot bring it back. A pinned entry is always sent to the model and kept as the writer left it: the
story's later changes to it are ignored, so a page written while the writer was correcting it cannot undo the
correction.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

#: Changes one page may carry from the model, and from the model and the writer together.
STORY_CHANGES_MAX = 6
PAGE_CHANGES_MAX = 200
NOW_MAX = 300
FACT_TITLE_MAX = 80
FACT_TEXT_MAX = 300


def story_state(pages: Sequence[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The state at the end of ``pages``, the visible run in order.

    ``characters`` holds a "now" line per character, ``facts`` what the story discovered; each names the page
    that last changed it and whether the writer pinned it. Both are listed in the order they first appeared.
    """
    characters: dict[str, dict[str, Any]] = {}
    facts: dict[str, dict[str, Any]] = {}
    removed: set[str] = set()
    for order, page in enumerate(pages):
        for change in page.get("changes") or []:
            kind, key = change.get("kind"), str(change.get("id") or "")
            if not key:
                continue
            by_writer = change.get("by") == "writer"
            entries = characters if kind == "character" else facts if kind == "world" else None
            if entries is None:
                continue
            if change.get("removed"):
                if by_writer:
                    entries.pop(key, None)
                    if kind == "world":
                        removed.add(key)
                continue
            if kind == "world" and key in removed and not by_writer:
                continue
            entry = entries.get(key)
            if entry is not None and entry["pinned"] and not by_writer:
                continue
            text = str(change.get("text") or "").strip()
            if entry is None:
                if not text:
                    continue  # a pin or an edit of something the run no longer has
                entry = entries[key] = {"id": key, "pinned": False}
                if kind == "world":
                    entry["title"] = ""
            if kind == "world":
                removed.discard(key)
                title = str(change.get("title") or "").strip()
                if title:
                    entry["title"] = title
            if text:
                entry["now" if kind == "character" else "text"] = text
                entry["page_id"] = page.get("id")
                entry["changed_at"] = order
            if isinstance(change.get("pinned"), bool):
                entry["pinned"] = change["pinned"]
    return {"characters": list(characters.values()), "facts": list(facts.values())}


def same_facts(changes: Sequence[dict[str, Any]], facts: Sequence[Mapping[str, Any]],
                key: Any) -> list[dict[str, Any]]:
    """The page's world changes under the ids the run already has: a fact the writer renamed is matched by its
    new title or its old one, so the story's change updates it rather than starting a second one. ``key`` makes
    a title comparable (``page_contract.name_key``)."""
    known: dict[str, str] = {}
    for fact in facts:
        known.setdefault(key(fact.get("title")), str(fact["id"]))
        known.setdefault(str(fact["id"]), str(fact["id"]))
    matched = []
    for change in changes:
        if change.get("kind") == "world":
            fact_id = known.get(key(change.get("title"))) or known.get(str(change.get("id")))
            if fact_id:
                change = {**change, "id": fact_id}
        matched.append(change)
    return matched


def facts_for_prompt(facts: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The facts in the order they go to the model while room lasts: pinned first, then the newest."""
    return sorted(facts, key=lambda fact: (not fact.get("pinned"), -int(fact.get("changed_at") or 0)))
