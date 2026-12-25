"""Taking, reporting, collecting and withdrawal (guilds-and-fixers.md, section 8).

Untaken jobs live only on boards. Taking one through a broker is all or nothing: the opportunity still open, the
hero allowed (membership or an open job, the grade, no rival's refusal, at the broker, room for another job, the
source's own conditions), the claim, then the quest made by the source's own builder under its own id,
``broker:<opportunity id>``, with a ``broker`` block, offered by the keeper (a client for their own work) and active
at once. Only authored, master and pressure jobs wait for the hero's report.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import (
    BoardLapsed,
    BrokerReportRequested,
    JobEnded,
    JobTaken,
    JobWithdrawn,
    OwedCollected,
    PurseChanged,
    QuestOffered,
    QuestStatusChanged,
    StateChange,
)
from app.apps.rpg.rules.brokers import ladder as L
from app.apps.rpg.rules.brokers import members as M
from app.apps.rpg.rules.brokers import opportunities as O
from app.apps.rpg.rules.brokers import state as S
from app.apps.rpg.rules.brokers import world as W
from app.apps.rpg.rules.dice import check_label

REPORTED = ("authored", "master", "pressure")  # the sources whose last step is the broker's report (section 8)
PAY_BASE_MEALS = 30


def quest_id_for(opportunity_id: str) -> str:
    """Every quest made through a broker has its own id (section 8): opaque, the opportunity's id as it stands."""
    return f"broker:{opportunity_id}"


def pay_meals(index: int) -> int:
    """The pay formula (section 7): ``30 * 16**i // 10**i`` meals at grade index ``i``."""
    return PAY_BASE_MEALS * 16 ** max(0, index) // 10 ** max(0, index)


def job_grade(row: Mapping[str, Any], opportunity: Mapping[str, Any]) -> int:
    """A job's grade: the ladder applied to the opportunity's level; an authored job's own (section 7)."""
    facts = _d(opportunity.get("facts"))
    if opportunity.get("source") in {"authored", "story"} and _s(facts.get("grade") or opportunity.get("grade")):
        found = L.index_of(row, _s(facts.get("grade") or opportunity.get("grade")))
        if found >= 0:
            return found
    return L.level_index(row, int(opportunity.get("level") or 1))


def _template(row: Mapping[str, Any], template_id: str) -> dict[str, Any]:
    return next((_d(job) for job in _l(row.get("jobs")) if _s(_d(job).get("id")) == template_id), {})


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or npc_id


def plain_title(simulation: Mapping[str, Any], row: Mapping[str, Any], opportunity: Mapping[str, Any]) -> str:
    """A job's facts in plain words, until its words are written (section 7)."""
    facts = _d(opportunity.get("facts"))
    source = _s(opportunity.get("source"))
    label = W.source_word(row, source)
    if source == "authored":
        return _s(_template(row, _s(facts.get("template"))).get("title")) or label
    if source == "pressure":
        return f"{label.capitalize()}: {_s(facts.get('title'))} ({_s(facts.get('hunted'))})"
    if source == "master":
        return f"{label.capitalize()}: {_s(facts.get('name'))}"
    if source == "shortage":
        return f"{label.capitalize()}: {_s(facts.get('group'))} wanted in {_place(simulation, _s(facts.get('market')))}"
    if source == "haul":
        return f"{label.capitalize()}: {_s(facts.get('name'))} to {_place(simulation, _s(facts.get('destination')))}"
    if source == "wanted":
        return f"{label.capitalize()}: {_s(facts.get('name'))}"
    if source == "person":
        return f"{label.capitalize()} from {_s(facts.get('name'))}: {_s(facts.get('summary'))}"
    if source == "story":
        return _s(_d(facts.get("draft") or opportunity.get("draft")).get("title")) or label
    return label


def _place(simulation: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("name")) or place_id


def title_of(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any]) -> str:
    words = _d(job.get("words"))
    if _s(words.get("title")):
        return _s(words["title"])
    return plain_title(simulation, row, S.opportunity(simulation, _s(job.get("opportunity_id"))))


def listing_named(simulation: Mapping[str, Any], name: str) -> str:
    """What to say when the hero accepts, as a quest, a job still on a board ("" when ``name`` names none)."""
    for row in W.brokers(simulation):
        for job_id, job in S.listings(simulation, _s(row.get("id"))).items():
            if name in {job_id, _s(job.get("opportunity_id")), quest_id_for(_s(job.get("opportunity_id")))}:
                return (f"That {W.word(row, 'job')} is on the {W.word(row, 'board')} of {W.name(row)}: take it "
                        "there first.")
    return ""


