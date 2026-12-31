"""What a quest's way says of the person it goes through (docs/rpg/design/real-people.md, 3; Q-133, Q-143).

A way of a step may carry marks: ``needs`` (``information``, ``work``, ``access`` or ``item``: the help it needs of the
person its ``talk`` condition names), ``weight`` (2 to 5, else by its ``needs``), ``arranged`` (the person was told in
advance to do it: they give, with no ask), ``sent_by`` (a person who sent the hero: a referral), ``gives`` (the item it
hands over), ``price`` (that item's price), ``concerns`` (ids of people, groups or places it is about) and ``conduct``
(whom it is open to: conduct-and-character.md, 5; ``rules/conduct/ways.py`` reads and checks it). A step of one
way keeps them on the step; of several, on each way (``{"all_of": [...], ...marks}``). Pure.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

NEEDS = ("information", "work", "access", "item")
NEEDS_WEIGHT = {"information": 2, "work": 2, "access": 3, "item": 3}
MARKS = ("needs", "weight", "arranged", "sent_by", "gives", "price", "concerns", "joins", "conduct")  # joins: party.md, 1
_RUNNING = frozenset({"active", "inactive"})


@dataclass(frozen=True)
class Way:
    """One way of a quest's open step, as the asks read it."""

    address: str
    quest_id: str
    quest: Mapping[str, Any]
    step: Mapping[str, Any]
    index: int
    conditions: tuple[Mapping[str, Any], ...]
    marks: Mapping[str, Any]

    @property
    def needs(self) -> str:
        return _s(self.marks.get("needs")) if _s(self.marks.get("needs")) in NEEDS else ""

    @property
    def person(self) -> str:
        """Whom the way's help is asked of: its one ``talk`` condition's subject."""
        talks = [_s(condition.get("talk")) for condition in self.conditions if _s(condition.get("talk"))]
        return talks[0] if len(talks) == 1 else ""

    @property
    def weight(self) -> int:
        raw = self.marks.get("weight")
        if isinstance(raw, int) and not isinstance(raw, bool) and 2 <= raw <= 5:
            return raw
        return NEEDS_WEIGHT.get(self.needs, 2)

    @property
    def gated(self) -> bool:
        """Whether the person's help must be had: a way with ``needs`` through one person."""
        return bool(self.needs and self.person)

    @property
    def arranged(self) -> bool:
        return self.marks.get("arranged") is True

    @property
    def gives(self) -> tuple[str, ...]:
        return tuple(_s(item) for item in _l(self.marks.get("gives")) if _s(item))

    @property
    def concerns(self) -> tuple[str, ...]:
        return tuple(_s(row) for row in _l(self.marks.get("concerns")) if _s(row))[:3]


def way_row(step: Mapping[str, Any], index: int) -> Mapping[str, Any]:
    """Where a way's marks and telling are kept: the step, for a step of one way; else the way's own row (a mapping
    with ``all_of``; a bare condition or list carries no marks)."""
    ways = _l(step.get("any_of"))
    if not ways:
        return step
    if 0 <= index < len(ways) and isinstance(ways[index], Mapping):
        row = _d(ways[index])
        return row if "all_of" in row else {}
    return {}


TALKED_ROUND = frozenset({"persuade", "deceive", "intimidate", "haggle"})  # checks made on somebody, by talking


