"""Reductions of the law and of paid work: cases, fines, cells, held goods, brokers and their groups."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from . import coin_book as _book, broker_book as _broker_book, law_book as _law_book
from .changes import (
    BoardLapsed, BoardPosted, BriefLapsed, BriefPending, BriefRefused, BrokerFaded, BrokerKeeperSet,
    BrokerMembershipChanged, BrokerReportRequested, BrokerTestRecorded, GradeChanged, JobCompleted, JobEnded, JobLoud,
    JobTaken, JobTakenByOthers, JobWithdrawn, JobWordsWritten, OpportunitiesCompacted, OpportunityClaimed,
    OpportunityEnded, OpportunityRegistered, OwedCollected, PromotionOffered, PromotionWithdrawn, PushApplied,
    RenownChanged, StoryPrepared, SubjectClosed, WordsDue, WordsRefused, WorkersNamed, OtherActCommitted, OtherActMoved,
    OtherDoerMoved, ActCommitted, ActNoticed, AlertClosed, ArrestOpened, BountyPaid, BountyPosted, BountyWithdrawn,
    BribeTaken, CasesCompacted, DecisionDelayed, DecisionSetAside, EscortChanged, FinePaid, FineRaised, FineRemitted, GroupMemberAdded,
    HeldReturned, HuntersBribed,
    HushAsked, HushSettled, IncidentKnown, ItemsHeld, ItemsReturned, Jailed, LockOpened, OffenceIdentified,
    OffenceSettled, PersonDelivered, PocketTried, Released, ReportMade, StandingLost, StandingRecovered, StopMade,
    StrongboxRolled, StrongboxTaken, VisitChanged, WarnedOff, WatchAlerted, WatchArrived, StateChange,
)

from .reduce_shown import _unequip_gone
from .reduce_table import writes
from .reduce_writer import (
    _book_moved, _ground, _items, _key, _put, _quantity, _take, _WORLD, _write_items, _Writer, ChangeRejected,
)
from app.apps.rpg.foundation.safe_values import dict_copy as _mapping

# -- crime and law (docs/rpg/design/crime-and-law.md) ----------------------------------------------------------------

_LAW = ("simulation_state", "law")
_LAW_ONLY = (ActCommitted, ActNoticed, ReportMade, DecisionSetAside, DecisionDelayed, IncidentKnown, OffenceIdentified, FinePaid,
             FineRemitted, FineRaised, OffenceSettled, BribeTaken, CasesCompacted, WatchAlerted, WatchArrived, ArrestOpened,
             AlertClosed, StopMade, VisitChanged, WarnedOff, Released, EscortChanged, PersonDelivered, LockOpened,
             PocketTried, HushAsked, HushSettled, HuntersBribed, StandingLost, StandingRecovered, StrongboxTaken,
             OtherActCommitted, OtherActMoved, OtherDoerMoved)
_LAW_CHANGES = (*_LAW_ONLY, Jailed, ItemsHeld, HeldReturned, ItemsReturned, BountyPosted, BountyPaid, BountyWithdrawn,
                StrongboxRolled)


_BROKERS = ("simulation_state", "brokers")
_BROKER_CHANGES = (BrokerMembershipChanged, RenownChanged, PromotionOffered, PromotionWithdrawn, GradeChanged,
                   BrokerTestRecorded, BoardPosted, BoardLapsed, OpportunityRegistered, OpportunityClaimed,
                   OpportunitiesCompacted, JobTaken, JobTakenByOthers, BrokerReportRequested, JobEnded, JobCompleted,
                   JobWithdrawn, OpportunityEnded, JobLoud, OwedCollected, JobWordsWritten, StoryPrepared, WorkersNamed,
                   BriefPending, BriefLapsed, BriefRefused, WordsRefused, WordsDue, PushApplied, SubjectClosed,
                   BrokerFaded)


@writes(*_BROKER_CHANGES)
def _brokers(writer: _Writer, change: StateChange) -> None:
    """A broker change (guilds-and-fixers.md, 15): the ``brokers`` section's, opened when first written."""
    held = writer.get(_BROKERS)
    try:
        writer.set(_BROKERS, _broker_book.apply(dict(held) if isinstance(held, dict) else {}, change))
    except _broker_book.BrokersRefused as error:
        raise ChangeRejected(str(error)) from error


