"""What the world's people are up to, day by day (docs/rpg/design/undertakings.md, sections 4, 11 and 14). Pure.

The scheduler (``session/turn/world_tick.py``) calls these on its working copy, folding each before the next:

- ``wake``, at each piece's end: the settlement the hero is in becomes active, for good. No past is made up for it,
  so its first undertaking can begin the next day at the earliest;
- in the day's turn-over, after the economy's day: ``troubles_day`` (time settles some, ordinary life gives one),
  ``raise_day`` (sums raised), ``settle_day`` (what has everything opens, what failed ends), the stalls' look
  (``rules/economy/ventures.look``) and ``choose_day``;
- in each piece, after the law's tick: ``steps_due``, each step at its own last minute.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import SettlementWoke, StateChange
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.undertakings import choose as C
from app.apps.rpg.rules.undertakings import ending
from app.apps.rpg.rules.undertakings import steps as S
from app.apps.rpg.rules.undertakings import troubles as T
from app.apps.rpg.foundation.state.undertakings_book import live


def wake(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The hero's settlement, if it isn't active yet."""
    here = C.hero_settlement(simulation)
    if not here or here in C.active(simulation):
        return []
    return [SettlementWoke(settlement=here, day=day)]


def troubles_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The troubles time settles today, what the road ends or brings (``life_stories/road.py``), then ordinary life's,
    a settlement at a time."""
    from app.apps.rpg.foundation.state.changes import TroubleBegan, TroubleSettled
    from app.apps.rpg.rules.life_stories import road
    from app.apps.rpg.rules.settings import undertakings as setting
    from app.apps.rpg.rules.undertakings.people import never_picked, residents
    from app.apps.rpg.rules.undertakings.settled_life import may_live

    out = T.lapses(simulation, day)
    if setting(simulation) == "off":
        return out
    people = residents(simulation)
    fit = set().union(*people.values()) - never_picked(simulation, lawless=False) if people else set()
    settled = may_live(simulation)
    lapsed = {_s(change.trouble_id) for change in out if isinstance(change, TroubleSettled)}
    roads = road.day_of(simulation, day, may=fit | settled, over=lapsed)
    out += roads
    taken = {_s(change.trouble.get("who")) for change in roads if isinstance(change, TroubleBegan)}
    fit, settled = fit - taken, settled - taken  # one new trouble a person a day
    for settlement in C.active(simulation):
        out += T.ordinary(simulation, day, settlement, list(people.get(settlement) or ()), fit=fit, settled=settled)
    from app.apps.rpg.rules.undertakings.kinds.search import lost

    return [*out, *lost(simulation, day, pending=sum(isinstance(change, TroubleBegan) for change in out))]


def begun_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What those who have come to lead a settled life were in the middle of (``settled_life.begun_day``)."""
    from app.apps.rpg.rules.undertakings.settled_life import begun_day as begun

    return begun(simulation, day)


def raise_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    out: list[StateChange] = []
    for row in live(simulation).values():
        module = C.KINDS.get(_s(row.get("kind")))
        if module is not None and not row.get("end"):
            out += module.raised(simulation, row, day)
    return out


def settle_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What has everything opens, what failed ends; what follows one already done runs its days (a haul kept), and any
    other settled one ends (``ending.over``), so nobody is kept busy by a plan that is over.
    Each is read on the world as the ones before it left it (a trial fold): two settles never both take a teacher's
    last place or settle one trouble."""
    from app.apps.rpg.foundation.state.trial import Trial

    out: list[StateChange] = []
    trial = Trial(simulation)
    for undertaking_id in list(live(simulation)):
        now = trial.now
        row = _d(live(now).get(undertaking_id))
        module = C.KINDS.get(_s(row.get("kind")))
        if module is None:
            continue
        made: list[StateChange] = []
        if not row.get("end"):
            made = module.settled(now, row, day)
            if _s(_d(row.get("why")).get("aspiration")) and made:  # begun for what someone wants from life
                from app.apps.rpg.rules.aspirations.day import after_undertaking

                made = [*made, *after_undertaking(now, row, made, day)]
        else:
            made = ending.over(now, row, day)
            if not made and hasattr(module, "follows"):
                made = module.follows(now, row, day)
        made = causes.stamped(made, causes.PLAN, undertaking_id)
        trial.fold(made)
        out += made
    return out


def left_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What the troubles that have just ended leave behind them (``leaves.left_day``), for those an ordinary trouble may
    fall to."""
    from app.apps.rpg.rules.settings import undertakings as setting
    from app.apps.rpg.rules.undertakings import leaves
    from app.apps.rpg.rules.undertakings.people import never_picked, residents
    from app.apps.rpg.rules.undertakings.settled_life import may_live

    if setting(simulation) == "off" or not leaves.ended_lately(simulation, day):
        return []
    people = residents(simulation)
    fit = {npc for those in people.values() for npc in those} - never_picked(simulation, lawless=False)
    return leaves.left_day(simulation, day, people=people, may=fit | may_live(simulation))


def law_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The watch's day with other people's acts (``crime/others.watch_day``)."""
    from app.apps.rpg.rules.crime.others import watch_day

    return watch_day(simulation, day)


def choose_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    from app.apps.rpg.rules.undertakings.people import residents

    return C.choose(simulation, day, residents(simulation))


def steps_due(simulation: Mapping[str, Any], *, before: int, after: int) -> list[StateChange]:
    """Each hourly step whose last minute falls in the piece, at that minute."""
    out: list[StateChange] = []
    for undertaking_id, step in S.due(simulation, before, after):
        out += S.take(simulation, undertaking_id, _d(step), since=before)
    return out


def window_due(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[int, str] | None:
    """The first window whose minute falls in the piece, if any (``window.settle`` each, one at a time)."""
    from app.apps.rpg.rules.undertakings.window import due

    found = due(simulation, before, after)
    return found[0] if found else None


def others_due(simulation: Mapping[str, Any], *, before: int, after: int) -> list[StateChange]:
    """Other people's acts in the piece: the reports and hushes their noticers decided, a box found robbed."""
    from app.apps.rpg.rules.crime.others import tick

    return tick(simulation, before, after)


def doubts_told(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What members told each other of the hero the day before (``doubts.told_day``)."""
    from app.apps.rpg.rules.undertakings.doubts import told_day

    return told_day(simulation, day)


def doubts_acted(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What they do about it, a step a day at most (``doubts.acted_day``)."""
    from app.apps.rpg.rules.undertakings.doubts import acted_day

    return acted_day(simulation, day)


__all__ = ["begun_day", "choose_day", "doubts_acted", "doubts_told", "law_day", "others_due", "raise_day", "settle_day", "steps_due", "troubles_day", "wake",
           "window_due"]
