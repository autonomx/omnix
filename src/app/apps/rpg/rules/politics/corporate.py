"""Corporations: shares, the board, control and dividends (politics.md, section 17; Q-368, Q-372). Pure.

- **100 shares** held by people, blocs, other polities, the hero, or the corporation itself (treasury shares, held
  under its own id, which neither vote nor take dividends).
- **The board** (``board``: 5, 7 or 9 seats, 7 by default) is apportioned among the voting holders by largest
  remainder (ties by id). **Every board vote is weighted** by the holder's voting shares: a person votes their own
  leaning, a bloc its own, a polity its ruler's; the hero's by their will (``sitting.hero_will``: their decision at
  court, else their standing order on the issue), abstaining where they left none.
- **Control:** a holder of more than half the voting shares controls the board (``controller``); a controlling person
  names the chief executive when the office falls vacant, a controlling polity one of its people, and a controlling
  hero takes the office themselves.
- **A share's price** is the treasury's cash ÷ 100 × legitimacy (its *confidence*) ÷ 60 (the corporation's property
  joins it with the hero's government). A holder sells for the price × (10 + greed) ÷ 10.
- **Dividends,** at the world week's end: half the week's net income above four weeks of obligations, paid per voting
  share the next day as transfers (a person's to their account, a polity's to its treasury, the hero's to the purse
  at once); a bloc's share stays in the treasury.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import BoardMoved, PurseChanged, StateChange
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import state as S

HERO = "hero"
BOARD = 7
DIVIDEND_K = 500
RESERVE_WEEKS = 4


def _int(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def is_corporate(row: Mapping[str, Any]) -> bool:
    return _s(row.get("kit")) == "corporate" and isinstance(row.get("shares"), Mapping) and bool(row.get("shares"))


def voting(row: Mapping[str, Any], polity_id: str) -> dict[str, int]:
    """The voting holders' shares (treasury shares held under its own id don't vote)."""
    return {holder: count for holder, count in sorted(_d(row.get("shares")).items())
            if holder != polity_id and _int(count) > 0}


def seats(row: Mapping[str, Any], polity_id: str) -> dict[str, int]:
    """The board's seats by holder: largest remainder, ties by id."""
    held = voting(row, polity_id)
    total, size = sum(held.values()), _int(row.get("board"), BOARD)
    if not total:
        return {}
    whole = {holder: count * size // total for holder, count in held.items()}
    left = size - sum(whole.values())
    by_rest = sorted(held, key=lambda holder: (-(held[holder] * size % total), holder))
    for holder in by_rest[:left]:
        whole[holder] += 1
    return {holder: count for holder, count in whole.items() if count}


def controller_of(shares: Mapping[str, int], polity_id: str) -> str:
    held = voting({"shares": shares}, polity_id)
    total = sum(held.values())
    return next((holder for holder, count in held.items() if 2 * count > total), "")


def board_vote(simulation: Mapping[str, Any], row: Mapping[str, Any], polity_id: str, proposal: str, issue: str
               ) -> tuple[bool, dict[str, str]]:
    """The board's weighted vote on a proposal: (passed, each seated holder's vote)."""
    from app.apps.rpg.rules.politics.sitting import _ruler, hero_will, member_sum

    held = voting(row, polity_id)
    blocs = _d(row.get("blocs"))
    votes: dict[str, str] = {}
    weight = {"for": 0, "against": 0}
    for holder in seats(row, polity_id):
        if holder == HERO:
            will = hero_will(row, issue)
            if will is None:
                votes[holder] = "abstains"
                continue
            total = 1 if will == proposal else -1
        elif holder in blocs:
            total = member_sum(simulation, row, person="", bloc=holder, proposal=proposal, issue=issue)
        elif holder in S.polities(simulation):
            ruler, bloc = _ruler(S.polity(simulation, holder))
            total = member_sum(simulation, row, person=ruler, bloc="", proposal=proposal, issue=issue)
        else:
            total = member_sum(simulation, row, person=holder, bloc="", proposal=proposal, issue=issue)
        vote = "for" if total > 0 else "against"
        votes[holder] = vote
        weight[vote] += held[holder]
    return weight["for"] > weight["against"], votes


def named_chief(simulation: Mapping[str, Any], row: Mapping[str, Any], polity_id: str) -> str:
    """Who a controller names to the vacant chief executive's office: a person themselves, a polity its first
    person, the hero themselves; "" when no one controls it."""
    from app.apps.rpg.rules.politics.succession import alive, members

    controller = controller_of(_d(row.get("shares")), polity_id)
    if not controller or controller == HERO:
        return controller
    if controller in S.polities(simulation):
        return next(iter(members(simulation, controller)), "")
    return controller if alive(simulation, controller) else ""


def holds(simulation: Mapping[str, Any], person: str) -> bool:
    """Whether a person holds a corporation's voting shares."""
    return any(is_corporate(_d(row)) and person in voting(_d(row), pid) for pid, row in S.polities(simulation).items())


def price(simulation: Mapping[str, Any], polity_id: str) -> int:
    """A share's price: the treasury's cash ÷ 100 × legitimacy ÷ 60, at least 1."""
    cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), A.treasury_of_polity(polity_id))
    return max(1, cash // 100 * _int(S.polity(simulation, polity_id).get("legitimacy"), 60) // 60)


def asking(simulation: Mapping[str, Any], polity_id: str, holder: str) -> int:
    """What a holder asks a share: the price × (10 + greed) ÷ 10."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return price(simulation, polity_id) * (10 + profile_of(simulation, holder).trait("greed")) // 10


def bought(simulation: Mapping[str, Any], polity_id: str, seller: str, buyer: str = HERO) -> list[StateChange]:
    """Every share the seller holds, bought by the hero: the coin to the seller, the shares moved, control anew."""
    from app.apps.rpg.rules.economy import market_trade

    row = S.polity(simulation, polity_id)
    shares = {holder: _int(count) for holder, count in _d(row.get("shares")).items()}
    count = shares.get(seller, 0)
    if not count:
        return []
    cost = asking(simulation, polity_id, seller) * count
    account = (market_trade.household_of_person(simulation, seller, "sink:shares")
               if market_trade.active(simulation) else "sink:shares")
    shares[buyer] = shares.get(buyer, 0) + count
    shares[seller] = 0
    return [PurseChanged(delta_copper=-cost, reason="shares", counterparty=account),
            BoardMoved(polity_id=polity_id, shares=shares, controller=controller_of(shares, polity_id))]


def dividend(simulation: Mapping[str, Any], polity_id: str, day: int) -> list[StateChange]:
    """The week's dividend, if any: obligations to the holders the next day, the hero's share to the purse."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.politics.issues import weekly_obligations

    row = S.polity(simulation, polity_id)
    if not is_corporate(row):
        return []
    account = A.treasury_of_polity(polity_id)
    cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), account)
    week_start = _int(_d(row.get("causes")).get("week_cash"), cash)
    above = cash - RESERVE_WEEKS * weekly_obligations(simulation, polity_id)
    payout = min(cash - week_start, above) * DIVIDEND_K // 1000
    held = voting(row, polity_id)
    total = sum(held.values())
    if payout <= 0 or not total:
        return []
    out: list[StateChange] = []
    obligations: dict[str, dict[str, Any]] = {}
    blocs = _d(row.get("blocs"))
    for holder, count in held.items():
        amount = payout * count // total
        if not amount or holder in blocs:
            continue
        if holder == HERO:
            out.append(PurseChanged(delta_copper=amount, reason="dividend", counterparty=account))
            continue
        payee = (A.treasury_of_polity(holder) if holder in S.polities(simulation)
                 else market_trade.household_of_person(simulation, holder, "sink:dividends")
                 if market_trade.active(simulation) else "sink:dividends")
        obligations[f"dividend:{polity_id}:{holder}:{day + 1}"] = {
            "kind": "transfer", "payer": account, "payee": payee, "amount": amount, "day": day + 1,
            "polity": polity_id, "why": "dividend"}
    if obligations:
        out.append(BoardMoved(polity_id=polity_id, obligations=obligations))
    return out


__all__ = ["BOARD", "HERO", "asking", "board_vote", "bought", "controller_of", "dividend", "is_corporate",
           "named_chief", "price", "seats", "voting"]
