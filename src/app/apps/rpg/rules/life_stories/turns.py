"""The life stories in a turn (docs/rpg/design/life-stories.md, sections 4 and 7). Pure: the record as it is after the
turn, and the player's two choices, whom to follow and nobody.

``kept`` comes last of what follows from a turn, over all its changes. A story that ended pays the hero a little
experience, the same for every ending (Q-982); one that only made room for others isn't over.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.foundation.state.changes import LifeStoriesKept, LifeStoryTold, StateChange
from app.apps.rpg.rules.life_stories import chapters as C
from app.apps.rpg.rules.life_stories import record

ENDED_XP = 20  # about what stepping into a fight on the road pays


@dataclass(frozen=True)
class Chosen:
    """What a choice of the player's changes, and the lines it is told in; ``refused`` with the reason in them."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False


def on(simulation: Mapping[str, Any]) -> bool:
    """Whether a life story may open: the setting, and the two that move the people it is about."""
    from app.apps.rpg.rules.settings import ambitions, life_stories, undertakings

    return life_stories(simulation) and undertakings(simulation) != "off" and ambitions(simulation)


def book_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return B.part_of(_sections.life_stories_of(simulation))


def _moved(was: Mapping[str, Any], now: Mapping[str, Any], day: int) -> list[StateChange]:
    parts = {key: now[key] for key in (B.OPEN, B.ASIDE, B.OVER, B.DEEDS) if now[key] != was[key]}
    return [LifeStoriesKept(day=day, **parts)] if parts else []


def written(book: Mapping[str, Any], changes: Sequence[StateChange], simulation: Mapping[str, Any]) -> list[str]:
    """That a chapter can be read now, for each that came with this turn: until its text is there, nothing is said of
    it."""
    from app.apps.rpg.rules.life_stories.plain import named
    from app.apps.rpg.rules.quest.progress import QuestNotice

    held, out = {_s(row.get("id")): row for row in [*B.stories(book), *book[B.OVER]]}, []
    for change in changes:
        story = held.get(change.story_id) if isinstance(change, LifeStoryTold) and change.text else None
        if story is None:
            continue
        name, last = named(simulation, _s(story["npc_id"])), _s(story.get("end")) not in ("", C.ROOM)
        out.append(f"The last chapter of the story of {name} is in your quests." if last else
                   f"The first chapter of the story of {name} is in your quests." if change.n == 1 else
                   f"There is a new chapter in the story of {name}, in your quests.")
    return [QuestNotice(line) for line in out]


def _said(was: Mapping[str, Any], now: Mapping[str, Any], simulation: Mapping[str, Any]) -> list[str]:
    """That a story has opened or is over, for the player alone: nobody in the world is told of it."""
    from app.apps.rpg.rules.life_stories.plain import named
    from app.apps.rpg.rules.quest.progress import QuestNotice

    before, story = {_s(row.get("id")): row for row in B.stories(was)}, now[B.OPEN]
    out = [f"The story of {named(simulation, _s(row.get('npc_id')))} has come to its end."
           for row in _ended(was, now)]
    if story and _s(story["id"]) != _s(was[B.OPEN].get("id")):
        name = named(simulation, _s(story["npc_id"]))
        out.append(f"You take up the story of {name} again." if _s(story["id"]) in before else
                   f"You follow the story of {name} now. It is in your quests, and goes on without you too.")
    return [QuestNotice(line) for line in out]


def _ended(was: Mapping[str, Any], now: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The stories that came to an end between the two; not one that only made room."""
    held = {_s(row.get("id")) for row in B.stories(was)}
    return [row for row in now[B.OVER] if _s(row.get("id")) in held and _s(row.get("end")) != C.ROOM]


def _paid(was: Mapping[str, Any], now: Mapping[str, Any], simulation: Mapping[str, Any]
          ) -> tuple[list[StateChange], list[str]]:
    """The experience for a story that came to its end, the same for every ending."""
    from app.apps.rpg.rules.player.progression import gain

    return gain(simulation, ENDED_XP) if _ended(was, now) else ([], [])


def kept(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange]
         ) -> tuple[list[StateChange], list[str]]:
    """The record after a turn, as a change when it moved, and what the player is told of it. With the setting off no
    story opens, and the open one is put aside, once; those there are go on noticing."""
    was, opens = book_of(after), on(after)
    if not opens and not B.stories(was) and not was[B.OVER]:
        return [], []
    news = written(was, changes, after)
    day = K.today(after)
    now = record.kept_after(was, before, after, changes, day=day, opens=opens, stop=bool(was[B.OPEN]) and not opens)
    made = _moved(was, now, day)
    if not made:
        return [], news
    earned, said = _paid(was, now, after)
    return [*made, *earned], [*news, *_said(was, now, after), *said]


def follow(simulation: Mapping[str, Any], npc_id: str) -> Chosen:
    """The player follows somebody: a story opens on them, or theirs is taken up where it stood. One put aside may have
    come to its end meanwhile: then this is its last chapter."""
    was = book_of(simulation)
    if not on(simulation):
        return Chosen(lines=["Life stories are off in this campaign."], refused=True)
    if npc_id and _s(was[B.OPEN].get("npc_id")) == npc_id:
        return Chosen(lines=["You follow their story already."], refused=True)
    now = record.kept_after(was, simulation, simulation, [], day=K.today(simulation), follow=npc_id)
    theirs = [now[B.OPEN], *_ended(was, now)]
    if not npc_id or npc_id not in {_s(row.get("npc_id")) for row in theirs}:
        return Chosen(lines=["There is nothing in their life to follow, as far as you know."], refused=True)
    earned, said = _paid(was, now, simulation)
    return Chosen([*_moved(was, now, K.today(simulation)), *earned], [*_said(was, now, simulation), *said])


def stop(simulation: Mapping[str, Any], npc_id: str = "") -> Chosen:
    """The player follows nobody. The story stands where it is, and can be taken up again."""
    from app.apps.rpg.rules.life_stories.plain import named
    from app.apps.rpg.rules.quest.progress import QuestNotice

    was = book_of(simulation)
    who = _s(was[B.OPEN].get("npc_id"))
    if not who or npc_id not in ("", who):
        return Chosen(lines=["You don't follow their story."], refused=True)
    now = record.kept_after(was, simulation, simulation, [], day=K.today(simulation), stop=True, opens=False)
    return Chosen(_moved(was, now, K.today(simulation)),
                  [QuestNotice(f"You stop following the story of {named(simulation, who)}. You can take it up again.")])


__all__ = ["Chosen", "ENDED_XP", "book_of", "follow", "kept", "on", "stop"]
