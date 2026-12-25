"""What the writer of a chapter is given (docs/rpg/design/life-stories.md, section 4, *Telling it*). Pure.

It is made of the chapter's own row, which holds only what the hero knows (``chapters.told_of``), in the lines
``plain`` says it in, and of what is public about the person. Every word of it has been through ``for_the_model``, so
no secret is in it. ``Brief`` keeps beside it what the check needs and the model isn't given: which ids its keys stand
for, which side the hero was on and whether anything came of what they did.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import chapters as C
from app.apps.rpg.rules.life_stories import closing, part, plain
from app.apps.rpg.rules.life_stories import events as E

WAYS_MOST = 8


@dataclass(frozen=True)
class Brief:
    """``data`` is what the model reads. The rest is for the check of what it writes."""

    data: dict[str, Any]
    name: str
    first: bool
    last: bool
    news: bool
    open_ids: dict[str, str] = field(default_factory=dict)
    goal_ids: dict[str, str] = field(default_factory=dict)
    sides: tuple[str, ...] = ()
    caused: bool = False
    titles: tuple[str, ...] = ()
    secrets: tuple[str, ...] = ()

    def lines(self) -> list[str]:
        """All of its text, for whoever asks whether something is in it. The number of a chapter is no part of it."""
        return _texts(self.data)


def _texts(value: Any) -> list[str]:
    if isinstance(value, Mapping):
        return [text for row in value.values() for text in _texts(row)]
    if isinstance(value, (list, tuple)):
        return [text for row in value for text in _texts(row)]
    return [value] if isinstance(value, str) else []


def digest(row: Mapping[str, Any]) -> str:
    """What a chapter's text is written from, in short: a text for another state of the row isn't its text."""
    told = {key: row.get(key) for key in ("n", "kind", "end", "about", "told", "open", "now")}
    return hashlib.sha256(json.dumps(told, sort_keys=True, default=str).encode()).hexdigest()[:16]


def secrets_of(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, ...]:
    """What must be in no chapter: the world's secrets, the lines of quests and old stories the hero hasn't come to,
    and what the person wants that the hero hasn't been told."""
    from app.apps.rpg.rules.aspirations.view import hidden_texts, wants_hidden
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.finds import withheld as finds_kept
    from app.apps.rpg.rules.quest.layers import withheld_lines

    world = _d(_sections.world_model_of(simulation))
    wants = [profile_of(simulation, npc_id).wants] if wants_hidden(simulation, npc_id) else []
    return tuple(text for text in [*secrets_held(world.get("npcs")), *withheld_lines(simulation), *finds_kept(simulation),
                                   *sorted(hidden_texts(simulation, npc_id)), *wants] if text)


def _when(day: Any, now: int) -> str:
    ago = now - int(day or 0)
    return "today" if ago <= 0 else "yesterday" if ago == 1 else f"{ago} days ago"


