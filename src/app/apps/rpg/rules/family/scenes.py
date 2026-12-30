"""The home's time together (docs/rpg/design/family.md, sections 7 and 8): home rests, family scenes, a wedding's
scene, and the closeness that moves with them. Pure.

- **A home rest** is a full rest (``RestTaken``) at the home's place with a resident there (a spouse keeping it, a
  child in care at home): the home's ``last_home_day`` set, each child at home closer to the hero by +3 (once a day;
  once in seven days while days are let pass, after-hollowmere-plan.md, 2), and, where one is pending, a **family scene** (+5 each, once a day).
- **A scene is pending** when a child came into the home since the last scene (a birth, an adoption), a milestone
  is committed and not yet told, or the hero was away more than 30 days. The scene is a ``FamilyScene``: who is there,
  the milestones it may tell (then marked told), and what it is about. The turn's narrator writes it from that and
  nothing else (the romance scene's sibling: committed state only, the hero described, never quoted; no new fact).
  Nothing else commits a milestone: a scene that claims one not committed is the narrator's claim check's to refuse.
- **A wedding's scene** is committed with the wedding (``acts.wed``): the couple, the place and the guests.
- **A gift a child likes** (a ``gift:`` regard move up) brings them closer to the hero by +2, once a day.
- The scene is the turn's only; the next turn clears it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ClosenessChanged, FamilyScene, HomeSet, RegardChanged, RestTaken, StateChange,
)
from app.apps.rpg.foundation.state.changes_days import QUIET_EVERY, DayPassed

HOME_REST, SCENE, GIFT = 3, 5, 2
ABSENCE_DAYS = 30


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "someone"


def children_at_home(simulation: Mapping[str, Any]) -> list[str]:
    """The children in the hero's care who live at the home."""
    family = K.family_of(simulation)
    place = _s(_d(family.get("home")).get("place"))
    return sorted(child for child, care in _d(family.get("care")).items()
                  if place and _s(_d(care).get("state")) in ("cared", "grace") and _s(_d(care).get("home")) == place
                  and K.alive(simulation, child))


def _keeper(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import companions

    keeper = _s(_d(K.family_of(simulation).get("home")).get("keeper"))
    return keeper if keeper and K.alive(simulation, keeper) and keeper not in companions(simulation) else ""


def _counted(simulation: Mapping[str, Any], child: str, reason: str, day: int) -> bool:
    row = _d(_d(_d(K.family_of(simulation).get("closeness")).get(child)).get(K.HERO))
    today = _d(row.get("today"))
    return today.get("day") == day and reason in _l(today.get("counted"))


def _rested_lately(simulation: Mapping[str, Any], child: str, day: int) -> bool:
    """Whether a night at home brought them closer within the last seven days: what days let pass are held to."""
    last = _d(_d(_d(K.family_of(simulation).get("closeness")).get(child)).get(K.HERO)).get("home_day")
    return isinstance(last, int) and day - last < QUIET_EVERY


def pending(simulation: Mapping[str, Any], day: int) -> list[str]:
    """Why a family scene is due, in words for the narrator ("" reasons are none)."""
    family = K.family_of(simulation)
    last = _d(family.get("last_scene"))
    since = int(last.get("day")) if isinstance(last.get("day"), int) else -1
    why: list[str] = []
    for child in children_at_home(simulation):
        care = _d(_d(family.get("care")).get(child))
        if int(care.get("since") or 0) > since and child not in _l(last.get("children")):
            why.append(f"{_name(simulation, child)} is new to the home")
    if untold(simulation):
        why.append("a milestone to tell")
    home_day = _d(family.get("home")).get("last_home_day")
    if isinstance(home_day, int) and day - home_day > ABSENCE_DAYS:
        why.append("the hero home after a long time away")
    return why


def untold(simulation: Mapping[str, Any]) -> list[dict[str, str]]:
    """Milestones committed and not yet told, of the children at home."""
    milestones = _d(K.family_of(simulation).get("milestones"))
    return [{"child": child, "kind": _s(_d(row).get("kind"))} for child in children_at_home(simulation)
            for row in _l(milestones.get(child)) if not _d(row).get("told")]


def home_rest(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """A full rest at home with a resident there: the day remembered, closeness, and a pending scene."""
    from app.apps.rpg.rules.family.home import MILESTONE_WORDS

    home = _d(K.family_of(simulation).get("home"))
    place = _s(home.get("place"))
    if not place or not any(isinstance(change, RestTaken) and change.location_id == place for change in changes):
        return [], []
    children, keeper = children_at_home(simulation), _keeper(simulation)
    if not children and not keeper:
        return [], []
    day = K.today(simulation)
    why = pending(simulation, day)
    passing = any(isinstance(change, DayPassed) for change in changes)
    made: list[StateChange] = [HomeSet(home={**home, "last_home_day": day})]
    for child in children:
        if not _counted(simulation, child, "home_rest", day) and not (passing and _rested_lately(simulation, child, day)):
            made.append(ClosenessChanged(npc_id=child, with_id=K.HERO, delta=HOME_REST, reason="home_rest", day=day))
    if not why:
        return made, ["You rest at home."]
    told = untold(simulation)
    words = "; ".join(f"{_name(simulation, row['child'])} {MILESTONE_WORDS.get(row['kind'], row['kind'])}"
                      for row in told)
    made.append(FamilyScene(scene={
        "kind": "home", "day": day, "place": place, "residents": [*([keeper] if keeper else []), *children],
        "children": children, "milestones": told,
        "about": "an evening at home with the household, " + ", ".join(why)
                 + (f"; what may be told: {words}" if words else "; it establishes nothing new")}))
    for child in children:
        if not _counted(simulation, child, "family_scene", day):
            made.append(ClosenessChanged(npc_id=child, with_id=K.HERO, delta=SCENE, reason="family_scene", day=day))
    return made, ["You rest at home, with your household around you."]


def wedding_scene(simulation: Mapping[str, Any], npc_id: str, place: str, guests: Sequence[str],
                  day: int, before: str = "before those who came to see it") -> FamilyScene:
    """The wedding's scene, committed with it: the couple, the place and the guests who saw it."""
    return FamilyScene(scene={"kind": "wedding", "day": day, "place": place, "residents": [npc_id, *guests],
                              "children": [], "milestones": [],
                              "about": f"the hero's wedding to {_name(simulation, npc_id)}, in the way of their "
                                       f"people, {before}"})


def gifts(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """A gift a child in the hero's care likes: closer by +2, once a day."""
    day = K.today(simulation)
    cared = set(_d(K.family_of(simulation).get("care")))
    made: list[StateChange] = []
    for change in changes:
        if (isinstance(change, RegardChanged) and change.reason.startswith("gift:") and change.delta > 0
                and not change.guise and change.npc_id in cared and not _counted(simulation, change.npc_id, "gift", day)
                and not any(isinstance(other, ClosenessChanged) and other.npc_id == change.npc_id for other in made)):
            made.append(ClosenessChanged(npc_id=change.npc_id, with_id=K.HERO, delta=GIFT, reason="gift", day=day))
    return made


def scenes(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """Family's part of the consequence step for the home's time together; last turn's scene cleared."""
    made, lines = home_rest(simulation, changes)
    made += gifts(simulation, changes)
    scened = any(isinstance(change, FamilyScene) for change in [*changes, *made])
    if not scened and _d(K.family_of(simulation).get("scene")):
        made.append(FamilyScene(scene={}))
    return made, lines
