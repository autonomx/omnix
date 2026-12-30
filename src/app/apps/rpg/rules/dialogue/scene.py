"""The scene a person answers in (docs/rpg/design/storytelling.md, 6): what was just said here, by them and by the
others present, what they said to the hero before, what has just happened, and the scene's mood as a short phrase.

Pure: it reads the campaign and returns what the line's writer is told, so a conversation goes on from where it is
instead of starting afresh each turn. It decides nothing; the plan (``plan.py``) still decides what may be said.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.dialogue import reach
from app.apps.rpg.rules.dialogue.asks import settled_lately
from app.apps.rpg.rules.intrigue.rows import same_one
from app.apps.rpg.rules.noticing import heard, here_now, may_have

SCENE_TICKS = 8  # exchanges this recent, with someone still here, are this scene's
SCENE_LINES = 6  # the most of this scene's exchanges the writer is told
EARLIER_LINES = 2  # and of the talks with this person before it
# What stands by every word of a small talk the hero joined wherever a writer is shown it again (npc-chatter.md, 6).
SMALL_TALK = "small talk, not established: go along with it, build nothing on it"
JUST_HAPPENED = 2  # the game's account of the hero's last turns today
SAW_TODAY = 2  # what broke in on the scene here earlier today, the newest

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


def exchanges_shown(simulation: Mapping[str, Any], speaker_id: str,
                    also_id: str = "") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The kept exchanges the writer of ``speaker_id``'s line is shown, oldest first: this scene's, with anyone still
    here, and the last of their own talks with the hero before it. Each is ``{"npc_id", "row", "recent"}``, ``recent``
    when it is among the scene's last ``SCENE_LINES``. Only those they were there for, and ``also_id`` too when the
    same call writes a line of theirs (conduct-and-character.md, step 1b); one left out is not made up for. And only those of
    the one each of them takes the hero for (stealth-and-intrigue.md, 18)."""
    listeners = [person for person in (speaker_id, also_id) if person]
    tick = int(simulation.get("tick") or 0)
    present = {_s(npc_id) for npc_id in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))}
    exchanges = _d(_d(_sections.dialogue_of(simulation)).get("exchanges"))
    here: list[dict[str, Any]] = []
    earlier: list[dict[str, Any]] = []
    for npc_id in sorted({*present, speaker_id}):
        for row in _l(exchanges.get(npc_id)):
            if tick - int(_d(row).get("tick") or 0) <= SCENE_TICKS:
                here.append({"npc_id": npc_id, "row": _d(row)})
            elif npc_id == speaker_id:
                earlier.append({"npc_id": npc_id, "row": _d(row)})
    here.sort(key=lambda item: int(item["row"].get("tick") or 0))  # stable: one person's lines keep their order in a tick
    here = [{**item, "recent": index >= len(here) - SCENE_LINES} for index, item in enumerate(here)]
    return tuple([item for item in rows if all(heard(item["row"], item["npc_id"], person)
                                               and same_one(simulation, person, item["row"]) for person in listeners)]
                 for rows in (here, earlier[-EARLIER_LINES:]))  # type: ignore[return-value]


def _as_small_talk(row: Mapping[str, Any]) -> dict[str, str]:
    return {"small_talk": SMALL_TALK} if row.get("small_talk") is not None else {}


def _saw_today(simulation: Mapping[str, Any], rows: list[Any], hero_at: str, people: list[str],
               told: list[str]) -> list[str]:
    """What broke in on the scene here earlier today with all of ``people`` there (the game master's complications),
    but what ``told`` holds: a runner shouted of a stopped wagon beside a captain, who two turns later had never heard
    of it, the hero's own small acts since having pushed it out of ``just_happened``."""
    lines = {_s(_d(fact).get("told")) for fact_id, fact in _d(_sections.world_facts_of(simulation)).items()
             if _s(fact_id).startswith("complication:")} - {"", *told}
    seen = [_s(_d(row).get("text")) for row in rows
            if hero_at and _s(_d(row).get("place")) == hero_at and _s(_d(row).get("text")) in lines
            and _d(row).get(TOLD_GUISE) is not True and may_have(_d(row), people)]
    return list(dict.fromkeys(seen))[-SAW_TODAY:]


