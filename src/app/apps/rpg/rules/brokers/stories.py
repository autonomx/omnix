"""Story jobs: prepared, then folded at the claim (guilds-and-fixers.md, section 7).

A broker's day records a pending brief (``board._brief``); after the commit, the session writes the story by a
``broker_story`` job, and the turn that folds its proposal checks the draft (``check_director``) and keeps it on a
new opportunity, adding nothing to the quest log, the world's people, places or knowledge. Taking the job folds the
draft for real, with ``director="broker"``: active at once, paid as an author's story at the hero's level.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.core.determinism import deterministic_rng
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import BriefRefused, QuestAdded, QuestStatusChanged, StateChange, StoryPrepared
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W
from app.apps.rpg.foundation.state.settlements import settlement_of

LONG_FROM_TOP = 2  # the top two grades write a long story; epic is never used (section 7)


def size_for(row: Mapping[str, Any], grade_index: int) -> str:
    return "long" if grade_index >= len(W.grades(row)) - LONG_FROM_TOP else "standard"


def brief_subject(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> str:
    """What a brief is about, by a seeded roll: a pressure, a master or a hireable goal of the broker's area, else
    the broker's own trade."""
    from app.apps.rpg.rules.brokers import opportunities as O
    from app.apps.rpg.rules.ecology import master_beaten

    world = _d(_sections.world_model_of(simulation))
    regions = set(W.served_regions(simulation, row))
    served = set(W.served(simulation, row))
    subjects: list[str] = []
    from app.apps.rpg.rules.pressures import pressure_regions

    subjects += [f"pressure:{pressure_id}" for pressure_id, region in pressure_regions(simulation) if region in regions]
    for region in sorted(regions):
        creature = _s(_d(_d(_d(world.get("region_play")).get(region)).get("master")).get("creature"))
        if creature and not master_beaten(simulation, creature):
            subjects.append(f"master:{creature}")
    for npc_id, goal in O.hireable_goals(simulation):
        place = _s(_d(_d(world.get("npcs")).get(npc_id)).get("location_id"))
        if settlement_of(world, place) in served:
            subjects.append(f"goal:{npc_id}:{_s(goal.get('goal_id'))}")
    subjects = sorted(set(subjects)) or [_s(row.get("id"))]
    return subjects[deterministic_rng(f"broker:brief:{_s(row.get('id'))}:{day}").randrange(len(subjects))]


def _story_number(simulation: Mapping[str, Any], broker_id: str) -> int:
    return S.counter(simulation, f"story:{broker_id}") + 1


def _draft(payload: Mapping[str, Any], opportunity_id: str, keeper: str) -> dict[str, Any]:
    options = {**_d(payload.get("options")), "size": _s(payload.get("size")) or "standard"}
    if keeper:
        options["giver"] = keeper
    return {"director": "broker", "draft_id": opportunity_id, "brief": _s(payload.get("brief")),
            "points": list(_l(payload.get("points"))), "options": options, "package": _d(payload.get("package"))}


def fold_broker_story(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A ``broker_story`` proposal (section 7): the draft checked against the campaign as it is, and kept on a new
    story opportunity (``StoryPrepared``); a draft the check refuses clears the brief and keeps the reason
    (``BriefRefused``), folded, so the next brief's prompt has it. A brief no longer pending folds nothing."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.quest.director import Refused, check_director

    simulation = _d(_sections.simulation_state_of(document))
    broker_id, brief_id = _s(payload.get("broker_id")), _s(payload.get("brief_id"))
    row = W.broker(simulation, broker_id)
    brief = _d(S.board(simulation, broker_id).get("brief"))
    if not row or _s(brief.get("brief_id")) != brief_id:
        return refused("the brief is no longer pending")
    opportunity_id = f"story:{broker_id}:{_story_number(simulation, broker_id)}"
    draft = _draft({**dict(payload), "size": _s(brief.get("size"))}, opportunity_id, next(iter(W.keepers(row)), ""))
    try:
        check_director(document, draft)
    except Refused as exc:
        return Folded([BriefRefused(broker_id=broker_id, brief_id=brief_id, reason=f"{exc.category}: {exc.reason}"[:600])])
    return Folded([StoryPrepared(opportunity_id=opportunity_id, broker_id=broker_id, brief_id=brief_id,
                                 grade=_s(brief.get("grade")), level=max(1, int(brief.get("level") or 1)), draft=draft,
                                 day=int(brief.get("day") or 0))])


def claim_story(document: Mapping[str, Any], row: Mapping[str, Any], opportunity: Mapping[str, Any], quest_id: str,
                keeper: str, block: Mapping[str, Any]) -> list[StateChange] | str:
    """The claim's fold (section 7): the prepared draft re-checked against the campaign as it is now and folded with
    ``director="broker"``, its row carrying the broker block and paid at the hero's level, then made active. A
    refusal's reason when the check refuses it (the caller makes the opportunity gone)."""
    from app.apps.rpg.rules.quest.director import Refused, check_director, reward_for

    simulation = _d(_sections.simulation_state_of(document))
    draft = _d(opportunity.get("draft"))
    if not draft:
        return "That story is no longer on offer."
    try:
        checked = check_director(document, {**draft, "director": "broker", "draft_id": _s(opportunity.get("id"))})
    except Refused as exc:
        return f"That work can't be taken now ({exc.category})."
    if checked.quest_id != quest_id:
        return "That work can't be taken now."
    changes: list[StateChange] = []
    for change in checked.changes:
        if isinstance(change, QuestAdded):
            quest = {**dict(change.quest), "broker": {**dict(block), "client": keeper},
                     "opportunity_id": _s(opportunity.get("id")),
                     "reward": reward_for(simulation, float(change.quest.get("pay") or 1.0))}
            change = change.model_copy(update={"quest": quest})
        changes.append(change)
    return [*changes, QuestStatusChanged(quest_id=quest_id, status="active")]


def brief_prompt(simulation: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    """What a ``broker_story`` job is told: the brief, the broker's words, the size, the last refusal's reason."""
    row = W.broker(simulation, broker_id)
    board = S.board(simulation, broker_id)
    brief = _d(board.get("brief"))
    return {"broker_id": broker_id, "brief_id": _s(brief.get("brief_id")), "subject": _s(brief.get("subject")),
            "grade": _s(brief.get("grade")), "level": int(brief.get("level") or 1),
            "size": _s(brief.get("size")) or "standard", "broker": W.name(row), "job": W.word(row, "job"),
            "keeper": next(iter(W.keepers(row)), ""), "last_refusal": _s(board.get("brief_reason"))}


__all__ = ["brief_prompt", "brief_subject", "claim_story", "fold_broker_story", "size_for"]
