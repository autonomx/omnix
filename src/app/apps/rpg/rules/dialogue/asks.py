"""What people ask of the hero, as state (docs/rpg/design/real-people.md, 2, "Open asks").

An ask is made with fixed terms (``AskMade``), met by a payment or a check aimed at it (``AskMet``), granted on the
hero's next line to the person (``AskGranted``: a fact told, or a way's step done through that way), or closed
(``AskClosed``): ``lapsed`` (a fact's, at the end of its day), ``void`` (the person gone from the world), ``moot``
(its way no longer open) or ``not_needed`` (they now give). Every rule and the player view read asks here, in order
(``met_at`` and then ``ask_id``, never by the document's key order).

``ask_consequences`` is the consequence step owned here (``session/turn/run.py``, after ``arc_turn``, the last step
that can end a quest): it records what a turn's payment or check did to an ask, grants a way whose step completed
through it, and closes asks gone moot or void. Pure.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    AskClosed,
    AskGranted,
    AskMade,
    AskMet,
    CheckResolved,
    ItemRemoved,
    KnowledgeShared,
    PurseChanged,
    QuestStepCompleted,
    StateChange,
    TradeRemembered,
)
from app.apps.rpg.foundation.state.people import called
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.dialogue.disposition import fact_subject, terms, way_subject
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.economy.wares import HAGGLE_DISCOUNT, haggled
from app.apps.rpg.rules.intrigue.quests import held_off
from app.apps.rpg.rules.intrigue.rows import same_one
from app.apps.rpg.rules.quest.marks import open_way, open_ways
from app.apps.rpg.rules.quest.progress import step_address
from app.apps.rpg.rules.routines import gone
from app.apps.rpg.rules.stamp import stamped

PAY_REASON = "ask:"  # a payment's reason: "ask:<ask id>"
UNRESOLVED = frozenset({"open", "met"})


def ask_id_for(revision: int, npc_id: str, subject: str) -> str:
    """An ask's id holds the revision that made it (revisions never go back), as memories' do."""
    return stamped(f"ask:{int(revision)}:{npc_id}:{subject}"[:200], revision)


def _rows(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The asks, oldest made first (then by id), whatever order the document holds them in."""
    held = _d(_sections.npc_asks_of(simulation))
    return sorted((dict(_d(row)) for row in held.values() if _s(_d(row).get("ask_id"))),
                  key=lambda row: (int(row.get("made_at") or 0), _s(row.get("ask_id"))))


