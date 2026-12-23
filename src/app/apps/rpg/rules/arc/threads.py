"""Reading a campaign's story threads (docs/rpg/design/main-story.md). Pure.

The ``arc`` section holds the threads: the main story (``main``, at most one unresolved) and up to two side threads
beside it, each its throughline, record, scope, clock and current act. These readers are what the other arc modules,
the narrator and the player's view see of it; only ``rules/arc`` writes it, through the reducer.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ARC_SCOPES, ARC_SIDE_THREADS, ARC_UNRESOLVED

SCOPES = ARC_SCOPES
MINUTES_PER_DAY = 24 * 60
MAX_ACTS = 20  # every thread's outer limit (Q-110)
SIDE_THREADS = ARC_SIDE_THREADS  # beside the main thread (Q-111); the reducer holds the same limit
SIDE_CAP = 8  # a force that cannot win its thread stops at Bold (Q-107, Q-113)
LOSS = 10  # a main thread from National up is lost here (Q-107)
MOVES_AT = (3, 6, 9)  # the force moves when ground first reaches these (section 4)
PROLOGUE_DAYS = 7  # an author's prologue waits this long at most before act 1 is written (section 1)
OFFER_BY_WORD_DAYS = 3  # a held act is offered by word after this (section 3)
STALL_CHOICE_DAYS = 3  # a stalled thread offers Retry and Let it go after this many failed days (section 3)
NEGLECT_DAYS = 14  # a side thread at its cap this long, untouched, fades (section 7)
DORMANT_DAYS = 30  # a side thread asleep this long fades; a main thread's next act is written anyway (section 7)
CANDIDATE_DAYS = 30  # a growth kept waiting longer than this is dropped (section 7)
UNRESOLVED = ARC_UNRESOLVED  # the reducer counts the same statuses
OPEN_ACT = frozenset({"available", "active", "inactive"})  # an act the clock runs on (section 4)
PARTS = ("link", "title", "premise", "question", "force")
WORDS = ((2, "Quiet"), (5, "Stirring"), (8, "Bold"), (10, "Ascendant"))


def arc_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.arc_of(simulation))


def threads(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(arc_of(simulation).get("threads")) if _s(_d(row).get("id"))]


def thread(simulation: Mapping[str, Any], thread_id: str) -> dict[str, Any] | None:
    return next((row for row in threads(simulation) if _s(row.get("id")) == thread_id), None)


def unresolved(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [row for row in threads(simulation) if _s(row.get("status")) in UNRESOLVED]


def main_thread(simulation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The main thread still unresolved, if there is one."""
    return next((row for row in unresolved(simulation) if row.get("main") is True), None)


def side_slots_free(simulation: Mapping[str, Any]) -> int:
    """How many side threads may still begin: every unresolved side thread holds a slot (Q-111)."""
    return max(0, SIDE_THREADS - sum(1 for row in unresolved(simulation) if row.get("main") is not True))


def candidates(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(arc_of(simulation).get("candidates")) if _s(_d(row).get("quest_id"))]


def rank(scope: Any) -> int:
    """A scope's place on the ladder (-1: none yet)."""
    return SCOPES.index(_s(scope)) if _s(scope) in SCOPES else -1


def cap(row: Mapping[str, Any]) -> int:
    """The most ground a thread's force may hold: a main thread at National or above may be lost (10); any other
    stops at 8 (Q-107, Q-113)."""
    return LOSS if row.get("main") is True and rank(row.get("scope")) >= rank("national") else SIDE_CAP


def ground_word(ground: int) -> str:
    """The card's word for the force's ground: never the number (section 4)."""
    return next(word for most, word in WORDS if int(ground) <= most)


def thread_fact(thread_id: str, name: str) -> str:
    """A thread's own fact (section 3): ``thread:<name>`` in an act is kept as this, and outlives the act."""
    return f"arc:{thread_id}:{name}"


def facts_of(thread_id: str, facts: Mapping[str, Any]) -> dict[str, Any]:
    prefix = thread_fact(thread_id, "")
    return {fact: _d(row).get("value") for fact, row in facts.items() if str(fact).startswith(prefix)}


def act_number(row: Mapping[str, Any]) -> int:
    """The number of the thread's last linked act (0: none yet)."""
    return max((int(_d(act).get("act") or 0) for act in _l(row.get("acts"))), default=0)


def current_act(row: Mapping[str, Any]) -> dict[str, Any]:
    return _d(row.get("act"))


def thread_of_quest(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any] | None:
    """The thread a quest is an act of (any act it linked, current or past)."""
    return next((row for row in threads(simulation)
                 if any(_s(_d(act).get("quest_id")) == quest_id for act in _l(row.get("acts")))), None)


