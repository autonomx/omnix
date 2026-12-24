"""The page of the hero's trades (docs/rpg/design/professions.md, section 10.3): read when it is opened, and again after
a turn. Whatever can be done from it is a card the server made for this turn; the browser sends it back unchanged."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

_ROUTE_SENTINEL = "_omnix_rpg_trades_routes_registered"


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RpgTradeAction(_Part):
    """What a button plays: the command its log keeps and the card; ``why_not`` it can't be done now, or ""."""

    label: str
    command: str
    card: dict[str, Any]
    why_not: str


class RpgTradeWay(_Part):
    """A way to learn the last of a trade that the hero knows of."""

    text: str
    action: RpgTradeAction | None = None


class RpgTradeHeld(_Part):
    trade: str
    word: str
    level: str
    level_word: str
    practice: int
    next_step: str
    ways: list[RpgTradeWay]
    last_learned: bool
    masterpiece: str
    closed: str
    leave: RpgTradeAction


class RpgTradeInput(_Part):
    name: str
    need: int
    have: int


class RpgTradeOdds(_Part):
    """How many in a hundred tries come out so."""

    rougher: int
    as_meant: int
    finer: int


class RpgTradeSpecial(_Part):
    """A special material the hero carries that the piece takes: what it would give, and the card that puts it in."""

    name: str
    gives: str
    use: RpgTradeAction


class RpgTradeMake(_Part):
    definition_id: str
    name: str
    amount: str
    trade: str
    trade_word: str
    rarity: str
    station: str
    stations: list[str]
    hours: int
    rent: str | None  # None: no such station here
    at_own: bool
    note: str
    odds: RpgTradeOdds
    shots: bool
    inputs: list[RpgTradeInput]
    specials: list[RpgTradeSpecial]
    make: RpgTradeAction


class RpgTradeKnownOf(_Part):
    definition_id: str
    name: str
    trade: str
    trade_word: str
    rarity: str
    level: str
    level_word: str
    sources: list[str]


class RpgTradeLesson(_Part):
    npc_id: str
    who: str
    kind: Literal["lesson", "pattern"]
    what: str
    trade: str
    price: str  # "" for nothing
    hours: int
    take: RpgTradeAction


class RpgTradeGround(_Part):
    good: str
    name: str
    units: int  # what one go could find here now
    room: int  # how many more the hero can carry
    take: RpgTradeAction


class RpgTradesResponse(_Part):
    ok: bool
    hours_left: float
    trades: list[RpgTradeHeld]
    makes: list[RpgTradeMake]
    known_of: list[RpgTradeKnownOf]
    lessons: list[RpgTradeLesson]
    ground: list[RpgTradeGround]


def register_rpg_trades_routes(router: APIRouter, state: object | None = None) -> None:
    if getattr(router, _ROUTE_SENTINEL, False):
        return
    setattr(router, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/sessions/{session_id}/trades", response_model=RpgTradesResponse, tags=["rpg-session"])
    def rpg_trades(session_id: str) -> dict[str, Any]:
        from app.apps.rpg.edge.api.payloads.trades_view import trades_view
        from app.apps.rpg.session.service import load_session

        session = load_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found",
                                                         "session_id": session_id})
        return {"ok": True, **trades_view(session)}


__all__ = ["RpgTradesResponse", "register_rpg_trades_routes"]
