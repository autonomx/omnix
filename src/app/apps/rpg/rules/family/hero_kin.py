"""The hero's own kin (docs/rpg/design/family.md, section 9, Q-393): the wizard's structured choices made into one
graph by code, validated, and committed at launch as one ``HeroKinMade``. Pure.

Up to three relatives, each a choice ``{"who", "name", "location_id"?, "line"?}`` with, by ``who``:

- ``parent``: a mother or father (``parent``, ``by: birth``); two parents are partners by ``parents`` (``wed`` by
  default, ``couple``, ``separated`` or ``ended``);
- ``step_parent``: ``partner_of`` (the slot of a chosen parent) and ``state``; ``raised`` makes them the hero's
  parent ``by: raising`` (and the siblings' who share that parent);
- ``sibling``: ``shares`` (the slots of the chosen parents they share; every chosen birth parent by default);
- ``spouse``: a real ``wed`` tie to the hero;
- ``child``: ``grown`` (needs an ``elder`` hero) or young, living with the hero's spouse or with a kin chosen here
  (``lives_with``, a slot); the spouse is their other parent unless ``spouse_parent`` is false.

Slots are 1, 2, 3 in the order given. A choice that can't be made whole is refused with the reason; nothing is made
from a background's words (the model may propose a structure, which the player accepts in the wizard).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.changes import HeroKinMade

MOST = 3
WHO = ("parent", "step_parent", "sibling", "spouse", "child")
PARTNER_STATES = ("wed", "couple", "separated", "ended")
NAME_MOST = 60


class KinRefused(ValueError):
    """A hero's family that can't be made whole, with the reason."""


def _id(slot: int) -> str:
    return f"person:hero_kin:{slot}"


def _slot(value: Any, chosen: Mapping[int, Mapping[str, Any]], who: tuple[str, ...]) -> int:
    slot = value if isinstance(value, int) and not isinstance(value, bool) else 0
    if slot not in chosen or _s(chosen[slot].get("who")) not in who:
        raise KinRefused(f"slot {value!r} names no {' or '.join(who)} chosen here")
    return slot


def hero_kin(simulation: Mapping[str, Any], choices: Sequence[Mapping[str, Any]], *, band: str = "adult",
             home: str = "") -> HeroKinMade | None:
    """The one change that makes the hero's kin, or ``None`` for none; ``KinRefused`` with the reason."""
    rows = [_d(row) for row in choices or ()]
    if len(rows) > MOST:
        raise KinRefused(f"at most {MOST} relatives")
    if band not in ("adult", "elder"):
        raise KinRefused("the hero is an adult or an elder")
    if not rows:
        return HeroKinMade(hero={"band": band}) if band != "adult" else None
    chosen = {index: row for index, row in enumerate(rows, start=1)}
    locations = _d(_d(simulation.get("world_model")).get("locations"))
    people: list[dict[str, Any]] = []
    for slot, row in chosen.items():
        who, name = _s(row.get("who")), " ".join(_s(row.get("name")).split())
        if who not in WHO:
            raise KinRefused(f"{who or '?'} is not a relative the wizard offers")
        if not name or len(name) > NAME_MOST:
            raise KinRefused(f"relative {slot} needs a name of at most {NAME_MOST} letters")
        where = _s(row.get("location_id"))
        where = where if where in locations else home
        young = who == "child" and row.get("grown") is not True
        if who == "child" and not young and band != "elder":
            raise KinRefused("a grown child needs an elder hero")
        people.append({"id": _id(slot), "name": name, "role": "", "description": _s(row.get("line"))[:200],
                       "location_id": where, "hero_kin": who, **pronouns.for_made(row, row.get("line")),
                       **({"age_band": "child", "stage": "young_child"} if young else
                          {"age_band": "elder" if who in ("parent", "step_parent") and band == "elder" else "adult"})})
    parents = [slot for slot, row in chosen.items() if _s(row.get("who")) == "parent"]
    if len(parents) > 2:
        raise KinRefused("two parents at most")
    spouses = [slot for slot, row in chosen.items() if _s(row.get("who")) == "spouse"]
    if len(spouses) > 1:
        raise KinRefused("one spouse at a time")
    ties: list[dict[str, Any]] = []

    def tie(tie_id: str, kind: str, a: str, b: str, **fields: Any) -> None:
        ties.append({"id": tie_id, "kind": kind, "a": a, "b": b, "since": "before", **fields})

    for slot in parents:
        tie(f"kin:hero:{slot}:parent", "parent", _id(slot), K.HERO, by="birth")
    if len(parents) == 2:
        state = _s(chosen[parents[0]].get("parents") or chosen[parents[1]].get("parents")) or "wed"
        if state not in PARTNER_STATES:
            raise KinRefused(f"two parents are wed, a couple, separated or parted, not {state}")
        tie("kin:hero:parents:partner", "partner", _id(parents[0]), _id(parents[1]),
            **({"state": "wed", "ended": "before", "why": "parted"} if state == "ended" else {"state": state}))
    for slot in spouses:
        tie(f"kin:hero:{slot}:partner", "partner", *sorted((K.HERO, _id(slot))), state="wed")
    siblings = [slot for slot, row in chosen.items() if _s(row.get("who")) == "sibling"]
    for slot in siblings:
        tie(f"kin:hero:{slot}:sibling", "sibling", K.HERO, _id(slot),
            half=len(parents) == 2 and len(_shares(chosen[slot], chosen)) == 1)
        for parent in _shares(chosen[slot], chosen):
            tie(f"kin:hero:{slot}:parent:{parent}", "parent", _id(parent), _id(slot), by="birth")
    for slot, row in chosen.items():
        if _s(row.get("who")) != "step_parent":
            continue
        partner = _slot(row.get("partner_of"), chosen, ("parent",))
        state = _s(row.get("state")) or "wed"
        if state not in PARTNER_STATES[:3]:
            raise KinRefused(f"a step-parent is wed, a couple or separated, not {state}")
        # The one-partner rule, said here as the wizard says it (the reducer would refuse it without a reason).
        together = _s(chosen[parents[0]].get("parents") or chosen[parents[1]].get("parents")) or "wed" \
            if len(parents) == 2 else ""
        if together in ("wed", "couple"):
            raise KinRefused("your parents are together: for a step-parent, they must have parted or separated")
        if together == "separated" and state == "wed":
            raise KinRefused("a separated parent may not marry again: make the step-parent their partner instead")
        tie(f"kin:hero:{slot}:partner", "partner", *sorted((_id(partner), _id(slot))), state=state)
        if row.get("raised") is True:
            tie(f"kin:hero:{slot}:parent", "parent", _id(slot), K.HERO, by="raising")
            for sibling in siblings:
                if partner in _shares(chosen[sibling], chosen):
                    tie(f"kin:hero:{slot}:parent:{sibling}", "parent", _id(slot), _id(sibling), by="raising")
    care: dict[str, Any] = {}
    for slot, row in chosen.items():
        if _s(row.get("who")) != "child":
            continue
        tie(f"kin:hero:{slot}:parent", "parent", K.HERO, _id(slot), by="birth")
        if spouses and row.get("spouse_parent") is not False:
            tie(f"kin:hero:{slot}:parent:{spouses[0]}", "parent", _id(spouses[0]), _id(slot), by="birth")
        if row.get("grown") is True:
            continue
        with_whom = (_slot(row.get("lives_with"), chosen, ("spouse", "parent", "step_parent", "sibling"))
                     if row.get("lives_with") is not None else spouses[0] if spouses else 0)
        if not with_whom:
            raise KinRefused("a young child lives with your spouse or a kin chosen here")
        people[slot - 1]["location_id"] = people[with_whom - 1]["location_id"]
        care[_id(slot)] = {"state": "cared", "since": 0, "home": "", "with": _id(with_whom)}
    return HeroKinMade(people=people, ties=ties, hero={"band": band}, care=care)


def _shares(row: Mapping[str, Any], chosen: Mapping[int, Mapping[str, Any]]) -> list[int]:
    parents = [slot for slot, other in chosen.items() if _s(other.get("who")) == "parent"]
    named = row.get("shares")
    if named is None:
        return parents
    return [slot for slot in (named if isinstance(named, list) else []) if slot in parents]
