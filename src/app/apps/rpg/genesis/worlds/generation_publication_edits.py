"""The edits that put a generated world right, applied to a copy of its topics. Pure.

A model proposes them (``generation_publication_fixes``). What an edit may touch is decided here: a field the entry
has, or its topic defines, with a value of the same kind that names only what the world has; or words quoted exactly
from the entry. An entry's identity, its generation slot and who wrote it are never edited.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from .entity_authoring import _entities, _known_ids, _row_id, replace_entity_content, validate_entity_references
from .topic_authoring import _topic_node, facts_in_step
from .topic_graph import field_definitions

LOCKED = frozenset({
    "id", "entity_id", "kind", "type", "topic_id", "world_id", "manifest_slot_id", "schema_version", "provenance",
    "authoring_status", "stale_reason", "dossier_status",
})
_NAMES = ("name", "title")
_TEXT_MOST = 6000
_AROUND = 60

Signer = Callable[[str, Mapping[str, Any], Mapping[str, Any]], dict[str, Any]]  # topic id, before, after -> signed


class EditRefused(ValueError):
    """An edit that may not be made, in words the model can act on."""


def entries(rows: Sequence[Mapping[str, Any]]) -> dict[str, tuple[str, dict[str, Any]]]:
    """Every entry of the world by its id, with its topic."""
    return {_row_id(entry): (str(row.get("topic_id") or ""), entry)
            for row in rows for entry in _entities(dict(row.get("content") or {})) if _row_id(entry)}


def entry_name(entry: Mapping[str, Any]) -> str:
    return next((str(entry[key]) for key in _NAMES if str(entry.get(key) or "").strip()), _row_id(entry))


def _mapped(value: Any, change: Callable[[str], str], key: str = "") -> Any:
    """``value`` with ``change`` made to each of its strings, what is locked left alone."""
    if key in LOCKED:
        return value
    if isinstance(value, Mapping):
        return {name: _mapped(item, change, str(name)) for name, item in value.items()}
    if isinstance(value, list):
        return [_mapped(item, change) for item in value]
    return change(value) if isinstance(value, str) else value


def _reworded(entry: Mapping[str, Any], old: str, new: str, known: set[str]) -> dict[str, Any]:
    entry_id = _row_id(entry)
    if not new.strip() or len(new) > _TEXT_MOST:
        raise EditRefused(f"{entry_id}: new_text must be between 1 and {_TEXT_MOST} characters")
    if old in known and new not in known:
        raise EditRefused(f"{entry_id}: {new} is not an entry of this world")

    def change(text: str) -> str:
        if old in known or text in known:  # an id is replaced whole, and words are never replaced inside one
            return new if text == old else text
        return text.replace(old, new)

    after = _mapped(entry, change)
    if after == entry:
        raise EditRefused(f"{entry_id}: old_text was not found in it exactly as quoted: {old[:160]!r}")
    return after


def _same_kind(value: Any, current: Any, value_type: str) -> bool:
    if value_type == "entity_ref_list" or isinstance(current, list):
        return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
    if value_type in {"integer", "number"} or (isinstance(current, (int, float)) and not isinstance(current, bool)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if value_type == "boolean" or isinstance(current, bool):
        return isinstance(value, bool)
    return isinstance(value, str) and bool(value.strip())


def _within(entry: Mapping[str, Any], path: Sequence[str], value: Any) -> dict[str, Any]:
    """``entry`` with a plain value inside one of its objects set, named by its path (polity.seat)."""
    entry_id, field = _row_id(entry), ".".join(path)

    def put(part: Any, at: int) -> dict[str, Any]:
        key = path[at]
        if not isinstance(part, Mapping) or key not in part or key in LOCKED or key == "dossier":
            raise EditRefused(f"{entry_id}: it has no field {field} that can be set")
        current = part[key]
        if at + 1 < len(path):
            return {**part, key: put(current, at + 1)}
        plain = not isinstance(current, Mapping) and not (
            isinstance(current, list) and any(not isinstance(item, str) for item in current))
        if not plain or not _same_kind(value, current, ""):
            raise EditRefused(f"{entry_id}: {field} takes the same kind of plain value it has now")
        return {**part, key: value}

    return put(entry, 0)


def _with_field(entry: Mapping[str, Any], field: str, value: Any, definition: Mapping[str, Any] | None) -> dict[str, Any]:
    if "." in field and field not in entry:
        return _within(entry, field.split("."), value)
    entry_id, current = _row_id(entry), entry.get(field)
    if field in LOCKED or field == "dossier" or isinstance(current, Mapping):
        raise EditRefused(f"{entry_id}: {field} can't be set whole; name a value inside it by its path, or quote its words in old_text and new_text")
    if field not in entry and definition is None:
        raise EditRefused(f"{entry_id}: it has no field {field}")
    if isinstance(current, list) and any(not isinstance(item, str) for item in current):
        raise EditRefused(f"{entry_id}: {field} can't be set whole; quote its words in old_text and new_text")
    if not _same_kind(value, current, str((definition or {}).get("value_type") or "")):
        raise EditRefused(f"{entry_id}: {field} takes the same kind of value it has now")
    allowed = [str(item) for item in (definition or {}).get("enum_values") or ()]
    if allowed and value not in allowed:
        raise EditRefused(f"{entry_id}: {field} is one of {', '.join(allowed)}")
    after = {**entry, field: value}
    for name, part in entry.items():  # a presentation repeats the fields it shows
        if name.endswith("_presentation") and isinstance(part, Mapping) and part.get(field) == current and field in part:
            after[name] = {**part, field: value}
    return after


def _renamed_elsewhere(world: dict[str, tuple[str, dict[str, Any]]], old: str, new: str) -> dict[str, dict[str, Any]]:
    """The other entries that say an entry's old name in full, saying the new one."""
    if len(old.split()) < 2:  # one common word is said for other reasons than naming this
        return {}
    said = re.compile(rf"(?<!\w){re.escape(old)}(?!\w)")
    changed = {}
    for entry_id, (_, entry) in world.items():
        after = _mapped(entry, lambda text: said.sub(lambda _: new, text))
        if after != entry:
            changed[entry_id] = after
    return changed


