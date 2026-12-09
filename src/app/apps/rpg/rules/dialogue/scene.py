"""The scene a person answers in (docs/rpg/design/storytelling.md, 6): what was just said here, by them and by the
others present, what they said to the hero before, what has just happened, and the scene's mood as a short phrase.

Pure: it reads the campaign and returns what the line's writer is told, so a conversation goes on from where it is
instead of starting afresh each turn. It decides nothing; the plan (``plan.py``) still decides what may be said.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines

SCENE_TICKS = 8  # exchanges this recent, with someone still here, are this scene's
SCENE_LINES = 6  # the most of this scene's exchanges the writer is told
EARLIER_LINES = 2  # and of the talks with this person before it
JUST_HAPPENED = 2  # the game's account of the hero's last turns today

_PARTS_OF_DAY = ((5, "deep night"), (8, "early morning"), (12, "morning"), (17, "afternoon"), (21, "evening"),
                 (24, "late night"))


def part_of_day(minutes: int) -> str:
    hour = (minutes % 1440) // 60
    return next(name for end, name in _PARTS_OF_DAY if hour < end)


def _names(simulation: Mapping[str, Any]) -> dict[str, str]:
    world = _d(_sections.world_model_of(simulation))
    index = _d(_sections.npc_index_of(simulation))
    people = {**index, **_d(world.get("npcs"))}
    return {npc_id: _s(_d(row).get("name")) for npc_id, row in people.items() if _s(_d(row).get("name"))}


def _mood(simulation: Mapping[str, Any], spoken_here: int, with_them: int) -> str:
    when = part_of_day(routines.clock(simulation))
    if not spoken_here:
        talk = "the talk has not begun"
    elif not with_them:
        talk = "others here have been talking with the hero; this is the first word with them"
    elif with_them < 3:
        talk = "the talk with them is under way"
    else:
        talk = "they have been talking a while"
    return f"{when}; {talk}"


def scene_context(simulation: Mapping[str, Any], runtime: Mapping[str, Any], speaker_id: str) -> dict[str, Any]:
    """What the writer of ``speaker_id``'s line is told of the scene: ``this_scene`` (the recent exchanges with anyone
    still here, oldest first, each with who answered), ``earlier_with_them`` (their talks with the hero before this
    scene), ``just_happened`` (the game's account of the hero's last turns) and ``mood``; empty parts are left out."""
    tick = int(simulation.get("tick") or 0)
    present = {_s(npc_id) for npc_id in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))}
    present.add(speaker_id)
    names = _names(simulation)
    exchanges = _d(_d(simulation.get("dialogue")).get("exchanges"))
    here: list[tuple[int, str, dict[str, Any]]] = []
    earlier: list[dict[str, Any]] = []
    for npc_id in sorted(present):
        for row in (_d(value) for value in _l(exchanges.get(npc_id))):
            said = {"hero": _s(row.get("player")), "they": _s(row.get("npc"))}
            if tick - int(row.get("tick") or 0) <= SCENE_TICKS:
                here.append((int(row.get("tick") or 0), npc_id, said))
            elif npc_id == speaker_id:
                earlier.append(said)
    here.sort(key=lambda item: item[0])  # a stable sort: one person's lines keep their order within a tick
    this_scene = [{"to": "them" if npc_id == speaker_id else names.get(npc_id, "someone here"),
                   "hero_said": said["hero"], "answer": said["they"]} for _, npc_id, said in here[-SCENE_LINES:]]
    journal = _d(_sections.player_journal_of(runtime))
    today = _d((_l(journal.get("entries")) or [{}])[-1])
    # What happened here since the hero came, without quest notices: the last rows at this place, back to where they
    # were elsewhere (real-people.md, 4: an errand told elsewhere is no business of theirs). Older rows have no place.
    hero_at = routines.hero_location(simulation)
    since: list[str] = []
    for row in reversed(_l(today.get("happened"))):
        if _s(_d(row).get("place")) != hero_at or not hero_at:
            break
        since.insert(0, _s(_d(row).get("text")))
    happened = [text for text in since[-JUST_HAPPENED:] if text]
    with_them = sum(1 for _, npc_id, _ in here if npc_id == speaker_id)
    return {key: value for key, value in {
        "mood": _mood(simulation, len(here), with_them),
        "this_scene": this_scene,
        "earlier_with_them": earlier[-EARLIER_LINES:],
        "just_happened": happened,
    }.items() if value}


__all__ = ["SCENE_TICKS", "part_of_day", "scene_context"]
