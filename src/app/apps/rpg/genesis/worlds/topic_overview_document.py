"""A forged topic's lore page, from its entities' own summaries (docs/rpg/design/world-forge.md).

A topic's documents are optional in the model's contract (``generation_contract_bundle.CollectionPolicy``), and a
model writing one entity at a time leaves them out, so a world can reach publication with no lore page at all, which
the canon refuses (``canon_compiler``: ``lore_documents``). Such a topic gets one page, titled as the topic is, that
gathers what the model wrote of each entity in it: its short summary, in the order listed. Nothing is invented and
no secret is read (secrets are their own fields; a summary never is one). The page is as visible as its entities:
when they share one visibility it takes it, otherwise it is game-master canon, so a page reveals nothing before the
entities it describes are discovered (``canon_compiler._discovery_state``). Pure: it reads the rows and returns the
page, or None when no entity has a summary.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

_HIDDEN = "game_master_canon"


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _cut(text: str, limit: int) -> str:
    """``text`` up to ``limit`` characters, ended at a sentence where one ends in reach, else at a word."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    sentence = max(head.rfind(". "), head.rfind("! "), head.rfind("? "))
    if sentence >= limit // 3:
        return head[: sentence + 1]
    return head.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def overview_document(topic_id: str, title: str, entities: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    kept = [entity for entity in entities if _text(entity.get("id")) and _text(entity.get("short_summary"))]
    if not kept:
        return None
    rows = [(_text(entity.get("id")), _text(entity.get("short_summary"))) for entity in kept]
    visibilities = {_text(entity.get("visibility")) or _HIDDEN for entity in kept}
    visibility = visibilities.pop() if len(visibilities) == 1 else _HIDDEN
    full_text = "\n\n".join(summary for _entity_id, summary in rows)
    return {
        "document_id": f"doc:{topic_id}:overview",
        "title": _text(title) or topic_id.replace("_", " ").title(),
        "full_text": full_text,
        "summary_500": _cut(" ".join(summary for _entity_id, summary in rows), 500),
        "summary_120": _cut(rows[0][1], 120),
        "entities": [entity_id for entity_id, _summary in rows],
        "visibility": visibility,
        "assembled_from": "entity_short_summaries",
    }


__all__ = ["overview_document"]
