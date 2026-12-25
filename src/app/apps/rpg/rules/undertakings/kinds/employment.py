"""``employment``: finding work with someone (docs/rpg/design/undertakings.md, section 5). Pure.

It answers ``wants_out`` of someone who doesn't sell from a place. It must have a place of work in the settlement that takes hands (a shop, or a place that
serves) with someone who keeps it, fewer than ``HANDS_MOST`` working there, not the person's own. One talk with the
keeper there, then the keeper's view decides: taken on, their work from that day a ``hand`` at the place in its
keeper's hours (``WorkChanged``, which ``work_of`` and ``role_of`` read), the trouble answered; or turned away, the
trouble still open. It pays nobody by name: an employer's payroll stays its settlement's households' (section 5).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange, TroubleSettled, WorkChanged
from app.apps.rpg.rules.undertakings.kinds import talk as T
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.foundation.state.settlements import settlement_at

KIND = "employment"
ANSWERS = ("wants_out",)
LAWLESS = False
HANDS_MOST = 3
TAKEN_ON = 50  # in a hundred, for even characters


def weight(character: Any) -> int:
    return character.trait("caution") + (6 - character.trait("greed")) + 2


def _hands(simulation: Mapping[str, Any], place: str) -> list[str]:
    """Who works at the place now, by a job or the world's own writing (not a guess)."""
    from app.apps.rpg.rules.occupation import work_of

    world = _d(_sections.world_model_of(simulation))
    found = []
    for npc in sorted(_d(world.get("npcs"))):
        work = work_of(simulation, str(npc))
        if work is not None and not work.guessed and work.place == place:
            found.append(str(npc))
    return found


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """Places that take hands, with their keeper: (place, [keeper])."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules import whose_place
    from app.apps.rpg.rules.economy import ventures
    from app.apps.rpg.rules.occupation import handed_from, keepers_at, trades_from, work_of

    world = _d(_sections.world_model_of(simulation))
    if trades_from(world, npc_id) or ventures.sells(simulation, npc_id) or handed_from(simulation, npc_id):
        return []  # whoever sells from a place already has their counter (section 5), a handed one included
    mine = work_of(simulation, npc_id)
    found = []
    for place in sorted(open_places(world)):
        if settlement_at(simulation, place) != settlement or (mine and mine.place == place):
            continue
        location = _d(_d(world.get("locations")).get(place))
        if whose_place.access(world, place) != "shop" and not M.serves_guests(location):
            continue
        keepers = [npc for npc in keepers_at(simulation, place) if npc != npc_id and npc in _d(world.get("npcs"))]
        if keepers and len(_hands(simulation, place)) < HANDS_MOST:
            found.append((place, keepers[:1]))
    return found


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    place, keepers = trade
    if not keepers:
        return None
    steps = T.talks(simulation, [(npc_id, keepers[0], place)], settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"place": place, "keeper": keepers[0]}, steps=steps)


raised = T.nothing
follows = T.follows


def _row(simulation: Mapping[str, Any], npc_id: str, place: str, keeper: str, day: int, uid: str) -> dict[str, Any]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import guessed_step, job_hours, jobs_of, marked, work_of

    before = work_of(simulation, npc_id)
    left = [_d(row) for row in _l(_d(jobs_of(simulation).get(npc_id)).get("left"))]
    if before is not None and not before.guessed and before.place:
        left = [*left, {"where": before.place, "for": before.for_, "day": day, "how": "well"}][-3:]
    start, end = job_hours(work_of(simulation, keeper), (8, 17))  # a span the jobs book keeps
    schedule = routines.written_days(_d(_sections.world_model_of(simulation))).get(npc_id) or []
    return {"what": "hand", "where": place, "for": keeper, "hours": [start, end], "since": day, "undertaking": uid,
            "replaces": [] if marked(schedule) else list(guessed_step(schedule) or ()), "left": left}


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    aim = _d(undertaking.get("aim"))
    seeker, keeper, place = T.leader(undertaking), _s(aim.get("keeper")), _s(aim.get("place"))
    if len(_hands(simulation, place)) >= HANDS_MOST:
        return T.ended(undertaking, today, "dropped", {"no_room": True})
    theirs, mine = T.character(simulation, keeper), T.character(simulation, seeker)
    chance = TAKEN_ON + 6 * (theirs.trait("warmth") - 3) - 6 * (theirs.trait("caution") - 3) + 6 * (
        mine.trait("candour") - 3)
    uid = _s(undertaking.get("id"))
    if T.roll(simulation, "employment", uid, today) >= chance:
        return T.ended(undertaking, today, "failed", {"turned_away": keeper})
    trouble = T.trouble_of(simulation, undertaking)
    return [WorkChanged(npc_id=seeker, row=_row(simulation, seeker, place, keeper, today, uid)),
            *([TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=today)]
              if trouble.get("state") == "open" else []),
            *T.ended(undertaking, today, "worked", {"taken_on": keeper})]


__all__ = ["ANSWERS", "HANDS_MOST", "KIND", "LAWLESS", "begun", "follows", "means", "raised", "settled", "weight"]
