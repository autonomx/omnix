"""The RPG's tolerant readers of loosely typed state (WP-8.6).

One definition for the coercions RPG modules used to copy locally. Each keeps
the exact behaviour of the copies it replaces: ``safe_dict`` and ``safe_list``
return the value itself; ``dict_copy``, ``list_copy`` and ``mapping_copy`` a shallow copy.

Which whole-number reader: ``whole`` takes an int and nothing else, ``whole_of_number`` also cuts a float down,
``coerced_int`` reads whatever ``int()`` does (a numeral, ``True`` as 1), ``safe_int`` the same but no bool, and
``lenient_int`` only an int, a float with no fraction or a string of digits.
"""
from __future__ import annotations

import copy
import hashlib
import json
import pickle
import re
from collections.abc import Mapping, Sequence
from typing import Any


def safe_dict(value: Any) -> dict[str, Any]:
    """The value if it is a dict, else an empty dict."""
    return value if isinstance(value, dict) else {}


def dict_copy(value: Any) -> dict[str, Any]:
    """A shallow copy of the value if it is a dict, else an empty dict."""
    return dict(value) if isinstance(value, dict) else {}


def safe_list(value: Any) -> list[Any]:
    """The value if it is a list, else an empty list."""
    return value if isinstance(value, list) else []


def list_copy(value: Any) -> list[Any]:
    """A shallow copy of the value if it is a list, else an empty list."""
    return list(value) if isinstance(value, list) else []


def safe_str(value: Any) -> str:
    """``''`` for None, else ``str(value)``."""
    return "" if value is None else str(value)


def safe_int(value: Any, default: int = 0) -> int:
    """The value as a whole number, or ``default`` when it is none (a bool counts as none)."""
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def is_whole(value: Any) -> bool:
    """Whether the value is a whole number (a bool is not)."""
    return isinstance(value, int) and not isinstance(value, bool)


def whole(value: Any, default: int = 0) -> int:
    """The value if it is a whole number, else ``default``; a bool, a float and a numeral are none."""
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def whole_or_none(value: Any) -> int | None:
    """The value if it is a whole number, else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def whole_of_number(value: Any) -> int:
    """An int or a float cut down to a whole number; anything else, a bool too, reads as 0."""
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def coerced_int(value: Any, default: int = 0) -> int:
    """What ``int()`` makes of the value (``True`` is 1), or ``default`` when it makes nothing."""
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def coerced_float(value: Any, default: float = 0.0) -> float:
    """What ``float()`` makes of the value, or ``default`` when it makes nothing."""
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return default


def lenient_int(value: Any, fallback: int) -> int:
    """An int, a float with no fraction or a string of digits as a whole number; else ``fallback``."""
    if isinstance(value, bool):
        return fallback
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return fallback


def safe_mapping(value: Any) -> Mapping[str, Any]:
    """The value itself if it is any Mapping, else an empty dict."""
    return value if isinstance(value, Mapping) else {}


def dict_rows(value: Any) -> list[dict[str, Any]]:
    """A copy of each mapping in a list or tuple, in order; anything else in it, or no list at all, is left out."""
    if not isinstance(value, (list, tuple)):
        return []
    return [dict(item) for item in value if isinstance(item, Mapping)]


def plain_text(value: Any) -> str:
    """``safe_str`` that hands a string back as it is, so a kind of string keeps what it carries."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


def string_or_blank(value: Any) -> str:
    """A string value as it is, not stripped; any other value reads as ``''``."""
    return value if isinstance(value, str) else ""


def scalar_text(value: Any) -> str:
    """A string or a whole number as stripped text; any other value reads as ``''``."""
    return str(value).strip() if isinstance(value, (str, int)) else ""


