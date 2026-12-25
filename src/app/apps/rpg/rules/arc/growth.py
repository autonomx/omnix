"""The hero's other stories and the threads (docs/rpg/design/main-story.md, 5 and 7). Pure.

**Weaving** (Q-95): a story from a *reveal* lead may be asked to tie into a running thread, by a seeded roll named
``rpg.arc.weave`` at 1 in 3 (``weave_for``, which also picks the thread). A story whose fold carries the weave is
marked woven (``ArcWoven``) only if it passes ``ties_to_the_story`` (``woven``); otherwise it plays as an ordinary
story. Completing a woven story pushes the force back by 1 and records its ending. A pledge's story, a director
quest, an author's story and an act are never woven.

**Growing** (Q-112): a finished story quest that is neither an act nor woven (Q-121) asks the game master whether it
continues as a thread (``gm_thread_grow``, ``fold_grow``): with a side slot free the story becomes the thread's act 1
and act 2 is asked for at once; with none, the growth is kept as a candidate, asked about again when a slot frees.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ArcActLinked,
    ArcCandidateDropped,
    ArcCandidateKept,
    ArcJobWanted,
    ArcRecorded,
    ArcStarted,
    ArcWoven,
    QuestAdded,
    QuestBottomReached,
    QuestStatusChanged,
    StateChange,
)
from app.apps.rpg.foundation.state.quest_layers import layered, layers_of, loose_state
from app.apps.rpg.foundation.state import arc_book as _threads

WEAVE_ODDS = 3  # 1 in 3 (Q-95)
WOVEN_GROUND = -1


def weave_for(simulation: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any]) -> str:
    """The thread a lead's story is asked to tie into ("" for none): only a reveal lead's, only into a thread running
    and not stalled, at 1 in 3, the thread picked by the same seeded roll."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    if _s(lead.get("kind")) != "reveal":
        return ""
    running = [row for row in _threads.unresolved(simulation) if _s(row.get("status")) == "running"
               and _s(row.get("source")) not in {"pledge", "director"}]
    if not running:
        return ""
    seed = _sections.rng_seed_of(simulation)
    seed = seed if isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed < 2 ** 64 else 0
    roll = rng_for(seed, 0, "rpg.arc.weave", stable_sub_index(lead_id))
    if roll.randrange(WEAVE_ODDS) != 0:
        return ""
    return _s(running[roll.randrange(len(running))].get("id"))


def _story_source(quest: Mapping[str, Any], simulation: Mapping[str, Any]) -> str:
    """Where a story came from: the hero's pledge or their own director quest (their own threads), else grown."""
    if _s(quest.get("director")) == "player":
        return "director"
    lead = _d(_d(_d(_sections.direction_of(simulation)).get("leads")).get(_s(quest.get("lead_id"))))
    return "pledge" if _s(lead.get("kind")) == "pledge" else "grown"


