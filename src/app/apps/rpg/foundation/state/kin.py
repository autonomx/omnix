"""The three readers of kin (section 3): ``kin_of`` (current kin, for word passing, news and shields),
``kin_history_of`` (every tie, for words only) and ``lineage_of`` (descent, for rules: politics and estates)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.safe_values import string_or_blank as _s

WITHIN = 3  # a reading goes at most three ties out (section 3)
LINEAGE_RULES = ("blood", "blood_and_adoption", "named")
_COUNTS = {"blood": ("birth",), "blood_and_adoption": ("birth", "adoption"), "named": K.PARENT_BY}

# The closed list of paths (section 3); a world's ``family_customs.words`` may rename any of them.
PATH_WORDS: dict[tuple[str, ...], str] = {
    ("partner",): "partner", ("parent",): "parent", ("child",): "child", ("sibling",): "sibling",
    ("guardian",): "guardian", ("ward",): "ward",
    ("parent", "parent"): "grandparent", ("child", "child"): "grandchild",
    ("parent", "child"): "sibling", ("parent", "sibling"): "aunt_or_uncle", ("sibling", "child"): "niece_or_nephew",
    ("child", "partner"): "child_in_law", ("sibling", "partner"): "sibling_in_law",
    ("partner", "parent"): "parent_in_law", ("partner", "sibling"): "sibling_in_law", ("partner", "child"): "stepchild",
    ("parent", "partner"): "step_parent",
    ("parent", "parent", "parent"): "great_grandparent", ("child", "child", "child"): "great_grandchild",
    ("parent", "sibling", "child"): "cousin", ("parent", "parent", "child"): "aunt_or_uncle",
    ("parent", "child", "child"): "niece_or_nephew", ("sibling", "child", "child"): "grandniece_or_grandnephew",
}
CLOSE = ("partner", "parent", "child", "sibling")


def _step(tie: Mapping[str, Any], person: str) -> str:
    """The word of one tie seen from ``person``: ``partner``, ``parent``, ``child``, ``sibling``, ``guardian``,
    ``ward``."""
    kind = _s(tie.get("kind"))
    if kind == "parent":
        return "parent" if _s(tie.get("b")) == person else "child"
    if kind == "guardian":
        return "guardian" if _s(tie.get("b")) == person else "ward"
    return kind


def word_of(simulation: Mapping[str, Any], path: tuple[str, ...]) -> str:
    """The word for a path: the world's own where its customs name one, else the closed list, else the path read
    out (``partner's cousin``)."""
    named = K.customs(simulation).get("words")
    if isinstance(named, Mapping):
        own = named.get("'s ".join(path))
        if isinstance(own, str) and own:
            return own
    if path in PATH_WORDS:
        return PATH_WORDS[path]
    if path[0] == "partner" and path[1:] in PATH_WORDS:
        return f"partner's {PATH_WORDS[path[1:]]}"
    return "'s ".join(path)


def kin_of(simulation: Mapping[str, Any], person: str, *, within: int = WITHIN) -> dict[str, dict[str, Any]]:
    """``person``'s living kin through ties that haven't ended, each by the shortest path (ties taken in id order):
    ``{id: {"path": (...), "word": str, "close": bool}}``. Wider kin are read, never stored. A partner counts only in
    a current state (``couple`` or ``wed``); a separated partner is kin at one tie and leads no further. It answers
    for a dead person too: their living relatives."""
    graph: dict[str, list[tuple[str, str]]] = {}
    for tie in sorted(K.ties(simulation).values(), key=lambda row: _s(row.get("id"))):
        a, b = _s(tie.get("a")), _s(tie.get("b"))
        if tie.get("kind") == "partner" and tie.get("state") not in K.CURRENT:
            graph.setdefault(a, []).append((b, "separated_partner"))
            graph.setdefault(b, []).append((a, "separated_partner"))
            continue
        graph.setdefault(a, []).append((b, _step(tie, a)))
        graph.setdefault(b, []).append((a, _step(tie, b)))
    found: dict[str, dict[str, Any]] = {}
    seen = {person}
    frontier: list[tuple[str, tuple[str, ...]]] = [(person, ())]
    for _ in range(max(0, within)):
        following: list[tuple[str, tuple[str, ...]]] = []
        for at, path in frontier:
            for other, step in graph.get(at, ()):
                if other in seen:
                    continue
                seen.add(other)
                walked = (*path, step)
                if K.alive(simulation, other):
                    found[other] = {"path": walked, "word": word_of(simulation, walked),
                                    "close": len(walked) == 1 and step in CLOSE}
                if step != "separated_partner":
                    following.append((other, walked))
        frontier = following
    return dict(sorted(found.items()))


def kin_history_of(simulation: Mapping[str, Any], person: str) -> list[dict[str, Any]]:
    """Every tie of ``person``, ended or not, the dead included: for words only ("his late wife", "her former
    husband", "separated from her husband"). No rule decides anything from it."""
    rows = []
    for tie in K.ties_of(simulation, person, include_ended=True):
        other, step = K.other_end(tie, person), _step(tie, person)
        ended, living = tie.get("ended") not in (None, ""), K.alive(simulation, other)
        if not living:
            word = f"late {step}"
        elif ended:
            word = f"former {step}"
        elif step == "partner" and tie.get("state") == "separated":
            word = "separated partner"
        else:
            word = step
        rows.append({"id": _s(tie.get("id")), "with": other, "kind": step, "word": word,
                     "state": _s(tie.get("state")), "ended": tie.get("ended"), "why": _s(tie.get("why")),
                     "alive": living})
    return rows


def _born_key(simulation: Mapping[str, Any], person: str) -> tuple[int, int, str]:
    born = K.born_of(simulation, person)
    day = born.get("day")
    return (0, int(day), person) if isinstance(day, int) else (1, 0, person)


def _children(simulation: Mapping[str, Any], every: Iterable[Mapping[str, Any]], person: str, rule: str,
              named: frozenset[str]) -> list[str]:
    counts = _COUNTS.get(rule, _COUNTS["blood"])
    found = set()
    for tie in every:
        child = _s(tie.get("b"))
        if _s(tie.get("a")) != person or not child:
            continue
        if tie.get("kind") == "parent" and ((_s(tie.get("by")) or "birth") in counts or child in named):
            found.add(child)
        elif tie.get("kind") == "guardian" and rule == "named" and child in named:
            found.add(child)
    return sorted(found, key=lambda child: _born_key(simulation, child))


def lineage_of(simulation: Mapping[str, Any], person: str, rule: str = "blood", *,
               named: Iterable[str] = ()) -> list[str]:
    """``person``'s line, in order, the dead included (callers keep the living they need): their children by
    ``born`` (earliest first; an approximate birth by its day; ties by id), each followed at once by their own line
    (depth first), then their siblings in the same order, each with their line. It walks ``parent`` ties ended or
    not and through the dead, and counts each by its ``by`` under the lineage rule (section 10): ``blood`` counts
    births, ``blood_and_adoption`` adoptions too, ``named`` every parent tie, and a guardian tie the holder names.
    Anyone in ``named`` counts under any rule."""
    named_set = frozenset(_s(item) for item in named)
    every = [tie for tie in K.ties(simulation, include_ended=True).values()]
    line: list[str] = []
    seen = {person}

    def descend(of: str) -> None:
        for child in _children(simulation, every, of, rule, named_set):
            if child not in seen:
                seen.add(child)
                line.append(child)
                descend(child)

    descend(person)
    counts = _COUNTS.get(rule, _COUNTS["blood"])
    parents = {_s(tie.get("a")) for tie in every
               if tie.get("kind") == "parent" and _s(tie.get("b")) == person and (_s(tie.get("by")) or "birth") in counts}
    siblings = {K.other_end(tie, person) for tie in every
                if tie.get("kind") == "sibling" and person in (_s(tie.get("a")), _s(tie.get("b")))}
    for parent in parents:
        siblings.update(_children(simulation, every, parent, rule, named_set))
    for sibling in sorted(siblings - seen, key=lambda other: _born_key(simulation, other)):
        if sibling in seen:
            continue
        seen.add(sibling)
        line.append(sibling)
        descend(sibling)
    return line


def lineage_rule(simulation: Mapping[str, Any], office: Mapping[str, Any] | None = None) -> str:
    """The lineage rule in force (section 10): the world's customs where they name one, else the office's, else
    ``blood``."""
    for rule in (K.customs(simulation).get("lineage"), (office or {}).get("lineage")):
        if rule in LINEAGE_RULES:
            return str(rule)
    return "blood"


def conflicts(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The grandfathered conflicts (section 3, Q-407): a save bound to two people, the later vow by person id."""
    found = K.family_of(simulation).get("conflicts")
    return dict(found) if isinstance(found, Mapping) else {}


def of_their_blood(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The word for ``npc_id`` as the hero's own family by blood or upbringing (``parent``, ``cousin``, ``ward``), or
    ``""``: no romance grows with one. A partner, and a partner's family, are not."""
    row = kin_of(simulation, K.HERO).get(npc_id)
    return _s(row.get("word")) if row and not {"partner", "separated_partner"} & set(row["path"]) else ""


def vow_refused(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why the hero may not make a vow to ``npc_id`` (romance's ``ask``, section 3), or ``""``: the hero has a current
    partner other than them, they have one other than the hero, or a grandfathered conflict stands."""
    if conflicts(simulation):
        return "you are bound to two people, and one of those must end first"
    mine = K.current_partner(simulation, K.HERO)
    if mine and mine != npc_id:
        return "you are already bound to another"
    theirs = K.current_partner(simulation, npc_id)
    if theirs and theirs != K.HERO:
        return "they are already bound to another"
    return K.partner_free(simulation, K.HERO, "couple", other=npc_id) or K.partner_free(
        simulation, npc_id, "couple", other=K.HERO)
