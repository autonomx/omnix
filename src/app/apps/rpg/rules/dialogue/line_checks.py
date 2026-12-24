"""What a written line of dialogue is checked against before it is shown: the plan's secrets, its prices, the wares and
the quest it was to name, and the facts it was to tell (``rules/dialogue/plan.py`` makes the plan). Pure."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Sequence

from app.apps.rpg.rules.economy import currency as _currency
from app.apps.rpg.rules.secrets import meaning_overlap as _overlap, meaning_words as _words, names_a_secret as _names_a_secret

if TYPE_CHECKING:
    from app.apps.rpg.rules.dialogue.plan import DialoguePlan

# Words an objective is built with, which say nothing of what it is about.
_UNTELLING = frozenset({"about", "from", "have", "hear", "help", "into", "that", "their", "them", "then", "there", "they", "this",
                        "what", "where", "which", "with", "your", "yours", "speak", "talk", "tell", "find", "bring", "back"})


def _stem(word: str) -> str:
    """``rooms`` and ``room`` are one word to a buyer."""
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def line_keeps_the_plan(plan: DialoguePlan, line: str) -> bool:
    """The written line may be shown: it is not empty, and repeats none of the speaker's secrets and nothing they
    keep back (a weighed fact not given: real-people.md, 4)."""
    return bool(line.strip()) and not _names_a_secret(line, [*plan.secrets, *plan.withheld])


# A refusal to come down ("not one copper less", but not "why not ten silver?"): never a demand that only starts with
# "no" ("no nine silver, no talk"), though "not one copper, no matter how you ask" is still a refusal.
_NEGATED = re.compile(r"(?<!why )\b(?:not|nor|no|never)(?:\s+(?:a|one|single|even|so much as))*\s*$", re.IGNORECASE)
_DEMAND = re.compile(r"^(?:\s+coins?)?\s*[,;]?\s*(?:and\s+)?no\b(?!\s+(?:matter|more|less|doubt|way|chance|one))",
                     re.IGNORECASE)


def _runs(text: str, coins: tuple[Any, ...] = ()) -> list[tuple[int, int, int]]:
    """Each amount the text names in the world's coins, with where it starts and ends, in internal units: coins named
    one after another are one amount ("1 silver, 8 copper" is 18, never 8 on its own)."""
    return _currency.runs_in(tuple(coins) or _currency.MEDIEVAL, text)


def names_an_amount(text: str, coins: tuple[Any, ...] = ()) -> bool:
    """Whether the text names a coin amount ("two silver", "a copper"), not the metal ("a silver ring")."""
    return bool(_runs(text, coins))


def _amounts(texts: Sequence[str], coins: tuple[Any, ...] = ()) -> set[int]:
    """Every coin amount the texts name, in internal units, each whole ("1 gold, 2 silver" is 120)."""
    return {copper for text in texts for _, _, copper in _runs(text, coins)}


def line_names_a_wrong_price(plan: DialoguePlan, line: str, *, also: Sequence[str] = ()) -> bool:
    """Whether the line names a coin amount it may not, where a price is at stake (real-people.md, 4: "it names no
    coin amount but the ask's"; "no conditions of their own"): with something asked of the hero, wares, a priced
    fact, something refused or a brush-off. An amount in digits or words, with its coin, in copper ("12 silver" is "1
    gold, 2 silver"), stands when the plan gives it (all the writer was told). One only heard (the hero's line, or
    ``also``: the scene it is said in, an earlier answer included) stands beside a price the plan sets, so a line may
    turn the hero's offer down but neither take it nor repeat a price it once made up instead; and, where the plan
    sets no price (a refusal, a brush-off), it stands alone: "keep your ten silver". A refusal to come down ("not one
    copper less") names no price. A line that gives what an ask met bought, and prices nothing else, names no amount
    but one the plan gives: what was asked is paid, so the price heard before is not asked again."""
    granting = bool(plan.granted) and not (plan.asking or plan.wares or plan.for_a_price)
    if not (granting or plan.asking or plan.wares or plan.for_a_price or plan.refusing or plan.brushed):
        return False
    priced = _amounts([*(row.get("terms", "") for row in plan.asking), *plan.wares, *plan.for_a_price], plan.coins)
    given = priced | _amounts([*plan.dealings, *plan.reveals, *plan.news, *plan.remembers,
                               json.dumps(plan.context(), ensure_ascii=False, default=str)], plan.coins)
    heard = set() if granting else _amounts([plan.player_said, *also], plan.coins)
    named = {copper for start, end, copper in _runs(line, plan.coins)
             if not _NEGATED.search(line[:start]) or _DEMAND.match(line[end:])}
    if named - given - heard:
        return True
    return bool(priced) and bool(named - given) and not named & priced


def line_names_the_wares(plan: DialoguePlan, line: str) -> bool:
    """The line names each ware asked about, by a word of its name. A line that leaves one out is asked for again;
    if the second leaves it out too, the line is still shown (the wares card lists the game's prices)."""
    said = {_stem(word) for word in _words(line)}
    return all(said & {_stem(word) for word in _words(name)} for name in plan.ware_names)


_TOLD = 0.15  # of a fact's meaning words: a line with fewer says nothing of it, however it is put


def untold(plan: DialoguePlan, line: str) -> tuple[str, ...]:
    """The facts told for the first time on this line that its words say nothing of (Wil Tarrow, with the night of
    the empty crane to tell, said again that he had been asleep, and the log had it as told)."""
    return tuple(text for text in plan.revealed_texts if _overlap(text, line) < _TOLD)


def without_untold(plan: DialoguePlan, line: str) -> DialoguePlan:
    """The plan without what the line shown left untold: nothing is known, or logged, that nobody said, and asked
    again they still have it to tell. What an ask met bought stays: it is paid for."""
    missing = set() if plan.granted else set(untold(plan, line))
    if not missing:
        return plan
    left = [(fact, text) for fact, text in zip(plan.revealed_ids, plan.revealed_texts) if text not in missing]
    return replace(plan, reveals=tuple(text for text in plan.reveals if text not in missing),
                   revealed_ids=tuple(fact for fact, _ in left), revealed_texts=tuple(text for _, text in left))


def line_names_the_quest(plan: DialoguePlan, line: str) -> bool:
    """The line says something of the quest it offers: a telling word of its title or its objective (the speaker's own
    name is none). As with wares, a line that leaves it out is asked for again, and shown if the second does too."""
    offered = plan.quest_offer
    telling = {_stem(word) for word in _words(f"{offered.get('title') or ''} {offered.get('objective') or ''}")
               if len(word) > 3 and word not in _UNTELLING} - {_stem(word) for word in _words(plan.speaker_name)}
    return not telling or bool({_stem(word) for word in _words(line)} & telling)


__all__ = ["line_keeps_the_plan", "line_names_a_wrong_price", "line_names_the_quest", "line_names_the_wares", "names_an_amount",
           "untold", "without_untold"]