@writes(GroupMemberAdded, BrokerKeeperSet)
def _group_member(writer: _Writer, change: StateChange) -> None:
    """A person joins a group in the world model (a broker's worker or keeper), and the group row when it is new; a
    default broker's keeper is set on its row (guilds-and-fixers.md, 11 and 15)."""
    assert isinstance(change, (GroupMemberAdded, BrokerKeeperSet))
    world = writer.get(_WORLD)
    if not isinstance(world, dict):
        raise ChangeRejected("the campaign has no world model")
    if change.npc_id not in _mapping(world.get("npcs")):
        raise ChangeRejected(f"no person {change.npc_id}")
    groups = _mapping(world.get("groups"))
    group = _mapping(getattr(change, "group", None))
    if change.group_id not in groups and group:
        writer.set(_WORLD + ("groups",), {**groups, change.group_id: group})
    rows = [dict(row) for row in world.get("group_members") or () if isinstance(row, dict)]
    for row in rows:  # one group per person (``consequences.group_members``): out of any other row first
        if row.get("group_id") != change.group_id and change.npc_id in (row.get("members") or ()):
            row["members"] = [npc for npc in row.get("members") or () if npc != change.npc_id]
    own = next((row for row in rows if row.get("group_id") == change.group_id), None)
    if own is None:
        rows.append({"group_id": change.group_id, "members": [change.npc_id]})
    elif change.npc_id not in (own.get("members") or ()):
        own["members"] = [*(own.get("members") or ()), change.npc_id]
    writer.set(_WORLD + ("group_members",), rows)
    if isinstance(change, BrokerKeeperSet):
        brokers = [dict(row) for row in world.get("brokers") or () if isinstance(row, dict)]
        broker = next((row for row in brokers if row.get("id") == change.broker_id), None)
        if broker is None:
            raise ChangeRejected(f"no broker {change.broker_id}")
        broker.update({"keeper_ids": [change.npc_id], "group_id": change.group_id})
        writer.set(_WORLD + ("brokers",), brokers)


def _law_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_LAW)
    return dict(held) if isinstance(held, dict) else {}


def _law_set(writer: _Writer, step) -> None:
    try:
        writer.set(_LAW, step(_law_section(writer)))
    except _law_book.LawRefused as error:
        raise ChangeRejected(str(error)) from error


