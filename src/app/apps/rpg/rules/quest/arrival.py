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
from app.apps.rpg.rules.crafts.orders import delivered as order_delivered
from app.apps.rpg.rules.economy.hauling import delivered
from app.apps.rpg.rules.economy.market_trade import reward_paid
from app.apps.rpg.rules.economy.story import supplied
from app.apps.rpg.rules.interactions.gear_cards import named as named_item
from app.apps.rpg.rules import currency as _currency
from app.apps.rpg.foundation.state.reads import hero_level, reward_item_id
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.interactions.gear_items import make, unmade
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.quest import promises
from app.apps.rpg.rules.quest.progress import giver_thanks



def _said(simulation_state: Mapping[str, Any], total: int) -> str:
    return _currency.say(_sections.world_model_of(simulation_state), total)


def _reward_coins(simulation_state: Mapping[str, Any], quest: Mapping[str, Any]) -> int:
    """The coin a quest pays, in internal units: what its ``rewards`` lines name in the world's money ("5 silver",
    "50 credits"), what its rewards with kinds say, and the ``reward`` a story, act, director or invented quest
    stores (``{"xp", "currency"}``)."""
    coins = _currency.units(_sections.world_model_of(simulation_state))
    named = promises.coin(quest) + sum(
        amount for reward in promises.unsaid(quest) for _, _, amount in _currency.runs_in(coins, reward))
    stored = Purse.read(_d(_d(quest.get("reward")).get("currency")))
    return named + (stored.total_copper if stored is not None else 0)


def _reward_paid(simulation_state: Mapping[str, Any], quest: Mapping[str, Any], copper: int, title: str,
                 spent: dict[str, int] | None = None) -> list[PurseChanged]:
    """A quest's coin reward, from its giver's account for a game-written quest, the rest minted (world-economy.md,
    section 4); ``spent``, what the step's other rewards took from each account."""
    quest_id = _s(quest.get("quest_id") or quest.get("id"))  # named, for a broker's cut (guilds-and-fixers.md, 10)
    return [PurseChanged(delta_copper=amount, reason=f"quest reward: {title}", counterparty=account, quest_id=quest_id)
            for account, amount in reward_paid(simulation_state, quest, copper, spent)]


def _unpaid(simulation_state: Mapping[str, Any], quest: Mapping[str, Any], asked: int, paid: int) -> str:
    """What to say of a bounty its treasury could not pay in full ("" when it paid, or it is no bounty)."""
    if not _s(quest.get("payer")) or paid >= asked:
        return ""
    if paid <= 0:
        return " The treasury that posted the bounty has no coin to pay it."
    return f" The treasury that posted the bounty can pay only {_said(simulation_state, paid)} of it."


def _reward_xp(quest: Mapping[str, Any]) -> int:
    """The experience a quest names: in its ``rewards`` lines ("100 xp"), or its rewards with kinds, and its stored
    ``reward``'s ``xp``; 0 when it names none (``_xp_paid``)."""
    named = promises.experience(quest) + sum(
        int(amount) for reward in promises.unsaid(quest)
        for amount in re.findall(r"(\d+)\s*(?:xp|experience)", reward.lower()))
    try:
        stored = int(_d(quest.get("reward")).get("xp") or 0)
    except (TypeError, ValueError):
        stored = 0
    return named + max(0, stored)


def _xp_paid(simulation: Mapping[str, Any], quest: Mapping[str, Any], stages: int) -> int:
    """What a quest pays: the experience it names, else QUEST_STEP_XP for each of its ``stages``. One of the world's main
    story never pays less than the least a quest of the hero's level does, its finale the most (progression.md): it paid
    a level 18 hero 200, the chapters before it 900. An errand's worth stays small: more would take a hero who does every
    one past the levels the world is balanced for (``test_balance.py``)."""
    if named := _reward_xp(quest):
        return named
    usual = budget(simulation, hero_level(simulation)).quest_reward.xp
    least = {"finale": usual.high, "main": usual.low}.get(_s(quest.get("tier")), 0)
    return max(progression.QUEST_STEP_XP * max(1, stages), least)


