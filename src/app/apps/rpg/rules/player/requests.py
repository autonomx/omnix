"""What the hero asks of themselves (RQ-2.5): taking on a quest, practising a skill and asking where they stand. Who
travels with them is the party's (``rules/party/``).

Pure rules: they read the campaign and say what happens as changes, and the facts to tell.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _int, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    QUEST_ENDED, QuestArchived, QuestStatusChanged, StateChange, standing_band,
)
from app.apps.rpg.foundation.state import access as _sections, belief_record as belief
from app.apps.rpg.foundation.state.kinship import today
from app.apps.rpg.foundation.state.reducer import member_need_words
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import currency as _currency, held_abilities, routines
from app.apps.rpg.rules.belief import world as creeds
from app.apps.rpg.rules.belief.standing import standing
from app.apps.rpg.rules.brokers.opportunities import claim
from app.apps.rpg.rules.consequences import world_facts
from app.apps.rpg.rules.crafts.orders import taken as order_taken
from app.apps.rpg.rules.crafts.trades import hours_told
from app.apps.rpg.rules.economy import carrying, market_trade, property as holdings
from app.apps.rpg.rules.economy.hauling import taken as haul_taken
from app.apps.rpg.rules.economy.property import for_sale_here, holdings_told
from app.apps.rpg.rules.economy.story import trade_told
from app.apps.rpg.rules.economy.trade import offers_told, wares_here
from app.apps.rpg.rules.economy.wares import clothes_here
from app.apps.rpg.rules.health.asked import healers_told, sickness_told
from app.apps.rpg.rules.hero_knowledge import places_told
from app.apps.rpg.rules.intrigue.captives import unknown_place
from app.apps.rpg.rules.intrigue.quests import taken_in
from app.apps.rpg.rules.player.progression import (
    SKILL_RANK_MAX, can_practise, growth_hint, practice, practice_hours, practice_words, practiced_to, ranks_waiting,
)
from app.apps.rpg.rules.player.tree import hero_rank
from app.apps.rpg.rules.politics.told import own_offices, petition_told, rule_told, shares_told, sittings_told, war_told
from app.apps.rpg.rules.quest.due import due_told, time_given
from app.apps.rpg.rules.quest.layers import ever_finished, layered
from app.apps.rpg.rules.quest.limits import no_room
from app.apps.rpg.rules.health import words as health_words
from app.apps.rpg.rules.quest.progress import ends_an_act, giver_failed, hero_ways, so_far, step_is_a_choice
from app.apps.rpg.rules.quest.promises import pay_told
from app.apps.rpg.rules.quest.story import ending_changes, keeps_at
from app.apps.rpg.rules.rides import is_ride_row, rides_told
from app.apps.rpg.rules.routines import clock, hero_location, present_now
from app.apps.rpg.foundation.state.reads import quest_id_of as _quest_id
from app.apps.rpg.foundation.state.reads import quest_rows as _quests
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules.rumours import news_told
from app.apps.rpg.rules.survival_body import body_words
from app.apps.rpg.rules.word import travel
from app.apps.rpg.rules.word.reputation import talk_of_you
from app.apps.rpg.rules.wording import listed_lines, stopped

PRACTICE_XP = 5  # an hour's practice, toward the skill's next rank (ability-trees.md)
PRACTICE_HOURS = 8  # and a day's at most


@dataclass(frozen=True)
class RequestOutcome(RuleOutcome):
    minutes: int = 10


def _part_done(quest: Mapping[str, Any]) -> str:
    """How far a quest that counts has got, after its objective."""
    told = so_far(quest, _d(_d(quest.get("progress")).get("counts")))
    return f", {told}" if told else ""


def _quest_told(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """One quest asked about by its title: how it stands, whose it is, what it is about and what it pays, as the log has it. "What is
    The Name Read at the Gate about?", asked of a quest on offer, was answered with the list of titles."""
    giver = _s(quest.get("giver_name"))
    how = {"available": f"offered to you{' by ' + giver if giver else ''}", "active": "under way", "inactive": "set aside",
           "awaiting_chapter": "waiting for what comes next", "completed": "finished", "failed": "failed",
           "abandoned": "given up"}.get(_s(quest.get("status")), "")
    about = _s(quest.get("premise")) or _s(quest.get("description"))
    pay = listed_lines(pay_told(simulation, quest)) if quest.get("status") in {"available", "active", "inactive"} else ""
    return " ".join(part for part in (f"{_s(quest.get('title'))}{f' ({how})' if how else ''}:", stopped(about)
                                      if about else "no more is known of it.", f"It pays: {stopped(pay)}" if pay else "") if part)


