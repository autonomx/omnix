"""Opportunities: one piece of work the world offers, with a stable identity (guilds-and-fixers.md, section 7).

A job is an opportunity's listing on one broker's board; a trader's in-person offer is its other door. One function,
``claim``, takes an opportunity by any route, and the first claim closes every listing and offer of it. Each source's
``open_`` half finds the work that exists in a settlement on a given day, with every check its rule makes except the
hero's presence; the in-person offers keep their own rules and register what they offer. Limits count the registry
and quest rows, each opportunity once.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import OpportunityClaimed, QuestArchived, QuestStatusChanged, StateChange
from app.apps.rpg.rules.brokers import state as S
from app.apps.rpg.rules.brokers import world as W

LIVE = frozenset({B.OPEN, B.CLAIMED})
_OPEN_ROWS = frozenset({"available", "active", "inactive", "awaiting_chapter"})
# How long a listing lasts by source, in days (section 7); haul and shortage by their own expiry, a pressure and a
# hireable goal while they hold.
LAPSE_DAYS = {"master": 14, "story": 14, "authored": 7, "haul": 1, "shortage": 1, "wanted": 14, "pressure": 14,
              "person": 14}


def subject_of(source: str, *parts: str) -> str:
    return ":".join(("goal" if source == "person" else source, *parts))


def opportunity_id(subject: str, number: int | str) -> str:
    return f"{subject}:{number}"


def live_subjects(simulation: Mapping[str, Any]) -> set[str]:
    """The subjects with an opportunity open or claimed (each opportunity counted once, whatever its doors)."""
    return {_s(row.get("subject")) for row in S.opportunities(simulation).values() if row.get("state") in LIVE}


def next_number(simulation: Mapping[str, Any], subject: str) -> int:
    return S.counter(simulation, subject) + 1


def open_rows_of(simulation: Mapping[str, Any], source: str) -> list[dict[str, Any]]:
    """The quest rows of a source still open, an opportunity's row counted once with its registry entry."""
    registry = S.opportunities(simulation)
    rows = []
    for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        row = _d(row)
        if _s(row.get("source")) != source or _s(row.get("status")) not in _OPEN_ROWS:
            continue
        if _s(row.get("opportunity_id")) in registry and registry[_s(row["opportunity_id"])].get("state") in LIVE:
            continue  # its registry entry counts it
        rows.append(row)
    return rows


def live_of(simulation: Mapping[str, Any], source: str) -> list[dict[str, Any]]:
    return [row for row in S.opportunities(simulation).values() if row.get("source") == source
            and row.get("state") in LIVE]


def claim(simulation: Mapping[str, Any], opportunity_id: str, *, route: str, quest_id: str,
          broker_id: str = "") -> list[StateChange] | str:
    """The one way an opportunity is taken (section 7): its claim, and a trader's pending offer of it set ``expired``
    and archived when a board claims it. A refusal's reason when it is no longer open."""
    row = S.opportunity(simulation, opportunity_id)
    if not row:
        return "That work is no longer on offer."
    if row.get("state") != B.OPEN:
        return "Someone has already taken that work."
    changes: list[StateChange] = [OpportunityClaimed(opportunity_id=opportunity_id, route=route, broker_id=broker_id,
                                                     quest_id=quest_id)]
    offered = _s(row.get("offered_quest_id"))
    if route == "broker" and offered and offered != quest_id:
        pending = S.quest_of(simulation, offered)
        if _s(pending.get("status")) == "available":
            changes += [QuestStatusChanged(quest_id=offered, status="expired"), QuestArchived(quest_id=offered)]
    return changes


# --- the sources' open halves (section 7) ---------------------------------------------------------------------------


def _opportunity(source: str, subject: str, number: int, level: int, settlement: str, day: int, facts: Mapping[str, Any],
                 *, lapses: int | None = None, region: str = "") -> dict[str, Any]:
    return {"id": opportunity_id(subject, number), "source": source, "subject": subject, "number": number,
            "level": max(1, int(level)), "settlement": settlement, "region": region, "day": day,
            "lapses": day + LAPSE_DAYS.get(source, 7) if lapses is None else lapses, "facts": dict(facts)}