def held(simulation: Mapping[str, Any], broker_id: str) -> int:
    return len(S.running_jobs(simulation, broker_id))


def _client(simulation: Mapping[str, Any], settlement: str, pattern: Any) -> str:
    """A person of a settlement whose work fits (a trader for goods), by id; "" for none."""
    world = _d(_sections.world_model_of(simulation))
    for npc_id, person in sorted(_d(world.get("npcs")).items()):
        person = _d(person)
        if person.get("dead") is True or W.settlement_of(world, _s(person.get("location_id"))) != settlement:
            continue
        from app.apps.rpg.rules.occupation import role_of

        if pattern.search(role_of(simulation, str(npc_id))):  # their work as it is now (undertakings.md, 3)
            return str(npc_id)
    return ""


def _reward(copper: int) -> dict[str, Any]:
    return {"currency": {"copper": max(0, int(copper))}}


def _condition(condition: Mapping[str, Any]) -> dict[str, Any]:
    """An authored condition (``kind``/``subject``) as a quest step reads it."""
    kind, subject = _s(condition.get("kind")), _s(condition.get("subject"))
    out: dict[str, Any] = {kind: subject}
    if kind in {"defeat", "hold"}:
        out["count"] = max(1, int(condition.get("count") or 1))
    if kind == "fact":
        out["value"] = condition.get("value", True)
    if kind in {"check", "give"} and _s(condition.get("target")):
        out["target"] = _s(condition["target"])
    if kind == "talk" and condition.get("about"):
        out["about"] = list(condition["about"])
    return out


_STEP_SUMMARIES = {"reach": "Go to {}", "defeat": "Defeat {}", "hold": "Get {}", "fact": "See it done",
          "talk": "Speak with {}", "give": "Hand over {}"}


_CHECK_SUMMARIES = {"sneak": "Get in and look unseen", "notice": "Watch who comes and goes", "search": "Search the place",
                    "persuade": "Talk {} round", "intimidate": "Frighten {} off", "deceive": "Have {} believe you"}


def _summary(simulation: Mapping[str, Any], condition: Mapping[str, Any], *, place: str = "") -> str:
    kind, subject = _s(condition.get("kind")), _s(condition.get("subject"))
    if kind == "check":
        said = _CHECK_SUMMARIES.get(subject, check_label(subject))
        whom = _name(simulation, _s(condition.get("target"))) if condition.get("target") else "them"
        return said.format(whom) + (f" at {_place(simulation, place)}" if place else "")
    if kind == "defeat":  # the creature by its name, and how many, as a pressure's hunt says it
        from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
        from app.apps.rpg.rules.pressures import plural

        creature = _s(_d(campaign_creature_definition(simulation, subject)).get("name"))
        count = max(1, int(condition.get("count") or 1))
        if creature:
            return f"Defeat {creature}" if count == 1 else f"Defeat {count} {plural(creature)}"
    world = _d(_sections.world_model_of(simulation))
    name = (_s(_d(_d(world.get("locations")).get(subject)).get("name")) or _s(_d(_d(world.get("npcs")).get(subject))
                                                                             .get("name")) or subject.rsplit(":", 1)[-1]
            .replace("-", " "))
    return _STEP_SUMMARIES.get(kind, "Do it").format(name)


def report_step(row: Mapping[str, Any], job_id: str) -> dict[str, Any]:
    keeper = W.word(row, "keeper")
    return {"id": "report", "summary": f"{W.word(row, 'report').capitalize()} to the {keeper} of {W.name(row)}",
            "all_of": [{"report": _s(row.get("id")), "job": job_id}]}