def scene_context(simulation: Mapping[str, Any], runtime: Mapping[str, Any], speaker_id: str,
                  also_id: str = "") -> dict[str, Any]:
    """What the writer of ``speaker_id``'s line is told of the scene: ``this_scene`` (the recent exchanges with anyone
    still here, oldest first, each with who answered), ``earlier_with_them`` (their talks with the hero before this
    scene), ``just_happened`` (the game's account of the hero's last turns), ``saw_here_today`` (what broke in on the
    scene here earlier today), ``they_asked_and_got`` (what they asked of the hero and the hero has met since
    yesterday, theirs alone), ``mood``, ``where_they_talk`` (the place, and
    whether under a roof) and ``people_here`` (what each is called, whether awake, and when their service can be had:
    improvements-after-vesper-9.md, 5); empty parts are left out. It
    holds only what they were there for, a turn's account only when they missed nothing in it, and only what
    ``also_id`` may have as well when the call writes a line of theirs too (conduct-and-character.md, step 1b)."""
    names = _names(simulation)
    here, before = exchanges_shown(simulation, speaker_id, also_id)
    talked = exchanges_shown(simulation, speaker_id)[0]
    earlier = [{"hero": _s(shown["row"].get("player")), "they": _s(shown["row"].get("npc")), **_as_small_talk(shown["row"])}
               for shown in before]
    this_scene = [{"to": "them" if shown["npc_id"] == speaker_id else names.get(shown["npc_id"], "someone here"),
                   "hero_said": _s(shown["row"].get("player")), "answer": _s(shown["row"].get("npc")),
                   **_as_small_talk(shown["row"])} for shown in here if shown["recent"]]
    journal = _d(_sections.player_journal_of(runtime))
    today = _d((_l(journal.get("entries")) or [{}])[-1])
    # What happened here since the hero came, without quest notices: the last rows at this place, back to where they
    # were elsewhere (real-people.md, 4: an errand told elsewhere is no business of theirs). Older rows have no place.
    hero_at = routines.hero_location(simulation)
    since: list[dict[str, Any]] = []
    for row in reversed(_l(today.get("happened"))):
        if _s(_d(row).get("place")) != hero_at or not hero_at:
            break
        since.insert(0, _d(row))
    present = [person for person in (speaker_id, also_id) if person]
    happened = [_s(row.get("text")) for row in since[-JUST_HAPPENED:] if _s(row.get("text")) and row.get(TOLD_GUISE) is not True
                and may_have(row, present)]
    with_them = sum(1 for shown in talked if shown["npc_id"] == speaker_id)
    now = here_now(simulation)
    from app.apps.rpg.rules.here_order import named_in_scene, SCENE_NAMED

    # The speaker first, then the others in the order that matters to the hero (after-hollowmere-plan.md, 7)
    others = dict.fromkeys(npc_id for npc_id in (*now["awake"], *now["asleep"]) if npc_id not in present)
    around = [*present, *named_in_scene(simulation, others)][:max(SCENE_NAMED, len(present))]
    return {key: value for key, value in {
        "mood": _mood(simulation, len(talked), with_them),
        "where_they_talk": reach.standing_in(simulation),
        "people_here": reach.here_told(simulation, around),
        "how_many_others_are_here": len(present) + len(others) - len(around),
        "this_scene": this_scene,
        "earlier_with_them": earlier,
        "just_happened": happened,
        "saw_here_today": _saw_today(simulation, _l(today.get("happened")), hero_at, present, happened),
        "they_asked_and_got": [] if also_id else [
            f"They asked something of the hero over {_s(row.get('about')) or 'this'}. The hero has met it: it is settled."
            for row in settled_lately(simulation, speaker_id)],
    }.items() if value}


__all__ = ["SCENE_TICKS", "SMALL_TALK", "exchanges_shown", "part_of_day", "scene_context"]