def _happened(simulation: Mapping[str, Any], row: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Each with when it was, and what it is to the story. Something somebody had in hand is dated by its end: when it
    began isn't known. A quarrel that ended for both of them that day is told once."""
    found = [{**({"means": line} if (line := plain.means_line(simulation, event, _d(row.get("about")), npc_id)) else {}),
             "when": ("ended " if event.get("kind") == E.PLAN else "")
             + _when(event.get("day"), int(row.get("day") or 0)), "lines": lines}
            for event in map(_d, _l(row.get("told"))) if (lines := plain.told_lines(simulation, event, npc_id))]
    return [one for at, one in enumerate(found) if one not in found[:at]]


def _open(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> list[tuple[str, str]]:
    day, still = int(row.get("day") or 0), int(row.get("n") or 1) > 1
    lines = [(_s(one.get("id")), plain.open_line(simulation, one, _s(story.get("npc_id")), day, still=still))
             for one in map(_d, _l(row.get("open")))]
    said = [line for _, line in lines]
    return [(one, line) for at, (one, line) in enumerate(lines) if line and line not in said[:at]]


def _so_far(simulation: Mapping[str, Any], story: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], day: int
            ) -> list[dict[str, Any]]:
    """The chapters before it, as they were told and how long ago; the facts of one that isn't written yet."""
    out = []
    for row in rows:
        when = _when(row.get("day"), day)
        if _s(row.get("text")):
            out.append({"n": row.get("n"), "told": when, "title": row.get("title"), "text": row.get("text")})
        else:
            facts = [line for one in _happened(simulation, row, _s(story.get("npc_id"))) for line in one["lines"]]
            facts += [line for _, line in _open(simulation, story, row)]
            out.append({"n": row.get("n"), "told": when, "not_written_yet": True, "facts": facts})
    return out


def _since(simulation: Mapping[str, Any], story: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]
           ) -> tuple[list[str], list[str]]:
    """What the chapters before said was open and this one doesn't, as the last of them that had it said it: (what the
    hero has learned is over, what they have heard nothing more of). A row that is full, or that tells of somebody's
    end, may have left out what is open still: then nothing is said of it."""
    *before, now = rows
    if len(_l(now.get("open"))) >= C.OPEN_MOST or _s(now.get("end")) in (C.MOVED, C.DIED):
        return [], []
    held = {_s(_d(one).get("id")) for one in _l(now.get("open"))}
    over = _heard_over(story, rows)
    lines = {one: line for row in before for one, line in _open(simulation, story, {**row, "n": 1, "open": [
        thing for thing in map(_d, _l(row.get("open"))) if thing.get("what") != E.CELL]})}
    here = [line for _, line in _open(simulation, story, {**now, "n": 1})]  # a quarrel one of the two has let go of
    left = {one: line for one, line in lines.items() if one not in held and line not in here}
    return [line for one, line in left.items() if one in over], [line for one, line in left.items() if one not in over]


