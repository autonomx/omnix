"""The ``belief`` section's reductions (docs/rpg/design/belief-and-culture.md, section 15), called only by the reducer.

``apply`` takes the section as it is and one belief change, and returns the section after it; a change the section
can't take (a second pilgrimage, a sanctuary when one is held, a creed left that isn't held) raises
``BeliefRefused``, which the reducer turns into ``ChangeRejected``. Every collection is bounded here or by the daily
pruning (``BeliefPruned``): one pilgrimage, one penance, one sanctuary, three last days a creed, one forgiveness point
a creed, a cooldown a sanctuary place, two days of taboos broken.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

from .changes import (
    BeliefPruned, CreedLeft, CreedTaken, Forgiven, PenanceDone, PenanceLapsed, PenanceSet, PilgrimageBegun,
    PilgrimageEnded, RiteObserved, SanctuaryLeft, SanctuaryTaken, TabooBroken,
)

BELIEF_CHANGES = (CreedTaken, CreedLeft, RiteObserved, PenanceSet, PilgrimageBegun, PilgrimageEnded, PenanceDone,
                  PenanceLapsed, Forgiven, SanctuaryTaken, SanctuaryLeft, TabooBroken, BeliefPruned)
# The changes whose actor is a person doing an act of faith (section 12): the reducer refuses a minor among them.
ACTED = ("creed_taken", "rite_observed", "penance_set", "pilgrimage_begun", "sanctuary_taken")
COOLDOWN_MINUTES = 30 * 24 * 60  # every sanctuary ending starts 30 days with none there (section 10.1, Q-525)


class BeliefRefused(ValueError):
    """A belief change the section can't take."""


def _creed(held: Mapping[str, Any]) -> dict[str, Any]:
    row = _d(held.get("creed"))
    return {"held": _s(row.get("held")), "since": row.get("since"), "past": [dict(_d(item)) for item in _l(row.get("past"))]}


def apply(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    held = dict(_d(section))
    if isinstance(change, CreedTaken):
        creed = _creed(held)
        if creed["held"]:
            raise BeliefRefused(f"the hero holds {creed['held']}: renounce it first")
        held["creed"] = {**creed, "held": change.creed, "since": change.day}
    elif isinstance(change, CreedLeft):
        creed = _creed(held)
        if creed["held"] != change.creed:
            raise BeliefRefused(f"the hero doesn't hold {change.creed}")
        past = [*creed["past"], {"creed": change.creed, "from": creed["since"], "to": change.day}]
        held["creed"] = {"held": "", "since": change.day, "past": past}
        rites = _d(held.get("rites"))
        kept = {key: value for key, value in _d(rites.get(change.creed)).items() if key == "offering"}
        held["rites"] = {**{key: value for key, value in rites.items() if key != change.creed},
                         **({change.creed: kept} if kept else {})}
    elif isinstance(change, RiteObserved):
        if change.rite != "offering" and not change.held:
            raise BeliefRefused("a service or pilgrimage counts only while the creed is held")
        rites = _d(held.get("rites"))
        held["rites"] = {**rites, change.creed: {**_d(rites.get(change.creed)), change.rite: change.day}}
        if change.rite == "pilgrimage":
            counts = _d(held.get("pilgrimages"))
            held["pilgrimages"] = {**counts, change.creed: int(counts.get(change.creed) or 0) + 1}
    elif isinstance(change, PenanceSet):
        if _d(held.get("penance")):
            raise BeliefRefused("one penance is set at a time")
        held["penance"] = dict(change.penance)
    elif isinstance(change, PilgrimageBegun):
        if _d(held.get("pilgrimage")):
            raise BeliefRefused("a pilgrimage is under way")
        held["pilgrimage"] = {"creed": change.creed, "destination": change.destination, "begun": change.day,
                              "deadline": change.deadline, "penance": change.penance}
    elif isinstance(change, PilgrimageEnded):
        if _s(_d(held.get("pilgrimage")).get("creed")) != change.creed:
            raise BeliefRefused("no such pilgrimage under way")
        held.pop("pilgrimage", None)
    elif isinstance(change, (PenanceDone, PenanceLapsed)):
        if _s(_d(held.get("penance")).get("creed")) != change.creed:
            raise BeliefRefused("no such penance set")
        held.pop("penance", None)
    elif isinstance(change, Forgiven):
        points = _d(held.get("forgiven_through"))
        before = points.get(change.creed)
        point = max(change.through, before) if isinstance(before, int) and not isinstance(before, bool) else change.through
        held["forgiven_through"] = {**points, change.creed: point}
    elif isinstance(change, SanctuaryTaken):
        sanctuary = _d(held.get("sanctuary"))
        if _d(sanctuary.get("held")):
            raise BeliefRefused("the hero holds sanctuary already")
        if int(_d(sanctuary.get("cooldowns")).get(change.place) or 0) > change.minute:
            raise BeliefRefused("that place gives no sanctuary yet")
        held["sanctuary"] = {**sanctuary, "held": {"place": change.place, "taken": change.minute, "until": change.until}}
    elif isinstance(change, SanctuaryLeft):
        sanctuary = _d(held.get("sanctuary"))
        if _s(_d(sanctuary.get("held")).get("place")) != change.place:
            raise BeliefRefused("no sanctuary held there")
        cooldowns = {**_d(sanctuary.get("cooldowns")), change.place: change.minute + COOLDOWN_MINUTES}
        held["sanctuary"] = {"cooldowns": dict(sorted(cooldowns.items()))}
    elif isinstance(change, TabooBroken):
        if change.everyday:
            days = _d(held.get("broken_today"))
            today = [_s(item) for item in _l(days.get(str(change.day)))]
            held["broken_today"] = {**days, str(change.day): sorted({*today, *change.everyday})}
    elif isinstance(change, BeliefPruned):
        if change.past_kept is not None:
            held["creed"] = {**_creed(held), "past": [dict(row) for row in change.past_kept]}
        if change.cooldowns_ended:
            sanctuary = _d(held.get("sanctuary"))
            cooldowns = {place: until for place, until in _d(sanctuary.get("cooldowns")).items()
                         if place not in change.cooldowns_ended}
            held["sanctuary"] = {**sanctuary, "cooldowns": cooldowns}
        if change.days_dropped:
            held["broken_today"] = {day: rows for day, rows in _d(held.get("broken_today")).items()
                                    if day not in change.days_dropped}
    else:
        raise BeliefRefused(f"{getattr(change, 'type', '?')} is no belief change")
    return held


__all__ = ["ACTED", "BELIEF_CHANGES", "BeliefRefused", "COOLDOWN_MINUTES", "apply"]
