"""What a fight is asked for, and what it answers with (docs/rpg/design/combat.md, action-points.md).

Two records in, one out: a ``Command`` is what the hero does with their turn; an ``Opening`` is how a fight begins that
isn't simply the hero going for somebody (a band on the road, an arrest, a creature met on a hunt); a ``FightTurn`` is
what came of it. ``fight.act`` and ``fight.open_fight`` take them.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field as made
from typing import Any, Literal

from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.aftermath import MINUTES_PER_TURN
from app.apps.rpg.rules.outcome import RuleOutcome

# defend, end_turn: the turn ends with what is left of it as defence (aimed at one of the party, defend guards them);
# throw: a bomb at a foe; reload: the weapon in hand filled from the pack (ammunition.md).
# pass: points spent on something else (a potion, another weapon); ability: one of the hero's, its effect given;
# confront: a foe comes at the hero (the road's danger), and the fight stands at the hero's turn;
# sneak, parley: before blows are traded, slipping past or talking it down (encounters.md)
# pay: a hostile band's toll paid before blows are traded (encounters.md, Q-90).
# handle: food held out to a beast before blows are traded, to win it (living-nature.md, 5.2)
Action = Literal["attack", "keep_striking", "flee", "defend", "end_turn", "ability", "pass", "confront", "sneak", "parley",
                 "pay", "close_in", "charge", "fall_back", "step", "step_clear", "go_quietly", "bribe",
                 "ask_hearing", "throw", "reload", "handle"]


@dataclass(frozen=True)
class Command:
    """One command of the hero's. With no fight on, a blow, an ability or a throw at ``target_ref`` opens one.

    An ``ability`` costs ``cost`` points, and so does something used or taken in hand (``pass``: ``thing`` names it, and
    ``a_turn`` how often a turn holds it)."""

    action: Action
    target_ref: str = ""  # a foe, one of the party, or a creature or person to go for: an id or the player's words
    ability: FightEffect | None = None
    ability_name: str = ""
    cost: int = points.USE_ITEM
    thing: str = ""  # what is used, or thrown
    a_turn: int = 0  # how often a turn holds it; 0 for no limit
    harm: Mapping[str, int] | None = None  # a thrown bomb's damage
    to: tuple[int, int] | None = None  # the square walked to, or a power is aimed at
    turned: str = ""  # which way a barrier runs from it
    # The foes the player was told would strike as they leave, or those of their own side an area would catch: a way
    # that leaves other foes who would strike is refused, to be asked first (edge-reactions-and-sustain.md, 3.5).
    confirmed: Sequence[str] = ()
    parley: Literal["persuade", "deceive", "intimidate"] = "persuade"  # how the hero talks a foe down
    weakness: str = ""  # the foe's weakness a blow tries (EV-2)
    blows: int = 0  # how many the hero said, of those the points pay for
    said: Sequence[str] = ()  # what the action did outside the fight (a potion drunk), told before the rest
    quickens: bool = False  # it took something that quickens the hero, from their next turn
    rearms: bool = False  # it changed what is in their hands


@dataclass(frozen=True)
class Opening:
    """How a fight begins. Read only as one does: a fight under way is what it is.

    One foe is ``foe`` (a creature's or a person's id or name), or the ``encounter`` a rule composed (a road's, a
    room's, a hunt's: enemies.md, 15), with its creature and what it is doing, or its people. Several are a ``band``
    (their rows, as ``fighters.person_in_fight`` makes them: a wayside encounter's, encounters.md; the watch's), with
    those who fight beside the hero (``allies``) and the ``toll`` the band asks, which ``pay`` pays before blows are
    traded."""

    foe: str = ""
    encounter: Mapping[str, Any] | None = None
    band: tuple[dict[str, Any], ...] = ()
    allies: tuple[dict[str, Any], ...] = ()
    toll: int = 0
    fine: bool = False  # the toll is the watch's fine: paid as one, and said so (real-people.md, 4, Q-137)
    # A person who attacks the hero: none of the cost of the hero attacking them, which is the hero's alone.
    started_by_them: bool = False
    surprised: bool = False  # the party was caught asleep: the foes go first
    seen_first: bool = False  # the party saw the foe first: it starts with no one beside them
    # An arrest of a law (crime-and-law.md, 9): its fine is paid through the law, the watch is talked down only from
    # offences of severity 2 or less, and breaking away or fighting it is ``resisting``, one charge a fight.
    law: str = ""
    hunters: str = ""  # bounty hunters', for the law's open record (crime-and-law.md, 11)
    guise: str = ""  # what the law has is read against whoever wears this look (stealth-and-intrigue.md, 8.1)
    settled: Sequence[str] = ()  # those who yielded in the last fight whom the same answer has settled already


@dataclass(frozen=True)
class FightTurn(RuleOutcome):
    """What a command came to. ``lines`` is what is told: of this command while the hero's turn goes on, of the whole turn
    once it is over."""

    minutes: int = MINUTES_PER_TURN
    ended: str = ""  # victory, defeat, fled, or "" while the fight goes on
    report: dict[str, Any] = made(default_factory=dict)  # the command's blows, as the play screen and logs read them
    open: bool = False  # the hero's turn goes on: no minute has passed, and no one is told yet
    path: tuple[tuple[int, int], ...] = ()  # the hero's way over the map, from where they stood
    asks: tuple[str, ...] = ()  # refused, to ask first: the foes that would strike as the hero leaves them
    word: str = ""  # said beside the telling, never in it: that the fight is going nowhere (``going_nowhere.py``)
    catching: tuple[str, ...] = ()  # refused, to ask first: those of their own side an area would catch


def refused(line: str) -> FightTurn:
    return FightTurn([], [line], refused=True, minutes=0)


__all__ = ["Action", "Command", "FightTurn", "Opening", "refused"]
