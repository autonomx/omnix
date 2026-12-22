"""What the hero did to someone, read once for every rule that asks (delayed-consequences.md, 5). Pure.

- :func:`spared`: who yielded and was let go. Someone bound and taken in to the law is settled by the same change, with
  an ``EscortChanged`` beside it, and is not among them. The word (``rules/word/deeds.py``), the party
  (``rules/party/deeds.py``) and the world's ``deed_facts`` all ask here, so that sparing means one thing.
- :func:`done_to`: the four deeds an author may hang facts on (``DEEDS``), each one committed change, never a reading
  of the player's words.
- :func:`deed_facts`: the world's ``deed_facts`` the turn's deeds call for, each once in a campaign.
"""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from typing import Any, Literal, NamedTuple, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    DeedCounted,
    EscortChanged,
    ItemRemoved,
    StateChange,
    YieldedSettled,
)

DeedKind = Literal["spared", "killed_yielded", "stole", "gave"]  # a closed list (Q-871)
DEEDS: tuple[str, ...] = get_args(DeedKind)
ROBBING = frozenset({"theft", "pickpocket"})  # the acts that take something from someone


class Done(NamedTuple):
    """A deed, whom it was done to, and whether it counts only for an entry that names them."""

    deed: str
    who: str
    named_only: bool = False


def spared(changes: Sequence[StateChange]) -> set[str]:
    """Who yielded and was let go this turn: not finished, and not led off to the law."""
    led = {change.npc_id for change in changes if isinstance(change, EscortChanged)}
    return {change.npc_id for change in changes
            if isinstance(change, YieldedSettled) and not change.finished and change.npc_id not in led}


def done_to(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> Iterator[Done]:
    """The turn's deeds of ``DEEDS``, in the order they were done."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.asks import brought_for_an_ask, person_name
    from app.apps.rpg.rules.quest.progress import given_for_a_quest

    let_go = spared(changes)
    asked: Collection[tuple[str, str]] | None = None
    for change in changes:
        if isinstance(change, YieldedSettled):
            if change.finished or change.npc_id in let_go:
                yield Done("killed_yielded" if change.finished else "spared", change.npc_id)
        elif isinstance(change, ActCommitted):
            if change.kind in ROBBING and change.outcome == "done" and person_name(simulation, change.victim_id):
                yield Done("stole", change.victim_id)
        elif isinstance(change, ItemRemoved) and change.to_npc:
            if asked is None:
                asked = brought_for_an_ask(simulation, changes)
            if not ({(change.to_npc, change.item_id), (change.to_npc, change.definition_id)} & set(asked)
                    or given_for_a_quest(simulation, changes, change)):
                yield Done("gave", change.to_npc, named_only=change.to_npc in routines.companions(simulation))


def address(entry: Mapping[str, Any]) -> str:
    """Where an entry's facts come from: ``deed:`` and its id."""
    return f"deed:{_s(entry.get('id'))}"


def deed_facts(simulation: Mapping[str, Any], changes: Sequence[StateChange]
               ) -> Iterator[tuple[str, list[dict[str, Any]], DeedCounted]]:
    """What the world's author hung on the turn's deeds: each entry's address, its ``sets``, and the change that counts
    it. One with no ``who`` takes the first deed of its kind; none counts twice in a campaign."""
    entries = [_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("deed_facts"))]
    if not entries:
        return
    counted = {_s(row) for row in _l(_d(_sections.later_facts_of(simulation)).get(facts_book.MADE))}
    for done in done_to(simulation, changes):
        for entry in entries:
            source, who = address(entry), _s(entry.get("who"))
            if entry.get("deed") != done.deed or source in counted:
                continue
            if who == done.who or not who and not done.named_only:
                counted.add(source)
                yield (source, [_d(row) for row in _l(entry.get("sets"))],
                       DeedCounted(source=source, deed=done.deed, npc_id=done.who))


__all__ = ["DEEDS", "DeedKind", "Done", "ROBBING", "address", "deed_facts", "done_to", "spared"]
