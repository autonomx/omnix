"""What the menu "Ask for a game" shows (docs/rpg/design/leisure.md, section 5): who is here and would sit down, the
games played here, and the stakes each could be played for now. Pure.

Everything is worked out by the rules' own functions; each choice is a card, made here and sent back unchanged.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.edge.api.payloads.trades_view import turn_card
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import leisure, routines

FAMILY = "game"
STAKES = 5  # how many sums are offered beside "nothing"


def games_view(document: Mapping[str, Any]) -> dict[str, Any]:
    """The games as the campaign stands now."""
    simulation = _d(_sections.simulation_state_of(document))
    turn, fight = _sections.turn_count_of(document), _d(_sections.combat_state_of(simulation)).get("active") is True
    here = leisure.games_at(simulation, routines.hero_location(simulation))
    return {"people": [_person(simulation, who, here, turn, fight) for who in _people(simulation)]}


def _people(simulation: Mapping[str, Any]) -> list[str]:
    known = _d(leisure.world_of(simulation).get("npcs"))
    return [who for who in dict.fromkeys(routines.present_now(simulation)[1]) if _s(_d(known.get(who)).get("name"))]


def stakes_up_to(most: int) -> list[int]:
    """A few sums from one coin to the most, the most among them."""
    if most <= STAKES:
        return list(range(1, most + 1))
    return sorted({max(1, most * at // STAKES) for at in range(1, STAKES + 1)})


def _person(simulation: Mapping[str, Any], who: str, here: list[dict[str, Any]], turn: int, fight: bool) -> dict[str, Any]:
    why = "Not in the middle of a fight." if fight else leisure.not_with(simulation, who)
    most = leisure.Most(0, "") if why else leisure.most(simulation, who)
    return {
        "npc_id": who, "name": leisure.name_of(simulation, who),
        "why_not": why or ("" if here else "There is nothing to play here."),
        "most": leisure.said(simulation, most.amount) if most.amount else "", "most_why": most.why,
        "games": [] if why else [_game(simulation, who, game, most.amount, turn) for game in here],
    }


def _game(simulation: Mapping[str, Any], who: str, game: Mapping[str, Any], most: int, turn: int) -> dict[str, Any]:
    edge, name = leisure.lead(simulation, who, game), leisure.name_of(simulation, who)
    return {"game_id": _s(game.get("id")), "name": _s(game.get("name")), "kind": leisure.KIND_TOLD[_s(game.get("kind"))],
            "lead": edge.value, "lead_why": edge.why,
            "stakes": [_stake(name, who, game, stake, _coin(simulation, stake), turn) for stake in (0, *stakes_up_to(most))],
            # apart from the stakes, and never where nothing can be won by it or it was tried today (section 2.5)
            "cheats": [] if leisure.cheated_today(simulation, who) else [
                _stake(name, who, game, stake, _coin(simulation, stake), turn, cheat=True) for stake in stakes_up_to(most)]}


def _coin(simulation: Mapping[str, Any], stake: int) -> str:
    return leisure.said(simulation, stake) if stake else ""


def _stake(name: str, who: str, game: Mapping[str, Any], stake: int, coin: str, turn: int, *, cheat: bool = False
           ) -> dict[str, Any]:
    title = _s(game.get("name"))
    cheats: dict[str, Any] = {"cheat": True} if cheat else {}
    return {"label": coin or "Nothing", "command": f"I play {title} with {name} for {coin or 'nothing'}{', and I cheat' if cheat else ''}.",
            "card": turn_card(turn, who, family=FAMILY, play="play", game=_s(game.get("id")), money=coin, **cheats)}


__all__ = ["games_view", "stakes_up_to"]
