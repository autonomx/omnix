"""What can be done about an occupation (politics.md, section 14, *As designed for play*; improvements-after-vesper-9.md,
7). Pure. ``war`` rolls the rising and pays its weeks through here, ``government`` offers the acts, and ``turn`` is a
step of the turn's consequences.

- **Loyal** (``loyal``): the living, grown people whose home is the occupied place, in no office or bloc of the
  occupier's: those tied to its sovereign first, then its residents while its allegiance is above 0.
- **Jobs** (``turn``) are quests of ``source`` ``resistance``, offered by a loyal person the hero stands with: one open
  at a time in a place, one offered a day. Under ``NEEDED`` influence, carrying word or bringing food, each worth
  ``RAISED``; from there on, while the garrison is too strong for a rising, an ambush on a patrol.
- **The ambush** ``politics:ambush:<place>``: three checks, two needed (``war:ambush:<turn>:<n>``). Won, the garrison
  loses a quarter of the bands that took the place and never its last (``after_ambush``). A fourth check
  (``war:ambush:<turn>:seen``) failed is a ``sabotage`` offence against the occupier's law.
- **The promise** ``politics:promise:<place>`` to fight in the rising, kept on the hero's record with its place and week:
  it counts when the hero is in the place as the week is rolled, and ends with that roll.
- **The chance** (``chance``): 150 in 1,000, +100 with the hero, +50 for each week the sovereign paid, at the Politics
  setting's rate; on Calm only with the hero.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    HeroPoliticsMoved,
    QuestOffered,
    QuestStatusChanged,
    StateChange,
    WarMoved,
)
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import state as S

SOURCE = "resistance"
NEEDED, RAISED, FULL = 30, 10, 100  # the influence a rising needs, what a job adds to it, and the most there is
WORD, FOOD, AMBUSH = "word", "food", "ambush"
RAISES = (WORD, FOOD)
CHECKS, WINS = 3, 2
BASE_K, HERO_K, WEEK_K, MOST_K = 150, 100, 50, 900
WEEKS_KEPT = 4  # what a treasury keeps behind a week it pays for, in such weeks
_OPEN = ("available", "active", "inactive")
_OBLIGATION = "resist:"


def _int(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _place_name(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_world(simulation).get("locations")).get(place)).get("name")) or place


def _person_name(simulation: Mapping[str, Any], npc: str) -> str:
    return _s(_d(_d(_world(simulation).get("npcs")).get(npc)).get("name")) or npc


def _polity_name(simulation: Mapping[str, Any], polity_id: str) -> str:
    return _s(S.polity(simulation, polity_id).get("name")) or polity_id


# -- how it stands ------------------------------------------------------------------------------------------------


def occupations(simulation: Mapping[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    """The places held in a war that is on: each with its war's id and its row there."""
    from app.apps.rpg.rules.politics import war

    return {place: (war_id, _d(row)) for war_id, held in sorted(war.wars(simulation).items())
            for place, row in sorted(_d(held.get("occupied")).items())}


