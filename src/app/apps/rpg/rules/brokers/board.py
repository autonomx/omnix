"""Boards: refill over the days a turn crossed, lapsing, others taking jobs, previews (guilds-and-fixers.md, 7).

``brokers_day`` runs in the world tick and walks every campaign day the turn crossed, in one call. It works over a
local copy of the section, moved by the section's own pure helpers, passes each day to the sources' ``open_`` halves
and seeds by it, and never reads the clock. A broker that has never posted posts its first board in the
consequence step (``visits``), so the player never waits for a dawn.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.core.determinism import deterministic_rng
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.foundation.state.changes import (
    BoardLapsed,
    BoardPosted,
    BriefLapsed,
    BriefPending,
    BrokerFaded,
    JobTakenByOthers,
    OpportunitiesCompacted,
    OpportunityEnded,
    StateChange,
    WordsDue,
)
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.rules.brokers import opportunities as O
from app.apps.rpg.rules import broker_perks as P
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W

MINUTES_PER_DAY = 24 * 60
BASE_SLOTS, MOST_SLOTS, MOST_PREVIEWS = 3, 8, 2
OTHERS_PERCENT = 15  # each day, an untaken job is taken by someone else on this chance, by world activity (Q-316)
WINDOW_WEIGHTS = (30, 50, 20)  # one grade below, at, one above the hero's (section 7)
COMPACT_EVERY_DAYS, COMPACT_AFTER_DAYS = 7, 7
MOST_DAYS = 14  # a long wait walks at most two weeks of boards: what was listed before then is long gone
DEFAULT_WEIGHTS = {"authored": 3, "pressure": 3, "master": 1, "shortage": 2, "haul": 2, "wanted": 2, "person": 2,
                   "story": 2}


def _with(simulation: Mapping[str, Any], section: Mapping[str, Any]) -> dict[str, Any]:
    return {**dict(simulation), "brokers": dict(section)}


def _moved(simulation: Mapping[str, Any], changes: list[StateChange]) -> dict[str, Any]:
    """The local copy after ``changes``: the section's own pure helpers, as the reducer will apply them."""
    section = S.section(simulation)
    for change in changes:
        section = B.apply(section, change)
    return _with(simulation, section)


