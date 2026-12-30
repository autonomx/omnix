"""One stretch of living, the part of a turn that lets its time happen (docs/rpg/design/after-hollowmere-plan.md,
section 2): what the hours did to the hero, what they brought in the world, what that led to, what the hero knows of it,
and whom it changed.

An ordinary turn is one stretch, a turn in which days pass has several (``days.py``), and both live it here. It is in three
pieces, for an ordinary turn does other things between them (it draws the scene's map, keeps the story's pace): ``live``,
``consequences._knowledge`` and ``told_and_changed``. Each stretch compares the campaign with ``session``, what it was as the
stretch began, so what came true in one is not new again in the next.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.later import beside_their_news
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.rules.word.deeds import witnesses
from app.apps.rpg.session.turn.body import BodyStep, body_said, drained_said, lived_through, members_said
from app.apps.rpg.session.turn.consequences import _people_changed, led_to
from app.apps.rpg.session.turn.health_told import health_told
from app.apps.rpg.session.turn.resolved import Resolution
from app.apps.rpg.session.turn.seen import came_and_went
from app.apps.rpg.session.turn.turn_world import TurnWorld
from app.apps.rpg.session.turn.world_tick import clock_minute, move_on


@dataclass
class Stretch:
    """What a stretch came to. ``changes``: what was written after the act's own changes, in its order. ``again``: the act
    as it must be played instead, when its hours held something it stops for; nothing else of the stretch holds then."""

    lived: BodyStep | None = None
    changes: list[StateChange] = field(default_factory=list)
    causal: dict[str, Any] = field(default_factory=dict)
    seen: list[str] = field(default_factory=list)  # what the hours did to the hero, who came and went, the news
    bodily: list[str] = field(default_factory=list)  # of those, how the hero's and the companions' bodies stand after it
    quest_lines: list[str] = field(default_factory=list)  # what it led to
    notices: list[str] = field(default_factory=list)
    witnessed: dict[str, Any] | None = None
    again: Resolution | None = None


def live(work: TurnWorld, session: Mapping[str, Any], resolution: Resolution, *, turn_key: str, ahead: Ahead,
         whom: Reading | None = None, learned: Sequence[StateChange] = (), folded: Sequence[StateChange] = (),
         on_road: int = 0, resting: bool = False, player: bool | None = True, counted: bool = True,
         stops: Callable[[Any], Resolution | None] | None = None) -> Stretch:
    """The first piece: from the hero's body to what the time led to. ``work`` holds the act's changes already.

    ``player``: whether the hero did something in the world, ``None`` for a game put back, which leads nowhere. ``folded``:
    what the load folded in before the act. ``stops``: the act played again up to the minute a grave illness begins."""
    began = _d(_sections.simulation_state_of(session))
    world = work.part()  # the world's own part, kept apart from what the hero did
    out = Stretch()
    # step 6a: what the turn's time did to the hero's body; a setback's hours or a forced sleep run the turn on
    out.lived = lived = lived_through(work.document, minutes=resolution.minutes, stepped=resolution.stepped,
                                      needs=resolution.needs, changes=resolution.changes, now=clock_minute(session),
                                      turn_key=turn_key)
    work.fold(lived.changes)
    minutes = resolution.minutes + lived.minutes
    # who saw the turn's deeds, before the world's tick moves anyone (news-and-reputation.md, section 3)
    out.witnessed = witnesses(began, work.simulation, resolution.changes)
    seen: list[str] = []
    if minutes:  # the world moves on only when time passed
        out.causal, seen = move_on(world, minutes=minutes, turn_key=turn_key, on_road=on_road, ahead=ahead)
        health = out.causal.pop("health", {})
        out.again = stops(health.get("grave_from")) if stops is not None else None
        if out.again is not None:
            return out
        out.notices += health.get("notices") or []
    back, back_seen = came_and_went(session, world.document, learned)  # a settlement come back to, a region come into
    if back:
        world.fold(back)
        seen = [*seen, *back_seen]
    # what the hero held or had ready, when the turn's time, a rest or a fall ended it (edge-reactions-and-sustain.md, 4)
    slipped = work.fold(held_abilities.lived(work.simulation, [*resolution.changes, *lived.changes], resting=resting,
                                             counted=counted))
    out.bodily = [*body_said(session, work.document, resolution.lines), *drained_said(session, work.document),
                  *members_said(session, work.document)]
    seen = [*lived.lines, *held_abilities.told(slipped), *out.bodily, *seen]
    brought = [*lived.changes, *slipped, *world.changes]
    after = work.part()  # what it led to
    if player:  # step 5: what it led to
        out.quest_lines = led_to(after, [*folded, *resolution.changes, *brought], seen=out.witnessed,
                                 start=clock_minute(session), whom=whom, before=began, told=seen)
    elif player is not None and (went_on := [*folded, *brought]):
        # the hero did nothing in the world, but what the load folded in and the turn's hours brought still lead
        # somewhere (delayed-consequences.md, 3); a game put back had its effects already. No one's talk is overheard
        # on such a turn (ambient-talk.md, 3: the player's turn in the world only)
        out.quest_lines = led_to(after, went_on, player=False, whom=whom, before=began, told=seen)
    out.seen, out.quest_lines = beside_their_news(seen, out.quest_lines)
    out.changes = [*brought, *after.changes]
    return out


def told_and_changed(work: TurnWorld, session: Mapping[str, Any], applied: Sequence[StateChange], *,
                     turn_key: str, everyone: bool = True) -> tuple[list[StateChange], list[str]]:
    """The third piece: what is told of an illness, and who was changed by all of it, with the notices of both. Not
    ``everyone`` for a game put back, in which nothing happened; on every other turn the world's day may have passed, a
    refused one too, and a death noted by no one is lost."""
    ailing, notices = health_told(work.simulation)
    made = work.fold(ailing)
    if not everyone:
        return made, notices
    changed, told_of = _people_changed(work, session, [*applied, *made], turn_id=turn_key, facts=work.facts.first)
    return [*made, *changed], [*notices, *told_of]


__all__ = ["Stretch", "live", "told_and_changed"]