def garrison(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    from app.apps.rpg.rules.politics import war

    force_id = _s(row.get("garrison"))
    return force_id, _d(war.forces(simulation).get(force_id))


def most_bands(row: Mapping[str, Any]) -> int:
    """The most bands a garrison can have for a rising against it: below half of those that took the place, or below a
    tenth of the resistance."""
    return max((_int(row.get("took")) - 1) // 2, _int(row.get("resistance")) // 10 - 1)


def possible(row: Mapping[str, Any], bands: int) -> bool:
    return _int(row.get("resistance")) >= NEEDED and bands <= most_bands(row)


def after_ambush(took: int, bands: int) -> int:
    """The bands left to a garrison after a won ambush: less a quarter of those that took the place, a half rounded up
    and at least one, and never less than the last."""
    return max(1, bands - max(1, (took + 2) // 4))


def loyal(simulation: Mapping[str, Any], place: str) -> list[str]:
    """Who would work against the occupier of ``place``, the sovereign's own first, then by id."""
    from app.apps.rpg.foundation.state.kinship import is_minor
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.politics import allegiance
    from app.apps.rpg.rules.politics.succession import members

    occupier, sovereign = A.occupier_of(simulation, place), A.sovereign_of(simulation, place)
    if not occupier or not sovereign:
        return []
    world = _world(simulation)
    ties, theirs = set(members(simulation, sovereign)), set(members(simulation, occupier))
    away = theirs | set(routines.companions(simulation)) | set(S.part(simulation, S.CAPTIVES))
    residents = [npc for npc, row in sorted(_d(world.get("npcs")).items())
                 if npc not in away and _d(row).get("dead") is not True and not is_minor(simulation, npc)
                 and A.settlement_of(world, _s(_d(row).get("home_location_id") or _d(row).get("location_id"))) == place]
    own = [npc for npc in residents if npc in ties]
    stands = allegiance.of(simulation, place)["value"] > 0
    return [*own, *(npc for npc in residents if npc not in ties)] if stands else own


def serves_occupier(simulation: Mapping[str, Any], place: str) -> bool:
    """Whether the hero holds an office of whoever occupies ``place``."""
    offices = _d(S.polity(simulation, A.occupier_of(simulation, place)).get("offices"))
    return any(_s(_d(office).get("holder")) == S.HERO for office in offices.values())


def _jobs(simulation: Mapping[str, Any], place: str = "") -> list[dict[str, Any]]:
    """The resistance's quests, the latest offered last."""
    rows = [_d(quest) for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
            if _s(_d(quest).get("source")) == SOURCE]
    rows = [quest for quest in rows if not place or _s(_d(quest.get(SOURCE)).get("place")) == place]
    return sorted(rows, key=lambda quest: (_int(quest.get("offered_at_minute")), _s(quest.get("quest_id"))))


def contact(simulation: Mapping[str, Any], place: str, present: Sequence[str]) -> str:
    """Whom the resistance speaks through to the hero, when they stand with them: whoever gave its last job here, while
    they live here and are loyal, else the first loyal person present."""
    those = loyal(simulation, place)
    last = next((_s(quest.get("giver_id")) for quest in reversed(_jobs(simulation, place))), "")
    if last in those:
        return last if last in present else ""
    return next((npc for npc in those if npc in present), "")


def _here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules import routines

    location = routines.hero_location(simulation)
    return A.settlement_of(_world(simulation), location) or location


def _record(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return dict(S.part(simulation, S.HERO))


def _week(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.economy.market_trade import week

    return max(1, week(simulation))


def night(simulation: Mapping[str, Any], day: int) -> str:
    """When the week is rolled, in words: at the close of its last day."""
    week = _week(simulation)
    left = week - 1 - day % week
    return "tonight" if left <= 0 else "tomorrow night" if left == 1 else f"in {left} nights"


def _asked(record: Mapping[str, Any], place: str, week: int) -> dict[str, Any]:
    rising = _d(record.get("rising"))
    return rising if _s(rising.get("place")) == place and rising.get("week") == week else {}


def _promised_elsewhere(simulation: Mapping[str, Any], record: Mapping[str, Any], place: str, week: int) -> bool:
    """Whether the hero gave their word for this week's rising in another place that is still occupied: they can be in
    one only, so nobody here asks for it too."""
    rising = _d(record.get("rising"))
    other = _s(rising.get("place"))
    return bool(rising.get("promised")) and other != place and rising.get("week") == week and other in occupations(simulation)


# -- the acts -----------------------------------------------------------------------------------------------------


def acts(simulation: Mapping[str, Any], present: Sequence[str]) -> list[tuple[str, str, dict[str, str]]]:
    """The ambush and the promise, where they are open to the hero (``government.offers``)."""
    from app.apps.rpg.rules.crime.law import today

    here = _here(simulation)
    _, row = occupations(simulation).get(here, ("", {}))
    if not row or serves_occupier(simulation, here):
        return []
    bands = _int(garrison(simulation, row)[1].get("strength"))
    day, record = today(simulation), _record(simulation)
    whose = _polity_name(simulation, _s(row.get("by")))
    if possible(row, bands):
        who = contact(simulation, here, present)
        week = day // _week(simulation)
        if not who or _asked(record, here, week).get("promised") or _promised_elsewhere(simulation, record, here, week):
            return []
        return [(f"politics:promise:{here}", f"Promise {_person_name(simulation, who)} to fight in the rising against "
                                             f"{whose}", {"kind": "promise", "place": here, "ruler": who})]
    job = next((quest for quest in _jobs(simulation, here) if _s(quest.get("status")) == "active"
                and _s(_d(quest.get(SOURCE)).get("job")) == AMBUSH), None)
    if job is None or bands <= 1 or _d(record.get("ambush")).get("day") == day:
        return []
    return [(f"politics:ambush:{here}", f"Ambush a patrol of {whose}'s garrison",
             {"kind": "ambush", "place": here, "quest": _s(job.get("quest_id"))})]


def act(simulation: Mapping[str, Any], need: Mapping[str, str], *, turn_key: str, day: int
        ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...], bool]:
    """One of ``acts``, done: (changes, lines, rolls, refused)."""
    if need["kind"] == "ambush":
        return _ambush(simulation, need["place"], need["quest"], turn_key=turn_key, day=day)
    place, who = need["place"], need["ruler"]
    record = _record(simulation)
    record["rising"] = {"place": place, "week": day // _week(simulation), "day": day, "to": who, "promised": True}
    return [HeroPoliticsMoved(hero=record)], [
        f"You give {_person_name(simulation, who)} your word to fight when {_place_name(simulation, place)} rises, "
        f"{night(simulation, day)}. Be in {_place_name(simulation, place)} then, or your word counts for nothing. "
        "You will make it likelier, and it can still fail."], (), False


def _ambush(simulation: Mapping[str, Any], place: str, quest_id: str, *, turn_key: str, day: int
            ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...], bool]:
    from app.apps.rpg.rules.politics.acts import rolled
    from app.apps.rpg.rules.politics.government import _level
    from app.apps.rpg.rules.politics.war import BAND

    _, row = occupations(simulation)[place]
    force_id, force = garrison(simulation, row)
    bonus = _level(simulation) // 2
    fights = [rolled(f"war:ambush:{turn_key}:{n}", "Ambush", bonus, chosen=n == 0) for n in range(CHECKS)]
    won = sum(1 for made, _ in fights if made) >= WINS
    unseen, last = rolled(f"war:ambush:{turn_key}:seen", "Away unseen", bonus, chosen=False)
    record = _record(simulation)
    record["ambush"] = {"place": place, "quest": quest_id, "won": won, "day": day}
    out: list[StateChange] = [HeroPoliticsMoved(hero=record)]
    bands = _int(force.get("strength"))
    if won:
        left = after_ambush(_int(row.get("took")), bands)
        out.append(WarMoved(polity_id=_s(row.get("by")), day=day, forces={force_id: {**force, "strength": left}}))
        lines = [f"The patrol is broken: the garrison is {BAND * (bands - left)} soldiers fewer, and {BAND * left} are "
                 "left."]
    else:
        lines = ["The patrol fights its way out, and the garrison is none the weaker for it."]
    if not unseen:
        out += _seen(simulation, turn_key)
        lines.append("You were seen at it.")
    return out, lines, (*(roll for _, roll in fights), last), False


def _seen(simulation: Mapping[str, Any], turn_key: str) -> list[StateChange]:
    """The ambush as the occupier's law has it: sabotage, as an opened gate is."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import record as R
    from app.apps.rpg.rules.intrigue.marks import shown_now

    location = routines.hero_location(simulation)
    law_id = L.law_at(simulation, location)
    if not law_id:
        return []
    offence = ActCommitted(act_id=f"act:{turn_key}:sabotage", law_id=law_id, kind="sabotage", place_id=location,
                           victim_id="", companions=routines.with_hero(simulation), outcome="done",
                           day=L.today(simulation), minute=L.now(simulation))
    guise = shown_now(simulation)
    offence = offence.model_copy(update={"guise": guise}) if guise else offence
    return [offence, *R.reported(simulation, offence.model_dump(), how="named")]


def ambushed(simulation: Mapping[str, Any], quest_id: str) -> bool | None:
    """How the ambush of a quest went, or None while it wasn't tried (a step's ``ambush`` condition)."""
    done = _d(_record(simulation).get("ambush"))
    return bool(done.get("won")) if quest_id and _s(done.get("quest")) == quest_id else None


# -- the jobs, a step of the turn's consequences ------------------------------------------------------------------


def turn(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, met: bool = True
         ) -> tuple[list[StateChange], list[str]]:
    """What the turn did for the resistance: a job done raises it, a lost ambush or an ended occupation ends one, and
    where the hero stands with someone loyal another is offered, or the rising is spoken of. ``met``: whether anyone
    here knows the hero is."""
    held = occupations(simulation)
    jobs = _jobs(simulation)
    if not held and not any(_s(quest.get("status")) in _OPEN for quest in jobs):
        return [], []
    from app.apps.rpg.rules.crime.law import today

    day = today(simulation)
    changes, lines = _done(simulation, applied, jobs, held, day)
    ended, said = _ended(simulation, jobs, held, day)
    changes, lines = [*changes, *ended], [*lines, *said]
    here = _here(simulation)
    if changes or lines or not met or here not in held or serves_occupier(simulation, here):
        return changes, lines  # what this turn moved is read again by the next
    made, said = _offered(simulation, here, held[here][1], day)
    return [*changes, *made], [*lines, *said]


def _done(simulation: Mapping[str, Any], applied: Sequence[StateChange], jobs: Sequence[Mapping[str, Any]],
          held: Mapping[str, tuple[str, dict[str, Any]]], day: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.politics import war

    completed = {change.quest_id for change in applied
                 if isinstance(change, QuestStatusChanged) and change.status == "completed"}
    changes: list[StateChange] = []
    lines: list[str] = []
    for quest in jobs:
        job = _d(quest.get(SOURCE))
        place = _s(job.get("place"))
        if _s(quest.get("quest_id")) not in completed or place not in held:
            continue
        war_id, row = held[place]
        if _s(job.get("job")) in RAISES:
            row = {**row, "resistance": min(FULL, _int(row.get("resistance")) + RAISED)}
            whole = war.wars(simulation)[war_id]
            changes.append(WarMoved(polity_id=_s(row.get("by")), day=day, wars={
                war_id: {**whole, "occupied": {**_d(whole.get("occupied")), place: row}}}))
            lines.append(f"The resistance in {_place_name(simulation, place)} is the stronger for it.")
        lines += standing(simulation, place, row, day)
    return changes, lines


def _taken_away(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Who a job still open needs and can't have, because a war took them captive ("" when nobody): it would stay open
    without an end, and no other job is offered beside it. Somebody's death ends a quest by itself (Q-838)."""
    from app.apps.rpg.rules.quest.progress import step_ways

    stage = _int(_d(quest.get("progress")).get("stage"))
    needed = [_s(_d(condition).get("talk") or _d(condition).get("target")) for step in _l(quest.get("steps"))[stage:]
              for way, _ in step_ways(step) for condition in way]
    captives = S.part(simulation, S.CAPTIVES)
    return next((npc for npc in needed if npc and npc in captives), "")


def _ended(simulation: Mapping[str, Any], jobs: Sequence[Mapping[str, Any]],
           held: Mapping[str, tuple[str, dict[str, Any]]], day: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.quest.progress import giver_failed

    changes: list[StateChange] = []
    lines: list[str] = []
    for quest in jobs:
        status, quest_id, job = _s(quest.get("status")), _s(quest.get("quest_id")), _d(quest.get(SOURCE))
        if status not in _OPEN:
            continue
        place, title = _s(job.get("place")), _s(quest.get("title"))
        row = held.get(place, ("", {}))[1]
        ambush = _s(job.get("job")) == AMBUSH
        bands = _int(garrison(simulation, row)[1].get("strength")) if row else 0
        if ambush and ambushed(simulation, quest_id) is False:
            changes += [QuestStatusChanged(quest_id=quest_id, status="failed"),
                        *giver_failed(simulation, quest, "failed")]
            lines.append(f"{title} has failed: the patrol got away.")
        elif not row or ambush and (bands <= 1 or possible(row, bands)) and not ambushed(simulation, quest_id):
            changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
            if status != "available":
                why = (f"{_place_name(simulation, place)} is occupied no longer" if not row else
                       "there is no more to be won by it")
                lines.append(f"{title} is over: {why}.")
        elif gone := _taken_away(simulation, quest):
            changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
            if status != "available":
                lines.append(f"{title} is over: {_person_name(simulation, gone)} has been taken captive.")
        elif status == "available" and day > _int(job.get("day")):
            changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
    return changes, lines


def _offered(simulation: Mapping[str, Any], place: str, row: Mapping[str, Any], day: int
             ) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules import routines

    location, now = routines.hero_location(simulation), routines.clock(simulation)
    present = sorted(set(routines.present_at(simulation, location, now)) - set(routines.companions(simulation)))
    who = contact(simulation, place, present) if present else ""
    if not who:
        return [], []
    name, bands = _person_name(simulation, who), _int(garrison(simulation, row)[1].get("strength"))
    if possible(row, bands):
        week, record = day // _week(simulation), _record(simulation)
        if _asked(record, place, week) or _promised_elsewhere(simulation, record, place, week):
            return [], []
        record["rising"] = {"place": place, "week": week, "day": day, "to": who, "promised": False}
        return [HeroPoliticsMoved(hero=record)], [
            f"{name} tells you {_place_name(simulation, place)} may rise against "
            f"{_polity_name(simulation, _s(row.get('by')))} {night(simulation, day)}, and asks if you would fight in it. "
            "It can fail, with you or without you."]
    before = _jobs(simulation, place)
    if any(_s(quest.get("status")) in _OPEN or _d(quest.get(SOURCE)).get("day") == day for quest in before):
        return [], []
    weak = _int(row.get("resistance")) < NEEDED
    if not weak and bands <= 1:
        return [], []
    quest = _job(simulation, place, row, who, day, sum(1 for quest in before if _d(quest.get(SOURCE)).get("job") in RAISES)
                 if weak else None)
    return [QuestOffered(quest_id=quest["quest_id"], npc_id=who, quest=quest)], [
        f'{name} asks for your help: "{quest["title"]}". {quest["steps"][0]["summary"]}.']


def _job(simulation: Mapping[str, Any], place: str, row: Mapping[str, Any], who: str, day: int, count: int | None
         ) -> dict[str, Any]:
    """The job's quest: an ambush when ``count`` is None, else one of those that raise the resistance, in turn."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.staples import STAPLES

    name, where = _person_name(simulation, who), _place_name(simulation, place)
    whose = _polity_name(simulation, _s(row.get("by")))
    report = {"id": "report", "summary": f"Tell {name} it is done", "all_of": [{"talk": who}]}
    other = next((npc for npc in loyal(simulation, place) if npc != who), "")
    quest_id = f"quest:resistance:{place}:{day}"
    if count is None:
        job, title = AMBUSH, f"A patrol in {where}"
        hook = (f"{name} knows the round a patrol of {whose}'s garrison makes. While the garrison is this strong "
                f"{where} can't rise; every patrol that doesn't come back is a few soldiers fewer. Whoever is seen at "
                "it answers to their law.")
        steps = [{"id": "ambush", "summary": f"Ambush a patrol of {whose}'s garrison in {where}",
                  "all_of": [{"ambush": place, "quest": quest_id}]}]
    elif count % 2 == 0 and other:
        job, title = WORD, f"Word for {_person_name(simulation, other)}"
        hook = (f"{name} is watched and can't be seen with {_person_name(simulation, other)}. Those in {where} who won't "
                f"have {whose} need to know they aren't alone.")
        steps = [{"id": "carry", "summary": f"Speak with {_person_name(simulation, other)} for {name}",
                  "all_of": [{"talk": other}]}, report]
    else:
        job, title = FOOD, f"Food for {where}"
        hook = f"{name} hides people {whose} is looking for, and has nothing left to feed them."
        steps = [{"id": "food", "summary": f"Bring {name} a ration, of any kind",
                  "any_of": [{"all_of": [{"give": _s(STAPLES[key]["item_id"]), "target": who}]}
                             for key in ("ration", "coarse_ration")]}]
    return {"id": quest_id, "quest_id": quest_id, "title": title, "status": "available", "tier": "side",
            "objective": steps[0]["summary"], "hook": hook, "rewards": [], "locations": [], "visited_locations": [],
            "steps": steps, "giver_id": who, "offered_at_minute": routines.clock(simulation), "source": SOURCE,
            SOURCE: {"place": place, "job": job, "day": day}}


# -- what the hero is told ----------------------------------------------------------------------------------------


def standing(simulation: Mapping[str, Any], place: str, row: Mapping[str, Any], day: int) -> list[str]:
    """How near the place is to a rising, and what is in its way."""
    from app.apps.rpg.rules.politics.war import BAND

    where, bands = _place_name(simulation, place), _int(garrison(simulation, row)[1].get("strength"))
    influence = _int(row.get("resistance"))
    if possible(row, bands):
        return [f"{where} may rise {night(simulation, day)}. It can fail."]
    if influence < NEEDED:
        return [f"The resistance in {where} is too weak to rise: it stands at {influence} of the {NEEDED} it needs."]
    return [f"The resistance in {where} is ready, and the garrison stands in the way: {BAND * bands} soldiers, where a "
            f"rising needs {BAND * most_bands(row)} or fewer."]


def told(simulation: Mapping[str, Any], place: str) -> list[str]:
    """What can be done about the occupation of ``place``, for whoever asks: how near it is to rising, who here would
    have work against the occupier, and what else would end it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.law import today

    _, row = occupations(simulation).get(place, ("", {}))
    if not row:
        return []
    whose = _polity_name(simulation, _s(row.get("by")))
    lines = standing(simulation, place, row, today(simulation))
    those = loyal(simulation, place)
    if serves_occupier(simulation, place):
        lines.append(f"You hold an office of {whose}: nobody here would ask you to work against it.")
    elif those:
        last = next((_s(quest.get("giver_id")) for quest in reversed(_jobs(simulation, place))), "")
        near = set(routines.present_at(simulation, routines.hero_location(simulation), routines.clock(simulation)))
        who = last if last in those else next((npc for npc in those if npc in near), those[0])
        name, theirs = _person_name(simulation, who), _polity_name(simulation, A.sovereign_of(simulation, place))
        lines.append(f"{name} is still loyal to {theirs}: whoever promises them to fight in it, and is there, makes it "
                     "likelier." if possible(row, _int(garrison(simulation, row)[1].get("strength"))) else
                     f"{name} is still loyal to {theirs} and would have work against {whose} for someone who came to "
                     "them.")
    else:
        lines.append(f"Nobody is left in {_place_name(simulation, place)} who would work against {whose}, so there is no "
                     "work to be had.")
    return [*lines, f"The occupation would end too if {whose}'s garrison were beaten or left, or with a peace."]


# -- the day's war ------------------------------------------------------------------------------------------------


def hero_counts(simulation: Mapping[str, Any], place: str, week: int, hero_at: str | None) -> bool:
    """Whether the hero fights in the week's rising: promised for this place and week, and in it (``hero_at`` is ``""``
    on the road)."""
    return bool(_asked(_record(simulation), place, week).get("promised")) and hero_at != "" and _here(simulation) == place


def chance(setting: int, *, hero: bool, paid: int) -> int:
    """A rising's chance in 1,000 at the Politics ``setting`` (0 Calm, 100 Normal, 150 Turbulent); 0 when none is
    rolled."""
    if setting <= 0 and not hero:
        return 0
    return min(MOST_K, (BASE_K + (HERO_K if hero else 0) + WEEK_K * max(0, paid)) * (setting if setting > 0 else 100) // 100)


def promise_over(simulation: Mapping[str, Any], week: int) -> tuple[list[StateChange], str]:
    """The hero's promise ended with its week's roll, and the place it was for when they had given it."""
    record = _record(simulation)
    rising = _d(record.pop("rising", None))
    if not rising or _int(rising.get("week"), week) > week:
        return [], ""
    return [HeroPoliticsMoved(hero=record)], _s(rising.get("place")) if rising.get("promised") else ""


def paid_today(simulation: Mapping[str, Any], day: int) -> tuple[list[str], list[str]]:
    """The payments for the resistance settled by ``day``, by their ids, and the places whose week was paid in full."""
    rows = _d(_d(_d(_sections.world_economy_of(simulation)).get(_book.LEDGER)).get(_book.OBLIGATIONS))
    over = sorted(name for name, row in S.part(simulation, S.OBLIGATIONS).items()
                  if name.startswith(_OBLIGATION) and _int(_d(row).get("day")) <= day)
    return over, [name.removeprefix(_OBLIGATION) for name in over
                  if _s(_d(rows.get(f"{day}:{name}")).get("result")) == "paid"]


def payments(simulation: Mapping[str, Any], places: Sequence[str], *, day: int, upkeep: int) -> dict[str, dict[str, Any]]:
    """What the sovereigns of the ``places`` still occupied at a week's end send them for the next, paid tomorrow:
    ``upkeep`` (a week of one band), out of a treasury that keeps ``WEEKS_KEPT`` such weeks behind it."""
    out: dict[str, dict[str, Any]] = {}
    for place in places:
        sovereign = A.sovereign_of(simulation, place)
        treasury = A.treasury_of_polity(sovereign)
        cash = _book.cash_of(_d(_sections.world_economy_of(simulation)), treasury)
        if f"{_OBLIGATION}{place}" in S.part(simulation, S.OBLIGATIONS):
            continue  # in a world of one-day weeks the last one ends today
        if sovereign and upkeep > 0 and cash >= (WEEKS_KEPT + 1) * upkeep:
            out[f"{_OBLIGATION}{place}"] = {"kind": "transfer", "payer": treasury, "payee": _book.households_of(place),
                                            "amount": upkeep, "day": day + 1, "polity": sovereign, "why": SOURCE}
    return out


__all__ = ["SOURCE", "act", "acts", "after_ambush", "ambushed", "chance", "contact", "hero_counts", "loyal", "most_bands",
           "occupations", "paid_today", "payments", "possible", "promise_over", "standing", "told", "turn"]
