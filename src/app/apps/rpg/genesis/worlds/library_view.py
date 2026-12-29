"""What the web is sent of the world library and of one world's page in it: the parts the panels read.

``read_world_detail`` holds every whole revision, release, topic and run, which the authoring services need. A generated
world of twenty topics and seven revisions came to 192 MB that way, sent at every opening of the page and every two
seconds while a run was going (the Hollowmere playtest). Every row is still listed, with its id, hash and dates; only
what is inside its document is cut down to what is read:

- a topic's ``entities`` and ``locations`` (the topic editor loads a topic whole from its own route);
- the newest revision's places and people (names, kinds, what is told of them), its topology and the maps it asks for;
  an older revision's document is empty, since only the newest one's is read;
- a release's certification but for its audits' findings, and whether it has a starter bubble;
- a run's progress, target topics and settings, without what its last publication wrote.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l

_TOPIC_CONTENT = ("entities", "locations")
_REVISION_DOCUMENT = ("topology", "blueprint_requirements")
_AUDITS = ("advisory_audits", "post_normalisation_audits", "audit_stages")
_WORKINGS = ("presentation_source_fact_ids", "incentive_signature")  # of an entity: what its writing went by


def _only(row: Any, keys: Sequence[str]) -> dict[str, Any]:
    row = _d(row)
    return {key: row[key] for key in keys if key in row}


def _entities(section: Any, but: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {entity_id: {key: value for key, value in _d(entity).items() if key not in _WORKINGS}
            for entity_id, entity in _d(_d(section).get("entities")).items() if entity_id not in (but or {})}


def _newest(document: Any) -> dict[str, Any]:
    document = _d(document)
    canon = _entities(document.get("canon"))
    return {**_only(document, _REVISION_DOCUMENT), "canon": {"entities": canon},
            # the canon's record of somebody stands over the manifest's: only those it lacks are sent from there
            "entity_manifest": {"entities": _entities(document.get("entity_manifest"), canon)}}


def _release(document: Any) -> dict[str, Any]:
    document = _d(document)
    return {"certification": {key: value for key, value in _d(document.get("certification")).items() if key not in _AUDITS},
            "indexes": {"starter_bubble": bool(_d(document.get("indexes")).get("starter_bubble"))}}


def _run(row: Mapping[str, Any]) -> dict[str, Any]:
    return {**row, "graph": {}, "context": {},
            "plan": _only(row.get("plan"), ("topic_ids",)),
            "progress": {key: value for key, value in _d(row.get("progress")).items() if key != "publication"}}


def library_view(detail: Mapping[str, Any]) -> dict[str, Any]:
    """``detail`` (``read_world_detail``) as the web is sent it. ``detail`` itself is left as it was."""
    revisions = _l(detail.get("revisions"))
    return {
        **{key: value for key, value in detail.items() if key != "generation_topic_results"},
        "topics": [{**row, "content": _only(row.get("content"), _TOPIC_CONTENT), "provenance": {}}
                   for row in _l(detail.get("topics"))],
        "revisions": [{**row, "document": {} if place else _newest(row.get("document"))}
                      for place, row in enumerate(revisions)],
        "releases": [{**row, "document": _release(row.get("document"))} for row in _l(detail.get("releases"))],
        "generation_runs": [_run(row) for row in _l(detail.get("generation_runs"))],
    }


def library_list_view(library: Mapping[str, Any]) -> dict[str, Any]:
    """``library`` (``read_world_library``) as the web is sent it: every world and run listed, each run cut down."""
    return {**library,
            "worlds": [{**row, "generation": _run(row["generation"]) if row.get("generation") else row.get("generation")}
                       for row in _l(library.get("worlds"))],
            "generation_runs": [_run(row) for row in _l(library.get("generation_runs"))]}