def text_tuple(value: Any) -> tuple[str, ...]:
    """The non-blank items of a sequence as stripped text, in order; () for a string or no sequence."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return ()
    return tuple(str(item).strip() for item in value if str(item).strip())


def distinct_texts(value: Any) -> tuple[str, ...]:
    """``text_tuple`` with each text once, where it first stood."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return ()
    return tuple(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def normalised_key(value: Any) -> str:
    """A name as a comparison key: its runs of a-z and 0-9, lower-cased and joined by ``_``."""
    return "_".join(re.findall(r"[a-z0-9]+", str(value or "").casefold()))


def normalised_identity(value: Any) -> str:
    """An id or a name as a comparison key: past any ``kind:`` prefix, its words (any script's) joined by ``_``."""
    rendered = str(value or "").strip().casefold()
    if ":" in rendered:
        rendered = rendered.split(":", 1)[-1]
    return "_".join("".join(character if character.isalnum() else " " for character in rendered).split())


def pair_key(first: str, second: str) -> str:
    """One key for two ids, whichever comes first."""
    return "|".join(sorted((first, second)))


def canonical_json(value: Any) -> str:
    """The value as JSON that is the same for equal values: sorted keys, no spaces."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_hash(value: Any) -> str:
    """The value's ``sha256:`` digest over its canonical JSON."""
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def whole_from_zero(value: Any) -> int:
    """What ``int()`` makes of the value, never below 0; 0 when it makes nothing."""
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def given_int(value: Any, default: int) -> int:
    """``default`` when there is no value (0 is one), else what ``int()`` reads of it."""
    return default if value is None else int(value)


def int_or_none(value: Any) -> int | None:
    """What ``int()`` makes of the value, or None when it makes nothing or the value is a bool."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def clamp(value: Any, low: Any, high: Any) -> Any:
    """The value kept between ``low`` and ``high``."""
    return max(low, min(high, value))


def unit_clamp(value: Any) -> float:
    """The value as a float between 0 and 1."""
    return max(0.0, min(1.0, float(value)))


def mapping_rows(value: Any) -> list[dict[str, Any]]:
    """A copy of each mapping in any iterable, in order; [] for None and every other falsy value."""
    return [dict(row) for row in value or () if isinstance(row, Mapping)]


def items_list(value: Any) -> list[Any]:
    """The items of a list or a tuple as a new list; [] for anything else."""
    return list(value) if isinstance(value, (list, tuple)) else []


def items_tuple(value: Any) -> tuple[Any, ...]:
    """The items of a sequence as a tuple; () for a string or no sequence."""
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return tuple(value)
    return ()


def first_text(*values: Any) -> str:
    """The first value that is not blank, as stripped text; None and every falsy value (0, False) read as blank."""
    for value in values:
        text = clean_text(value)
        if text:
            return text
    return ""


def first_plain_text(*values: Any) -> str:
    """The first value that is not blank, as stripped text; only None reads as blank, so 0 reads as ``'0'``."""
    for value in values:
        text = safe_str(value).strip()
        if text:
            return text
    return ""


def underscored(value: Any, fallback: str) -> str:
    """The value as a lower-case key with ``_`` for its spaces and hyphens, or ``fallback`` when blank."""
    text = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    return text or fallback


def clean_text(value: Any, fallback: str = "") -> str:
    """The value as stripped text, or ``fallback`` when blank; None and every falsy value (0, False) read as blank."""
    return str(value or "").strip() or fallback


def stripped_text(value: Any, fallback: str = "") -> str:
    """The value as stripped text, or ``fallback`` when blank; only None reads as blank, so 0 reads as ``'0'``."""
    return ("" if value is None else str(value).strip()) or fallback


def string_text(value: Any) -> str:
    """A string value stripped; any other value, even a number, reads as ``''``."""
    return value.strip() if isinstance(value, str) else ""


def folded_text(value: Any) -> str:
    """A string value stripped and lower-cased; any other value reads as ``''``."""
    return string_text(value).lower()


def optional_text(value: Any) -> str | None:
    """A string value stripped, or None when it is blank or not a string."""
    return string_text(value) or None


def collapsed_text(value: Any) -> str:
    """The value as text with every run of whitespace collapsed to one space; falsy values read as ``''``."""
    return " ".join(str(value or "").split())


def mapping_copy(value: Any) -> dict[str, Any]:
    """A plain dict copy of the value if it is any Mapping, else an empty dict."""
    return dict(value) if isinstance(value, Mapping) else {}


def freeze_state(value: Any) -> bytes | Any:
    """A frozen copy of in-memory state: pickled bytes, or a deep copy when it cannot be pickled."""
    try:
        return pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)
    except (pickle.PicklingError, TypeError, AttributeError):
        return copy.deepcopy(value)


def thaw_state(frozen: bytes | Any) -> Any:
    """A fresh copy of what ``freeze_state`` froze."""
    if isinstance(frozen, bytes):
        # Only bytes this process just produced from its own state: never untrusted input.
        return pickle.loads(frozen)
    return copy.deepcopy(frozen)


def copy_state(value: Any) -> Any:
    """A deep copy of session state, about 2.5x faster than ``copy.deepcopy`` (WP-5.6).

    A pickle round trip of the process's own state: it keeps shared references
    and container types as ``deepcopy`` does, and falls back to it for a value
    pickle cannot carry.
    """
    return thaw_state(freeze_state(value))