def woven(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> list[StateChange]:
    """A story folded this turn with a weave, tied into its thread when it ties to the story (section 5)."""
    from app.apps.rpg.rules.arc.acts import story_cast, ties_to_the_story

    made: list[StateChange] = []
    for change in applied:
        if not isinstance(change, QuestAdded) or not _s(change.quest.get("weave")):
            continue
        row = _threads.thread(simulation, _s(change.quest["weave"]))
        quest = _threads.quest_row(simulation, change.quest_id) or {**change.quest, "quest_id": change.quest_id}
        if row is None or _s(row.get("status")) != "running" or _threads.is_act(quest) \
                or _story_source(quest, simulation) != "grown":
            continue
        cast, places = story_cast(simulation, quest)
        facts = [_s(_d(fact).get("fact")) for step in _l(quest.get("steps"))
                 for way in (_l(_d(step).get("any_of")) or [step]) for fact in _l(_d(way).get("sets"))]
        if ties_to_the_story(simulation, row, cast, places, facts):
            made.append(ArcWoven(thread_id=_s(row["id"]), quest_id=change.quest_id))
    return made


def weave_free(simulation: Mapping[str, Any], thread_id: str, changes: Sequence[StateChange]) -> bool:
    """Whether a story asked to tie into ``thread_id`` names none of the thread's unrevealed title and force: a
    story that does folds as an ordinary story, its weave dropped (section 5: a failed weave costs nothing)."""
    row = _threads.thread(simulation, thread_id)
    if row is None:
        return False
    names = _threads.unrevealed_names(simulation, row)
    return not any(_threads.names_in(text, names) for text in _written(changes))


_WRITTEN_QUEST_KEYS = ("title", "objective", "description", "premise", "stakes", "truth", "steps", "endings", "layers")


def _written(changes: Sequence[StateChange]) -> list[str]:
    """The texts a story's writer wrote, as an act's check reads them (``check_act``): never a name the package
    copies in from the world (its giver's, its places'), which names a person, not what the person is part of."""
    from app.apps.rpg.foundation.state.changes import GoalAdded, InventionAdded, KnowledgeAdded, QuestAdded, SecretAdded
    from app.apps.rpg.rules.quest.story_package import texts_of

    texts: list[str] = []
    for change in changes:
        if isinstance(change, QuestAdded):
            texts += texts_of([change.quest.get(key) for key in _WRITTEN_QUEST_KEYS])
        elif isinstance(change, InventionAdded):
            texts += [change.name, *texts_of([change.row, change.play])]
        elif isinstance(change, GoalAdded):
            texts += texts_of(change.goal)
        elif isinstance(change, KnowledgeAdded):
            texts += texts_of(change.facts)
        elif isinstance(change, SecretAdded):
            texts.append(change.secret)
    return texts


def woven_thread(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any] | None:
    return next((row for row in _threads.threads(simulation) if quest_id in {_s(item) for item in _l(row.get("woven"))}), None)


def stories_ended(simulation: Mapping[str, Any], applied: Sequence[StateChange], *, revision: int,
                  now: int) -> list[StateChange]:
    """A story quest's end, for the threads: a woven one's ending recorded (and, completed, the force pushed back by
    1); any other finished story, not an act, asked whether it grows into a thread (sections 5 and 7). A quest of
    layers is asked at its bottom instead, once, and an author's too (Q-833)."""
    from app.apps.rpg.rules.arc.clock import ground_changes
    from app.apps.rpg.rules.quest.story import story_fact

    made: list[StateChange] = []
    for change in applied:
        if isinstance(change, QuestBottomReached):
            made += _bottom_grown(simulation, change.quest_id, revision, now)
        if not isinstance(change, QuestStatusChanged) or change.status not in {"completed", "failed"}:
            continue
        quest = _threads.quest_row(simulation, change.quest_id)
        if quest.get("story") is not True or _threads.is_act(quest):
            continue
        owner = woven_thread(simulation, change.quest_id)
        if owner is not None:
            if _s(owner.get("status")) in _threads.UNRESOLVED:
                from app.apps.rpg.rules.consequences import fact_value

                key = _s(fact_value(simulation, story_fact(change.quest_id, "ending")))
                ending = settled_ending(quest) if layered(quest) else next(
                    (_d(row) for row in _l(quest.get("endings")) if _s(_d(row).get("key")) == key), {})
                made.append(ArcRecorded(thread_id=_s(owner["id"]), entry={
                    "kind": "woven", "quest_id": change.quest_id, "title": _s(quest.get("title")), "status": change.status,
                    "ending": {"title": _s(ending.get("title")), "told": _s(ending.get("told"))}, "minute": now}))
                if change.status == "completed":
                    made += ground_changes(owner, WOVEN_GROUND, minute=now, reason="woven story", revision=revision)
            continue  # woven or grown, never both (Q-121)
        if layered(quest):
            continue
        grown_id = f"grown-{_threads_slug(change.quest_id)}"
        if _threads.thread(simulation, grown_id) is None:
            made.append(ArcJobWanted(thread_id=grown_id, job="grow", revision=revision, minute=now,
                                     quest_id=change.quest_id))
    return made


def settled_ending(quest: Mapping[str, Any]) -> dict[str, Any]:
    """The deepest ending taken in a quest of layers, as a story's ending is told."""
    for layer in reversed(layers_of(quest)):
        ending = next((_d(row) for row in _l(layer.get("endings"))
                       if _s(layer.get("settled_by")) and _s(_d(row).get("id")) == _s(layer.get("settled_by"))), None)
        if ending is not None:
            how = _d(ending.get("failure")) if layer.get("settled_failed") is True else ending
            return {"title": _s(ending.get("label")), "told": _s(how.get("told"))}
    return {}


def _bottom_grown(simulation: Mapping[str, Any], quest_id: str, revision: int, now: int) -> list[StateChange]:
    """A quest of layers at its bottom with something in it that never added up: whether that becomes a thread."""
    quest = _threads.quest_row(simulation, quest_id)
    if (_s(quest.get("status")) != "completed" or _threads.is_act(quest) or woven_thread(simulation, quest_id) is not None
            or not any(loose_state(layer) in {"shown", "cold"} for layer in layers_of(quest))):
        return []
    grown_id = f"grown-{_threads_slug(quest_id)}"
    if _threads.thread(simulation, grown_id) is not None:
        return []
    return [ArcJobWanted(thread_id=grown_id, job="grow", revision=revision, minute=now, quest_id=quest_id)]


def _threads_slug(quest_id: str) -> str:
    """A grown thread's id part: the story's slug and a short hash of its whole id, so two stories whose slugs agree
    (cut at 60 characters, or differing only in punctuation) never grow into one thread."""
    import hashlib

    from app.apps.rpg.rules.quest.story_package import slug

    digest = hashlib.sha256(quest_id.encode("utf-8")).hexdigest()[:8]
    return f"{slug(quest_id.rsplit(':', 1)[-1])[:60] or 'story'}-{digest}"


def candidate_asked(simulation: Mapping[str, Any], *, revision: int, now: int) -> list[StateChange]:
    """A slot free and a growth waiting: the newest candidate asked about again (section 7)."""
    waiting = _threads.candidates(simulation)
    growing = _d(_threads.arc_of(simulation).get("growing"))
    if not waiting or growing or _threads.side_slots_free(simulation) <= 0:
        return []
    newest = waiting[-1]
    quest_id = _s(newest.get("quest_id"))
    return [ArcCandidateDropped(quest_id=quest_id),
            ArcJobWanted(thread_id=f"grown-{_threads_slug(quest_id)}", job="grow", revision=revision, minute=now,
                         quest_id=quest_id)]


def fold_grow(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A thread grown from a finished story (``gm_thread_grow``, section 7): a full throughline (hidden as any is),
    a force (a world group, person or pressure, or a person of the story), the story's scope (Personal or Local) and
    its first loose ends; the story becomes act 1, act 2 is asked for at once. With no side slot free, kept as a
    candidate. A failed or empty call keeps the story an ordinary finished one."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.arc.acts import check_throughline, story_cast
    from app.apps.rpg.rules.quest import story as _story
    from app.apps.rpg.rules.quest import story_package as _package
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    thread_id = _s(payload.get("thread_id"))
    wanted = _d(_d(_threads.arc_of(simulation).get("growing")).get(thread_id))
    revision = int(payload.get("revision") if payload.get("revision") is not None else -1)
    if not wanted or revision != int(wanted.get("revision") or 0):
        return refused("no growth is waited for, or it was asked for in another timeline")
    quest_id = _s(wanted.get("quest_id"))
    quest = _threads.quest_row(simulation, quest_id)
    grows = bool(quest.get("bottom")) if layered(quest) else quest.get("story") is True
    if not grows or _threads.is_act(quest) or woven_thread(simulation, quest_id) is not None:
        return refused("only a finished story that is neither an act nor woven grows (Q-121)")
    if payload.get("failed") is True or payload.get("grows") is False:  # it stays an ordinary finished story
        return Folded([ArcCandidateDropped(quest_id=quest_id)])
    scope = _s(payload.get("scope")).casefold() or "personal"
    try:
        if scope not in {"personal", "local"}:
            raise _package.Refused("a grown thread starts at Personal or Local")
        throughline = check_throughline(simulation, _d(payload.get("throughline")))
        force = _d(throughline.get("force"))
        cast, places = story_cast(simulation, quest)
        if force.get("kind") == "new_person":
            raise _package.Refused("a grown thread's force is the world's, or a person of the story")
    except _package.Refused as exc:
        return refused(str(exc))
    notes = [_package.text_of(note, 300) for note in _l(payload.get("loose_ends"))[:3] if _s(note)]
    now = clock(simulation)
    if _threads.side_slots_free(simulation) <= 0:  # every slot full: kept for when one frees
        from app.apps.rpg.rules.consequences import fact_value

        key = _s(fact_value(simulation, _story.story_fact(quest_id, "ending")))
        ending = _s(settled_ending(quest).get("title")) or next(
            (_s(_d(row).get("title")) for row in _l(quest.get("endings")) if _s(_d(row).get("key")) == key), "")
        return Folded([ArcCandidateKept(candidate={"quest_id": quest_id, "loose_end": notes[0] if notes else "",
                                                   "ending": ending, "kept_at_minute": now,
                                                   "needs": [*cast[:6], *places[:4]]})])
    source = _story_source(quest, simulation)
    act_entry = {"kind": "act", "quest_id": quest_id, "act": 1, "title": _s(quest.get("title")), "scope": scope,
                 "status": _s(quest.get("status")), "grown": True, "minute": now}
    return Folded([
        ArcStarted(thread_id=thread_id, source=source,  # type: ignore[arg-type]
                   thread={"main": False, "throughline": throughline, "notes": notes, "started_minute": now,
                           "from_story": quest_id}),
        ArcActLinked(thread_id=thread_id, quest_id=quest_id, act=1, scope=scope, notes=notes,
                     title=_s(quest.get("title")), cast=cast, places=places),
        ArcRecorded(thread_id=thread_id, entry=act_entry),
        ArcJobWanted(thread_id=thread_id, job="act", act=2, revision=revision, minute=now)])


__all__ = ["WEAVE_ODDS", "candidate_asked", "fold_grow", "settled_ending", "stories_ended", "weave_for", "weave_free", "woven", "woven_thread"]