def _moot(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    return _s(row.get("kind")) == "way" and _s(row.get("subject")) not in {way.address for way in open_ways(simulation)}


def _lapsed(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    expires = row.get("expires_at")
    return (row.get("status") == "open" and isinstance(expires, int)
            and routines.clock(simulation) >= expires)


def why_dead(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why an unresolved ask no longer stands ("" when it does): lapsed, void or moot."""
    if row.get("status") not in UNRESOLVED:
        return ""
    if gone(simulation, _s(row.get("npc_id"))):
        return "void"
    if _moot(simulation, row):
        return "moot"
    return "lapsed" if _lapsed(simulation, row) else ""


def _met_order(row: Mapping[str, Any]) -> tuple[int, str]:
    return (int(row.get("met_at") or 0), _s(row.get("ask_id")))


def settled_lately(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """What ``npc_id`` asked and the hero met within the last day, as the one they take them for: granted, oldest met
    first. What was asked for stands in their own last words, and nothing else there says that it was met."""
    since = routines.clock(simulation) - routines.MINUTES_PER_DAY
    return sorted((row for row in _rows(simulation) if row.get("npc_id") == npc_id and row.get("status") == "granted"
                   and int(row.get("met_at") or 0) > since and same_one(simulation, npc_id, row)), key=_met_order)


def payable_asks(simulation: Mapping[str, Any], npc_id: str = "") -> list[dict[str, Any]]:
    """Open asks that still stand, oldest first: those a payment or a check may meet."""
    return [row for row in _rows(simulation) if row.get("status") == "open" and not why_dead(simulation, row)
            and (not npc_id or row.get("npc_id") == npc_id)]


def asks_to_grant(simulation: Mapping[str, Any], npc_id: str = "") -> list[dict[str, Any]]:
    """Met asks not yet granted that still stand, by ``met_at`` and then ``ask_id``."""
    return sorted((row for row in _rows(simulation) if row.get("status") == "met" and not why_dead(simulation, row)
                   and (not npc_id or row.get("npc_id") == npc_id)), key=_met_order)


def unresolved_ask(simulation: Mapping[str, Any], npc_id: str, subject: str) -> dict[str, Any]:
    """The open or met ask on ``subject`` that still stands, which asking again reuses; {} when none."""
    return next((row for row in _rows(simulation) if row.get("npc_id") == npc_id and row.get("subject") == subject
                 and row.get("status") in UNRESOLVED and not why_dead(simulation, row)), {})


def person_name(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The person's name, as the world or the town's people have it; "" when they have none."""
    world = _d(_sections.world_model_of(simulation))
    return _s(_d(_d(world.get("npcs")).get(npc_id)).get("name")) or _s(
        _d(_d(_sections.npc_index_of(simulation)).get(npc_id)).get("name"))


def unresolved_asks_of(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """The person's open and met asks that still stand (the card's, and the reading's scene): open first, then met."""
    return [*payable_asks(simulation, npc_id), *asks_to_grant(simulation, npc_id)]


def ask_name(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[str, ...]:
    """How a line may name the ask: "what Pell wants", "Pell's price", "what Pell asks for the road". The first is the
    one the reading shows, so it says what is paid and what for: with "what Oren wants" alone, "I buy the frame from
    Oren" was read as talk, since nothing on offer was a frame."""
    name = person_name(simulation, _s(row.get("npc_id"))) or "them"
    first = called(name)
    about = _s(row.get("about")).strip().rstrip(".")
    shown = f"pay {name} {describe(row, simulation)}" + (f" for: {about}" if about else "")
    return tuple(dict.fromkeys([shown, f"what {name} wants", f"{first}'s price", f"what {first} asks",
                                f"what {first} asks for {_s(row.get('about'))}".strip()]))


def ask(simulation: Mapping[str, Any], ask_id: str) -> dict[str, Any]:
    return dict(_d(_d(_sections.npc_asks_of(simulation)).get(ask_id)))


def stale_for(simulation: Mapping[str, Any], npc_id: str = "", subject: str = "") -> list[AskClosed]:
    """The ``AskClosed`` of each unresolved ask (of ``npc_id``, on ``subject``) that no longer stands."""
    return [AskClosed(ask_id=_s(row.get("ask_id")), reason=why_dead(simulation, row)) for row in _rows(simulation)  # type: ignore[arg-type]
            if why_dead(simulation, row) and (not npc_id or row.get("npc_id") == npc_id)
            and (not subject or row.get("subject") == subject)]


def made(simulation: Mapping[str, Any], npc_id: str, subject: Any, terms: Mapping[str, Any], *,
         revision: int) -> list[StateChange]:
    """A new ask on ``subject`` (``rules/dialogue/disposition.Subject``), after the close of any old one on it that
    lapsed: one subject never has two open rows. A fact's ask and an ask to join lapse at the end of their day; a way's
    lasts while its way is open."""
    now = routines.clock(simulation)
    end_of_day = (now // routines.MINUTES_PER_DAY + 1) * routines.MINUTES_PER_DAY
    return [*stale_for(simulation, npc_id, subject.subject),
            AskMade(ask_id=ask_id_for(revision, npc_id, subject.subject), npc_id=npc_id, subject=subject.subject,
                    kind=subject.kind, about=subject.about[:300], ways=dict(terms), made_at=now,
                    expires_at=end_of_day if subject.kind in {"fact", "recruit"} else None)]


def coin_asked(row: Mapping[str, Any], simulation: Any = None) -> int:
    """The coin an ask names, in internal units: less a tenth for the rest of a day on which the hero won a haggle
    with whoever asks it, as their wares are (economy.md); a companion's pay is settled when they join."""
    coin = int(_d(row.get("ways")).get("coin") or 0)
    if coin <= 1 or _s(row.get("kind")) == "recruit" or not isinstance(simulation, Mapping) or not haggled(
            simulation, _s(row.get("npc_id"))):
        return coin
    return max(1, round(coin * HAGGLE_DISCOUNT))


def describe(row: Mapping[str, Any], simulation: Any = None) -> str:
    """An ask's terms in words, for the narrator, the line's writer and the card: "4 silver, or convince them"."""
    ways = _d(row.get("ways"))
    said = []
    if coin := coin_asked(row, simulation):
        said.append(coins(coin, simulation))
    if int(ways.get("buy") or 0) > 0:
        said.append(f"buying {coins(int(ways['buy']), simulation)} of their goods")
    if _s(_d(ways.get("favour")).get("name")):
        said.append(f"bringing them {_s(_d(ways['favour']).get('name'))}")
    if _d(ways.get("checks")):
        said.append("convincing")
    return " or ".join(said) or "something"


# -- the consequence step -------------------------------------------------------------------------------------------


def _way_of(row: Mapping[str, Any]) -> str:
    return _s(row.get("subject"))


def met_by(simulation: Mapping[str, Any], applied: Sequence[StateChange], whom: Any = None) -> dict[str, str]:
    """The standing asks the turn has met, by id, and how: a purchase or a favour, a payment for it, or a check aimed
    at it that didn't fail. Never one held off while its person takes the hero for somebody else (``whom``)."""
    rows = {_s(row.get("ask_id")): row for row in _rows(simulation)}
    met = dict(_bought_or_brought(simulation, applied, whom))
    for change in applied:
        if isinstance(change, PurseChanged) and change.reason.startswith(PAY_REASON) and change.delta_copper < 0:
            ask_id, way = change.reason.removeprefix(PAY_REASON), "coin"
        elif isinstance(change, CheckResolved) and change.ask_id and change.band != "failure":
            ask_id, way = change.ask_id, change.kind
        else:
            continue
        if rows.get(ask_id, {}).get("status") == "open" and not held_off(simulation, rows[ask_id], whom):
            met.setdefault(ask_id, way)
    return met


def _told_now(row: Mapping[str, Any], applied: Sequence[StateChange]) -> bool:
    """Whether what a fact's ask was for has been told or handed over this turn."""
    return row.get("kind") == "fact" and any(
        isinstance(change, KnowledgeShared) and change.npc_id == row.get("npc_id") and change.fact_id == row.get("subject")
        for change in applied)


def ask_consequences(simulation: Mapping[str, Any], applied: Sequence[StateChange], *,
                     revision: int, whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """What the turn did to asks: a payment's reason or a check's ``ask_id`` meets that ask; a check aimed when no
    ask stood (``CheckResolved.subject`` without ``ask_id``) makes it, after closing a lapsed one, and meets it on a
    success; a way's ask is granted on the turn its step completes through that way; and every unresolved ask that
    no longer stands closes (moot, void), whatever ended it. An ask that its person join the hero isn't met while they
    take the hero for somebody else (stealth-and-intrigue.md, 7)."""
    now = routines.clock(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    rows = {_s(row.get("ask_id")): row for row in _rows(simulation)}
    met_now: set[str] = set()
    granted: set[str] = set()
    for ask_id, way in met_by(simulation, applied, whom).items():
        changes.append(AskMet(ask_id=ask_id, way=way, met_at=now))
        met_now.add(ask_id)
        if _told_now(rows.get(ask_id, {}), applied):  # a thing it was for changed hands with the coin (layer_steps)
            changes.append(AskGranted(ask_id=ask_id))
            granted.add(ask_id)
    for change in applied:
        if isinstance(change, CheckResolved) and not change.ask_id and change.subject and change.target_id:
            # Aimed when no ask stood: the check rule decided the answer was an ask; it is made from that alone.
            npc_id = change.target_id
            asked_way = open_way(simulation, change.subject)
            if asked_way is not None:
                subject = way_subject(simulation, asked_way)
            else:
                fact = next((row for row in _person_facts(simulation, npc_id)
                             if _s(row.get("fact_id")) == change.subject), None)
                if fact is None:
                    continue
                subject = fact_subject(simulation, npc_id, fact)
            new = made(simulation, npc_id, subject, terms(simulation, npc_id, subject), revision=revision)
            changes.extend(new)
            made_row = next(row for row in new if isinstance(row, AskMade))
            if change.band != "failure":
                changes.append(AskMet(ask_id=made_row.ask_id, way=change.kind, met_at=now))
                met_now.add(made_row.ask_id)
    for change in applied:
        if not isinstance(change, QuestStepCompleted):
            continue
        address = step_address(change.quest_id, change.step_id, change.branch or 0)
        for row in rows.values():
            if _way_of(row) == address and (row.get("status") == "met" or _s(row.get("ask_id")) in met_now):
                changes.append(AskGranted(ask_id=_s(row.get("ask_id"))))
                granted.add(_s(row.get("ask_id")))
    # Paid, a person said nothing and the coin was gone: the turn says that what it bought is there to be asked for.
    made_now = {change.ask_id: {"npc_id": change.npc_id, "kind": change.kind, "about": change.about}
                for change in changes if isinstance(change, AskMade)}
    for ask_id in sorted(met_now - granted):
        row = rows.get(ask_id) or made_now.get(ask_id) or {}
        name, about = person_name(simulation, _s(row.get("npc_id"))), _s(row.get("about")).strip().rstrip(".")
        if name and about and row.get("kind") == "fact":
            lines.append(f"{name} has what they asked for, and will tell you of {about} now: you have only to ask.")
        elif name and row.get("kind") == "way":  # a quest's step they were asked for, and it isn't through yet
            lines.append(f"{name} has what they asked for, and will answer now: you have only to ask again.")
    closed = {change.ask_id for change in changes if isinstance(change, AskClosed)}
    closing = {ask_id for ask_id in rows if ask_id not in granted and ask_id not in closed and ask_id not in met_now}
    for row in rows.values():
        ask_id = _s(row.get("ask_id"))
        if ask_id not in closing or row.get("status") not in UNRESOLVED:
            continue
        reason = "void" if gone(simulation, _s(row.get("npc_id"))) else "moot" if _moot(simulation, row) else ""
        if reason:
            changes.append(AskClosed(ask_id=ask_id, reason=reason))  # type: ignore[arg-type]
    return changes, lines


def _bought_or_brought(simulation: Mapping[str, Any], applied: Sequence[StateChange],
                       whom: Any = None) -> list[tuple[str, str]]:
    """Asks met by buying first or by a favour (version 2): each person's oldest open ask whose ``buy`` the turn's
    purchases from them reach, and whose ``favour`` item the hero gave them. A purchase is the trade rule's ledger row
    (``TradeRemembered``), which names its seller by id."""
    spent: dict[str, int] = {}
    given: dict[str, set[str]] = {}
    for change in applied:
        if isinstance(change, TradeRemembered) and change.deal == "bought":
            spent[change.provider_id] = spent.get(change.provider_id, 0) + change.copper
        elif isinstance(change, ItemRemoved) and change.to_npc:
            given.setdefault(change.to_npc, set()).update({change.item_id, change.definition_id} - {""})
    if not spent and not given:
        return []
    found: list[tuple[str, str]] = []
    met: set[str] = set()  # one ask a person for a purchase or a gift
    for row in payable_asks(simulation):
        npc_id = _s(row.get("npc_id"))
        ways = _d(row.get("ways"))
        way = ("buy" if int(ways.get("buy") or 0) > 0 and spent.get(npc_id, 0) >= int(ways["buy"])
               else "favour" if _s(_d(ways.get("favour")).get("item")) in given.get(npc_id, set()) else "")
        if way and npc_id not in met and not held_off(simulation, row, whom):
            found.append((_s(row.get("ask_id")), way))
            met.add(npc_id)
    return found


def brought_for_an_ask(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> set[tuple[str, str]]:
    """The items given this turn that a person had asked for, as (person, item): by an ask the turn has met, or is
    about to meet (``ask_consequences`` comes after the facts of the turn's deeds are written)."""
    met = {ask_id for ask_id, way in _bought_or_brought(simulation, applied) if way == "favour"}
    met |= {change.ask_id for change in applied if isinstance(change, AskMet) and change.way == "favour"}
    wanted = {(_s(row.get("npc_id")), _s(_d(_d(row.get("ways")).get("favour")).get("item")))
              for row in _rows(simulation) if _s(row.get("ask_id")) in met}
    return {(npc_id, item) for npc_id, item in wanted if item}


def _person_facts(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.dialogue.plan import facts_of

    return facts_of(simulation, npc_id)


__all__ = ["PAY_REASON", "UNRESOLVED", "ask", "ask_consequences", "ask_id_for", "ask_name", "asks_to_grant", "brought_for_an_ask", "coin_asked",
           "describe", "gone", "person_name", "unresolved_asks_of",
           "made", "met_by", "payable_asks", "stale_for", "unresolved_ask", "why_dead"]