def edited_rows(
    rows: Sequence[Mapping[str, Any]], edits: Sequence[Mapping[str, Any]], *, world: Mapping[str, Any],
    run: Mapping[str, Any], sign: Signer,
) -> list[dict[str, Any]]:
    """The topics with ``edits`` made: every entry's references known, its compiled facts in step, and the text
    signed as the model's. ``EditRefused`` for an edit that may not be made; then none of them is."""
    if not edits:
        raise EditRefused("no edit was given")
    known = _known_ids(rows, str(world.get("id") or ""))
    current = entries(rows)
    touched: dict[str, dict[str, Any]] = {}

    def put(entry_id: str, after: dict[str, Any]) -> None:
        current[entry_id] = (current[entry_id][0], after)
        touched[entry_id] = after

    for edit in edits:
        entry_id, field = str(edit.get("entity_id") or "").strip(), str(edit.get("field") or "").strip()
        if entry_id not in current:
            raise EditRefused(f"{entry_id or 'an edit without entity_id'}: not an entry of this world")
        topic_id, entry = current[entry_id]
        old_name = entry_name(entry)
        if str(edit.get("old_text") or ""):
            after = _reworded(entry, str(edit["old_text"]), str(edit.get("new_text") or ""), known)
        elif field:
            definitions = {str(row.get("field_id") or ""): row for row in field_definitions(_topic_node(world, run, topic_id))}
            after = _with_field(entry, field, edit.get("value"), definitions.get(field))
        else:
            raise EditRefused(f"{entry_id}: an edit names a field, or quotes old_text")
        try:
            validate_entity_references(after, known)
        except ValueError as exc:
            _, where, missing = (*str(exc).split(":", 2), "", "")[:3]
            raise EditRefused(f"{entry_id}: {where} names {missing}, which is not in this world") from exc
        put(entry_id, after)
        if entry_name(after) != old_name:
            for other, renamed in _renamed_elsewhere(current, old_name, entry_name(after)).items():
                put(other, renamed)
    result = []
    for row in rows:
        topic_id, before = str(row.get("topic_id") or ""), dict(row.get("content") or {})
        content = before
        for entry_id, after in touched.items():
            if current[entry_id][0] == topic_id:
                content = replace_entity_content(content, entry_id, after)
        if content != before:
            content = sign(topic_id, before, facts_in_step(world, run, topic_id, content))
            result.append({**row, "content": content})
        else:
            result.append(dict(row))
    return result


# -- what was changed, for the author ---------------------------------------------------------------------------------
def _label(field: str) -> str:
    return re.sub(r"_ids?$", "", field).replace("_", " ").strip().capitalize()


def _shown(value: Any, names: Mapping[str, str]) -> str:
    if isinstance(value, list):
        return ", ".join(_shown(item, names) for item in value)
    return names.get(str(value), str(value)) if value is not None else ""


def _excerpt(before: str, after: str) -> tuple[str, str]:
    """The words around what differs, so a change in a long paragraph is read without the paragraph."""
    start = next((index for index, (a, b) in enumerate(zip(before, after)) if a != b), min(len(before), len(after)))
    end = 0
    while end < min(len(before), len(after)) - start and before[-1 - end] == after[-1 - end]:
        end += 1

    def cut(text: str) -> str:
        first, last = max(0, start - _AROUND), min(len(text), len(text) - end + _AROUND)
        first = text.find(" ", first) + 1 if first and text.find(" ", first, start) >= 0 else first
        last = text.rfind(" ", len(text) - end, last) if last < len(text) and " " in text[len(text) - end:last] else last
        return ("…" if first else "") + text[first:last].strip() + ("…" if last < len(text) else "")

    return cut(before), cut(after)


def _differences(before: Any, after: Any, label: str, names: Mapping[str, str]) -> list[dict[str, str]]:
    """What differs, each under its field's name, or the heading of the dossier section it stands in."""
    if before == after:
        return []
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        heading = str(after.get("heading") or after.get("title") or "") if label else ""
        return [row for key in after if not str(key).endswith("_presentation")
                for row in _differences(before.get(key), after[key], heading or label or _label(str(key)), names)]
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after) and not all(
            isinstance(item, str) and item in names for item in (*before, *after)):
        return [row for old, new in zip(before, after) for row in _differences(old, new, label, names)]
    if isinstance(before, str) and isinstance(after, str) and before not in names:
        old_text, new_text = _excerpt(before, after)
    else:
        old_text, new_text = _shown(before, names), _shown(after, names)
    return [{"label": label, "before": old_text, "after": new_text}]


def changes_between(before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    """What was changed in which entry, in names and quoted words. The same words changed twice are said once."""
    old, new = entries(before), entries(after)
    names = {entry_id: entry_name(entry) for entry_id, (_, entry) in new.items()}
    found: dict[tuple[str, str, str], dict[str, str]] = {}
    for entry_id, (topic_id, entry) in new.items():
        for row in _differences(old.get(entry_id, ("", {}))[1], entry, "", names):
            found.setdefault((entry_id, row["before"], row["after"]),
                             {"topic_id": topic_id, "entity_id": entry_id, "name": names[entry_id], **row})
    return list(found.values())


__all__ = ["LOCKED", "EditRefused", "changes_between", "edited_rows", "entries", "entry_name"]
