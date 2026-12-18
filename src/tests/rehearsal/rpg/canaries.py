"""Canaries for the world's secrets (takes-inspector-pacing-settings.md, 2.4; Q-560).

``plant`` appends a unique token to every protected field of a campaign's document; ``leaks`` finds a token in a
recorded request, which means a protected field was copied into a prompt. ``text_matches`` is the second detector: a
protected field's own text in a request. It misses short secrets and paraphrases, so it reports and never fails a run.

A canary run is its own run, never the golden: the tokens change the world's text, and so its secret and claim checks.
Neither detector sees a secret paraphrased by a call whose own input held it, or the Hermes sidecar's own prompts.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.model_records import ModelCallRecord

# The fields that hold secrets, named here rather than read from the code that keeps them: a test fails when
# ``rules/secrets.SECRET_FIELDS`` gains one this list lacks. On a thing of the world only, and strings only
# (``secret`` is also a yes or no). A creed is such a thing, so its ``secret`` is covered here.
CANARY_FIELDS = frozenset({"secrets", "secret", "hidden_truth", "hidden_truths"})
THING_KEYS = ("id", "name", "npc_id", "entity_id")
MIN_MATCH = 12  # the shortest protected text the second detector looks for, normalised
_TOKEN = re.compile(r"canary:([0-9a-f]{8})")

# A protected field a call is sent by design, as (the call's kind, the part that holds it): why.
EXEMPT: dict[tuple[str, str], str] = {
    ("gm_director", "SECRET"): "Q-39: an author's story about their own world's secret is sent the one they chose",
}


@dataclass
class Planted:
    """What was planted: each token's field and the text it was added to."""

    fields: dict[str, str] = field(default_factory=dict)
    texts: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Found:
    """A protected field in a request: the call's kind, the part it was in and the field it came from."""

    kind: str
    part: str
    field: str
    expected: str = ""  # why it may be there (``EXEMPT``); "" for a leak

    def __str__(self) -> str:
        return f"{self.kind}: {self.field} in {self.part}" + (f" (expected: {self.expected})" if self.expected else "")


def plant(value: Any, planted: Planted, path: str = "") -> Any:
    """``value`` with a canary on every protected field. The same text has the same token wherever it stands."""
    if isinstance(value, Mapping):
        thing = any(isinstance(value.get(key), str) for key in THING_KEYS)
        hidden_goal = value.get("hidden") is True and isinstance(value.get("summary"), str) and "goal_id" in value
        row = {}
        for key, item in value.items():
            where = f"{path}.{key}" if path else str(key)
            if thing and key in CANARY_FIELDS:
                row[key] = _marked(item, planted, where)
            elif hidden_goal and key == "summary":
                row[key] = _marked(item, planted, where)
            else:
                row[key] = plant(item, planted, where)
        return row
    if isinstance(value, list):
        return [plant(item, planted, f"{path}[{index}]") for index, item in enumerate(value)]
    return value


def _marked(value: Any, planted: Planted, path: str) -> Any:
    if isinstance(value, list):
        return [_marked(item, planted, path) for item in value]
    if not isinstance(value, str) or not value.strip() or _TOKEN.search(value):
        return value
    token = hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]
    planted.fields.setdefault(token, path)
    planted.texts.setdefault(token, value)
    return f"{value} ⟦canary:{token}⟧"


def leaks(records: Iterable[ModelCallRecord], planted: Planted) -> list[Found]:
    """Every canary in every recorded request, whole: a leak, or expected where ``EXEMPT`` says so."""
    found: list[Found] = []
    for record in records:
        for text, part in _pieces(record):
            for token in dict.fromkeys(_TOKEN.findall(text)):
                name = planted.fields.get(token)
                if name is not None:
                    found.append(Found(record.kind, part, name, EXEMPT.get((record.kind, part), "")))
    return found


def text_matches(records: Iterable[ModelCallRecord], planted: Planted) -> list[Found]:
    """Protected text found in a request without its canary (at least ``MIN_MATCH`` characters, normalised)."""
    wanted = [(_normal(text), planted.fields[token]) for token, text in planted.texts.items()
              if len(_normal(text)) >= MIN_MATCH]
    return [Found(record.kind, part, name, EXEMPT.get((record.kind, part), ""))
            for record in records for text, part in _pieces(record) for needle, name in wanted if needle in _normal(text)]


def _pieces(record: ModelCallRecord) -> Sequence[tuple[str, str]]:
    """The request's text by part where the parts cover it, with what no part holds under ``request``."""
    whole = [str(row.get("content") or "") for row in record.request.get("messages") or ()
             if isinstance(row, Mapping)]
    if not record.parts:
        return [(text, "whole") for text in whole]
    rest = whole
    for part in sorted(record.parts, key=lambda part: len(part.text), reverse=True):
        rest = [text.replace(part.text.strip(), " ") if part.text.strip() else text for text in rest]
    return [*((part.text, part.label) for part in record.parts), *((text, "request") for text in rest)]


def _normal(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


__all__ = ["CANARY_FIELDS", "EXEMPT", "Found", "Planted", "leaks", "plant", "text_matches"]