def build(simulation: Mapping[str, Any], row: Mapping[str, Any], opportunity: Mapping[str, Any], job_id: str,
          quest_id: str, keeper: str) -> tuple[dict[str, Any], str] | str:
    """The quest a job makes, by its source's own builder, and who offers it; a refusal's reason when it can't."""
    from app.apps.rpg.rules import pressures
    from app.apps.rpg.rules.economy.livelihood import bounty_payer, payer_for_place

    facts = _d(opportunity.get("facts"))
    source = _s(opportunity.get("source"))
    index = job_grade(row, opportunity)
    meal = M.meal(simulation)
    now = M._minute(simulation)
    title = plain_title(simulation, row, opportunity)
    base: dict[str, Any] = {"id": quest_id, "quest_id": quest_id, "title": title, "status": "available", "tier": "side",
                            "rewards": [], "locations": [], "visited_locations": [], "offered_at_minute": now}
    if source == "authored":
        template = _template(row, _s(facts.get("template")))
        if not template:
            return "That job is no longer on offer."
        steps, place = [], ""
        for index_, condition in enumerate(map(_d, _l(template.get("conditions")))):
            # A check is passed where the job sent the hero, not wherever they stand when they next try one.
            here = place if condition.get("kind") == "check" else ""
            steps.append({"id": f"step-{index_}", "summary": _summary(simulation, condition, place=here),
                          "all_of": [*([{"reach": here}] if here else []), _condition(condition)]})
            place = _s(condition.get("subject")) if condition.get("kind") == "reach" else place
        if template.get("report") is not False:
            steps.append(report_step(row, job_id))
        pay = 0 if template.get("test") else (int(template.get("pay") or 0) or pay_meals(index)) * meal
        payer = _s(template.get("payer"))
        quest = {**base, "title": _s(template.get("title")) or title, "hook": _s(template.get("notice")),
                 "objective": steps[0]["summary"], "steps": steps, "giver_id": keeper, "reward": _reward(pay),
                 **({"payer": payer} if payer else {}),
                 **({"deadline_hours": int(template["deadline_hours"])} if template.get("deadline_hours") else {})}
        return quest, keeper
    if source == "pressure":
        payer, can_pay = bounty_payer(simulation, keeper, pressures.PRESSURE_QUEST_REWARD)
        if not can_pay:
            return "There is no coin to pay that hunt now."
        steps = pressures.hunt_steps(facts, report_step(row, job_id))
        quest = {**base, "title": _s(facts.get("title")) or title, "hook": _s(facts.get("summary")),
                 "objective": steps[0]["summary"], "steps": steps, "giver_id": keeper,
                 "reward": _reward(pressures.PRESSURE_QUEST_REWARD),  # stored: what a short payer owes (section 10)
                 "pressure_id": _s(facts.get("pressure_id")), "source": "pressure", **({"payer": payer} if payer else {})}
        return quest, keeper
    if source == "master":
        pay = pay_meals(index) * meal
        # A broker with no rooms of their own (one reached by message) has their keeper's (a playtest's campaign, its
        # book listing the hunt for a region's master, opened no more: a server error on every read of it).
        people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
        place = _s(next(iter(_l(row.get("location_ids"))), "") or _d(people.get(keeper)).get("location_id"))
        payer, _ = payer_for_place(simulation, place, pay)
        steps = [{"id": "hunt", "summary": f"Defeat {_s(facts.get('name'))}",
                  "all_of": [{"defeat": _s(facts.get("creature_id")), "count": 1}]}, report_step(row, job_id)]
        quest = {**base, "hook": f"The master of these parts: {_s(facts.get('name'))}.", "objective": steps[0]["summary"],
                 "steps": steps, "giver_id": keeper, "reward": _reward(pay), **({"payer": payer} if payer else {})}
        return quest, keeper
    if source == "shortage":
        from app.apps.rpg.rules.economy import story

        client = story.shortage_giver(simulation, _s(facts.get("group")), _people_of(simulation, _s(facts.get("market"))))
        if not client:
            return "There is no one there to hand the goods to."
        return {**story.shortage_quest(simulation, {**facts, "opportunity_id": opportunity.get("id")}, client,
                                       quest_id), "offered_at_minute": now}, client
    if source == "haul":
        from app.apps.rpg.rules.economy import hauling

        client = _client(simulation, _s(facts.get("market")), hauling._GIVERS) or keeper
        return {**hauling.haul_quest(simulation, {**facts, "opportunity_id": opportunity.get("id")}, client,
                                     quest_id), "offered_at_minute": now}, client
    if source == "wanted":
        npc_id = _s(facts.get("npc_id"))
        steps = [{"id": "bring", "summary": f"Bring {_s(facts.get('name'))} to the law",
                  "all_of": [{"deliver_person": npc_id}]}]
        return {**base, "hook": f"{_s(facts.get('name'))} is wanted.", "objective": steps[0]["summary"],
                "steps": steps, "offered_by": keeper}, keeper
    if source == "person":
        client = _s(facts.get("npc_id"))
        done_when = _d(facts.get("done_when"))
        condition = _condition(done_when)
        # What to do is said ("Defeat 2 Scrubber Drones"), beside what they want of it ("Keep the bunkhouse off every
        # map"); a fact's step has no words of its own, so theirs are the step.
        wish = _s(facts.get("summary"))
        doing = wish if wish and done_when.get("kind") == "fact" else _summary(simulation, done_when)
        steps = [{"id": "do", "summary": doing, "all_of": [condition]},
                 {"id": "hand-over", "summary": f"Tell {_name(simulation, client)} it is done",
                  "all_of": [{"talk": client}]}]
        payer = _s(facts.get("payer"))
        hook = wish if not wish or wish.casefold() == doing.casefold() else f"{wish.rstrip('.')}. {doing}."
        return {**base, "hook": hook, "objective": steps[0]["summary"], "steps": steps,
                "giver_id": client, "reward": _reward(int(facts.get("pay") or 0)),
                **({"payer": payer} if payer else {})}, client
    return "That work can't be taken here."