def slots(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """3 plus the hero's grade index there, at most 8; a non-member sees 3."""
    if not S.is_member(simulation, _s(row.get("id"))):
        return BASE_SLOTS
    return min(MOST_SLOTS, BASE_SLOTS + max(0, L.hero_index(simulation, row)))


def weights(row: Mapping[str, Any]) -> dict[str, int]:
    weights = {key: int(value) for key, value in _d(row.get("sources")).items() if isinstance(value, int)}
    return weights or dict(DEFAULT_WEIGHTS)


def _window(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    return max(0, L.hero_index(simulation, row)) if S.is_member(simulation, _s(row.get("id"))) else 0


def _job(row: Mapping[str, Any], opportunity: Mapping[str, Any], day: int) -> dict[str, Any]:
    from app.apps.rpg.rules.brokers.jobs import job_grade

    broker_id = _s(row.get("id"))
    return {"job_id": B.job_id_of(broker_id, _s(opportunity.get("id"))), "opportunity_id": _s(opportunity.get("id")),
            "grade": L.grade_id(row, job_grade(row, opportunity)), "source": _s(opportunity.get("source")),
            "posted": day, "lapses": int(opportunity.get("lapses") or day + 7), "words_due": day}


def _pick(rng: Any, weighted: list[tuple[str, int]]) -> str:
    total = sum(weight for _, weight in weighted)
    if total <= 0:
        return ""
    roll = rng.randrange(total)
    for key, weight in weighted:
        if roll < weight:
            return key
        roll -= weight
    return weighted[-1][0]


def filled(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> BoardPosted | None:
    """A board's refill for ``day``: its empty slots filled by the broker's source weights among opportunities in the
    hero's grade window (one below, at, one above; 30/50/20 among grades present), and up to two locked previews of
    work two or more grades above. None when nothing changes."""
    from app.apps.rpg.rules.brokers.jobs import job_grade

    broker_id = _s(row.get("id"))
    listed = S.listings(simulation, broker_id)
    open_now = [job for job in listed.values() if not job.get("taken")]
    listed_opportunities = {_s(job.get("opportunity_id")) for job in listed.values()}
    found = [opportunity for opportunity in O.gathered(simulation, row, day)
             if _s(opportunity.get("id")) not in listed_opportunities]
    hero = _window(simulation, row)
    weighted = weights(row)
    rng = deterministic_rng(f"broker:board:{broker_id}:{day}")
    jobs: list[dict[str, Any]] = []
    new: list[dict[str, Any]] = []
    graded = [(job_grade(row, opportunity), opportunity) for opportunity in found]
    window = {hero - 1: WINDOW_WEIGHTS[0], hero: WINDOW_WEIGHTS[1], hero + 1: WINDOW_WEIGHTS[2]}
    for _ in range(max(0, slots(simulation, row) - len(open_now))):
        candidates = [(grade, opportunity) for grade, opportunity in graded if grade in window
                      and opportunity not in new]
        if not candidates:
            break
        by_source: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        for grade, opportunity in candidates:
            by_source.setdefault(_s(opportunity.get("source")), []).append((grade, opportunity))
        source = _pick(rng, [(key, weighted.get(key, 0)) for key in sorted(by_source) if weighted.get(key, 0) > 0])
        if not source:
            break
        present = sorted({grade for grade, _ in by_source[source]})
        grade = int(_pick(rng, [(str(value), window[value]) for value in present]))
        chosen = [opportunity for value, opportunity in by_source[source] if value == grade]
        opportunity = chosen[rng.randrange(len(chosen))]
        new.append(opportunity)
        jobs.append(_job(row, opportunity, day))
    previews = [_s(opportunity.get("id")) for grade, opportunity in sorted(
        graded, key=lambda item: (item[0], _s(item[1].get("id")))) if grade >= hero + 2][:MOST_PREVIEWS]
    old_previews = list(S.board(simulation, broker_id).get(B.PREVIEWS) or ())
    if not jobs and previews == old_previews and S.board(simulation, broker_id).get(B.POSTED_DAY) == day:
        return None
    # previews are not registered: a locked glimpse holds nothing open (no hunt, no haul blocked by it); the view finds
    # them again among the day's gathered work
    registering = [{key: value for key, value in opportunity.items() if key != "state"}
                   for opportunity in new if not S.opportunity(simulation, _s(opportunity.get("id")))]
    from app.apps.rpg.rules.brokers.jobs import plain_title

    titles = {_s(opportunity.get("id")): plain_title(simulation, row, opportunity) for _, opportunity in graded
              if _s(opportunity.get("id")) in previews}
    return BoardPosted(broker_id=broker_id, day=day, jobs=jobs, previews=previews, preview_titles=titles,
                       opportunities=registering)


def _source_holds(simulation: Mapping[str, Any], opportunity: Mapping[str, Any]) -> bool:
    """Whether an opportunity's source still holds (a wanted person still wanted, a client still in the world, a
    pressure still pressing, a master not beaten)."""
    facts = _d(opportunity.get("facts"))
    source = _s(opportunity.get("source"))
    if source == "wanted":
        from app.apps.rpg.rules.crime import wanted

        return _s(facts.get("npc_id")) in set(wanted.wanted(simulation))
    if source == "person":
        from app.apps.rpg.rules.routines import gone

        return not gone(simulation, _s(facts.get("npc_id")))
    if source == "master":
        from app.apps.rpg.rules.ecology import master_beaten

        return not master_beaten(simulation, _s(facts.get("creature_id")))
    if source == "pressure":
        from app.apps.rpg.rules import pressures

        return pressures.pressure_holds(simulation, _s(facts.get("pressure_id")))
    return True


def lapsed(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> BoardLapsed | None:
    """What leaves a board on ``day``: an untaken listing past its lapse day or whose source no longer holds, and a
    listing taken (by the hero, by others or at another door) a day after. An open opportunity no board lists any
    more and no trader offers is gone."""
    broker_id = _s(row.get("id"))
    gone_jobs: list[str] = []
    gone: list[str] = []
    for job_id, job in sorted(S.listings(simulation, broker_id).items()):
        opportunity = S.opportunity(simulation, _s(job.get("opportunity_id")))
        if job.get("taken"):
            if int(job.get("taken_day") or job.get("posted") or 0) < day or opportunity.get("state") != B.OPEN:
                gone_jobs.append(job_id)
            continue
        if not opportunity or opportunity.get("state") != B.OPEN:
            gone_jobs.append(job_id)
            continue
        if int(job.get("lapses") or 0) <= day or not _source_holds(simulation, opportunity):
            gone_jobs.append(job_id)
            others = [board for board in opportunity.get("boards") or () if board != broker_id]
            offered = S.quest_of(simulation, _s(opportunity.get("offered_quest_id")))
            if not others and _s(offered.get("status")) != "available":
                gone.append(_s(opportunity.get("id")))
    if not gone_jobs:
        return None
    return BoardLapsed(broker_id=broker_id, job_ids=gone_jobs, day=day, gone=gone)


def swept(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Once a day, the registry's open work no board lists and no trader still offers, past its lapse day or with its
    source gone (section 7: an open opportunity stays open "until ``brokers_day`` lapses it, by its source's own
    expiry"), so a trader's lapsed offer or a board's lapsed listing frees its subject."""
    out: list[StateChange] = []
    for opportunity_id, opportunity in sorted(S.opportunities(simulation).items()):
        if opportunity.get("state") != B.OPEN or opportunity.get("boards"):
            continue
        if S.quest_of(simulation, _s(opportunity.get("offered_quest_id"))).get("status") == "available":
            continue
        lapses = opportunity.get("lapses")
        if (isinstance(lapses, int) and lapses <= day) or not _source_holds(simulation, opportunity):
            out.append(OpportunityEnded(opportunity_id=opportunity_id, state=B.GONE, minute=day * MINUTES_PER_DAY))
    return out


def others_took(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each untaken job posted before ``day`` is taken by someone else on its seeded roll (Q-316). A hunt taken by
    others leaves a pending push on its opportunity: half the hunt's ease, pulled by the next consequence step."""
    from app.apps.rpg.rules.settings import amount

    chance = OTHERS_PERCENT * amount(simulation, "world_activity")  # in hundredths of a percent
    broker_id = _s(row.get("id"))
    out: list[StateChange] = []
    for job_id, job in sorted(S.listings(simulation, broker_id).items()):
        if job.get("taken") or int(job.get("posted") or 0) >= day:
            continue
        opportunity_id = _s(job.get("opportunity_id"))
        opportunity = S.opportunity(simulation, opportunity_id)
        if opportunity.get("state") != B.OPEN:
            continue
        if deterministic_rng(f"broker:taken:{opportunity_id}:{day}").randrange(10_000) >= chance:
            continue
        facts = _d(opportunity.get("facts"))
        pressure = _s(opportunity.get("source")) == "pressure"
        out.append(JobTakenByOthers(broker_id=broker_id, job_id=job_id, opportunity_id=opportunity_id,
                                    pressure_id=_s(facts.get("pressure_id")) if pressure else "",
                                    push=max(1, int(facts.get("ease") or 0) // 2) if pressure else 0, day=day))
    return out


def _brief(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """A pending brief for a prepared story (section 7): when the hero's grade there reaches ``story_from`` and the
    broker has no prepared story listed or pending. A brief older than a day lapses, so a failed job never sticks."""
    broker_id = _s(row.get("id"))
    board = S.board(simulation, broker_id)
    brief = _d(board.get(B.BRIEF))
    if brief:
        if int(brief.get("day") or 0) < day - 1:
            return [BriefLapsed(broker_id=broker_id, brief_id=_s(brief.get("brief_id")))]
        return []
    story_from = _s(_d(row.get("ladder")).get("story_from"))
    if not story_from or not S.is_member(simulation, broker_id):
        return []
    start = L.index_of(row, story_from)
    hero = L.hero_index(simulation, row)
    if start < 0 or hero < start:
        return []
    if any(opportunity.get("source") == "story" and opportunity.get("broker_id") == broker_id
           and opportunity.get("state") == B.OPEN for opportunity in S.opportunities(simulation).values()):
        return []
    from app.apps.rpg.rules.brokers.stories import brief_subject, size_for

    subject = brief_subject(simulation, row, day)
    if not subject:
        return []
    grade = min(hero, len(W.grades(row)) - 1)
    level = int(_d(W.grades(row)[grade]).get("level") or 1)
    return [BriefPending(broker_id=broker_id, brief_id=f"brief:{broker_id}:{day}", subject=subject,
                         grade=L.grade_id(row, grade), level=level, size=size_for(row, grade), day=day)]


def _words_due(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """Listings still without words whose attempt is older than a day move to ``day`` (section 7)."""
    broker_id = _s(row.get("id"))
    stale = [job_id for job_id, job in sorted(S.listings(simulation, broker_id).items())
             if not job.get("taken") and not _d(job.get("words")) and isinstance(job.get("words_due"), int)
             and int(job["words_due"]) < day - 1]
    return [WordsDue(broker_id=broker_id, job_ids=stale, day=day)] if stale else []


def compacted(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Weekly: opportunities done or gone more than a week, with no push still pending, are dropped; counters keep
    the numbering."""
    if day % COMPACT_EVERY_DAYS:
        return []
    ids = [opportunity_id for opportunity_id, opportunity in sorted(S.opportunities(simulation).items())
           if opportunity.get("state") in {B.DONE, B.GONE}
           and int(opportunity.get("ended_day") if isinstance(opportunity.get("ended_day"), int) else day)
           <= day - COMPACT_AFTER_DAYS and not _d(opportunity.get("push")).get("pending")]
    return [OpportunitiesCompacted(ids=ids, day=day)] if ids else []


def faded(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    broker_id = _s(row.get("id"))
    renown = L.faded(row, S.record(simulation, broker_id), day)
    return [BrokerFaded(broker_id=broker_id, renown=renown, day=day)] if renown is not None else []


def posting(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """A broker whose board is up: kept, and posted at least once."""
    return W.kept(row) and isinstance(S.board(simulation, _s(row.get("id"))).get(B.POSTED_DAY), int)


FLOOR_TALK = ("pressure", "master")  # what the floor talks of before the board lists it (section 11)


def floor_talk(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int, spread_ids: set[str]
               ) -> list[StateChange]:
    """The floor talks (section 11): word at the broker's places of one served region's pressure or master the board
    does not list yet, once each, so a hero there hears what the board will soon carry. A message broker has no
    floor."""
    from app.apps.rpg.rules.brokers.jobs import plain_title
    from app.apps.rpg.rules.word.records import told as told_word
    from app.apps.rpg.foundation.state.word_book import words

    places = [_s(place) for place in _l(row.get("location_ids")) if _s(place)]
    if not places or W.channel(row) == "message":
        return []
    broker_id = _s(row.get("id"))
    board = S.board(simulation, broker_id)
    listed = {_s(job.get("opportunity_id")) for job in S.listings(simulation, broker_id).values()}
    listed |= {_s(item) for item in board.get(B.PREVIEWS) or ()}
    told = spread_ids | set(words(simulation))
    for opportunity in O.gathered(simulation, row, day):
        stem = f"broker-floor:{broker_id}:{_s(opportunity.get('subject')) or _s(opportunity.get('id'))}"
        if _s(opportunity.get("source")) not in FLOOR_TALK or _s(opportunity.get("id")) in listed or stem in told:
            continue
        spread_ids.add(stem)
        title = plain_title(simulation, row, opportunity)
        return told_word(simulation, stem, f"Word on the floor of {W.name(row)}: {title}. It may be posted soon.",
                         places, source="broker", weight=1, day=day, hero_hears=False)[0]
    return []


def brokers_day(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """Every broker's day, for each campaign day the turn crossed (section 7): lapsing, others taking, the refill,
    briefs and words, reputed fading; weekly compaction. Returns the changes for all the days at once."""
    first, last = before // MINUTES_PER_DAY + 1, after // MINUTES_PER_DAY
    if last < first or not W.brokers(simulation):
        return [], []
    local = _with(simulation, S.section(simulation))
    out: list[StateChange] = []
    spread_ids: set[str] = set()
    for day in range(max(first, last - MOST_DAYS + 1), last + 1):
        for row in W.brokers(local):
            if not posting(local, row):
                continue
            for step in (lambda: [change] if (change := lapsed(local, row, day)) else [],
                         lambda: others_took(local, row, day),
                         lambda: [change] if (change := filled(local, row, day)) else [],
                         lambda: _brief(local, row, day),
                         lambda: _words_due(local, row, day),
                         lambda: faded(local, row, day)):
                changes = step()
                if changes:
                    local = _moved(local, changes)
                    out.extend(changes)
            out.extend(floor_talk(local, row, day, spread_ids))  # word, not the section: ``local`` needs none of it
        changes = [*swept(local, day), *compacted(local, day)]
        if changes:
            local = _moved(local, changes)
            out.extend(changes)
    return out, []


def first_board(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """A broker's first board, posted at once on the hero's first turn at it (a message broker's on the first turn
    after it exists), seeded by that day."""
    if not W.kept(row) or posting(simulation, row):
        return []
    change = filled(simulation, row, day)
    if change is None:
        change = BoardPosted(broker_id=_s(row.get("id")), day=day, jobs=[], previews=[], opportunities=[])
    return [change]


def board_view(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """What the board shows: its listings with their titles, grades and state, and the locked previews."""
    from app.apps.rpg.rules.brokers.jobs import offer_of, plain_title, title_of

    broker_id = _s(row.get("id"))
    board = S.board(simulation, broker_id)
    jobs = []
    for job_id, job in sorted(S.listings(simulation, broker_id).items()):
        notice, pay = offer_of(simulation, row, job)
        intel = P.intel(simulation, row, S.opportunity(simulation, _s(job.get("opportunity_id"))))
        jobs.append({"job_id": job_id, "title": title_of(simulation, row, job), "notice": notice, "pay": pay,
                     "intel": intel,
                     "grade": _s(job.get("grade")), "label": L.label(row, L.index_of(row, _s(job.get("grade")))),
                     "source": _s(job.get("source")), "taken": _s(job.get("taken"))})
    previews = []
    titles = _d(board.get(B.PREVIEW_TITLES))
    for opportunity_id in [_s(item) for item in board.get(B.PREVIEWS) or ()]:
        opportunity = S.opportunity(simulation, opportunity_id)
        title = _s(titles.get(opportunity_id)) or (plain_title(simulation, row, opportunity) if opportunity else "")
        if title:
            previews.append({"opportunity_id": opportunity_id, "title": title})
    return {"broker_id": broker_id, "jobs": jobs, "previews": previews}


__all__ = ["BASE_SLOTS", "FLOOR_TALK", "MOST_SLOTS", "OTHERS_PERCENT", "board_view", "brokers_day", "compacted", "filled",
           "first_board", "floor_talk", "lapsed", "others_took", "posting", "slots", "swept", "weights"]
