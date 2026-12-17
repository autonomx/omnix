"""A world's authored kin, checked (section 3): the bundle checks and the Forge refuse a breach.

Each person's ``kin`` block is a list of tie records (``{"id", "tie", "with", ...}``), never the flat list of ids an
earlier shape used; every tie has an id, none repeated; the other person exists; a parent is not younger than their
child; no one is their own ancestor; and no one has more than one current partner, or a ``wed`` tie while a
``separated`` one stands.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K


def kin_findings(people: Iterable[Mapping[str, Any]]) -> list[str]:
    """What is wrong with the world's authored kin, as findings (``kin:...``), or none."""
    rows = {_s(row.get("id")): row for row in people if _s(row.get("id"))}
    findings: list[str] = []
    seen: dict[str, str] = {}
    ties: dict[str, dict[str, Any]] = {}
    for person, row in sorted(rows.items()):
        if "kin" in row and not isinstance(row.get("kin"), list):
            findings.append(f"kin:{person}:not_a_list")
            continue
        for raw in _l(row.get("kin")):
            if not isinstance(raw, Mapping):
                findings.append(f"kin:{person}:flat_form")  # the old list of ids: a tie is a record
                continue
            tie_id = _s(raw.get("id"))
            if not tie_id:
                findings.append(f"kin:{person}:tie_without_id")
                continue
            if tie_id in seen and seen[tie_id] != person:
                findings.append(f"kin:{tie_id}:repeated")
                continue
            seen[tie_id] = person
            other = _s(raw.get("with"))
            if other not in rows:
                findings.append(f"kin:{tie_id}:no_person:{other}")
                continue
            tie = K.tie_from_view(person, raw, source="authored")
            if tie is None:
                findings.append(f"kin:{tie_id}:unknown_tie")
                continue
            ties.setdefault(tie_id, tie)
    for tie in ties.values():
        if tie["kind"] != "parent":
            continue
        parent, child = _d(rows[tie["a"]].get("born")).get("day"), _d(rows[tie["b"]].get("born")).get("day")
        if isinstance(parent, int) and isinstance(child, int) and parent >= child:
            findings.append(f"kin:{tie['id']}:parent_younger_than_child")
    children: dict[str, set[str]] = {}
    for tie in ties.values():
        if tie["kind"] == "parent":
            children.setdefault(tie["a"], set()).add(tie["b"])
    for person in sorted(children):
        stack, found = list(children[person]), set()
        while stack:
            at = stack.pop()
            if at == person:
                findings.append(f"kin:{person}:own_ancestor")
                break
            if at not in found:
                found.add(at)
                stack.extend(children.get(at, ()))
    held: dict[str, list[str]] = {}
    for tie in ties.values():
        if tie["kind"] == "partner":
            for end in (tie["a"], tie["b"]):
                held.setdefault(end, []).append(tie["state"])
    for person, states in sorted(held.items()):
        current = sum(1 for state in states if state in K.CURRENT)
        if current > 1 or ("wed" in states and "separated" in states):
            findings.append(f"kin:{person}:more_than_one_partner")
    return sorted(set(findings))
