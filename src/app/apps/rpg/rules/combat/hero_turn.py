"""The hero's turn in a fight (docs/rpg/design/action-points.md, 2, 5, 7 and 9): the points it began with and those left,
the blows struck, what may be done once and has been, and what has been done and not yet told to the narrator.

One record on the fight's section (``hero_turn``), made as the hero's turn comes round and dropped as it ends. The
sums are ``points``'; the fight decides when to call these.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import quickened
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import blow_price
from app.apps.rpg.rules.fight_core import participant
from app.apps.rpg.rules.interactions.equipment_runtime import worn_pieces
from app.apps.rpg.rules.interactions.gear_properties import POINTS
from app.apps.rpg.rules.survival import attribute_modifier, boost

_WORDS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
          "Thirteen", "Fourteen")


def parts(simulation: Mapping[str, Any], combat: Mapping[str, Any] | None = None) -> list[tuple[str, int]]:
    """Where the hero's points come from, as their turn begins: dexterity as the fight reads it (hunger and effects
    included), a worn piece made to give them, what is installed in them, and what quickens them: as ``combat`` counts
    it, or with no fight given, as it would count in one."""
    player = _d(_sections.player_state_of(simulation))
    installed = _d(_d(player.get("growth")).get("augment_points"))
    return points.heros(attribute_modifier(simulation, "dexterity"),
                        worn=sum(int(piece["bonuses"].get(POINTS) or 0) for piece in worn_pieces(simulation)),
                        augments=sum(int(amount or 0) for amount in installed.values()),
                        quickened=quickened.counts(combat) if combat is not None else boost(simulation, quickened.TARGET))


def begin(simulation: Mapping[str, Any], combat: dict[str, Any]) -> None:
    """The hero's turn comes round: their points, worked out once; what their last turn left them is over."""
    hero = participant(combat, "player")
    for name in ("unspent", "guarding", "charging", "reacted", "struck_by_hand"):
        hero.pop(name, None)
    made_of = parts(simulation, combat)
    less = points.slowed(hero, sum(amount for _, amount in made_of), blow_price(simulation))
    made_of += [("slowed", -less)] if less else []
    quickened.began(combat)
    most = sum(amount for _, amount in made_of)
    combat["hero_turn"] = {"max_points": most, "points_left": most, "parts": [list(part) for part in made_of],
                           "blows": 0, "acted": False}


def record(combat: Mapping[str, Any]) -> dict[str, Any]:
    return _d(combat.get("hero_turn"))


def left(combat: Mapping[str, Any]) -> int:
    return int(record(combat).get("points_left") or 0)


def most(combat: Mapping[str, Any]) -> int:
    return int(record(combat).get("max_points") or 0)


def acted(combat: Mapping[str, Any]) -> bool:
    """Whether anything has been done in it: what takes the whole turn can only be the first thing."""
    return record(combat).get("acted") is True


def pay(combat: dict[str, Any], cost: int) -> None:
    turn = combat["hero_turn"]
    turn["points_left"] = max(0, left(combat) - int(cost))
    turn["acted"] = True


def pay_whole(combat: dict[str, Any]) -> None:
    """Everything that takes the whole turn leaves nothing, whatever it had no use for."""
    pay(combat, left(combat))


def gives_back(combat: dict[str, Any], amount: int) -> int:
    """Points given back, never above what the turn began with: how many."""
    had = left(combat)
    combat["hero_turn"]["points_left"] = min(most(combat), had + int(amount))
    return left(combat) - had


def blow(combat: dict[str, Any]) -> int:
    """The number of the blow about to be struck, in this turn."""
    turn = combat["hero_turn"]
    turn["blows"] = int(turn.get("blows") or 0) + 1
    return int(turn["blows"])


def times(combat: Mapping[str, Any], what: str) -> int:
    """How often something has been done this turn (a weakness tried, an ability or an item used)."""
    return int(_d(record(combat).get("used")).get(what) or 0)


def count(combat: dict[str, Any], what: str, *, by: int = 1) -> None:
    used = combat["hero_turn"].setdefault("used", {})
    used[what] = int(used.get(what) or 0) + int(by)


def landed(combat: dict[str, Any], skill: str) -> None:
    """A blow landed with a skill: its practice comes once a skill, as the turn ends."""
    turn = combat["hero_turn"]
    if skill and skill not in _l(turn.get("landed")):
        turn["landed"] = [*_l(turn.get("landed")), skill]


def keep(combat: dict[str, Any], lines: Sequence[str]) -> None:
    """What was done, for the narrator, who speaks once, as the turn ends."""
    turn = combat["hero_turn"]
    turn["told"] = [*_l(turn.get("told")), *lines]


def end(combat: dict[str, Any]) -> dict[str, Any]:
    """The hero's turn ends: what they left unspent is their defence until the next. The turn as it was."""
    turn = _d(combat.pop("hero_turn", None))
    defence = points.unspent(int(turn.get("points_left") or 0), int(turn.get("max_points") or 0))
    if defence:
        participant(combat, "player")["unspent"] = defence
    return turn


def refusal(combat: Mapping[str, Any], cost: int) -> str:
    """Why an action can't be paid for, with its price; "" when it can."""
    have = left(combat)
    if cost <= have:
        return ""
    return (f"That takes {cost} points, and you have {have}. "
            f"{'You could do something smaller, or end' if have else 'End'} your turn.")


def left_words(combat: Mapping[str, Any]) -> str:
    have = left(combat)
    return f"{_WORDS[have] if have < len(_WORDS) else have} point{'' if have == 1 else 's'} left."


def view(combat: Mapping[str, Any]) -> dict[str, Any]:
    """The turn as the screen shows it."""
    turn = record(combat)
    made_of = [(_s(source), int(amount)) for source, amount in _l(turn.get("parts"))]
    return {"points_left": left(combat), "max_points": most(combat), "from": points.told(made_of),
            "first": not acted(combat), "end_defence": points.unspent(left(combat), most(combat))} if turn else {}


__all__ = ["acted", "begin", "blow", "count", "end", "gives_back", "keep", "landed", "left", "left_words", "most", "parts", "pay",
           "pay_whole", "record", "refusal", "times", "view"]