def _heard_over(story: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> set[str]:
    """The troubles, wishes and debts whose end the hero had learned of by the last of ``rows``, and knew which it was:
    told in them, or waiting to be told. That two of them have made it up is the end of any quarrel between them."""
    day = int(rows[-1].get("day") or 0)
    known = [_d(event) for row in rows for event in _l(row.get("told"))]
    known += [C.told_of(event) for event in map(_d, _l(story.get("events")))
              if C.tells(event) and int(_d(event["learned"]).get("day") or 0) <= day]
    known += [_d(one) for event in known for one in _l(event.get("parts"))]
    over = {_s(event.get("of")) for event in known if event.get("what") and (
            event.get("kind") == E.OVER or event.get("kind") == E.WISH and event.get("how") in E.WISH_ENDS)
            or event.get("kind") == E.LOAN and event.get("how") not in ("made", "part", "missed")}
    ends = [(_d(event.get("end")), set(_l(event.get("who")))) for event in known if event.get("kind") == E.PLAN]
    mended = [who for end, who in ends if end.get("mended")]
    over |= {_s(end.get("need_answered")) for end, _ in ends}
    return over | {_s(one.get("id")) for row in rows for one in map(_d, _l(row.get("open")))
                   if one.get("kind") == "quarrel" and any({one.get("who"), one.get("about")} <= who for who in mended)}


def _goals(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Those of the person's own goals that may be told, and that the story may turn on; none once one is chosen."""
    from app.apps.rpg.rules.aspirations.view import goals_told

    if _s(story.get("goal")):
        return []
    rows = sorted(goals_told(simulation, _s(story.get("npc_id"))),
                  key=lambda row: (-int(row.get("priority") or 0), _s(row.get("goal_id"))))
    return [(_s(row.get("goal_id")), _s(row.get("summary"))) for row in rows if _s(row.get("goal_id")) and _s(row.get("summary"))]


def ways_of(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """What the hero could do now and what it costs, as the card offers it: for the newest chapter of the story they
    follow, and no other."""
    from app.apps.rpg.rules.life_stories.card import ways

    book = B.part_of(_sections.life_stories_of(simulation))
    chapters = _l(story.get("chapters"))
    if book[B.OPEN].get("id") != story.get("id") or row.get("end") or not chapters or chapters[-1].get("n") != row.get("n"):
        return []
    return ways(simulation, story)[:WAYS_MOST]


def _about(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.occupation import role_of

    person = _d(K.people(simulation).get(npc_id))
    return {key: value for key, value in {
        "name": plain.named(simulation, npc_id), "work": role_of(simulation, npc_id),
        "description": _s(person.get("description")), "bio": profile_of(simulation, npc_id).bio}.items() if value}


def _others(simulation: Mapping[str, Any], npc_id: str, text: str) -> list[dict[str, str]]:
    """Who else its lines name, with their work, so that nobody is made into somebody else."""
    from app.apps.rpg.rules.occupation import role_of

    return [{"name": name, "work": role_of(simulation, one)} for one, row in sorted(K.people(simulation).items())
            if one != npc_id and (name := _s(_d(row).get("name"))) and name in text]


def brief_of(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any],
             ways: Sequence[str] = ()) -> Brief:
    """The brief for one chapter of ``story``. ``ways`` as ``ways_of`` read them when it was asked for."""
    from app.apps.rpg.rules.secrets import for_the_model

    npc_id, opened = _s(story.get("npc_id")), closing.upto(story, row)
    upto = opened["chapters"]
    first, end = row.get("kind") == C.FIRST, _s(row.get("end"))
    open_rows, goals = _open(simulation, story, row), _goals(simulation, story)
    open_ids = {f"O{at}": one for at, (one, _) in enumerate(open_rows, start=1)}
    goal_ids = {f"G{at}": one for at, (one, _) in enumerate(goals, start=1)}
    happened, sides = _happened(simulation, row, npc_id), part.sided(opened)
    no_longer, last_heard = _since(simulation, story, upto)
    deeds = {_s(_d(deed).get("side")) for deed in _l(_d(story.get("opened")).get("deeds"))} if first else set()
    wording = [_s(_d(one).get("text")) for one in _l(story.get("wording"))][-1:]
    told = [_d(event) for one in upto for event in _l(one.get("told"))]
    told += [_d(one) for event in told for one in _l(event.get("parts"))]
    coin = any(event.get("kind") == E.COIN or event.get("kind") == E.LOAN and event.get("by") == E.HERO for event in told)
    data = {
        "PERSON": _about(simulation, npc_id),
        "SO_FAR": _so_far(simulation, story, upto[:-1], int(row.get("day") or 0)),
        "ABOUT": plain.about_line(simulation, _d(row.get("about")), npc_id) if row.get("about") else "",
        "CONCERN": wording[0] if wording else "",
        "CHAPTER": {"n": int(row.get("n") or 1), "first": first, "last": bool(end)},
        "HAPPENED": happened,
        "THE_HERO_BEFORE_THIS": [plain.DEEDS[side] for side in (part.FOR, part.AGAINST) if side in deeds],
        "OPEN": {key: line for key, (_, line) in zip(open_ids, open_rows)},
        "NO_LONGER_OPEN": no_longer,
        "LAST_HEARD": last_heard,
        "WHAT_MATTERS_TO_THEM": plain.goal_of(simulation, story) if _s(story.get("goal")) else "",
        "GOALS": {key: text for key, (_, text) in zip(goal_ids, goals)},
        "WAYS": [_s(way) for way in ways],
        "ANSWERS": {key: lines for key, lines in closing.answers(simulation, story, row).items() if lines} if end else {}}
    data["PEOPLE"] = _others(simulation, npc_id, " ".join(_texts({key: data[key] for key in (
        "SO_FAR", "HAPPENED", "OPEN", "WAYS", "GOALS", "ABOUT", "ANSWERS")})))
    secrets = secrets_of(simulation, npc_id)
    cleaned = for_the_model({key: value for key, value in data.items() if value}, secrets)
    return Brief(
        data=cleaned, name=plain.named(simulation, npc_id), first=first, last=bool(end),
        news=bool(happened), open_ids=open_ids, goal_ids=goal_ids, secrets=secrets,
        sides=tuple(sorted({*sides, *([part.FOR] if coin else [])})),
        caused=any(_d(event.get("hero")).get("caused") and (event.get("kind") != E.PLAN or "because" in part.says(event))
                   for event in told),
        titles=tuple(_s(one.get("title")) for one in upto[:-1] if _s(one.get("title"))))


__all__ = ["Brief", "WAYS_MOST", "brief_of", "digest", "secrets_of", "ways_of"]
