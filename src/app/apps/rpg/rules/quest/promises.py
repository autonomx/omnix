"""What a quest's rewards are and how each is paid (docs/rpg/design/after-hollowmere-plan.md, 5). A world's author says
beside the words of each reward ("Bran's trust") what kind of thing it is; a quest that has them pays by them, once,
and a line nobody has said the kind of pays what its words name, as it always did (``arrival``). Pure.

An item, coin and experience are made and paid where every quest's are; standing and knowledge here. A right and a
change in the world are facts the quest leaves (its ``sets``), written and read where every fact is
(``rules/consequences.py``): here they are only said. A story is nothing but its words.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s, whole as _int
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    EntryMet,
    FactLearned,
    KnowledgeShared,
    QuestPaid,
    RegardChanged,
    StandingChanged,
    StateChange,
)
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules import currency as _currency
from app.apps.rpg.rules.wording import listed, listed_lines

KINDS = ("item", "coin", "experience", "standing", "right", "knowledge", "world", "story")
# What each kind says of itself, one of them: a right is a price waived (a fact) or a thing whose permit opens a way.
DATA: dict[str, tuple[str, ...]] = {
    "item": ("item", "thing"), "coin": ("copper",), "experience": ("xp",), "standing": ("group", "person"),
    "right": ("fact", "item", "thing"), "knowledge": ("fact", "entry"), "world": ("fact",), "story": ()}
ALSO, ONLY_SAID = "Also yours:", "And in the telling only:"
NOTHING_REAL = frozenset({"story", "experience"})  # a quest that gives only these gives nothing (plan, 5)


def of(quest: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(quest.get("promises")) if isinstance(row, Mapping)]


def told(line: Any) -> str:
    """A reward's words as two of them are told apart: a promise's line is the lore's, at most its first 200 letters."""
    return " ".join(_s(line).split())[:200].casefold()


def unsaid(quest: Mapping[str, Any]) -> list[str]:
    """The lines of its rewards that nobody has said the kind of: those pay what their words name, as they always did,
    beside the ones that have a kind."""
    said = {told(row.get("line")) for row in of(quest)}
    return [_s(line) for line in _l(quest.get("rewards")) if told(line) not in said]


def gives(promise: Mapping[str, Any]) -> str:
    """The thing it puts in the hero's pack, by id."""
    return _s(promise.get("item")) or _s(_d(promise.get("thing")).get("id"))


def _took(quest: Mapping[str, Any], promise: Mapping[str, Any]) -> bool:
    """Whether the hero did what this one is for: its way of its step, or its ending; one for neither is for anybody."""
    if ending := _s(promise.get("ending")):
        return ending in _l(quest.get("ended_by"))
    if not (step := _s(promise.get("step"))):
        return True
    steps = [_s(_d(row).get("id")) for row in _l(quest.get("steps"))]
    if step not in steps:
        return False
    taken = next((_int(_d(row).get("branch")) for row in _l(_d(quest.get("progress")).get("branches"))
                  if _int(_d(row).get("stage")) == steps.index(step)), 0)  # none is kept for a step of one way
    return taken == _int(promise.get("way"))


def due(quest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the quest pays the hero as it ended: ``progress.branches`` says the ways taken, ``ended_by`` the ending of a
    layered one, and ``pays`` how much of it (anything but ``full``: its coin and experience alone)."""
    whole = _s(quest.get("pays")) in {"", "full"}
    return [row for row in of(quest) if _took(quest, row) and (whole or row.get("kind") in {"coin", "experience"})]


def coin(quest: Mapping[str, Any]) -> int:
    return sum(_int(row.get("copper")) for row in due(quest))


def experience(quest: Mapping[str, Any]) -> int:
    return sum(_int(row.get("xp")) for row in due(quest))


def things(quest: Mapping[str, Any]) -> Iterator[tuple[str, int, dict[str, Any]]]:
    """What goes into the pack: its id, how many, and what it is when the promise made it up."""
    for row in due(quest):
        if item := gives(row):
            yield item, max(1, _int(row.get("quantity"))), _d(row.get("thing"))


def in_its_words(quest: Mapping[str, Any], what: str, *, thing: str = "", bare: Callable[[str], bool] | None = None) -> str:
    """What was received, in the promise's own words where they name it ("5 silver from the watch"), else beside them
    ("Lodging Token (a bed for a week)"). ``thing``: the item it is; none: the quest's coin, where ``bare`` says a line
    is nothing but a sum, which ``what`` has said already in its own coins."""
    lines = [_s(row.get("line")) for row in due(quest) if (gives(row) == thing if thing else row.get("kind") == "coin")
             and _s(row.get("line")) != gives(row)]  # a line that is the thing's id has no words of its own
    if bare is not None:
        lines = [line for line in lines if not bare(line)]
    if not lines or what.casefold() == lines[0].casefold():
        return what
    if not thing and len(lines) == 1 and what.casefold() in lines[0].casefold():
        return lines[0]
    named = what.split(" (")[0].casefold()  # a thing's name, before its rarity and what it gives
    return what if any(named in line.casefold() for line in lines) else f"{what} ({listed(lines)})"


def paid_mark(quest: Mapping[str, Any]) -> list[StateChange]:
    """That a quest whose rewards have kinds is paid, by the step it ended on and the way taken there: the reducer
    refuses a second payment, and the turn with it."""
    if not of(quest):
        return []
    last = max((_d(row) for row in _l(_d(quest.get("progress")).get("branches"))),
               key=lambda row: _int(row.get("stage")), default={})
    steps = _l(quest.get("steps"))
    return [QuestPaid(quest_id=_s(quest.get("quest_id") or quest.get("id")), profile="full",
                      step=_s(_d(steps[-1]).get("id")) if steps else "",
                      way=_int(last.get("branch")) if steps and _int(last.get("stage")) == len(steps) - 1 else 0)]


def pay_told(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """What a quest says it pays: the lines of its rewards, or, of a story's, an act's or a director's, whose pay is
    kept in numbers, the coin in the world's money and the experience. The log had no word of it, nor had the game when
    it was asked (the Hollowmere month). A line said to be the story's pays nothing, so it is told only where nothing
    else is: Hollowmere writes a quest's endings among its rewards ("Public strike with evidence")."""
    lines = [_s(line) or _s(_d(line).get("label")) or _s(_d(line).get("name")) for line in _l(quest.get("rewards"))]
    if lines := [line for line in lines if line]:
        story = {told(row.get("line")) for row in of(quest) if row.get("kind") == "story"} - {
            told(row.get("line")) for row in of(quest) if row.get("kind") != "story"}
        return [line for line in lines if told(line) not in story] or lines
    stored = _d(quest.get("reward"))
    purse, xp = Purse.read(_d(stored.get("currency"))), _int(stored.get("xp"))
    coins = purse.total_copper if purse is not None else 0
    return [*([_currency.say(_sections.world_model_of(simulation), coins)] if coins > 0 else []),
            *([f"{xp} experience"] if xp > 0 else [])]


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("npcs"))