def _reward_items(simulation: Mapping[str, Any], quest: Mapping[str, Any],
                  given: set[str] | None = None) -> list[ItemAdded]:
    """A quest's reward items, made at the quest's level, else the hero's (gear-and-items.md section 3): those its
    rewards with kinds are, and those its other lines name. A unique already made, or ``given`` already this step (another
    quest ending with it), is not made again."""
    given = set() if given is None else given
    named = [*promises.things(quest), *((reward_item_id(simulation, line), 1, {}) for line in promises.unsaid(quest))]

    level = int(quest.get("level") or 0) if isinstance(quest.get("level"), int) else 0
    items: list[ItemAdded] = []
    for reward, quantity, new in named:
        if not reward or not unmade(simulation, reward) or reward in given:
            continue
        added = make(simulation, reward, quantity=quantity, level=level, fallback={
            "name": _s(new.get("name")) or reward.rsplit(":", 1)[-1].replace("-", " ").title(),
            "type": _s(new.get("type")) or "misc"})
        if added is not None:
            items.append(added)
            if added.gear.get("unique") is True:
                given.add(reward)
    return items


def _received(simulation_state: Mapping[str, Any], quest: Mapping[str, Any], copper: int, asked: int,
              items: list[ItemAdded]) -> list[str]:
    """What the hero receives, thing by thing: with its rarity and what it gives (gear-and-items.md, 9), and in the
    words of the reward it is where the quest's rewards have kinds."""
    coins = _said(simulation_state, copper) if copper > 0 else ""
    if not promises.of(quest):
        return [*([coins] if coins else []), *(named_item(item.name, item.gear) for item in items)]
    units = _currency.units(_sections.world_model_of(simulation_state))

    def bare(line: str) -> bool:
        return any(start == 0 and not line[end:].strip(" .!") for start, end, _ in _currency.runs_in(units, line))

    return [*([promises.in_its_words(quest, coins, bare=bare) if copper == asked else coins] if coins else []),
            *(promises.in_its_words(quest, named_item(item.name, item.gear) + (f" x{item.quantity}" if item.quantity > 1 else ""),
                                    thing=item.definition_id or item.item_id) for item in items)]


def quest_rewards(simulation_state: Mapping[str, Any], quest: Mapping[str, Any], *,
                  given: set[str] | None = None, spent: dict[str, int] | None = None) -> tuple[list[StateChange], str]:
    """A completed quest's rewards (its coin, items and experience: what it names, else what its steps or places and
    the hero's level make it, progression.md), and how to say what the hero receives; ``given``, the uniques other quests gave in the
    same step (a unique is made once). One whose rewards have kinds is marked as paid with them, and pays once."""
    if promises.of(quest) and quest.get("paid"):
        return [], ""
    copper = _reward_coins(simulation_state, quest)
    changes: list[StateChange] = promises.paid_mark(quest)
    asked = copper
    paid = _reward_paid(simulation_state, quest, copper, _s(quest.get("title")), spent)
    changes += paid
    copper = sum(change.delta_copper for change in paid)  # a bounty pays what its treasury holds
    unpaid = _unpaid(simulation_state, quest, asked, copper)
    hauled = ""
    if isinstance(quest.get("haul"), Mapping):  # a hauling contract delivered (world-economy.md, 13)

        settled, hauled = delivered(simulation_state, quest)
        changes += settled
    elif isinstance(quest.get("shortage"), Mapping):  # goods brought to a market short of them (world-economy.md, 17)

        settled, hauled = supplied(simulation_state, quest)
        changes += settled
    elif isinstance(quest.get("order"), Mapping):  # a piece made for whoever ordered it (professions.md, 9)

        settled, hauled = order_delivered(simulation_state, quest)
        changes += settled
    items = _reward_items(simulation_state, quest, given)
    changes.extend(items)
    received = _received(simulation_state, quest, copper, asked, items)
    rest, also = promises.others(simulation_state, quest, ", ".join(received))
    changes.extend(rest)
    stages = len(_l(quest.get("steps"))) or len(_l(quest.get("locations")))
    gained, xp_lines = progression.gain(simulation_state, _xp_paid(simulation_state, quest, stages))
    said = " ".join([*([hauled] if hauled else []), *([f"You receive {', '.join(received)}."] if received else []),
                     *([unpaid.strip()] if unpaid else []), *([also] if also else []), *xp_lines])
    return [*changes, *gained], said