def one_act(row: Mapping[str, Any], conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A way's conditions with what the hero does to one person asked for once. A turn plans one mechanic and a way
    holds on one turn, so "speak with her" beside "intimidate her", or beside "give it to her", could never be done
    (the Hollowmere playtest: a companion's own story, stuck at its second step). The check or the gift is the talk;
    but a way that ``needs`` something of them keeps the talk, and what they ask for it decides, by coin or by a
    check of the hero's choosing (real-people.md, 3)."""
    people = {_s(condition.get("talk")) for condition in conditions} - {""}
    if len(people) != 1:
        return conditions
    person = next(iter(people))
    done = [condition for condition in conditions
            if (condition.get("give") and _s(condition.get("target")) in {"", person})
            or (condition.get("check") and (_s(condition.get("target")) == person or not _s(condition.get("target"))
                                            and _s(condition["check"]) in TALKED_ROUND))]
    if not done:
        return conditions
    if _s(row.get("needs")) in NEEDS and not row.get("on_failure"):
        return [condition for condition in conditions if not (condition.get("check") and condition in done)]
    return [{**condition, "target": person} if condition in done else condition
            for condition in conditions if not condition.get("talk")]


def way_marks(step: Mapping[str, Any], index: int) -> dict[str, Any]:
    row = way_row(step, index)
    return {key: row[key] for key in MARKS if key in row}


def split_address(address: str) -> tuple[str, str, int] | None:
    quest_id, _, rest = address.partition("|")
    step_id, _, way = rest.rpartition("|")
    try:
        return (quest_id, step_id, int(way)) if quest_id and way else None
    except ValueError:
        return None


def open_ways(simulation: Mapping[str, Any]) -> list[Way]:
    """Every way open to the hero of the current stage of their running quests, each with its address and marks."""
    from app.apps.rpg.rules.quest.progress import hero_ways, step_address

    found: list[Way] = []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        if quest.get("status") not in _RUNNING or stage >= len(steps) or not quest_id:
            continue
        step = steps[stage]
        for index, conditions, _ in hero_ways(simulation, step):
            found.append(Way(step_address(quest_id, _s(step.get("id")), index), quest_id, quest, step, index,
                             tuple(conditions), way_marks(step, index)))
    return found


def open_way(simulation: Mapping[str, Any], address: str) -> Way | None:
    return next((way for way in open_ways(simulation) if way.address == address), None)


def way_was_taken(quest: Mapping[str, Any], person: str, before_stage: int) -> bool:
    """Whether a completed earlier step of ``quest`` was taken through a way that names ``person`` (``sent_by``
    counts only then, section 3): a step of several ways by the branch its completion recorded, one of a single way
    through that way."""
    from app.apps.rpg.rules.quest.progress import step_ways

    steps = [_d(step) for step in _l(quest.get("steps"))]
    taken = {int(_d(row).get("stage") or 0): int(_d(row).get("branch") or 0)
             for row in _l(_d(quest.get("progress")).get("branches"))}
    for stage in range(min(before_stage, len(steps))):
        ways = step_ways(steps[stage])
        branch = taken.get(stage, 0) if len(ways) > 1 else 0
        if len(ways) > 1 and stage not in taken:
            continue
        if branch < len(ways) and any(person in {_s(condition.get(key)) for key in ("talk", "give", "target",
                                                                                     "companion", "regard", "freed")}
                                      for condition in ways[branch][0]):
            return True
    return False


def went_with_a_way(simulation: Mapping[str, Any], quest: Mapping[str, Any], step: Mapping[str, Any], thing: str) -> bool:
    """Whether a story's thing can't be had any more: only a way of an earlier step hands it over, the hero took
    another, and it lies nowhere and nobody sells it. The Hollowmere playtest: who had asked the smith what his order
    said, and not paid for the fork, was still sent to strike the fork."""
    from app.apps.rpg.rules.quest.progress import step_ways

    steps = [_d(row) for row in _l(quest.get("steps"))]
    at = next((index for index, row in enumerate(steps) if row == step), None)
    if at is None or not thing:
        return False
    progress = _d(quest.get("progress"))
    now = int(progress.get("stage") or 0)
    taken = {int(_d(row).get("stage") or 0): int(_d(row).get("branch") or 0) for row in _l(progress.get("branches"))}
    givers = [(stage, index) for stage, row in enumerate(steps[:at]) for index in range(len(step_ways(row)))
              if thing in map(_s, _l(way_row(row, index).get("gives")))]
    if not givers or any(stage >= now or len(step_ways(steps[stage])) == 1 or taken.get(stage, index) == index
                         for stage, index in givers):
        return False
    lying = [row for rows in _d(_d(simulation.get("world_items")).get("by_location")).values() for row in _l(rows)]
    sold = [row for rows in _d(_d(_sections.world_model_of(simulation)).get("offers")).values() for row in _l(rows)]
    return not any(thing in {_s(_d(row).get(key)) for key in ("item_id", "id", "definition_id")} for row in (*lying, *sold))


def referred(way: Way) -> bool:
    """Whether the way's ``sent_by`` holds: the sender's earlier step was taken through a way naming them."""
    sender = _s(way.marks.get("sent_by"))
    stage = int(_d(way.quest.get("progress")).get("stage") or 0)
    return bool(sender) and way_was_taken(way.quest, sender, stage)


def marks_problem(step: Mapping[str, Any], index: int, conditions: Sequence[Mapping[str, Any]], *,
                  people: set[str], items: set[str], earlier: set[str] | None = None) -> str:
    """Why a way's marks cannot stand (publication and a package's fold alike), or "": a way with ``needs`` has
    exactly one ``talk`` condition on a person of the world; an ``item`` way names an item of the world in ``gives``,
    and a price unless it is arranged; ``sent_by`` names a person of the world, one a way of an earlier step names
    (``earlier``, when known)."""
    marks = way_marks(step, index)
    needs = _s(marks.get("needs"))
    if needs and needs not in NEEDS:
        return f"needs {needs} is none of {', '.join(NEEDS)}"
    talks = [_s(condition.get("talk")) for condition in conditions if _s(condition.get("talk"))]
    if needs and (len(talks) != 1 or talks[0] not in people):
        return "way_needs_without_talk"
    if needs == "item":
        gives = [_s(item) for item in _l(marks.get("gives")) if _s(item)]
        if not gives or any(item not in items for item in gives):
            return "an item way gives no item of the world"
        if marks.get("arranged") is not True and not _price_copper(marks.get("price")):
            return "an item way has no price"
    joins = _s(marks.get("joins"))  # a story recruit (party.md, 1): one of the world's people
    if joins and joins not in people:
        return "joins names no person of the world"
    sender = _s(marks.get("sent_by"))
    if sender and sender not in people:
        return "sent_by names no person of the world"
    if sender and earlier is not None and sender not in earlier:
        return "sent_by names no one of an earlier step"
    weight = marks.get("weight")
    if weight is not None and (not isinstance(weight, int) or isinstance(weight, bool) or not 2 <= weight <= 5):
        return "weight is not 2 to 5"
    return ""


def people_named(conditions: Sequence[Mapping[str, Any]]) -> set[str]:
    """The people a way's conditions name: whom to talk to (as oneself or in a guise), give to, have along, be
    thought well of by or set free."""
    return {_s(condition.get(key)) for condition in conditions for key in ("talk", "companion", "regard", "freed")
            if _s(condition.get(key))} | {_s(condition.get("target")) for condition in conditions
                                          if (condition.get("give") or condition.get("guise"))
                                          and _s(condition.get("target"))}


def _price_copper(price: Any) -> int:
    from app.apps.rpg.rules.economy.trade import copper

    if isinstance(price, int) and not isinstance(price, bool):
        return max(0, price)
    return copper(_d(price)) if isinstance(price, Mapping) else 0


def price_copper(way: Way) -> int:
    return _price_copper(way.marks.get("price"))


__all__ = ["MARKS", "NEEDS", "NEEDS_WEIGHT", "TALKED_ROUND", "Way", "marks_problem", "open_way", "open_ways", "people_named",
           "price_copper",
           "referred", "split_address", "way_marks", "way_row", "way_was_taken", "went_with_a_way"]