def _knowers(simulation: Mapping[str, Any], fact: str) -> str:
    """Who knows this fact of a person's, by id ("" for none of the world's people)."""
    return next((_s(_d(row).get("npc_id")) for row in _l(_d(_sections.world_model_of(simulation)).get("knowledge"))
                 if any(_s(_d(known).get("fact_id")) == fact for known in _l(_d(row).get("facts")))), "")


def _paid(simulation: Mapping[str, Any], quest_id: str, promise: Mapping[str, Any]) -> list[StateChange] | None:
    """What one of the rest changes; None when the world no longer has what it names, so that nothing is said of it."""
    kind, fact = promise.get("kind"), _s(promise.get("fact"))
    if kind == "standing":
        if group := _s(promise.get("group")):
            known = group in _d(_d(_sections.world_model_of(simulation)).get("groups"))
            return [StandingChanged(group_id=group, delta=_int(promise.get("by")), source=quest_id)] if known else None
        person = _s(promise.get("person"))
        if person not in _people(simulation):
            return None
        return [RegardChanged(npc_id=person, name=_s(_d(_people(simulation)[person]).get("name")) or person,
                              delta=_int(promise.get("by")), reason=f"completed:{quest_id}")]
    if kind == "knowledge":
        if entry := _s(promise.get("entry")):
            return [EntryMet(entry_id=entry, kind="heard_of", source=quest_id)]
        if knower := _knowers(simulation, fact):
            return [KnowledgeShared(npc_id=knower, fact_id=fact)]
        # one the quest leaves is known as it is written; another the world has not written yet is nobody's to know
        return [FactLearned(fact_id=fact, source=quest_id)] if fact in _d(_sections.world_facts_of(simulation)) else []
    return []


def others(simulation: Mapping[str, Any], quest: Mapping[str, Any], received: str = "") -> tuple[list[StateChange], str]:
    """The rewards that are neither coin, experience nor a thing, and how the hero is told of them, in their own words;
    a line the hero has ``received`` something of in the same words is not said again. A story's line gives nothing and
    is said apart (the Hollowmere month: "Also yours: a copy of Vosk's dawn tally", and no copy in the pack)."""
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    changes: list[StateChange] = []
    said: list[str] = []
    only_said: list[str] = []
    for row in due(quest):
        if row.get("kind") in {"coin", "experience"} or gives(row):
            continue
        if row.get("kind") == "story":
            only_said += [line] if (line := _s(row.get("line"))).casefold() not in received.casefold() else []
            continue
        paid = _paid(simulation, quest_id, row)
        if paid is not None:
            changes += paid
            if _s(row.get("line")).casefold() not in received.casefold():
                said.append(_s(row.get("line")))
    told_of = [(ALSO, list(dict.fromkeys(said))), (ONLY_SAID, [line for line in dict.fromkeys(only_said) if line not in said])]
    return changes, " ".join(f"{how} {listed_lines(lines)}." for how, lines in told_of if lines)


def names(quest: Mapping[str, Any], *, person: str = "", group: str = "") -> bool:
    """Whether what the quest pays says itself what somebody, or a group, thinks of the hero for it: then nobody's
    usual thanks come on top."""
    return any(row.get("kind") == "standing" and (person and row.get("person") == person or group and row.get("group") == group)
               for row in due(quest))


__all__ = ["DATA", "KINDS", "NOTHING_REAL", "coin", "due", "experience", "gives", "in_its_words", "names", "of", "others",
           "paid_mark", "things", "told", "unsaid"]