@writes(*_LAW_CHANGES)
def _law(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A crime and law change: the ``law`` section's, and for some the pack, the floor or the book besides."""
    if isinstance(change, _LAW_ONLY):
        _law_set(writer, lambda section: _law_book.apply(section, change))
        return
    if isinstance(change, Jailed):
        if _law_section(writer).get(_law_book.JAIL):
            raise ChangeRejected("the hero is already in the cells")
        _law_set(writer, lambda section: {**section, _law_book.JAIL: change.model_dump(
            exclude={"type", *(name for name in ("awaiting", "heard") if not getattr(change, name))})})
    elif isinstance(change, ItemsHeld):  # into the evidence chest: whole stacks, unequipped
        items = _items(writer)
        held = [dict(row) for row in _law_section(writer).get(_law_book.HELD) or () if isinstance(row, dict)]
        for item_id in change.item_ids:
            stack = next((item for item in items if _key(item) == item_id), None)
            if stack is None:
                raise ChangeRejected(f"the pack holds no {item_id}")
            taken = _take(items, item_id, _quantity(stack))
            held.append({**taken, _law_book.HELD_BY: change.law_id} if change.law_id else taken)
        _write_items(writer, items)
        _unequip_gone(writer)
        _law_set(writer, lambda section: {**section, _law_book.HELD: held})
    elif isinstance(change, HeldReturned):  # that law's stacks back to the pack; another law's stay in the chest
        items = _items(writer)
        kept = []
        for stack in _law_section(writer).get(_law_book.HELD) or ():
            if not isinstance(stack, dict):
                continue
            if change.law_id and str(stack.get(_law_book.HELD_BY) or "") not in {"", change.law_id}:
                kept.append(dict(stack))
            else:
                _put(items, _unheld(stack))
        _write_items(writer, items)
        _law_set(writer, lambda section: {**section, _law_book.HELD: kept})
    elif isinstance(change, ItemsReturned):
        _items_returned(writer, change)
    elif isinstance(change, BountyPosted):
        _law_set(writer, lambda section: _law_book.bounty_posted(section, change))
        account = _book.BOUNTY_PREFIX + change.bounty_id.removeprefix(_book.BOUNTY_PREFIX)
        _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.BOUNTY_RESERVES, account),
                                                        change.from_account or "mint:bounty", account, change.amount))
    elif isinstance(change, (BountyPaid, BountyWithdrawn)):
        record = dict((_law_section(writer).get(_law_book.BOUNTIES) or {}).get(change.law_id) or {})
        _law_set(writer, lambda section: _law_book.bounty_closed(
            section, change.law_id, change.bounty_id, "paid" if isinstance(change, BountyPaid) else "withdrawn"))
        account = _book.BOUNTY_PREFIX + change.bounty_id.removeprefix(_book.BOUNTY_PREFIX)
        source = str(record.get("from") or "")
        payee = ("sink:bounty_hunters" if isinstance(change, BountyPaid)
                 else "sink:bounty_withdrawn" if not source or source.startswith(_book.MINT) else source)

        def closed(book: dict[str, Any]) -> dict[str, Any]:
            book = _book.transfer(book, account, payee, _book.cash_of(book, account)) if _book.part_of(book, account) else book
            return _book.closed(book, account)

        _book_moved(writer, closed)
    elif isinstance(change, StrongboxRolled):
        _law_set(writer, lambda section: _law_book.apply(section, change))
        account = _book.STRONGBOX_PREFIX + change.place_id
        if change.coins and change.owner_account:
            _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.STRONGBOXES, account),
                                                            change.owner_account, account, change.coins))


_STACK_KEYS = frozenset({"item_id", "id", "name", "qty", "quantity", "category", "definition_id", "gear"})
_MARKS = frozenset({"stolen_from", "stolen_owner", "act_id", "owner"})


def _as_added(stack: dict[str, Any]) -> dict[str, Any]:
    """A pack's stack as a strongbox keeps its things (an ``ItemAdded``'s fields), its marks and stolen id gone. An
    ending that isn't a theft's stays: the piece made for an order is told by it (professions.md, 9)."""
    item_id = str(stack.get("item_id") or stack.get("id") or "")
    return {"item_id": item_id.split("!", 1)[0] if stack.get("act_id") else item_id,
            "name": str(stack.get("name") or stack.get("item_id") or "thing"), "quantity": max(1, _quantity(stack)),
            **({"category": stack["category"]} if stack.get("category") else {}),
            **({"definition_id": stack["definition_id"]} if stack.get("definition_id") else {}),
            **({"gear": dict(stack["gear"])} if isinstance(stack.get("gear"), dict) and stack["gear"] else {}),
            "fields": {key: value for key, value in stack.items() if key not in _STACK_KEYS | _MARKS}}


def _unheld(stack: dict[str, Any]) -> dict[str, Any]:
    """A stack out of the evidence chest, without the mark of the law that held it."""
    return {key: value for key, value in stack.items() if key != _law_book.HELD_BY}


