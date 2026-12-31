"""A member's companion path (party.md, 5): at levels 3, 5, 7 and 9, and every third level from 12 to 27, a member has a
pick waiting, a numbers row: +1 to hit, +2 most health, harder blows (three at most), or +1 on the checks their calling
helps with (only for a calling that helps on one). The player picks on the companion's card (the grow choice
``member:<npc_id>:<pick>``), or lets them choose (``member:<npc_id>:let``): code picks from their leanings by a fixed
rule (``their_picks``), each counting those before it, now and at each pick after. A pick may also be
a power of the world's tree (``member:<npc_id>:power:<ability id>``; powers.md, 8), which the player alone picks. Pure: it
reads the campaign and returns changes and the lines.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import CompanionPicked, StateChange
from app.apps.rpg.foundation.state.member_path import HARDER_MOST, PICKS, POWER_PICK, pick_count, picks_taken, picks_waiting
from app.apps.rpg.rules.callings import HELPS, calling
from app.apps.rpg.foundation.state.party_book import active_members, member
from app.apps.rpg.rules.party.member_powers import open_to
from app.apps.rpg.rules.player.progression import Growth
from app.apps.rpg.rules.powers.contract import told
from app.apps.rpg.rules.wording import listed

PICK_WORDS = {"hit": "+1 to hit", "health": "+2 most health", "harder": "to strike harder",
              "check": "+1 on the checks they help with"}
# a leaning held for, and the pick it makes when a member chooses for themselves (the first that fits wins)
LEANS_TO = {"daring": "hit", "freedom": "hit", "gain": "hit", "caution": "health", "loyalty": "health",
            "mercy": "health", "law": "check", "honesty": "check"}
LEANING_MOST = 2  # how many of one kind their leanings make them take, before they even things out
CHOICE = "member"


def offered(row: Mapping[str, Any]) -> tuple[str, ...]:
    """The picks open to a member: a check only for a calling that helps on one, harder blows until they have three."""
    return tuple(pick for pick in PICKS if (pick != "check" or HELPS.get(calling(row)))
                 and (pick != "harder" or pick_count(row, "harder") < HARDER_MOST))


def _leans(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The picks a member's leanings name, in the order they are held; a daring one and a guard name harder blows right
    after +1 to hit."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    held = [name for name, stance in profile_of(simulation, _s(row.get("npc_id"))).leanings if stance == "for"]
    fights = "daring" in held or calling(row) == "guard"
    named = [LEANS_TO[name] for name in held if name in LEANS_TO]
    if fights and "hit" not in named:
        named.append("hit")
    return [pick for name in dict.fromkeys(named) for pick in ((name, "harder") if fights and name == "hit" else (name,))]


def their_picks(simulation: Mapping[str, Any], row: Mapping[str, Any], marks: Sequence[int]) -> list[str]:
    """What a member picks for themselves at each of ``marks``, each pick counting those before it: the first their
    leanings name that they don't hold twice already; with none left, the kind they hold least (at equal numbers, in the
    order of ``PICKS``)."""
    leans, chosen = _leans(simulation, row), []
    for mark in marks:
        open_ = offered(row)
        pick = next((name for name in leans if name in open_ and pick_count(row, name) < LEANING_MOST), "")
        pick = pick or min(open_, key=lambda name: pick_count(row, name))
        row = {**row, "picks": [*picks_taken(row), {"level": mark, "pick": pick}]}
        chosen.append(pick)
    return chosen


def they_choose(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[list[StateChange], str]:
    """Every pick a member has waiting, taken by themselves, and in words what they learn ("" when none waits)."""
    waiting = picks_waiting(row)
    chosen = their_picks(simulation, row, waiting)
    changes: list[StateChange] = [CompanionPicked(npc_id=_s(row.get("npc_id")), level=mark, pick=pick, by="them")
                                  for mark, pick in zip(waiting, chosen, strict=True)]
    return changes, listed([PICK_WORDS[pick] + (f" ({count} times)" if count > 1 else "")
                            for pick, count in Counter(chosen).items()])


def _name(row: Mapping[str, Any]) -> str:
    return _s(row.get("name")) or _s(row.get("npc_id"))


def choices(simulation: Mapping[str, Any], tree: Mapping[str, Any]) -> list[str]:
    """The grow choices a member's waiting picks offer, as a reading names them."""
    return [f"{CHOICE}:{_s(row.get('npc_id'))}:{pick}" for row in active_members(simulation) if picks_waiting(row)
            for pick in (*offered(row), *(f"{POWER_PICK}{power['ability_id']}" for power in open_to(simulation, row, tree)), "let")]


