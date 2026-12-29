"""What became of the lines after which nothing changed, for ``rpg_intent_eval.py`` (after-hollowmere-plan.md, 1b).

A line labelled as changing the game, after which nothing did, is **missed**. That is two faults in one figure, which want
different work, so it is parted here:

- **misread**: the reading was not the labelled act on the labelled person or thing. A line answered with a question is one,
  however good the question, so that asking more never looks like understanding more; how many those were is counted.
- **read rightly and refused**: a rule said no, and told the player why. One that said nothing counts as misread.

What each is a share of is the lines the labels say change the game, never how a run went. A line with several acts is
counted apart, in acts: done, or offered next, in the line's order.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from tests.rehearsal.rpg.stats import proportion

FATES = ("changed", "asked", "refused", "misread")
_LATER = re.compile(r",?\s+(?:and\s+then|and|then)\s+|,\s+", re.I)
_LITTLE = frozenset({"a", "an", "the", "i", "me", "my", "to", "then", "and"})


def fate(item: dict[str, Any], record: dict[str, Any]) -> str:
    """What became of a line that should have changed the game; "" for one that should not."""
    if not item["stateful"]:
        return ""
    if record["prediction"]["stateful"]:
        return "changed"
    ran = (record.get("ran") or [{}])[-1]
    if ran.get("mechanic") == "clarify" or record.get("asked"):
        return "asked"
    right = record["correct"]["family"] and record["correct"]["target"] is not False
    return "refused" if right and any(str(line).strip() for line in ran.get("lines") or ()) else "misread"


def refusal(record: dict[str, Any]) -> str:
    """The rule that said no, and what it told."""
    ran = (record.get("ran") or [{}])[-1]
    said = " ".join(str(line).strip() for line in ran.get("lines") or ())
    return f"{ran.get('mechanic', '')}: {said[:160]}" + ("" if ran.get("refused") else " (done, and nothing of it is measured)")


def parted(items: list[dict[str, Any]], records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The missed lines by what became of them. Records of before 2026-12-29 don't say what a rule told: {}."""
    acts = [item for item in items if item["stateful"]]
    if any("lines" not in (records[item["id"]].get("ran") or [{}])[-1] for item in acts):
        return {}  # nor do the grammar's, which play no turn
    found = Counter(fate(item, records[item["id"]]) for item in acts)
    return {"misread_rate": proportion(found["misread"] + found["asked"], len(acts)),
            "read_and_refused_rate": proportion(found["refused"], len(acts)),
            "missed_by_a_question": found["asked"]}


def refusals(items: list[dict[str, Any]], records: dict[str, dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Each line that was read rightly and refused, with the rule and what it told."""
    return {item["id"]: {"input": item["input"], "refused": refusal(records[item["id"]])} for item in items
            if fate(item, records[item["id"]]) == "refused"}


def later_acts(line: str) -> list[str]:
    """The acts a line of several asks for after its first, in its own words."""
    return [part.strip(" .!") for part in _LATER.split(line)[1:] if part.strip(" .!")]


def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.casefold())) - _LITTLE


def several_acts(items: list[dict[str, Any]], records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The acts of the lines tagged ``multi_step``: the first done, and those after it offered next in the line's order."""
    lines = acts = met = whole = 0
    for item in items:
        if "multi_step" not in (item.get("tags") or ()):
            continue
        record = records[item["id"]]
        left = [_words(act) for act in ((record.get("ran") or [{}])[-1].get("left") or ())]
        first = bool(record["correct"]["family"] and record["prediction"]["stateful"] == item["stateful"])
        wanted, kept = later_acts(item["input"]), 0
        for said in wanted:
            if kept < len(left) and left[kept] & _words(said):
                kept += 1
            else:
                break  # out of its order, or not there: those after it are not counted either
        lines, acts, met = lines + 1, acts + 1 + len(wanted), met + first + kept
        whole += first and kept == len(wanted)
    return {"lines": lines, "acts": proportion(met, acts), "whole_lines": whole} if lines else {}


__all__ = ["FATES", "fate", "later_acts", "parted", "refusal", "refusals", "several_acts"]
