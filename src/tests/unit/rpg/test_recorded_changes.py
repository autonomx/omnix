"""A turn's record keeps its changes as they were made (roadmap, section 4.1).

A turn folds its changes into a document it owns, in place, and the later steps change that document again
(``reducer.reduce``, ``owned``). Were a change's own dict or list put into the document as it is, a later write would
change the record as well: what the turn stored, and showed, would no longer be what happened.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Iterator

from app.apps.rpg.foundation.safe_values import copy_state
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from tests.unit.rpg.change_examples import _examples

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"


def _containers(value: Any) -> Iterator[Any]:
    if isinstance(value, (dict, list)):
        yield value
    fields = getattr(type(value), "model_fields", None)
    held = [getattr(value, name) for name in fields] if fields else (
        value.values() if isinstance(value, dict) else value if isinstance(value, (list, tuple)) else ())
    for part in held:
        yield from _containers(part)


def test_no_change_shares_a_container_with_the_document_it_was_folded_into() -> None:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    shared: set[str] = set()
    for change, before in _examples(document):
        own = {id(part) for part in _containers(change)}
        if not own:
            continue
        after, _ = reduce(copy_state(before), [change], owned=True)
        if any(id(part) in own for part in _containers(after)):
            shared.add(type(change).__name__)
    assert not shared, f"put into the document as they are, so a later write changes the turn's record: {sorted(shared)}"