def open_authored(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A broker's authored job templates (section 7): one opportunity per template at a time; a test template only
    while its grade's promotion waits on its test (or, for joining, to a non-member)."""
    from app.apps.rpg.rules.brokers import ladder as L

    broker_id = _s(row.get("id"))
    live = live_subjects(simulation)
    out = []
    member = S.is_member(simulation, broker_id)
    due = L.test_due(simulation, row, day) if member else ""
    for template in map(_d, _l(row.get("jobs"))):
        grade = _s(template.get("grade"))
        if template.get("test") is True:
            joining = not member and _d(row.get("joining")).get("test") and L.index_of(row, grade) == 0
            if grade != due and not joining:
                continue
        subject = subject_of("authored", broker_id, _s(template.get("id")))
        if subject in live:
            continue
        level = int(_d(W.grades(row)[max(0, L.index_of(row, grade))]).get("level") or 1)
        out.append(_opportunity("authored", subject, next_number(simulation, subject), level,
                                W.home_settlement(simulation, row), day,
                                {"template": _s(template.get("id")), "broker_id": broker_id, "grade": grade,
                                 "test": template.get("test") is True, "quiet": template.get("quiet") is True,
                                 "title": _s(template.get("title"))},
                                lapses=day + int(template.get("lapse_days") or LAPSE_DAYS["authored"])))
    return out


def open_pressures(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A pressure's hunt in a served region (``pressures.open_hunts``: one hunt open in the whole world)."""
    from app.apps.rpg.rules import pressures

    regions = set(W.served_regions(simulation, row))
    out: list[dict[str, Any]] = []
    for hunt in pressures.open_hunts(simulation, day):
        if hunt["region"] not in regions or out:  # one hunt open in the whole world: the first served
            continue
        subject = subject_of("pressure", hunt["pressure_id"])
        number = max(next_number(simulation, subject), hunt["number"])
        out.append(_opportunity("pressure", subject, number, hunt["level"], W.home_settlement(simulation, row), day,
                                {key: hunt[key] for key in ("pressure_id", "creature_id", "count", "title", "summary",
                                                            "hunted", "ease")}, region=hunt["region"]))
    return out


def creature_level(simulation: Mapping[str, Any], creature_id: str) -> int:
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    creature = _d(campaign_creature_definition(simulation, creature_id))
    levels = _d(creature.get("levels"))
    high = levels.get("high") if isinstance(levels.get("high"), int) else None
    return int(high or creature.get("level") or 1)


def open_masters(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A served region's master, not beaten (``ecology.master_beaten``): a master is beaten once, for good."""
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
    from app.apps.rpg.rules.ecology import master_beaten

    world = _d(_sections.world_model_of(simulation))
    live = live_subjects(simulation)
    out = []
    for region in W.served_regions(simulation, row):
        play = _d(_d(world.get("region_play")).get(region))
        creature_id = _s(_d(play.get("master")).get("creature"))
        if not creature_id or master_beaten(simulation, creature_id):
            continue
        subject = subject_of("master", creature_id)
        if subject in live:  # beaten is for good (``master_beaten``); a withdrawn one is offered again, numbered on
            continue
        creature = _d(campaign_creature_definition(simulation, creature_id))
        danger = _d(play.get("danger"))
        level = creature_level(simulation, creature_id) if creature else int(danger.get("high") or 1)
        if not creature and not danger:
            continue
        out.append(_opportunity("master", subject, next_number(simulation, subject), level, W.home_settlement(simulation, row), day,
                                {"creature_id": creature_id, "name": _s(creature.get("name")) or creature_id},
                                region=region))
    return out


def market_settlements(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The served settlements that keep a market."""
    from app.apps.rpg.rules.economy import market_trade

    places = _d(market_trade.model_of(simulation).get("settlements"))
    return [settlement for settlement in W.served(simulation, row) if settlement in places]


def open_shortages(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy import story

    if not market_trade.active(simulation):
        return []
    out = []
    for market in market_settlements(simulation, row):
        asked = story.open_shortage(simulation, market, day)
        if not asked:
            continue
        subject = subject_of("shortage", market, asked["group"])
        # an open one keeps its id (one opportunity, two doors), so it is never registered twice
        out.append({**_opportunity("shortage", subject, day, 1, market, day, asked, lapses=day + 1),
                    "id": _s(asked.get("opportunity_id")) or f"shortage:{market}:{asked['group']}:{day}"})
    return out


def open_hauls(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A haul is listed only by a board in the seller's settlement: the cargo is loaded at taking (section 7)."""
    from app.apps.rpg.rules.economy import hauling, market_trade

    if not market_trade.active(simulation) or W.channel(row) == "message":
        return []
    world = _d(_sections.world_model_of(simulation))
    homes = {W.settlement_of(world, _s(place)) for place in _l(row.get("location_ids"))} - {""}
    out = []
    for market in sorted(homes):
        load = hauling.open_haul(simulation, market, day)
        if not load:
            continue
        subject = subject_of("haul", market, load["group"])
        # its grade from the road's days: a long road is harder work
        level = int(_d(W.grades(row)[min(len(W.grades(row)) - 1, max(0, int(load["days"]) - 1))]).get("level") or 1)
        out.append({**_opportunity("haul", subject, day, level, market, day, load, lapses=day + 1),
                    "id": _s(load.get("opportunity_id")) or f"haul:{market}:{load['destination']}:{load['group']}:{day}"})
    return out


def open_wanted(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A wanted person of a law in the served settlements (crime-and-law.md, 14)."""
    from app.apps.rpg.rules.crime import law as crime_law, wanted

    world = _d(_sections.world_model_of(simulation))
    served = set(W.served(simulation, row))
    live = live_subjects(simulation)
    out = []
    for npc_id in wanted.wanted(simulation):
        terms = wanted.terms(simulation, npc_id)
        places = {W.settlement_of(world, _s(watch.get("location_id"))) for watch in crime_law.rows(world)
                  if crime_law.law_of_row(watch) == terms["law_id"]}
        if not places & served:
            continue
        subject = subject_of("wanted", npc_id)
        if subject in live:
            continue
        person = _d(_d(world.get("npcs")).get(npc_id))
        out.append(_opportunity("wanted", subject, next_number(simulation, subject), int(person.get("level") or 1),
                                sorted(places & served)[0], day,
                                {"npc_id": npc_id, "name": _s(person.get("name")) or npc_id, **terms}))
    return out


def hireable_goals(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Every person's goal that carries a ``hire`` block, read from the routines directly (a goal with no beats is
    hireable too; ``routines.goals`` drops it)."""
    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    return [(_s(_d(routine).get("npc_id")), _d(goal)) for routine in _l(world.get("routines"))
            if _s(_d(routine).get("npc_id")) in people
            for goal in _l(_d(routine).get("goals")) if _s(_d(goal).get("goal_id")) and _d(_d(goal).get("hire"))]


def person_account(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int]:
    """Who pays a person's hire and what it can pay: their own holder account within its cash, else their
    household within 5% of its cash (section 7)."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade

    if not market_trade.active(simulation):
        return "", 0
    book = market_trade.book_of(simulation)
    if _book.part_of(book, npc_id) == _book.HOLDERS:
        return npc_id, _book.cash_of(book, npc_id)
    account = market_trade.household_of_person(simulation, npc_id, "")
    if not account or not _book.part_of(book, account):
        return "", 0
    return account, _book.cash_of(book, account) * 5 // 100


def hire_level(simulation: Mapping[str, Any], hire: Mapping[str, Any]) -> int:
    if isinstance(hire.get("level"), int):
        return int(hire["level"])
    condition = _d(hire.get("done_when"))
    if _s(condition.get("kind")) == "defeat":
        return creature_level(simulation, _s(condition.get("subject")))
    if _s(condition.get("kind")) == "check":
        return max(1, int(condition.get("count") or 1))
    return 1


def open_people(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """Hireable goals (Q-320) of people in the served settlements: open while the person is in the world and the
    subject is not closed; listed while they can pay."""
    from app.apps.rpg.rules.dialogue.asks import gone
    from app.apps.rpg.rules.brokers.members import meal

    world = _d(_sections.world_model_of(simulation))
    served = set(W.served(simulation, row))
    live = live_subjects(simulation)
    out = []
    for npc_id, goal in hireable_goals(simulation):
        person = _d(_d(world.get("npcs")).get(npc_id))
        settlement = W.settlement_of(world, _s(person.get("location_id")))
        subject = subject_of("person", npc_id, _s(goal.get("goal_id")))
        if settlement not in served or gone(simulation, npc_id) or S.is_closed(simulation, subject) or subject in live:
            continue
        hire = _d(goal.get("hire"))
        pay = int(hire.get("pay") or 0) * meal(simulation)
        account, most = person_account(simulation, npc_id)
        if account and most < pay:
            continue
        out.append(_opportunity("person", subject, next_number(simulation, subject), hire_level(simulation, hire),
                                settlement, day,
                                {"npc_id": npc_id, "goal_id": _s(goal.get("goal_id")), "summary": _s(goal.get("summary")),
                                 "pay": pay, "payer": account, "done_when": _d(hire.get("done_when")),
                                 "name": _s(person.get("name")) or npc_id}))
    return out


def open_stories(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """A broker's prepared stories (section 7): registered when their draft passed, open until claimed or lapsed."""
    return [dict(opportunity) for opportunity in S.opportunities(simulation).values()
            if opportunity.get("source") == "story" and opportunity.get("broker_id") == row.get("id")
            and opportunity.get("state") == B.OPEN]


OPENERS = {"authored": open_authored, "pressure": open_pressures, "master": open_masters,
           "shortage": open_shortages, "haul": open_hauls, "wanted": open_wanted, "person": open_people,
           "story": open_stories}


def gathered(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """Every opportunity a broker could list on ``day``: from the sources it lists, new ones and open ones of the
    registry (another board's, a trader's door), by id."""
    weights = _d(row.get("sources"))
    found: dict[str, dict[str, Any]] = {}
    for source, opener in OPENERS.items():
        if weights and int(weights.get(source) or 0) <= 0:
            continue
        for opportunity in opener(simulation, row, day):
            held = S.opportunity(simulation, opportunity["id"])
            if held and held.get("state") != B.OPEN:
                continue
            found[opportunity["id"]] = {**opportunity, **held} if held else opportunity
    # and the registry's open work in its area that another board listed or a trader offers (one opportunity, two
    # doors): a source's open half skips a subject already live
    served, regions = set(W.served(simulation, row)), set(W.served_regions(simulation, row))
    world = _d(_sections.world_model_of(simulation))
    homes = {W.settlement_of(world, _s(place)) for place in _l(row.get("location_ids"))} - {""}
    for opportunity_id, held in S.opportunities(simulation).items():
        source = _s(held.get("source"))
        if held.get("state") != B.OPEN or opportunity_id in found or source in {"authored", "story"}:
            continue
        if weights and int(weights.get(source) or 0) <= 0:
            continue
        if source == "haul" and (W.channel(row) == "message" or _s(held.get("settlement")) not in homes):
            continue
        if _s(held.get("settlement")) in served or (_s(held.get("region")) and _s(held.get("region")) in regions):
            found[opportunity_id] = dict(held)
    return [found[key] for key in sorted(found)]


__all__ = ["LAPSE_DAYS", "LIVE", "OPENERS", "claim", "creature_level", "gathered", "hire_level", "hireable_goals", "live_of",
           "live_subjects", "market_settlements", "next_number", "open_rows_of", "opportunity_id", "person_account",
           "subject_of"]