def _asked(value: str) -> tuple[str, str]:
    """Whose pick a choice is, and what it takes; a member's id may have colons of its own."""
    npc_id, power, ability_id = _s(value).strip().partition(f":{POWER_PICK}")
    if power:
        return npc_id, f"{POWER_PICK}{ability_id}"
    npc_id, _, what = npc_id.rpartition(":")
    return npc_id, what


def pick(simulation: Mapping[str, Any], value: str, tree: Mapping[str, Any]):
    """The player's pick for a member (``<npc_id>:<pick>``, ``<npc_id>:power:<ability id>`` or ``<npc_id>:let``), as the
    growth rule's result."""
    npc_id, what = _asked(value)
    row = member(simulation, npc_id)
    if row is None or row not in active_members(simulation):
        return Growth([], ["They are not with you."], refused=True, detail={"choice": CHOICE, "npc_id": npc_id})
    waiting, name = picks_waiting(row), _name(row)
    detail = {"choice": CHOICE, "npc_id": npc_id, "pick": what}
    if not waiting:
        return Growth([], [f"{name} has nothing new to learn yet."], refused=True, detail=detail)
    if what == "let":
        changes, learned = they_choose(simulation, row)
        return Growth(changes, [f"You let {name} choose. {name} learns: {learned}."], detail=detail)
    if what.startswith(POWER_PICK):
        ability = next((power for power in open_to(simulation, row, tree) if what == f"{POWER_PICK}{power['ability_id']}"), None)
        if ability is None:
            return Growth([], [f"{name} cannot learn that power."], refused=True, detail=detail)
        return Growth([CompanionPicked(npc_id=npc_id, level=waiting[0], pick=what, power={**ability, "told": told(tree, ability)})],
                      [f"{name} learns {_s(ability.get('name'))}, for one use in each fight and one a day outside them."],
                      detail=detail)
    if what not in offered(row):
        return Growth([], [f"{name} cannot learn that; they can take {_listed(row)}."], refused=True, detail=detail)
    return Growth([CompanionPicked(npc_id=npc_id, level=waiting[0], pick=what)],
                  [f"{name} learns: {PICK_WORDS[what]}."], detail=detail)


def _listed(row: Mapping[str, Any]) -> str:
    words = [PICK_WORDS[pick] for pick in offered(row)]
    return ", ".join(words[:-1]) + f" or {words[-1]}"


def on_rising(simulation: Mapping[str, Any], row: Mapping[str, Any], level: int) -> tuple[list[StateChange], list[str]]:
    """A member reaching ``level``: every pick then waiting, taken by them if they choose their own, else the path
    levels passed on the way told as waiting on their card."""
    held = row.get("level")
    was = held if isinstance(held, int) else 1
    risen = {**row, "level": level}
    if row.get("choose_own") is True:
        return catching_up(simulation, risen)
    if not any(mark > was for mark in picks_waiting(risen)):
        return [], []
    return [], [f"{_name(row)} has something new to learn (on their card)."]


def catching_up(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """One who chooses for themselves takes every pick waiting, one a later version of the path added included: as they
    rise, and at each day's start (``rules/party/upkeep``)."""
    if row.get("choose_own") is not True or not picks_waiting(row):
        return [], []
    changes, learned = they_choose(simulation, row)
    return changes, [f"{_name(row)} chooses what to learn: {learned}."]


def hit_bonus(row: Mapping[str, Any]) -> int:
    return pick_count(row, "hit")


def check_bonus(row: Mapping[str, Any]) -> int:
    return pick_count(row, "check")


def harder_picks(row: Mapping[str, Any]) -> int:
    return pick_count(row, "harder")


__all__ = ["CHOICE", "LEANING_MOST", "LEANS_TO", "PICK_WORDS", "catching_up", "check_bonus", "choices", "harder_picks",
           "hit_bonus", "offered", "on_rising", "pick", "their_picks", "they_choose"]