def paid_now(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """The coin, the things and the rights a quest finished now pays the hero ("1 gold, Ash Cloak"), else ""."""
    changes, _ = quest_rewards(simulation, quest)
    copper = sum(change.delta_copper for change in changes if isinstance(change, PurseChanged) and change.delta_copper > 0)
    return ", ".join([*([_said(simulation, copper)] if copper else []),
                      *(change.name for change in changes if isinstance(change, ItemAdded)),
                      *(_s(row.get("line")) for row in promises.due(quest)
                        if row.get("kind") == "right" and not promises.gives(row))])


def arrival_changes(simulation_state: Mapping[str, Any], location_id: str, *,
                    discovery_xp: int = 0) -> tuple[list[StateChange], list[str]]:
    """What reaching ``location_id`` does to the hero's active quests, and how to say it; the experience the arrival
    earns (a quest finished, and ``discovery_xp`` for a first visit) is gained at once, on the one curve."""
    earned = discovery_xp
    given: set[str] = set()  # the uniques the quests ending here give: two naming one, the first gives it
    spent: dict[str, int] = {}  # what the rewards paid here took from each account
    changes: list[StateChange] = []
    lines: list[str] = []
    for quest in _l(_d(_sections.quest_state_of(simulation_state)).get("quests")):
        quest = _d(quest)
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        places = [_s(place) for place in _l(quest.get("locations"))]
        visited = [_s(place) for place in _l(quest.get("visited_locations"))]
        if (not quest_id or quest.get("status") not in {"active", "inactive"} or location_id not in places or location_id in visited
                # a quest of steps advances by them (progress.py), one of layers by its questions (layer_steps.py)
                or _l(quest.get("steps")) or _l(quest.get("layers"))):
            continue
        changes.append(QuestPlaceReached(quest_id=quest_id, location_id=location_id))
        title = _s(quest.get("title")) or quest_id
        if set(places) <= {*visited, location_id}:
            changes.append(QuestStatusChanged(quest_id=quest_id, status="completed"))
            changes.extend(promises.paid_mark(quest))
            changes.extend(giver_thanks(simulation_state, quest))
            copper = _reward_coins(simulation_state, quest)
            asked = copper
            paid = _reward_paid(simulation_state, quest, copper, title, spent)
            changes += paid
            copper = sum(change.delta_copper for change in paid)  # a bounty pays what its treasury holds
            items = _reward_items(simulation_state, quest, given)
            changes.extend(items)
            received = _received(simulation_state, quest, copper, asked, items)
            rest, also = promises.others(simulation_state, quest, ", ".join(received))
            changes.extend(rest)
            lines.append(f"Quest complete: {title}." + (f" You receive {', '.join(received)}." if received else "")
                         + _unpaid(simulation_state, quest, asked, copper) + (f" {also}" if also else ""))
            earned += _xp_paid(simulation_state, quest, len(places))
        else:
            lines.append(f"Progress on {title}: {len(visited) + 1} of {len(places)} places reached.")
    gained, xp_lines = progression.gain(simulation_state, earned)
    return [*changes, *gained], [*lines, *xp_lines]


def rewarder(simulation_state: Mapping[str, Any]):
    """``quest_rewards`` for one step's quests: a unique two of them name is given by the first."""
    given: set[str] = set()
    spent: dict[str, int] = {}  # what the step's rewards took from each account (two bounties of one treasury)
    return lambda quest: quest_rewards(simulation_state, quest, given=given, spent=spent)


__all__ = ["arrival_changes", "paid_now", "quest_rewards", "reward_item_id", "rewarder"]
