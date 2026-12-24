"""A teacher or a pupil found by the hero (docs/rpg/design/life-stories-next.md, section 3). Pure.

Two moves for what somebody wants from life, when the hero knows both sides of it: **name one**, telling whoever wants
it of somebody who has the other half of it, and **carry it**, asking that somebody here for them. Neither rolls: the
one asked answers by the rules anybody is asked by (``aspirations/arranged.willing``), and the hero's word stands in
for knowing the pupil once they trust the hero. Nobody is moved who teaches nobody, and nobody is made to want to
learn. A trouble of the wisher's own comes first here too: the asking waits for it.
"""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import AspirationMoved

NAME_ONE = "name_one"
CARRY = "carry"
MOVES = (NAME_ONE, CARRY)


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.foundation.state import kinship as K

    return K.today(simulation)


def _wishes(simulation: Mapping[str, Any]) -> dict[str, tuple[dict[str, Any], str, str]]:
    """By whose it is, each wish the hero knows of that wants a teacher or a pupil now, and nobody is at with a plan:
    (the wish, the need, the trade)."""
    from app.apps.rpg.rules.aspirations import further, kinds
    from app.apps.rpg.rules.aspirations.view import known
    from app.apps.rpg.rules.aspirations.wish_steps import settled
    from app.apps.rpg.rules.settings import ambitions
    from app.apps.rpg.rules.undertakings.people import never_picked

    told = _d(_d(_d(_sections.aspirations_of(simulation)).get(B.KNOWN)).get("told"))
    if not told or not ambitions(simulation):
        return {}
    never, day, out = never_picked(simulation, lawless=False), _day(simulation), {}
    at = {_s(_d(_d(row).get("why")).get("aspiration"))
          for row in _d(_d(_sections.undertakings_of(simulation)).get("live")).values()}
    for npc_id in sorted(told):
        if npc_id in never or not known(simulation, npc_id):
            continue
        wish = settled(simulation, npc_id, day, never)
        if not wish or _s(wish.get("state")) != "pursued" or _s(wish.get("id")) in at:
            continue
        need, _, about = kinds.next_need(simulation, npc_id, wish)
        if need in further.ELSEWHERE:
            out[npc_id] = (wish, need, about)
    return out


def _known_to(simulation: Mapping[str, Any], need: str, about: str,
              wishes: Mapping[str, tuple[dict[str, Any], str, str]]) -> Iterator[str]:
    """Whom the hero knows of with the other half: somebody met whose work is the trade, or whose own wish it is."""
    from app.apps.rpg.rules.aspirations import trades
    from app.apps.rpg.rules.aspirations.view import known
    from app.apps.rpg.rules.hero_knowledge import known_entries
    from app.apps.rpg.rules.occupation import role_of

    met = sorted(npc for npc, how in known_entries(simulation).items() if how == "met")
    for other in met:
        if need == "pupil":
            if wishes.get(other, ({}, "", ""))[1:] == ("teacher", about):
                yield other
        elif about in trades.of_job(role_of(simulation, other)):
            yield other
        else:
            wish = known(simulation, other)
            if _s(wish.get("wants")) in ("pass_it_on", "mastery") and _s(_d(wish.get("of")).get("trade")) == about:
                yield other


def _label(simulation: Mapping[str, Any], move: str, npc_id: str, other: str, need: str, about: str) -> str:
    from app.apps.rpg.rules.aspirations.view import trade_words
    from app.apps.rpg.rules.undertakings.finding import person_name

    name, whom, trade = person_name(simulation, npc_id), person_name(simulation, other), trade_words(about)
    if move == CARRY:
        return f"Ask {whom} to teach {name} {trade}" if need == "teacher" else f"Ask {whom} to learn {trade} from {name}"
    return f"Tell {name} of {whom}, who {'knows' if need == 'teacher' else 'wants to learn'} {trade}"


def offers(simulation: Mapping[str, Any], *, here: Collection[str] | None = None) -> list[dict[str, Any]]:
    """What the hero could do for a wish they know of now: ``person`` is whom they would speak to. For one of the same
    pair somebody here is asked rather than told, since that has its answer at once."""
    from app.apps.rpg.rules.aspirations import further, lessons
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.undertakings.giving import _here

    wishes = _wishes(simulation)
    if not wishes or len(lessons.lessons(simulation)) >= B.LESSONS_MOST:
        return []
    here = {npc for npc in (_here(simulation) if here is None else here) if not only_knows(simulation, npc)}
    day, out = _day(simulation), []
    for npc_id, (wish, need, about) in wishes.items():
        named = {_s(_d(wish.get(key)).get("with")) for key in ("asking", "named")}
        for other in _known_to(simulation, need, about, wishes) if here else ():
            if other == npc_id or not here & {npc_id, other}:
                continue
            move, person = (CARRY, other) if other in here else (NAME_ONE, npc_id)
            if move == NAME_ONE and other in named or further.can_ask(simulation, npc_id, wish, other, need, about, day):
                continue
            theirs = _s(wishes[other][0].get("id")) if other in wishes else ""
            out.append({"move": move, "trouble": _s(wish.get("id")), "target": other, "person": person, "who": npc_id,
                        "wishes": [one for one in (_s(wish.get("id")), theirs) if one],
                        "label": _label(simulation, move, npc_id, other, need, about)})
    carried = {frozenset((row["who"], row["target"])) for row in out if row["move"] == CARRY}
    return [row for row in out if row["move"] == CARRY or frozenset((row["who"], row["target"])) not in carried]


