"""Choices seeded by a thing's id and a named purpose (docs/rpg/design/looks.md). Pure: the same id gives the same
look on every read, in every process."""
from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def _number(key: str, purpose: str) -> int:
    return int(hashlib.sha256(f"look|{key}|{purpose}".encode()).hexdigest()[:12], 16)


def pick(options: Sequence[T], key: str, purpose: str) -> T:
    """One of ``options``, the same one for the same key and purpose."""
    return options[_number(key, purpose) % len(options)]


def roll(key: str, purpose: str) -> float:
    """A number in [0, 1), the same for the same key and purpose."""
    return _number(key, purpose) / float(16 ** 12)


__all__ = ["pick", "roll"]
