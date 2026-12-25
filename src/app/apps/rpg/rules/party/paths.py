"""A member's companion path (party.md, 5): at levels 3, 5, 7 and 9 a member has a pick waiting, a numbers row: +1 to
hit, +2 most health, or +1 on the checks their calling helps with (only for a calling that helps on one). The player
picks on the companion's card (the grow choice ``member:<npc_id>:<pick>``), or lets them choose
(``member:<npc_id>:let``): code picks from their leanings by a fixed table, now and at each pick after. A pick may also be
a power of the world's tree (``member:<npc_id>:power:<ability id>``; powers.md, 8), which the player alone picks. Pure: it
reads the campaign and returns changes and the lines.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import CompanionPicked, StateChange
from app.apps.rpg.foundation.state.member_path import PICKS, POWER_PICK, pick_count, picks_waiting
from app.apps.rpg.rules.callings import HELPS, calling
from app.apps.rpg.foundation.state.party_book import active_members, member
from app.apps.rpg.rules.party.member_powers import open_to
from app.apps.rpg.rules.powers.contract import told

PICK_WORDS = {"hit": "+1 to hit", "health": "+2 most health", "check": "+1 on the checks they help with"}
# a leaning held for, and the pick it makes when a member chooses for themselves (the first that fits wins)
LEANS_TO = {"daring": "hit", "freedom": "hit", "gain": "hit", "caution": "health", "loyalty": "health",
            "mercy": "health", "law": "check", "honesty": "check"}
CALLING_PICK = {"guard": "hit", "scout": "check", "guide": "check", "merchant": "check", "scholar": "check"}
CHOICE = "member"


def offered(row: Mapping[str, Any]) -> tuple[str, ...]:
    """The picks open to a member: a check only for a calling that helps on one."""
    return tuple(pick for pick in PICKS if pick != "check" or HELPS.get(calling(row)))


def their_pick(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What a member picks for themselves: their first leaning held for that names an open pick, else their calling's,
    else +1 to hit."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    open_ = offered(row)
    for name, stance in profile_of(simulation, _s(row.get("npc_id"))).leanings:
        if stance == "for" and LEANS_TO.get(name) in open_:
            return LEANS_TO[name]
    by_calling = CALLING_PICK.get(calling(row), "hit")
    return by_calling if by_calling in open_ else "hit"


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
    from app.apps.rpg.rules.player.progression import Growth

    npc_id, what = _asked(value)
    row = member(simulation, npc_id)
    if row is None or row not in active_members(simulation):
        return Growth([], ["They are not with you."], refused=True, detail={"choice": CHOICE, "npc_id": npc_id})
    waiting, name = picks_waiting(row), _name(row)
    detail = {"choice": CHOICE, "npc_id": npc_id, "pick": what}
    if not waiting:
        return Growth([], [f"{name} has nothing new to learn yet."], refused=True, detail=detail)
    if what == "let":
        chosen = their_pick(simulation, row)
        changes: list[StateChange] = [CompanionPicked(npc_id=npc_id, level=mark, pick=chosen, by="them")
                                      for mark in waiting]
        return Growth(changes, [f"You let {name} choose. {name} learns: {PICK_WORDS[chosen]}"
                                + (f" ({len(waiting)} times)." if len(waiting) > 1 else ".")], detail=detail)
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
    """A member reaching ``level``: the path levels passed on the way, picked by them if they choose their own,
    else told as waiting on their card."""
    was = row.get("level") if isinstance(row.get("level"), int) else 1
    marks = [mark for mark in picks_waiting({**row, "level": level}) if mark > was]
    if not marks:
        return [], []
    npc_id, name = _s(row.get("npc_id")), _name(row)
    if row.get("choose_own") is True:
        chosen = their_pick(simulation, row)
        return ([CompanionPicked(npc_id=npc_id, level=mark, pick=chosen, by="them") for mark in marks],
                [f"{name} chooses what to learn: {PICK_WORDS[chosen]}."])
    return [], [f"{name} has something new to learn (on their card)."]


def hit_bonus(row: Mapping[str, Any]) -> int:
    return pick_count(row, "hit")


def check_bonus(row: Mapping[str, Any]) -> int:
    return pick_count(row, "check")


__all__ = ["CALLING_PICK", "CHOICE", "LEANS_TO", "PICK_WORDS", "check_bonus", "choices", "hit_bonus", "offered",
           "on_rising", "pick", "their_pick"]