def quest_row(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    return next((_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                 if _s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id), {})


def is_act(quest: Mapping[str, Any]) -> bool:
    return isinstance(quest.get("arc"), Mapping) and bool(_s(_d(quest.get("arc")).get("id")))


def acts_at_scope(row: Mapping[str, Any]) -> int:
    """How many acts the thread has spent at its established scope (the prompt's guide, Q-106)."""
    scope = _s(row.get("scope"))
    return sum(1 for act in _l(row.get("acts")) if _s(_d(act).get("scope")) == scope)


def cast_of(row: Mapping[str, Any]) -> set[str]:
    """Everyone an earlier act of the thread named by id (section 2a)."""
    return {_s(person) for act in _l(row.get("acts")) for person in _l(_d(act).get("cast")) if _s(person)}


def kept_people(simulation: Mapping[str, Any]) -> set[str]:
    """Whom the stories keep out of ordinary life: everyone an act of a thread that isn't over has named. One that is
    over keeps nobody (life-stories.md, Q-991)."""
    from app.apps.rpg.rules.life_stories.switch import on

    return set().union(*(cast_of(row) for row in (unresolved(simulation) if on() else threads(simulation))))


def places_of(row: Mapping[str, Any]) -> set[str]:
    return {_s(place) for act in _l(row.get("acts")) for place in _l(_d(act).get("places")) if _s(place)}


def revealed(row: Mapping[str, Any]) -> list[str]:
    return [_s(part) for part in _l(row.get("revealed")) if _s(part) in PARTS]


def is_shown(row: Mapping[str, Any]) -> bool:
    """Whether the hero knows the thread is a thread: its link is revealed, or the hero chose to carry it on (a
    pledge or a director quest grown, section 7)."""
    return "link" in revealed(row) or _s(row.get("source")) in {"pledge", "director"}


def pressures(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's pressures by id (the causal runtime's plan), which a force may be."""
    plan = _d(_d(simulation.get("causal_world_runtime")).get("pressure_plan"))
    return {_s(_d(row).get("pressure_id")): _d(row) for row in _l(plan.get("pressures")) if _s(_d(row).get("pressure_id"))}


def force_name(simulation: Mapping[str, Any], force_id: str) -> str:
    """The display name of a world's group, person or pressure."""
    world = _d(_sections.world_model_of(simulation))
    return (_s(_d(_d(world.get("groups")).get(force_id)).get("name"))
            or _s(_d(_d(world.get("npcs")).get(force_id)).get("name"))
            or _s(pressures(simulation).get(force_id, {}).get("name")))


def force_names(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The names the throughline check keeps out of an act's text while the force is unrevealed (section 2): the
    force's display name, a faction force's leader, and the leader's family name alone."""
    force = _d(_d(row.get("throughline")).get("force"))
    world = _d(_sections.world_model_of(simulation))
    force_id, names = _s(force.get("id")), [_s(force.get("name")), _s(pressures(simulation).get(_s(force.get("id")), {}).get("name"))]
    people = [_s(force.get("name"))] if _s(force.get("kind")) in {"person", "new_person"} else []
    for family in ("groups", "npcs"):
        entry = _d(_d(world.get(family)).get(force_id))
        if entry:
            names.append(_s(entry.get("name")))
            if family == "npcs":
                people.append(_s(entry.get("name")))
            leader = _s(entry.get("leader"))
            leader_row = _d(_d(world.get("npcs")).get(leader))
            leader_name = _s(leader_row.get("name")) or (leader if not leader.count(":") else "")
            if leader_name:
                names.append(leader_name)
                people.append(leader_name)
    for person in people:  # a person's family name alone, the force's own or a group's leader's ("Malrec")
        parts = person.split()
        if len(parts) > 1 and len(parts[-1]) >= 4 and parts[-1][:1].isupper():
            names.append(parts[-1])
    return [name for name in dict.fromkeys(name.strip() for name in names) if name]


def unrevealed_names(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """A thread's title and force names the hero has not learned (section 2)."""
    known, throughline = set(revealed(row)), _d(row.get("throughline"))
    names = [_s(throughline.get("title"))] if "title" not in known and _s(throughline.get("title")) else []
    return names + ([] if "force" in known else force_names(simulation, row))


def names_in(text: str, names: Sequence[str]) -> str:
    """The first of ``names`` ``text`` holds as a whole phrase, case ignored ("the Glass Synod" is caught; "glass
    beads" and "glass-buttoned" are not); "" when none. A single-word name (a leader's family name) matches only as
    written, capitalised, so "Stone" is caught and "the old stone bridge" is not."""
    for name in names:
        flags = 0 if len(name.split()) == 1 else re.IGNORECASE
        if name and re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, flags=flags):
            return name
    return ""


__all__ = ["CANDIDATE_DAYS", "DORMANT_DAYS", "LOSS", "MAX_ACTS", "MINUTES_PER_DAY", "MOVES_AT", "NEGLECT_DAYS",
           "OFFER_BY_WORD_DAYS", "OPEN_ACT", "PARTS", "PROLOGUE_DAYS", "SCOPES", "SIDE_CAP", "SIDE_THREADS",
           "STALL_CHOICE_DAYS", "UNRESOLVED", "act_number", "acts_at_scope", "arc_of", "candidates", "cap", "cast_of",
           "current_act", "facts_of", "force_name", "force_names", "ground_word", "is_act", "is_shown", "main_thread", "names_in",
           "places_of", "pressures", "quest_row", "rank", "revealed", "side_slots_free", "thread", "thread_fact",
           "thread_of_quest", "threads", "unresolved", "unrevealed_names"]