def _named(simulation: Mapping[str, Any], npc_id: str, other: str, need: str, about: str, day: int, hero: str
           ) -> tuple[list[Any], bool, str]:
    """The word kept on the wish, and the asking when nothing is before it: (the changes, whether they ask now, the
    trouble that comes first)."""
    from app.apps.rpg.foundation.state.trial import Trial
    from app.apps.rpg.rules.aspirations import further
    from app.apps.rpg.rules.aspirations.wish_steps import settled, stepped
    from app.apps.rpg.rules.health.sick import unwell
    from app.apps.rpg.rules.undertakings.waiting import waits

    ill = unwell(simulation, day)
    first = stepped(simulation, npc_id, settled(simulation, npc_id, day), day, "named", {"with": other, "hero": hero})
    trouble = waits(simulation, npc_id, day, ill=ill)
    if not first or trouble or {npc_id, other} & (further.asked_now(simulation) | ill):
        return first, False, trouble
    now = Trial(simulation).fold(first)
    return [*first, *further.asks(now, npc_id, settled(now, npc_id, day), other, need, about, day, hero=hero)], True, ""


def _refusal(simulation: Mapping[str, Any], changes: list[Any], other: str, name: str, need: str, spoken: bool) -> str:
    """Why the one the hero asked says no, as far as they would say it."""
    from app.apps.rpg.rules.aspirations.arranged import NO_HOUR, NO_ROOM
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.finding import person_name

    whom = person_name(simulation, other)
    step = next((change.step for change in changes if isinstance(change, AspirationMoved) and change.turn == "refused"), {})
    if step.get("why") == NO_HOUR:
        return f"{whom} would, but no hour would do for both of them."
    if step.get("why") == NO_ROOM:
        return f"{whom} can't take it on now."
    who = next((change.npc_id for change in changes if isinstance(change, AspirationMoved)), "")
    if need == "teacher" and not spoken and ties.warmth(simulation, other, who) == 0:
        return f"{whom} says no: they don't know {name}, and your word isn't enough for them yet."
    return f"{whom} says no."


def move(simulation: Mapping[str, Any], name: str, *, trouble_id: str, target: str = "", turn_key: str = "") -> Any:
    from app.apps.rpg.foundation.state.trial import Trial
    from app.apps.rpg.rules.aspirations import further
    from app.apps.rpg.rules.aspirations.wish_steps import settled
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.undertakings.finding import person_name
    from app.apps.rpg.rules.undertakings.giving import _here
    from app.apps.rpg.rules.undertakings.moves import Moved, _no

    here = _here(simulation)
    offer = next((row for row in offers(simulation, here=here)
                  if (row["move"], row["trouble"], row["target"]) == (name, trouble_id, target)), None)
    if offer is None:
        stranger = only_knows(simulation, target) if name == CARRY and target in here else ""
        return _no(stranger or "That cannot be done now.")
    npc_id, day = offer["who"], _day(simulation)
    wish, need, about = _wishes(simulation)[npc_id]
    person, whom = person_name(simulation, npc_id), person_name(simulation, target)
    if name == NAME_ONE:
        changes, asks, trouble = _named(simulation, npc_id, target, need, about, day, further.NAMED)
        if not changes:
            return _no("That cannot be done now.")
        return Moved(changes, [f"{person} means to ask {whom}, and should have an answer in a few days." if asks else
                               f"{person} will ask {whom} once something else is settled." if trouble else
                               f"{person} will ask {whom} when they can."])
    spoken = trust_of(simulation, target) >= further.SPOKEN_FOR
    first, _, trouble = _named(simulation, npc_id, target, need, about, day, further.CARRIED)
    if not first:
        return _no("That cannot be done now.")
    first = first[:1]  # they are asked here and now: the word kept, then the answer
    now = Trial(simulation).fold(first)
    yes, changes = further.answered(now, npc_id, settled(now, npc_id, day), target, need, about, day,
                                    hero=further.CARRIED, known=spoken)
    if not yes:
        return Moved([*first, *changes], [_refusal(now, changes, target, person, need, spoken)])
    if trouble:  # willing; but nothing is agreed while a trouble of the wisher's comes first
        waits = further.asks(now, npc_id, settled(now, npc_id, day), target, need, about, day, hero=further.CARRIED)
        return Moved([*first, *waits], [f"{whom} would. {person} has something else to settle before it can begin."])
    done = f"{whom} will teach {person}." if need == "teacher" else f"{whom} will learn from {person}."
    return Moved([*first, *changes], [f"{whom} says yes. {done}"])


__all__ = ["CARRY", "MOVES", "NAME_ONE", "move", "offers"]
