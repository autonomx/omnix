"""A quest that names its places advances as the hero reaches them, and pays its rewards when the last is reached.

The rule reads the campaign and says what happens as changes (RQ-2.1, RQ-2.5): the place reached, the quest
completed, and its rewards, coin and items, for the reducer to apply.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ItemAdded,
    PurseChanged,
    QuestPlaceReached,
    QuestStatusChanged,
    StateChange,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.interactions.gear_cards import named as named_item

_COINS = {"gold": 100, "silver": 10, "copper": 1}


def _reward_coins(quest: Mapping[str, Any]) -> dict[str, int]:
    """The coin a quest pays: what its ``rewards`` lines name ("5 silver"), and the ``reward`` a story, act, director
    or invented quest stores (``{"xp", "currency"}``)."""
    coins = {"gold": 0, "silver": 0, "copper": 0}
    for reward in (_s(reward) for reward in _l(quest.get("rewards"))):
        for amount, coin in re.findall(r"(\d+)\s*(gold|silver|copper)", reward.lower()):
            coins[coin] += int(amount)
    stored = Purse.read(_d(_d(quest.get("reward")).get("currency")))
    if stored is not None and stored.total_copper > 0:
        for coin, amount in Purse.of_copper(stored.total_copper).model_dump().items():
            coins[coin] += amount
    return coins


def _reward_xp(quest: Mapping[str, Any]) -> int:
    """The experience a quest names: in its ``rewards`` lines ("100 xp") and its stored ``reward``'s ``xp``; 0 when it
    names none, and the caller pays for its stages instead (progression.md)."""
    named = sum(int(amount) for reward in _l(quest.get("rewards"))
                for amount in re.findall(r"(\d+)\s*(?:xp|experience)", _s(reward).lower()))
    try:
        stored = int(_d(quest.get("reward")).get("xp") or 0)
    except (TypeError, ValueError):
        stored = 0
    return named + max(0, stored)


def _reward_items(simulation: Mapping[str, Any], quest: Mapping[str, Any], rewards: list[str],
                  given: set[str] | None = None) -> list[ItemAdded]:
    """A quest's reward items, made at the quest's level, else the hero's (gear-and-items.md section 3); a unique
    already made, or ``given`` already this step (another quest ending with it), is not made again."""
    given = set() if given is None else given
    from app.apps.rpg.rules.interactions.gear_items import make, unmade

    level = int(quest.get("level") or 0) if isinstance(quest.get("level"), int) else 0
    items: list[ItemAdded] = []
    for reward in rewards:
        if not reward.startswith("item:") or not unmade(simulation, reward) or reward in given:
            continue
        added = make(simulation, reward, level=level, fallback={
            "name": reward.rsplit(":", 1)[-1].replace("-", " ").title(), "type": "misc"})
        if added is not None:
            items.append(added)
            if added.gear.get("unique") is True:
                given.add(reward)
    return items


def quest_rewards(simulation_state: Mapping[str, Any], quest: Mapping[str, Any], *,
                  given: set[str] | None = None) -> tuple[list[StateChange], str]:
    """A completed quest's rewards (its coin, items and experience: what it names, else 50 for each of its steps or
    places, progression.md), and how to say what the hero receives; ``given``, the uniques other quests gave in the
    same step (a unique is made once)."""
    from app.apps.rpg.rules.player import progression

    rewards = [_s(reward) for reward in _l(quest.get("rewards"))]
    coins = _reward_coins(quest)
    changes: list[StateChange] = []
    copper = sum(amount * _COINS[coin] for coin, amount in coins.items())
    if copper:
        changes.append(PurseChanged(delta_copper=copper, reason=f"quest reward: {_s(quest.get('title'))}"))
    items = _reward_items(simulation_state, quest, rewards, given)
    changes.extend(items)
    named = _reward_xp(quest)
    stages = len(_l(quest.get("steps"))) or len(_l(quest.get("locations")))
    gained, xp_lines = progression.gain(simulation_state, named or progression.QUEST_STEP_XP * max(1, stages))
    received = [*(f"{amount} {coin}" for coin, amount in coins.items() if amount),
                *(named_item(item.name, item.gear) for item in items)]  # its rarity and what it gives (gear 9)
    said = " ".join([*([f"You receive {', '.join(received)}."] if received else []), *xp_lines])
    return [*changes, *gained], said


def arrival_changes(simulation_state: Mapping[str, Any], location_id: str, *,
                    discovery_xp: int = 0) -> tuple[list[StateChange], list[str]]:
    """What reaching ``location_id`` does to the hero's active quests, and how to say it; the experience the arrival
    earns (a quest finished, and ``discovery_xp`` for a first visit) is gained at once, on the one curve."""
    from app.apps.rpg.rules.player import progression

    earned = discovery_xp
    given: set[str] = set()  # the uniques the quests ending here give: two naming one, the first gives it
    changes: list[StateChange] = []
    lines: list[str] = []
    for quest in _l(_d(_sections.quest_state_of(simulation_state)).get("quests")):
        quest = _d(quest)
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        places = [_s(place) for place in _l(quest.get("locations"))]
        visited = [_s(place) for place in _l(quest.get("visited_locations"))]
        if (not quest_id or quest.get("status") not in {"active", "inactive"} or location_id not in places or location_id in visited
                or _l(quest.get("steps"))):  # a quest of steps advances by them (progress.py)
            continue
        changes.append(QuestPlaceReached(quest_id=quest_id, location_id=location_id))
        title = _s(quest.get("title")) or quest_id
        if set(places) <= {*visited, location_id}:
            rewards = [_s(reward) for reward in _l(quest.get("rewards"))]
            changes.append(QuestStatusChanged(quest_id=quest_id, status="completed"))
            from app.apps.rpg.rules.quest.progress import giver_thanks

            changes.extend(giver_thanks(simulation_state, quest))
            coins = _reward_coins(quest)
            copper = sum(amount * _COINS[coin] for coin, amount in coins.items())
            if copper:
                changes.append(PurseChanged(delta_copper=copper, reason=f"quest reward: {title}"))
            items = _reward_items(simulation_state, quest, rewards, given)
            changes.extend(items)
            received = [*(f"{amount} {coin}" for coin, amount in coins.items() if amount),
                *(named_item(item.name, item.gear) for item in items)]  # its rarity and what it gives (gear 9)
            lines.append(f"Quest complete: {title}." + (f" You receive {', '.join(received)}." if received else ""))
            # The experience the quest names, else QUEST_STEP_XP (50) for each of its places (progression.md).
            named = _reward_xp(quest)
            earned += named or progression.QUEST_STEP_XP * max(1, len(places))
        else:
            lines.append(f"Progress on {title}: {len(visited) + 1} of {len(places)} places reached.")
    gained, xp_lines = progression.gain(simulation_state, earned)
    return [*changes, *gained], [*lines, *xp_lines]


def rewarder(simulation_state: Mapping[str, Any]):
    """``quest_rewards`` for one step's quests: a unique two of them name is given by the first."""
    given: set[str] = set()
    return lambda quest: quest_rewards(simulation_state, quest, given=given)


__all__ = ["arrival_changes", "quest_rewards", "rewarder"]
