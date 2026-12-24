"""What the hero asks of themselves (RQ-2.5): taking on a quest, practising a skill and asking where they stand. Who
travels with them is the party's (``rules/party/``).

Pure rules: they read the campaign and say what happens as changes, and the facts to tell.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    QUEST_ENDED,
    QuestArchived,
    QuestStatusChanged,
    StateChange,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules.economy import currency as _currency
from app.apps.rpg.rules.quest.layers import ever_finished
from app.apps.rpg.rules.health import words as health_words
from app.apps.rpg.rules.routines import clock

PRACTICE_XP = 5  # an hour's practice, toward the skill's next rank (ability-trees.md)


@dataclass(frozen=True)
class RequestOutcome:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 10


def _quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(quest) for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]


def _quest_id(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("quest_id") or quest.get("id"))


def _for_the_hero_alone(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why the giver of a main story's act or a deep quest, here and taking the hero for somebody else, won't have them
    take it on (stealth-and-intrigue.md, 7): it is meant for the hero. "" for an ordinary one, or a giver elsewhere."""
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.quest.layers import layered
    from app.apps.rpg.rules.routines import present_now

    giver = _s(quest.get("giver_id"))
    if not (isinstance(quest.get("arc"), Mapping) or layered(quest)) or giver not in present_now(simulation)[1]:
        return ""
    return only_knows(simulation, giver)


def accept_quest(simulation: Mapping[str, Any], quest_id: str) -> RequestOutcome:
    quests = _quests(simulation)
    quest = next((row for row in quests if _quest_id(row) == quest_id), None)
    if quest is None and not quest_id:  # "I accept the quest", with one on offer: that one
        available = [row for row in quests if row.get("status") == "available"]
        quest = available[0] if len(available) == 1 else None
    if quest is None and quest_id:
        from app.apps.rpg.rules.brokers.jobs import listing_named

        listed = listing_named(simulation, quest_id)
        if listed:  # a job on a broker's board is no quest until it is taken there (guilds-and-fixers.md, 8)
            return RequestOutcome(lines=[listed], refused=True, minutes=0)
    if quest is None:
        # One of the world's quests no one has offered yet (the playtest: it was a free action, "you do so").
        unoffered = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("quests")).get(quest_id)).get("title"))
        return RequestOutcome(lines=[f"No one has offered you {unoffered} yet." if unoffered
                                     else "No such quest is offered to you."], refused=True, minutes=0)
    if quest.get("status") != "available":
        # A side quest offered again under its title (a pressure's next, quests.md): the offer is the one meant.
        quest = next((row for row in quests if row.get("status") == "available"
                      and _s(row.get("title")) == _s(quest.get("title"))), quest)
    title = _s(quest.get("title")) or _quest_id(quest)
    status = _s(quest.get("status"))
    if status == "held":  # a story quest made but not yet offered (dynamic-quests.md, 3): no one has offered it
        return RequestOutcome(lines=["No such quest is offered to you."], refused=True, minutes=0)
    if status in QUEST_ENDED:
        return RequestOutcome(lines=[f"{title} is already {status}."], refused=True, minutes=0)
    if status == "active":
        return RequestOutcome(lines=[f"{title} is already among your active quests."], refused=True, minutes=0)
    if status == "inactive":
        return RequestOutcome(lines=[f"{title} is set aside in your quest log; set it active to take it up again."],
                              refused=True, minutes=0)
    if status != "available":
        return RequestOutcome(lines=[f"{title} is already under way."], refused=True, minutes=0)
    if stranger := _for_the_hero_alone(simulation, quest):
        return RequestOutcome(lines=[stranger], refused=True, minutes=0)
    full = no_room(simulation, quest)
    if full:
        return RequestOutcome(lines=[full], refused=True, minutes=0)
    objective = _s(quest.get("objective"))
    taken: list[StateChange] = []
    said: list[str] = []
    claimed: list[StateChange] = []
    if _s(quest.get("opportunity_id")):  # a trader's door to an opportunity a board may list too (Q-323)
        from app.apps.rpg.rules.brokers.opportunities import claim

        made = claim(simulation, _s(quest["opportunity_id"]), route="trader", quest_id=_quest_id(quest))
        if isinstance(made, str):
            return RequestOutcome(lines=[made], refused=True, minutes=0)
        claimed = made
    if isinstance(quest.get("haul"), Mapping):  # a hauling contract: its surety and load (world-economy.md, 13)
        from app.apps.rpg.rules.economy.hauling import taken as haul_taken

        taken, why = haul_taken(simulation, quest)
        if not taken:
            return RequestOutcome(lines=[why], refused=True, minutes=0)
        said = [why]
    elif isinstance(quest.get("order"), Mapping):  # a piece ordered: the coin put aside (professions.md, 9)
        from app.apps.rpg.rules.crafts.orders import taken as order_taken

        taken, why, begun = order_taken(simulation, quest)
        if not begun:  # not to be had here; or the shop can't pay any more, and the offer is over
            return RequestOutcome(taken, [why], refused=not taken, minutes=10 if taken else 0)
        said = [why]
    from app.apps.rpg.rules.intrigue.quests import taken_in

    look = taken_in(simulation, _s(quest.get("giver_id") or quest.get("offered_by")))
    return RequestOutcome([*claimed, QuestStatusChanged(quest_id=_quest_id(quest), status="active", look=look), *taken],
                          [f"You take on the quest {title}" + (f": {objective}." if objective else "."), *said])