def _items_returned(writer: _Writer, change: ItemsReturned) -> None:
    """Stolen things given back (crime-and-law.md, section 4): out of the pack (or the evidence chest), each to its
    source. An offer's stock goes back by the ``StockTaken`` beside this change; a pocket's coin by a purse change."""
    if change.from_held:
        held = [dict(row) for row in _law_section(writer).get(_law_book.HELD) or () if isinstance(row, dict)]
        taken = [_unheld(_take(held, item_id, change.quantity)) for item_id in change.item_ids]
        _law_set(writer, lambda section: {**section, _law_book.HELD: held})
    else:
        items = _items(writer)
        taken = [_take(items, item_id, change.quantity) for item_id in change.item_ids]
        _write_items(writer, items)
        _unequip_gone(writer)
    if change.act_id:  # the act keeps how many of each thing are back (what makes it whole, section 4)
        def counted(section: dict[str, Any]) -> dict[str, Any]:
            acts = dict(section.get(_law_book.ACTS) or {})
            act = dict(acts.get(change.act_id) or {})
            if not act:
                return section
            back = {str(key): int(value or 0) for key, value in dict(act.get("returned") or {}).items()}
            for item_id, stack in zip(change.item_ids, taken):
                back[item_id] = back.get(item_id, 0) + _quantity(stack)
            acts[change.act_id] = {**act, "returned": dict(sorted(back.items()))}
            return {**section, _law_book.ACTS: acts}

        _law_set(writer, counted)
    if change.to == "stall" and change.target and change.market and change.definition_id:
        count = sum(_quantity(stack) for stack in taken)
        _book_moved(writer, lambda book: _book.move_goods(book, change.target, change.market, change.definition_id,
                                                          count))
    elif change.to == "floor" and change.place_id:
        ground = _ground(writer, change.place_id)
        place = writer.get(_WORLD + ("locations", change.place_id))
        kept = {_s(spot.get("id")) for spot in (place if isinstance(place, dict) else {}).get("spots") or ()
                if isinstance(spot, dict) and spot.get("gone") is not True}
        for stack in taken:
            if stack.get("spot") not in kept:  # what it lay in is no more: on the floor, then
                stack = {key: value for key, value in stack.items() if key != "spot"}
            original = str(stack.get("item_id") or "").split("!", 1)[0]
            clean = {key: value for key, value in stack.items()
                     if key not in {"stolen_from", "stolen_owner", "act_id", "owner"}}
            _put(ground, {**clean, "item_id": original, **({"id": original} if "id" in clean else {})})
        writer.set(("simulation_state", "world_items", "by_location", change.place_id), ground)
    elif change.to == "strongbox" and change.target:
        def put_back(section: dict[str, Any]) -> dict[str, Any]:
            hauls = dict(section.get(_law_book.HAULS) or {})
            haul = dict(hauls.get(change.target) or {})
            act = dict(dict(section.get(_law_book.ACTS) or {}).get(change.act_id) or {})
            rows: dict[str, tuple[int, int]] = {}  # an item id's count and worth, over every row the act keeps of it
            for row in act.get("taken") or ():
                if isinstance(row, dict):
                    count, worth = rows.get(str(row.get("item_id") or ""), (0, 0))
                    rows[str(row.get("item_id") or "")] = (count + max(1, int(row.get("quantity") or 1)),
                                                           worth + int(row.get("value") or 0))

            def kept(stack: dict[str, Any]) -> dict[str, Any]:  # its worth kept, and kept past the week's roll
                count, worth = rows.get(str(stack.get("item_id") or stack.get("id") or ""), (1, 0))
                return {**_as_added(stack), "value": worth * min(_quantity(stack), count) // max(1, count),
                        "returned": True}

            haul["items"] = [*(dict(row) for row in haul.get("items") or ()), *map(kept, taken)]
            hauls[change.target] = haul
            return {**section, _law_book.HAULS: dict(sorted(hauls.items()))}

        _law_set(writer, put_back)