def offer_of(simulation: Mapping[str, Any], row: Mapping[str, Any], job: Mapping[str, Any]) -> tuple[str, str]:
    """What a listing asks and what it pays, in words, as its board says them: its written notice, else its source's
    own; its pay, with the broker's cut (section 10). "" for what its source does not say before it is taken."""
    from app.apps.rpg.rules.brokers.money import cut_percent
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.interactions.gear_items import copper_of

    opportunity = S.opportunity(simulation, _s(job.get("opportunity_id")))
    facts = _d(opportunity.get("facts"))
    keeper = W.keeper_here(simulation, row) or next(iter(W.keepers(row)), "")
    built = build(simulation, row, opportunity, "", "", keeper) if opportunity else ""
    quest = built[0] if isinstance(built, tuple) else _d(facts.get("draft") or opportunity.get("draft"))
    notice = _s(_d(job.get("words")).get("notice")) or _s(quest.get("hook"))
    paid = copper_of(_d(quest.get("reward")).get("currency"))
    if not paid:
        return notice, ""
    kept = cut_percent(row, {**job, "test": facts.get("test") is True,
                             "open": not S.is_member(simulation, _s(row.get("id")))})
    return notice, coins(paid, simulation) + (f", less a cut of {kept}%" if kept else "")


def _people_of(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    world = _d(_sections.world_model_of(simulation))
    return [str(npc) for npc, person in sorted(_d(world.get("npcs")).items())
            if _d(person).get("dead") is not True and W.settlement_of(world, _s(_d(person).get("location_id"))) == settlement]


def take(simulation: Mapping[str, Any], broker_id: str, job_id: str,
         document: Mapping[str, Any] | None = None) -> M.Done:
    """Taking a job through a broker, in one resolution, all or nothing (section 8). ``document``: the campaign, for
    a story's fold (its check reads the whole campaign)."""
    from app.apps.rpg.rules.intrigue.quests import taken_in
    from app.apps.rpg.rules.intrigue.reading import whom_of
    from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES, _active_stories, _quests

    row = W.broker(simulation, broker_id)
    job = S.listings(simulation, broker_id).get(job_id)
    if not row or not job:
        return M.refused("There is no such job on offer.")
    word, title = W.word(row, "job"), W.name(row)
    opportunity_id = _s(job.get("opportunity_id"))
    opportunity = S.opportunity(simulation, opportunity_id)
    if not opportunity or opportunity.get("state") != B.OPEN or job.get("taken"):
        return M.refused(f"That {word} has been taken.")
    index = job_grade(row, opportunity)
    stranger = W.stranger_to(simulation, row)  # open work is a stranger's to take, whoever they are under the hood
    member = S.is_member(simulation, broker_id) and not stranger
    if stranger and not (row.get("open_jobs") is not False and index == 0):
        return M.refused(stranger)
    if not member and not (row.get("open_jobs") is not False and index == 0):
        asks = M.joining_asks(simulation, row)
        return M.refused(f"Only those {W.word(row, 'member')} with {title} may take that {word}." + (
            f" To {W.word(row, 'join')} them you still need {' and '.join(asks)}." if asks else
            f" You could {W.word(row, 'join')} them now."))
    if member and not L.may_take(simulation, row, index):
        return M.refused(f"That {word} is beyond your {W.word(row, 'grade')}.")
    if not member and not stranger and M.rival_holding(simulation, row):
        return M.refused(f"{title} won't give work to one of its rivals.")
    if not stranger and (S.expelled(simulation, broker_id, M.today(simulation))
                         or S.record(simulation, broker_id).get(B.FOR_GOOD)):
        return M.refused(f"{title} won't deal with you.")
    if not W.at_post(simulation, row):
        return M.refused(f"You need to be at the {W.word(row, 'board')} of {title} to take that.")
    hero = L.hero_index(simulation, row)
    if held(simulation, broker_id) >= (L.can_hold(hero) if member else 1):
        return M.refused(f"You hold as many {W.word(row, 'jobs')} from {title} as your {W.word(row, 'grade')} allows.")
    if opportunity.get("source") == "story" and _active_stories(_quests(simulation)) >= MAX_ACTIVE_STORIES:
        from app.apps.rpg.rules.player.requests import _STORY_LIMIT

        return M.refused(_STORY_LIMIT)
    keeper = W.keeper_here(simulation, row) or next(iter(W.keepers(row)), "")
    quest_id = quest_id_for(opportunity_id)
    claimed = O.claim(simulation, opportunity_id, route="broker", quest_id=quest_id, broker_id=broker_id)
    if isinstance(claimed, str):
        return M.refused(claimed)
    source = _s(opportunity.get("source"))
    facts = _d(opportunity.get("facts"))
    # A keeper who knows a member under the hood and hasn't shown it gives the work as to anybody: the giver hears of
    # whoever was seen taking it, and it counts for no standing with the broker (stealth-and-intrigue.md, 16).
    as_anybody = not member or whom_of(simulation, W.keeper_here(simulation, row)).knew
    test = not (stranger or member and as_anybody) and (bool(facts.get("test")) or (
        source in {"master", "pressure"} and member
        and L.test_due(simulation, row, M.today(simulation)) == L.grade_id(row, index)))
    grade = L.grade_id(row, index)
    block = {"broker_id": broker_id, "job_id": job_id, "grade": grade, "source": source,
             "quiet": facts.get("quiet") is True, "open": as_anybody, "test": test}
    if source == "story":
        from app.apps.rpg.rules.brokers.stories import claim_story

        made = claim_story(document if document is not None else {"simulation_state": dict(simulation)}, row,
                           opportunity, quest_id, keeper, block)
        if isinstance(made, str):  # a refused fold refuses the claim and the story is gone (section 7)
            return M.Done([BoardLapsed(broker_id=broker_id, job_ids=[job_id], day=M.today(simulation),
                                       gone=[opportunity_id])], [made])
        quest_changes = made
        client = keeper
    else:
        built = build(simulation, row, opportunity, job_id, quest_id, keeper)
        if isinstance(built, str):
            return M.refused(built)
        quest, client = built
        quest = {**quest, "broker": {**block, "client": client}, "opportunity_id": opportunity_id}
        quest_changes = [QuestOffered(quest_id=quest_id, npc_id=client or keeper, quest=quest),
                         QuestStatusChanged(quest_id=quest_id, status="active",
                                            # open work is for whoever takes it: how the hero went to whoever gave it
                                            look={} if not as_anybody else taken_in(simulation, client or keeper))]
    extra: list[StateChange] = []
    said = []
    if source == "haul":
        from app.apps.rpg.rules.economy.hauling import taken

        extra, why = taken(simulation, quest)
        if not extra:
            return M.refused(why)
        said.append(why)
    taken_row = JobTaken(broker_id=broker_id, job_id=job_id, opportunity_id=opportunity_id, quest_id=quest_id,
                         hero_grade=L.grade_id(row, max(0, hero)) if not as_anybody else "", grade=grade, source=source,
                         minute=M._minute(simulation), test=test, open=as_anybody, quiet=facts.get("quiet") is True)
    lines = [f"You take the {word} from {title}: {title_of(simulation, row, job)}.", *said]
    return M.Done([*claimed, *quest_changes, taken_row, *extra], [*lines, *_by_message(simulation, row)])


def _by_message(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """Said when a broker is dealt with from afar: "You report back to Nell Kessick's book." let the narrator seat its
    keeper, with a ledger, in a street they were nowhere near."""
    if W.channel(row) != "message":
        return []
    from app.apps.rpg.rules import routines

    at, present = routines.present_now(simulation)
    if at == routines.hero_location(simulation) and any(npc in present for npc in W.keepers(row)):
        return []
    return [f"It goes by message: the {W.word(row, 'keeper')} isn't here."]


def reportable(simulation: Mapping[str, Any], broker_id: str) -> list[str]:
    """The jobs through a broker whose quests wait on the report now (their current step has it)."""
    out = []
    for job_id, job in S.running_jobs(simulation, broker_id):
        quest = S.quest_of(simulation, _s(job.get("quest_id")))
        steps = _l(quest.get("steps"))
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        if stage < len(steps) and any(_d(condition).get("report") for condition in
                                      _l(_d(steps[stage]).get("all_of"))):
            out.append(job_id)
    return out


def report(simulation: Mapping[str, Any], broker_id: str, job_id: str) -> M.Done:
    row = W.broker(simulation, broker_id)
    if job_id not in reportable(simulation, broker_id):
        return M.refused("There is nothing to report on that yet.")
    if W.channel(row) != "message" and not W.keeper_here(simulation, row):
        return M.refused(f"The {W.word(row, 'keeper')} of {W.name(row)} isn't here to hear it.")
    return M.Done([BrokerReportRequested(broker_id=broker_id, job_id=job_id)],
                  [f"You {W.word(row, 'report')} to {W.name(row)}.", *_by_message(simulation, row)])


def owed(simulation: Mapping[str, Any], broker_id: str) -> list[str]:
    return [job_id for job_id, job in sorted(S.taken(simulation).items())
            if job.get("broker_id") == broker_id and int(job.get("owed") or 0) > 0]


def collect(simulation: Mapping[str, Any], broker_id: str, job_id: str) -> M.Done:
    """What a broke payer owed, collected later at a keeper: what it holds now, less the cut (section 10)."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.brokers.money import cut_of
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins

    row = W.broker(simulation, broker_id)
    job = S.taken(simulation).get(job_id) or {}
    due = int(job.get("owed") or 0)
    if not due:
        return M.refused("Nothing is owed on that.")
    if W.channel(row) != "message" and not W.keeper_here(simulation, row):
        return M.refused(f"The {W.word(row, 'keeper')} of {W.name(row)} isn't here.")
    quest = S.quest_of(simulation, _s(job.get("quest_id")))
    payer = _s(quest.get("payer"))
    book = market_trade.book_of(simulation)
    paid = min(due, _book.cash_of(book, payer)) if payer and _book.part_of(book, payer) else 0
    if paid <= 0:
        return M.refused("There is still no coin to pay what is owed.")
    cut = cut_of(simulation, row, job, paid)
    changes: list[StateChange] = [PurseChanged(delta_copper=paid, reason="owed pay collected", counterparty=payer,
                                               quest_id=_s(job.get("quest_id"))),
                                  OwedCollected(broker_id=broker_id, job_id=job_id, amount=paid)]
    if cut:
        changes.insert(1, PurseChanged(delta_copper=-cut, reason=f"{W.name(row)}'s cut",
                                       counterparty=M.reserve_account(simulation, broker_id),
                                       quest_id=_s(job.get("quest_id"))))
    return M.Done(changes, [f"You collect {coins(paid - cut, simulation)} of what was owed"
                            + (f" ({W.name(row)} keeps {coins(cut, simulation)})." if cut else ".")])


def withdraw(simulation: Mapping[str, Any], job_id: str, job: Mapping[str, Any], why: str) -> list[StateChange]:
    """A job withdrawn by a fall or an expulsion (Q-311): the quest failed, its giver's regard once, its end recorded,
    and a haul's surety forfeit on the same turn (section 8)."""
    from app.apps.rpg.rules.economy.hauling import forfeited
    from app.apps.rpg.rules.quest.progress import giver_failed

    quest = S.quest_of(simulation, _s(job.get("quest_id")))
    broker_id = _s(job.get("broker_id"))
    return [JobWithdrawn(broker_id=broker_id, job_id=job_id, why="expelled" if why == "expelled" else "fell"),
            JobEnded(broker_id=broker_id, job_id=job_id, outcome="withdrawn", ended_at_minute=M._minute(simulation)),
            QuestStatusChanged(quest_id=_s(job.get("quest_id")), status="failed"),
            *giver_failed(simulation, quest, "withdrawn"),
            *(forfeited(simulation, quest) if isinstance(quest.get("haul"), Mapping) else [])]


__all__ = ["REPORTED", "build", "collect", "held", "job_grade", "listing_named", "offer_of", "owed", "pay_meals", "plain_title",
           "quest_id_for", "report", "report_step", "reportable", "take", "title_of", "withdraw"]