MAX_ACTIVE_STORIES = 2  # story quests under way at once (dynamic-quests.md, 6); inactive ones do not count
_STORY_LIMIT = (f"You already have {MAX_ACTIVE_STORIES} stories under way; set one aside or finish one first.")
# What each of the log's actions applies to (dynamic-quests.md, 7).
_LOG_ACTIONS: dict[str, frozenset[str]] = {
    "inactive": frozenset({"active"}),
    "active": frozenset({"inactive"}),
    "abandon": frozenset({"active", "inactive", "awaiting_chapter"}),
    "archive": QUEST_ENDED,
    "restore": QUEST_ENDED,
    "decline": frozenset({"available"}),  # a story offered: an author's offer never lapses (director-quests.md)
}


def _limited(quest: Mapping[str, Any]) -> bool:
    """A story the limit holds back: not a story thread's act (main-story.md, 3), not a member's own (party.md, 7)."""
    return bool(quest.get("story")) and not isinstance(quest.get("arc"), Mapping) and not quest.get("personal_of")


def _active_stories(quests: list[dict[str, Any]]) -> int:
    """Stories under way: active ones, and a player's own held quest, taken already (director-quests.md)."""
    from app.apps.rpg.rules.quest.director import under_way

    # A story thread's act counts toward no limit of the stories' (main-story.md, 3).
    return sum(1 for row in quests if under_way(row) and not isinstance(row.get("arc"), Mapping))