def _ways_on(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """What the hero could do next in a story under way, by the log's own words for each way: "what do I do next?" told
    what is at stake and by when, and left every way through to the log (the Hollowmere playtest). A way that waits
    somewhere else says where: "press Odo on where the sheets go" was tried on Odo in the hall, and waited at the stair."""
    if quest.get("status") != "active" or quest.get("story") is not True or layered(quest):
        return []
    steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return []
    step, here, names = _d(steps[stage]), hero_location(simulation), _d(_d(_sections.world_model_of(simulation)).get("locations"))
    raw, ways = _l(step.get("any_of")) or [step], []
    for index, conditions, _ in hero_ways(simulation, step):
        label = _s(_d(raw[index]).get("label")).rstrip(".")
        if not label:
            continue
        place = next((_s(row.get("reach")) for row in conditions if row.get("reach")), "")
        name = _s(_d(names.get(place)).get("name")) if place != here else ""
        ways.append(label[0].lower() + label[1:] + (f" (at {name})" if name and name.casefold() not in label.casefold() else ""))
    if not ways:
        return []
    return [f"{_s(quest.get('title'))}: you could {'; '.join(ways[:-1])}{'; or ' if ways[1:] else ''}{ways[-1]}."]


def _yours_to_say(simulation: Mapping[str, Any], quests: list[dict[str, Any]]) -> list[str]:
    """Of a step that waits for the hero's choice, that it does, and where it can be said: "Choose who learns of the
    clause" told a hero who asked nothing of how (the Hollowmere month)."""
    lines, names = [], _d(_d(_sections.world_model_of(simulation)).get("locations"))
    for quest in quests:
        steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
        if stage >= len(steps) or not step_is_a_choice(simulation, _d(steps[stage]), last=ends_an_act(quest)):
            continue
        places = dict.fromkeys(_s(condition.get("reach")) for _, way, _ in hero_ways(simulation, _d(steps[stage]))
                               for condition in way if condition.get("reach"))
        told = [name for place in places if (name := _s(_d(names.get(place)).get("name")))]
        lines.append("It waits for what you choose, and that is yours to say"
                     + (f", at {' or at '.join(told)}." if told else "."))
    return lines


def _whom_to_find(simulation: Mapping[str, Any], quests: list[dict[str, Any]]) -> list[str]:
    """Where whoever the active quests' open steps ask for is now, when that is a place the hero knows of or the quest
    names: "Hear from Inspector Nadi Vale", and no one would say where Vale was."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    world = _d(_sections.world_model_of(simulation))
    people, places = _d(world.get("npcs")), _d(world.get("locations"))
    asked: dict[str, set[str]] = {}
    for quest in quests:
        steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
        for _, way, _ in hero_ways(simulation, _d(steps[stage])) if quest.get("status") == "active" and stage < len(steps) else []:
            for condition in way:
                who = _s(condition.get("talk") or (condition.get("target") if condition.get("give") or condition.get("check") else ""))
                if who in people:
                    asked.setdefault(who, set()).update(_s(place) for place in _l(quest.get("locations")))
    if not asked:
        return []
    here, known = routines.hero_location(simulation), set(known_entries(simulation))
    now = routines.whereabouts(simulation, routines.clock(simulation))
    unknown = unknown_place(simulation)  # carried off: nobody knows where (stealth-and-intrigue.md, 15)
    found = [(who, getattr(now.get(who), "location_id", "")) for who in asked if who not in unknown]
    return [f"{_s(_d(people[who]).get('name'))} is at {_s(_d(places[place]).get('name'))} at this hour." for who, place in found
            if place in places and place != here and (place in known or place in asked[who])][:4]


def _where_they_live(simulation: Mapping[str, Any], quests: list[dict[str, Any]]) -> list[str]:
    """Where to look for the creatures the active quests' open steps want beaten, by the grounds the hero knows: "where
    do they live?" was answered with the count alone, and the card for it knew (the Hollowmere playthrough)."""
    from app.apps.rpg.rules import ecology
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    lines: dict[str, str] = {}
    for quest in quests:
        steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
        for _, way, _ in hero_ways(simulation, _d(steps[stage])) if quest.get("status") == "active" and stage < len(steps) else []:
            for wanted in filter(None, (_s(condition.get("defeat")) for condition in way)):
                found = _d(campaign_creature_definition(simulation, wanted))
                if found.get("name") and not ecology.is_unique(found) and (where := ecology.whereabouts(simulation, found)):
                    lines[wanted] = f"{_s(found.get('name'))}: {where[0].lower()}{where[1:]}"
    return list(lines.values())[:3]


def _who_waits(simulation: Mapping[str, Any], quests: list[dict[str, Any]]) -> list[str]:
    """Whom to look up when the main story's next act waits for its giver to be met (main-story.md, 3), if the hero knows
    them: only that they may have something, never what. The playtest: act 8 was ready, and "what do I do next?" was
    answered with nothing at all until word came three days on."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    known, present = set(known_entries(simulation)), set(present_now(simulation)[1])
    givers = dict.fromkeys(_s(quest.get("giver_id")) for quest in quests
                           if quest.get("status") == "held" and isinstance(quest.get("arc"), Mapping))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return [f"{_s(_d(people[who]).get('name'))}{keeps_at(simulation, who)} may have something for you."
            for who in givers if who in people and who in known and who not in present]


def _for_the_hero_alone(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why the giver of a main story's act or a deep quest, here and taking the hero for somebody else, won't have them
    take it on (stealth-and-intrigue.md, 7): it is meant for the hero. "" for an ordinary one, or a giver elsewhere."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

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

        made = claim(simulation, _s(quest["opportunity_id"]), route="trader", quest_id=_quest_id(quest))
        if isinstance(made, str):
            return RequestOutcome(lines=[made], refused=True, minutes=0)
        claimed = made
    if isinstance(quest.get("haul"), Mapping):  # a hauling contract: its surety and load (world-economy.md, 13)

        taken, why = haul_taken(simulation, quest)
        if not taken:
            return RequestOutcome(lines=[why], refused=True, minutes=0)
        said = [why]
    elif isinstance(quest.get("order"), Mapping):  # a piece ordered: the coin put aside (professions.md, 9)

        taken, why, begun = order_taken(simulation, quest)
        if not begun:  # not to be had here; or the shop can't pay any more, and the offer is over
            return RequestOutcome(taken, [why], refused=not taken, minutes=10 if taken else 0)
        said = [why]
    elif given := time_given(quest):
        said = [given]

    look = taken_in(simulation, _s(quest.get("giver_id") or quest.get("offered_by")))
    return RequestOutcome([*claimed, QuestStatusChanged(quest_id=_quest_id(quest), status="active", look=look), *taken],
                          [f"You take on the quest {title}" + (f": {stopped(objective)}" if objective else "."), *said])


# What each of the log's actions applies to (dynamic-quests.md, 7).
_LOG_ACTIONS: dict[str, frozenset[str]] = {
    "inactive": frozenset({"active"}),
    "active": frozenset({"inactive"}),
    "abandon": frozenset({"active", "inactive", "awaiting_chapter"}),
    "archive": QUEST_ENDED,
    "restore": QUEST_ENDED,
    "decline": frozenset({"available"}),  # a story offered: an author's offer never lapses (director-quests.md)
}


def _act_ending(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[StateChange]:
    """A story thread's act given up still ends: its last ending applies, with no reward (main-story.md, 3)."""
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

    changes: list[StateChange] = [*_act_ending(simulation, quest),
                                  QuestStatusChanged(quest_id=quest_id, status="abandoned", by_log=True,
                                                     cause="given_up")]
    # the giver notices (Q-20); a quest of the world's own, or of someone gone, only ends
    changes.extend(giver_failed(simulation, quest, "abandoned"))
    return RequestOutcome(changes, [f"You give up {title}."], minutes=0)


def practise(simulation: Mapping[str, Any], skill_id: str, hours: int = 1) -> RequestOutcome:
    """The hours the line says, an hour when it says none and a day's work at most; it stops once the practice is full."""
    skill_id = skill_id.removeprefix("skill:")
    skills = _d(_d(_sections.player_state_of(simulation)).get("skills"))
    if skill_id not in skills:
        return RequestOutcome(lines=["You have no such skill to practise."], refused=True, minutes=0)

    row = _d(skills.get(skill_id))
    name = _s(row.get("name")) or skill_id.replace("_", " ")
    if practiced_to(row) >= SKILL_RANK_MAX:
        return RequestOutcome(lines=[f"Your {name} is as good as practice can make it."], refused=True, minutes=0)
    if not can_practise(row):  # two ranks or more wait for points, and the next is as near as it can come (Q-1049)
        waiting = ranks_waiting(hero_rank(row), practiced_to(row))
        return RequestOutcome(lines=[f"Your {name} practice is full: points buy {waiting} before you can go further."],
                              refused=True, minutes=0)
    hours = practice_hours(row, min(max(1, hours), PRACTICE_HOURS), PRACTICE_XP)
    changes, lines = practice(simulation, skill_id, PRACTICE_XP * hours)
    spent = "an hour" if hours == 1 else f"{hours_told(60 * hours)} hours"
    return RequestOutcome(changes, [f"You practise {name} for {spent}.", *lines], minutes=60 * hours)


def _count(item: Mapping[str, Any]) -> int:
    return int(item.get("qty") or item.get("quantity") or 1)


def _coins(purse: Mapping[str, Any], simulation: Mapping[str, Any]) -> str:
    total = copper_in(purse)
    return _currency.say(_sections.world_model_of(simulation), total) if total > 0 else "no coin"


def _and(words: Sequence[str]) -> str:
    """Words listed as said aloud: "hungry, parched and weakened"."""
    return " and ".join(part for part in (", ".join(words[:-1]), words[-1]) if part)


def status(simulation: Mapping[str, Any], topics: tuple[str, ...] = (), *, buys: str = "",
           abilities: Sequence[str] = (), offers: Sequence[str] = ()) -> RequestOutcome:
    """Where the hero stands, from the campaign, on what they ask (the reading's topics: health, progress, inventory,
    quests, skills, standing, wares: what is sold where they are; unnamed, what they carry and their health): nothing changes and no time passes. ``buys`` is what
    their points buy now, in words (``progression.points_buy``), and ``abilities`` the names of those they have;
    ``offers`` are the goods on sale here the topic of that name tells, the trade goods that of ``goods`` prices, or the
    quests that of ``quests`` is asked of."""
    topics = tuple(topics) or ("inventory", "health")
    player = _d(_sections.player_state_of(simulation))
    lines = []
    if {"health", "progress"} & set(topics) and _d(_sections.combat_state_of(simulation)).get("active") is True:
        from app.apps.rpg.rules.combat.ways_out import how_it_stands

        lines.append(how_it_stands(simulation, ours="health" not in topics))  # "how is the fight going?"
    if "health" in topics:
        hp = _d(_d(player.get("resources")).get("hp"))
        conditions = [*health_words.told(simulation, _l(player.get("conditions")), clock(simulation)), *body_words(simulation)]
        lines.append(f"You have {int(hp.get('current') or 0)} of {int(hp.get('max') or 0)} health"
                     + (f"; you are {_and(conditions)}." if conditions else "."))
        for row in active_members(simulation):  # "how are we all doing?" was told of the hero alone
            hurt = [*health_words.told(simulation, _l(row.get("conditions")), clock(simulation)), *member_need_words(row)]
            if int(row.get("max_hp") or 0) > 0:
                lines.append(f"{_s(row.get('name'))} has {int(row.get('hp') or 0)} of {int(row['max_hp'])} health"
                             + (f" and is {_and(hurt)}." if hurt else "."))
    if "progress" in topics:
        lines.append(f"You are level {int(player.get('level') or 1)}, with {int(player.get('xp') or 0)} of "
                     f"{int(player.get('xp_to_next') or 100)} experience toward the next level.")
    points = int(player.get("unspent_points") or 0)
    if points > 0 and {"progress", "skills"} & set(topics):
        lines.append(f"{points} point{'s wait' if points != 1 else ' waits'} to be spent. {growth_hint(player)}")
        lines += [buys] if buys else []
    if "skills" in topics:
        kept = held_abilities.view(simulation)
        lines += [f"You are keeping {row['name']} going: {row['helps']}, for {row['minutes_left']} minutes more."
                  for row in [kept["sustained"]] if row]
        lines += [f"{row['name']} waits for your next check of its kind: {row['helps']}." for row in kept["readied"]]
    if "inventory" in topics:
        store = _d(_sections.inventory_state_of(player))

        items = [_d(item) for item in _l(store.get("items"))
                 if _d(item).get("name") and not is_ride_row(simulation, _d(item))]
        counts: dict[str, int] = {}  # by name: two rows of one thing ("Stim Patch, Stim Patch") are two of it
        for item in items:
            counts[_s(item["name"])] = counts.get(_s(item["name"]), 0) + _count(item)
        carried = ", ".join(f"{count} {name}" if count > 1 else name for name, count in counts.items())
        held = _s(_d(store.get("equipment")).get("main_hand"))
        in_hand = next((_s(item["name"]) for item in items if held and _s(item.get("item_id") or item.get("id")) == held), "")
        lines.append(f"You carry {carried or 'nothing'}{f', with the {in_hand} in hand' if in_hand else ''}; your purse holds "
                     f"{_coins(_d(store.get('currency') or player.get('currency')), simulation)}.")
        from app.apps.rpg.rules.combat import companion_arms
        from app.apps.rpg.rules.economy import credit, crime

        lines += companion_arms.hero_told(simulation)
        riding = rides_told(simulation)
        if market_trade.active(simulation) and (carrying.load(simulation) or riding):  # what a trader needs to know
            riding = [*riding, f"Your trade goods take up {carrying.load(simulation)} of the "
                               f"{carrying.capacity(simulation, market_trade.today(simulation))} you can move, by hand "
                               "and with the rides you have with you."]
        lines += [*riding, *credit.debts_told(simulation), *holdings.holdings_told(simulation),  # world-economy.md, 18, 19
                  *crime.law_told(simulation)]  # and 15
    if "quests" in topics:
        quests = _quests(simulation)
        if of := [quest for quest in quests if _quest_id(quest) in offers and quest.get("status") != "held"]:
            quests = [quest for quest in of if quest.get("status") == "active"]  # the one asked about, and no other
            lines += [_quest_told(simulation, quest) for quest in of]
        active = [f"{_s(quest.get('title'))} ({_s(quest.get('objective')).rstrip('.')}{_part_done(quest)})"
                  if quest.get("objective") else _s(quest.get("title"))
                  for quest in quests if quest.get("status") == "active"]
        available = [_s(quest.get("title")) for quest in quests if quest.get("status") == "available"]
        aside = [_s(quest.get("title")) for quest in quests if quest.get("status") == "inactive"]
        waiting = [_s(quest.get("title")) for quest in quests if quest.get("status") == "awaiting_chapter"]
        if not of:
            lines.append(f"Active quests: {'; '.join(active)}." if active else "You have no active quest.")
        elif active:
            lines.append(f"What is left to do: {'; '.join(active)}.")
            lines += _yours_to_say(simulation, quests)
        done = [_s(quest.get("title")) for quest in sorted(quests, key=lambda quest: _int(quest.get("ended_at_minute")))
                if quest.get("status") == "completed"]
        if done and not active:  # "where does that leave me?", asked of the quest just finished
            lines.append(f"The last you finished: {done[-1]}.")
        from app.apps.rpg.rules.quest.log import answers_told

        for quest in quests:  # a finished quest may have more in it (deep-quests.md, 3)
            told = answers_told(simulation, quest) if quest.get("status") in {"active", "completed"} else []
            lines += [f"There is more to {_s(quest.get('title'))}, finished as it is.", *told] if (
                told and quest.get("status") == "completed") else told
        lines += [line for quest in quests for line in _ways_on(simulation, quest)]
        lines += [*_whom_to_find(simulation, quests), *_where_they_live(simulation, quests), *_who_waits(simulation, quests)]
        now = routines.clock(simulation)
        lines += [f"{_s(quest.get('title'))}: {until[0].lower()}{until[1:]}" for quest in quests
                  if quest.get("status") == "active" and (until := due_told(quest, now))]
        if aside:
            lines.append(f"Set aside: {', '.join(aside)}.")
        if waiting:
            lines.append(f"Waiting for what comes next: {', '.join(waiting)}.")
        if available:
            lines.append(f"Quests you could take on: {', '.join(available)}.")
    if "skills" in topics:
        trained = [f"{_s(_d(row).get('name')) or skill.replace('_', ' ')} rank {int(_d(row).get('level') or 0)} "
                   f"({practice_words(_d(row))})"
                   for skill, row in _d(player.get("skills")).items()
                   if int(_d(row).get("xp") or 0) or int(_d(row).get("level") or 0) or practiced_to(_d(row))]
        lines.append(f"Your skills: {'; '.join(trained)}." if trained else "None of your skills has progressed yet.")
        if abilities:  # "What abilities have I got?" was told what more could be learned, never what they had
            lines.append(f"Your abilities: {', '.join(abilities)}.")
    if "standing" in topics:
        from app.apps.rpg.rules.economy import crime
        from app.apps.rpg.rules.intrigue.view import told as goes_as

        # "what does the law hold against me?" was told of the groups' regard alone: what it holds comes first
        by_law = [] if "inventory" in topics else crime.law_told(simulation)
        lines += by_law + goes_as(simulation) + _standings(simulation)  # "who am I to the people here?"
        if not by_law and "inventory" not in topics:
            lines += crime.law_clear(simulation)
    if "wares" in topics:
        lines += wares_here(simulation)
    elif {"food", "beds"} & set(topics):
        lines += [line for only in ("food", "beds") if only in topics for line in wares_here(simulation, only=only)]
    if "clothes" in topics:
        lines += clothes_here(simulation)
    if "property" in topics:
        lines += for_sale_here(simulation)
    if "offers" in topics:
        lines += offers_told(simulation, offers)
    if {"trade", "caravans"} & set(topics):
        lines += trade_told(simulation, caravans="trade" not in topics)
    if "goods" in topics:
        lines += trade_told(simulation, only=offers)
    if "rule" in topics:
        lines += rule_told(simulation)
    if "war" in topics:
        lines += war_told(simulation)
    if "petition" in topics:
        lines += petition_told(simulation, next(iter(offers), ""))
    if "sittings" in topics:
        lines += sittings_told(simulation, next(iter(offers), ""))
    if "shares" in topics:
        lines += shares_told(simulation)
    if "holdings" in topics:
        lines += holdings_told(simulation) or ["You own no place and no share in a trade."]
    if "news" in topics:
        lines += news_told(simulation)
    if {"sickness", "healers"} & set(topics):
        lines += sickness_told(simulation) if "sickness" in topics else healers_told(simulation)
    if "places" in topics:
        lines += places_told(simulation)
    if "doings" in topics:
        from app.apps.rpg.rules.undertakings.card import told as doings_told

        lines += doings_told(simulation)
    if "storyteller" in topics:
        lines.append("What you wish of the story is told to the storyteller itself: open Game Master at the top of the "
                     "screen and say it there.")
    if "settings" in topics:
        lines.append("How hard checks and fights are, hunger, prices, the pace of time and the other rules of play are "
                     "yours to change at any time: open Settings in the menu at the top of the screen.")
    if "stay" in topics:
        from app.apps.rpg.rules.crime.court_card import stay_told

        lines += stay_told(simulation) or ["Nobody holds you, and no hearing is set for you."]
    if "boards" in topics:
        from app.apps.rpg.rules.brokers.view import told_boards

        lines += told_boards(simulation)
    if "undo" in topics:
        lines.append("A turn is taken back with \u201cUndo last turn\u201d, beside the box you write in; "
                     "\u201cSave points\u201d goes back to a moment you kept.")
    return RequestOutcome(lines=lines, minutes=0)


def _standings(simulation: Mapping[str, Any]) -> list[str]:
    """How the world's groups regard the hero, best first, and how those of the hero's own creed do where they are."""
    from app.apps.rpg.rules.brokers.view import told_standing

    world = _d(_sections.world_model_of(simulation))
    groups = _d(world.get("groups"))
    rows = sorted(((int(value), _s(_d(groups.get(group)).get("name"))) for group, value
                   in _d(_sections.group_standing_of(simulation)).items() if _d(groups.get(group)).get("name")),
                  key=lambda row: (-row[0], row[1]))
    by_band: dict[str, list[str]] = {}
    for value, name in rows:
        by_band.setdefault(standing_band(value), []).append(name)
    told = [f"{band}: {', '.join(names)}" for band, names in by_band.items() if band != "neutral"]
    lines = [f"How they regard you: {'; '.join(told)}." if told
             else "No group holds you in any special regard, good or bad."]
    lines += own_offices(simulation) + talk_of_you(simulation) + told_standing(simulation)
    creed_id = belief.hero_creed(simulation)
    if creed_id:
        here = travel.nearest_settlement(simulation, hero_location(simulation))[0]
        name = _s(_d(creeds.creed(simulation, creed_id)).get("name")) or creed_id
        lines.append(f"Among those of your own creed here ({name}), you are "
                     f"{standing(simulation, creed_id, here, today(simulation))}.")
    return lines


__all__ = ["RequestOutcome", "accept_quest", "manage_quest", "practise", "status"]
