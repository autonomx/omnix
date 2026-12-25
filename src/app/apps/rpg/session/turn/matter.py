"""The quest log's buttons as turns: a deep quest's question settled, let lie or looked into (deep-quests.md, 4), and a
person's story followed or no longer (life-stories.md, 4)."""
from __future__ import annotations

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.session.turn.asked import Act, Answer, Asked, button, noted, Refused, refused_by
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn


def matter(asked: Asked) -> Answer:
    """A button of the quest log (deep-quests.md, 4): an ending taken, a question let lie, or a loose end looked into.
    The button said first what can't be undone, so it isn't asked again."""
    target = _s(asked.action.get("matter_id"))
    if asked.fighting:
        return Refused("matter_refused", "That can wait until the fight is over.")
    planned = PlannedAction(mechanic="settle", target_id=target, ticks=0, reason=target.partition("|")[0],
                            confirmed=True)
    resolution = resolve_turn(planned, asked.session, "")
    if resolution.refused:
        return refused_by("matter_refused", resolution)
    return Act(planned, button("settle", target_id=target, reason="log"), resolution)


def life_story(asked: Asked) -> Answer:
    """*Follow* on a person's card, or *Stop following* on their story's; no time passes and no model is called."""
    from app.apps.rpg.rules.life_stories.turns import follow, stop  # the mechanic's owning rule

    name = _s(asked.action.get("move"))
    move = {"follow": follow, "stop": stop}.get(name)
    chosen = move(asked.simulation, _s(asked.action.get("npc_id"))) if move else None
    if chosen is None:
        return Refused("life_story_refused")
    return noted("life_story", chosen, PlannedAction(mechanic="life_story", ticks=0, reason=name))


__all__ = ["life_story", "matter"]