def no_room(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why a quest can't be under way now: too many stories are, each named (deep-quests.md, 2). "" when it can."""
    from app.apps.rpg.rules.quest.director import under_way

    quests = _quests(simulation)
    if not _limited(quest) or _active_stories(quests) < MAX_ACTIVE_STORIES:
        return ""
    names = [_s(row.get("title")) or _quest_id(row) for row in quests
             if under_way(row) and not isinstance(row.get("arc"), Mapping)]
    return f"{_STORY_LIMIT} Under way: {', '.join(names)}."


def _act_ending(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[StateChange]:
    """A story thread's act given up still ends: its last ending applies, with no reward (main-story.md, 3)."""
    from app.apps.rpg.rules.consequences import world_facts
    from app.apps.rpg.rules.quest.story import ending_changes

    if not isinstance(quest.get("arc"), Mapping):
        return []
    endings = list(quest.get("endings") or [])
    last = {**dict(quest), "endings": endings[-1:]}  # the last (no-condition) ending, whatever the facts
    return ending_changes(simulation, last, world_facts(simulation))[0]


def manage_quest(simulation: Mapping[str, Any], quest_id: str, action: str) -> RequestOutcome:
    """The player's own management of the quest log (dynamic-quests.md, 7): set a quest aside or take it up again,
    give one up, or archive an ended one. No time passes. Setting a quest aside changes nothing in the world, which
    keeps running (Q-19); giving one up costs its giver's regard as a failed quest does (Q-20); archiving only tidies
    the log."""
    quests = _quests(simulation)
    quest = next((row for row in quests if _quest_id(row) == quest_id and row.get("status") != "held"), None)
    if quest is None or action not in _LOG_ACTIONS:
        return RequestOutcome(lines=["There is no such quest in your log."], refused=True, minutes=0)
    title = _s(quest.get("title")) or quest_id
    status = _s(quest.get("status"))
    archived = quest.get("archived") is True
    if status not in _LOG_ACTIONS[action] or (action == "archive" and archived) or (action == "restore" and not archived):
        why = {"inactive": "is not under way", "active": "is not set aside", "abandon": "is not under way",
               "archive": "has not ended" if status not in QUEST_ENDED else "is already archived",
               "restore": "is not archived", "decline": "is not offered to you"}[action]
        return RequestOutcome(lines=[f"{title} {why}."], refused=True, minutes=0)
    if action == "abandon" and ever_finished(quest):  # what it settled stands (deep-quests.md, section 2)
        return RequestOutcome(lines=[f"{title} is finished, and what you settled stands. You can set the rest aside."],
                              refused=True, minutes=0)
    if action == "decline":
        if quest.get("story") is not True:
            return RequestOutcome(lines=[f"{title} is not a story offered to you."], refused=True, minutes=0)
        return RequestOutcome([*_act_ending(simulation, quest),
                               QuestStatusChanged(quest_id=quest_id, status="abandoned", by_log=True)],
                              [f"You decline {title}."], minutes=0)
    if action == "archive" or action == "restore":
        return RequestOutcome([QuestArchived(quest_id=quest_id, archived=action == "archive")],
                              [f"{title} is {'archived' if action == 'archive' else 'back in your quest log'}."], minutes=0)
    if action == "inactive":
        return RequestOutcome([QuestStatusChanged(quest_id=quest_id, status="inactive", by_log=True)],
                              [f"You set {title} aside."], minutes=0)
    if action == "active":
        full = no_room(simulation, quest)
        if full:
            return RequestOutcome(lines=[full], refused=True, minutes=0)
        return RequestOutcome([QuestStatusChanged(quest_id=quest_id, status="active", by_log=True)],
                              [f"You take up {title} again."], minutes=0)
    from app.apps.rpg.rules.quest.progress import giver_failed

    changes: list[StateChange] = [*_act_ending(simulation, quest),
                                  QuestStatusChanged(quest_id=quest_id, status="abandoned", by_log=True,
                                                     cause="given_up")]
    # the giver notices (Q-20); a quest of the world's own, or of someone gone, only ends
    changes.extend(giver_failed(simulation, quest, "abandoned"))
    return RequestOutcome(changes, [f"You give up {title}."], minutes=0)


def practise(simulation: Mapping[str, Any], skill_id: str) -> RequestOutcome:
    skill_id = skill_id.removeprefix("skill:")
    skills = _d(_d(_sections.player_state_of(simulation)).get("skills"))
    if skill_id not in skills:
        return RequestOutcome(lines=["You have no such skill to practise."], refused=True, minutes=0)
    from app.apps.rpg.rules.player.progression import SKILL_RANK_MAX, practice, practiced_to

    row = _d(skills.get(skill_id))
    name = _s(row.get("name")) or skill_id.replace("_", " ")
    if practiced_to(row) >= SKILL_RANK_MAX:
        return RequestOutcome(lines=[f"Your {name} is as good as practice can make it."], refused=True, minutes=0)
    if practiced_to(row) > int(row.get("level") or 0):  # a full bar waits for a point (Q-44)
        return RequestOutcome(lines=[f"Your {name} practice is full: a point buys its next rank."], refused=True,
                              minutes=0)
    changes, lines = practice(simulation, skill_id, PRACTICE_XP)
    return RequestOutcome(changes, [f"You practise {name} for an hour.", *lines], minutes=60)


def _count(item: Mapping[str, Any]) -> int:
    return int(item.get("qty") or item.get("quantity") or 1)


def _coins(purse: Mapping[str, Any], simulation: Mapping[str, Any]) -> str:
    total = copper_in(purse)
    return _currency.say(_sections.world_model_of(simulation), total) if total > 0 else "no coin"


def status(simulation: Mapping[str, Any], topics: tuple[str, ...] = ()) -> RequestOutcome:
    """Where the hero stands, from the campaign, on what they ask (the reading's topics: health, progress, inventory,
    quests, skills; unnamed, what they carry and their health): nothing changes and no time passes."""
    topics = tuple(topics) or ("inventory", "health")
    player = _d(_sections.player_state_of(simulation))
    lines = []
    if "health" in topics:
        hp = _d(_d(player.get("resources")).get("hp"))
        conditions = health_words.told(simulation, _l(player.get("conditions")), clock(simulation))
        lines.append(f"You have {int(hp.get('current') or 0)} of {int(hp.get('max') or 0)} health"
                     + (f"; you are {' and '.join(conditions)}." if conditions else "."))
    if "progress" in topics:
        lines.append(f"You are level {int(player.get('level') or 1)}, with {int(player.get('xp') or 0)} of "
                     f"{int(player.get('xp_to_next') or 100)} experience toward the next level.")
        points = int(player.get("unspent_points") or 0)
        if points > 0:
            lines.append(f"{points} point{'s wait' if points != 1 else ' waits'} to be spent: a skill's rank (\"put a point in "
                         'stealth"), an ability ("learn <ability>"), or an attribute ("raise strength").')
    if "inventory" in topics:
        store = _d(_sections.inventory_state_of(player))
        items = [_d(item) for item in _l(store.get("items")) if _d(item).get("name")]
        carried = ", ".join(f"{_count(item)} {item['name']}" if _count(item) > 1 else _s(item["name"]) for item in items)
        lines.append(f"You carry {carried or 'nothing'}; your purse holds "
                     f"{_coins(_d(store.get('currency') or player.get('currency')), simulation)}.")
        from app.apps.rpg.rules.economy import credit, crime, property as holdings

        lines += [*credit.debts_told(simulation), *holdings.holdings_told(simulation),  # world-economy.md, 18, 19
                  *crime.law_told(simulation)]  # and 15
    if "quests" in topics:
        quests = _quests(simulation)
        active = [f"{_s(quest.get('title'))} ({_s(quest.get('objective'))})" if quest.get("objective") else _s(quest.get("title"))
                  for quest in quests if quest.get("status") == "active"]
        available = [_s(quest.get("title")) for quest in quests if quest.get("status") == "available"]
        aside = [_s(quest.get("title")) for quest in quests if quest.get("status") == "inactive"]
        waiting = [_s(quest.get("title")) for quest in quests if quest.get("status") == "awaiting_chapter"]
        lines.append(f"Active quests: {'; '.join(active)}." if active else "You have no active quest.")
        if aside:
            lines.append(f"Set aside: {', '.join(aside)}.")
        if waiting:
            lines.append(f"Waiting for what comes next: {', '.join(waiting)}.")
        if available:
            lines.append(f"Quests you could take on: {', '.join(available)}.")
    if "skills" in topics:
        from app.apps.rpg.rules.player.progression import practiced_to

        trained = [f"{_s(_d(row).get('name')) or skill.replace('_', ' ')} rank {int(_d(row).get('level') or 0)} ("
                   + ("practice full: a point buys the next rank" if practiced_to(_d(row)) > int(_d(row).get("level") or 0)
                      else f"practice {int(_d(row).get('xp') or 0)} of {int(_d(row).get('xp_to_next') or 50)}") + ")"
                   for skill, row in _d(player.get("skills")).items()
                   if int(_d(row).get("xp") or 0) or int(_d(row).get("level") or 0) or practiced_to(_d(row))]
        lines.append(f"Your skills: {'; '.join(trained)}." if trained else "None of your skills has progressed yet.")
    return RequestOutcome(lines=lines, minutes=0)


__all__ = ["MAX_ACTIVE_STORIES", "RequestOutcome", "accept_quest", "manage_quest", "no_room", "practise", "status"]
