"""The game master's stories: quests made from a conversation (docs/rpg/design/dynamic-quests.md). Pure.

A lead (``rules/quest/leads.py``) asks the story job for a package: a short story told as a quest, with its cast, its
places and things, a hidden truth one of its people keeps, its first chapter's stages (each with its ways through),
what its people know, an opposition with goals of its own, and its endings. The model writes it; this module decides
what of it is played. ``fold_story`` checks the package against the world and itself, all or nothing (section 3), and
folds it in as ordinary changes: the new entries (``InventionAdded``, marked as the package's so the world's review
never files them, Q-18), the keeper's secret, the opposition's hidden goals, what people know, the endings' fact
effects, and the quest's full row, ``held``. ``story_turn`` offers a held quest when its giver is with the hero, lets
an untaken offer, an unoffered story and a stale lead lapse, and ends a story whose next chapter never came.
``fold_chapter`` appends a chapter. ``public_row`` is a story quest's row as it may leave the server (section 4).

A story's facts are its own: the package names them shortly (``noticed``) and they are kept as
``quest:<quest id>:<name>``, so a story never decides an outcome the world's author left to the hero.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import given_int as _given_int, safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.arc_book import thread
from app.apps.rpg.foundation.state.changes import (
    PopulationFolded,
    BeatAdvanced, ConversationHeard, DialogueExchanged, FactClaimed, FactEffectsAdded, FactSet, GoalAdded,
    InventionAdded, KnowledgeAdded, KnowledgeShared, LeadUsed, QuestAdded, QuestChapterAdded, QuestOffered,
    QuestStatusChanged, QuestStepCompleted, RevisionRestored, SecretAdded, SecretRevealed, StateChange,
)
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.rules import later, routines
from app.apps.rpg.rules.consequences import moved_people, world_facts
from app.apps.rpg.rules.intrigue.quests import takes_for_another
from app.apps.rpg.rules.quest.due import due_told, stage_hours
from app.apps.rpg.rules.quest.layers import layered
from app.apps.rpg.rules.quest.story_package import (
    _check_package, ACT_BY_WORD_DAYS, CHAPTER_DAYS, checked_stages, ending_fact,
    endings_reachable as endings_reachable, fact_value as fact_value, HELD_DAYS, LEAD_DAYS, Limits as Limits,
    MAX_CONDITIONS as MAX_CONDITIONS, MAX_STAGES as MAX_STAGES, MIN_STAGES as MIN_STAGES, MINUTES_PER_DAY,
    OFFER_DAYS, Package, PERCENT_MOST as PERCENT_MOST, refuse_secrets, Refused, revealed_fact,
    SETS_MOST as SETS_MOST, SHARES as SHARES, slug as slug, STANDING_MOST as STANDING_MOST, STORIES_PER_DAY,
    STORY_BEATS_PER_DAY as STORY_BEATS_PER_DAY, STORY_BEATS_PER_STORY as STORY_BEATS_PER_STORY,
    story_fact as story_fact, texts_of,
)
from app.apps.rpg.foundation.state.party_book import held_members
from app.apps.rpg.rules.routines import present_now
_PUBLIC_KEYS = ("quest_id", "id", "title", "objective", "description", "premise", "status", "giver_id", "offered_by",
                "tier", "story", "archived", "reward", "rewards", "chapter", "accepted_at_minute", "offered_at_minute",
                "ended_at_minute", "awaiting_since_minute", "places", "giver_name", "director", "sealed", "personal_of")
_HELD_KEYS = frozenset({"held_minutes", "chapter_held_minutes"})  # quest/held.py


def generation_on(simulation: Mapping[str, Any]) -> bool:
    """Whether the game master may make stories here: on unless the world's author switched it off (Q-21). A
    campaign that does not say reads as on."""
    return _d(_sections.campaign_rules_of(simulation)).get("story_quests") is not False


def leads(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(_d(_sections.direction_of(simulation)).get("leads")).items()}


def pending_lead(simulation: Mapping[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """The lead a story is to be written from. One of a companion's own waits while they are held
    (stealth-and-intrigue.md, 15)."""
    held = held_members(simulation)
    return next(((lead_id, row) for lead_id, row in leads(simulation).items() if row.get("status") == "pending"
                 and not (row.get("kind") == "personal" and row.get("npc_id") in held)), None)


def stories_today(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    day = clock(simulation) // MINUTES_PER_DAY
    return int(_d(_d(_sections.direction_of(simulation)).get("stories")).get(str(day)) or 0)


def story_quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")) if _d(row).get("story") is True]


def _facts_hold(when: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    return bool(when) and all(fact in facts and facts[fact].get("value") == value for fact, value in when.items())


def _story_changes(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any], package: dict[str, Any]) -> list[Any]:
    """The package checked, as the changes that make it a quest; raises ``Refused``."""
    if _d(package.get("layer")):  # told as a question with more under it (deep-quests.md, Q-819)
        from app.apps.rpg.rules.quest.writing import first

        return first(document, lead_id, lead, package)
    return _check_package(document, lead_id, lead, package)


def story_refusal(document: Mapping[str, Any], lead_id: str, package: Mapping[str, Any]) -> str:
    """Why a lead's package can't be folded in as it is written, or "": asked by the job that wrote it, which has it
    mended while there is still somebody to mend it (section 2)."""
    lead = leads(_d(_sections.simulation_state_of(document))).get(lead_id) or {}
    try:
        _story_changes(document, lead_id, lead, _d(package))
    except Refused as exc:
        return str(exc)
    except (TypeError, ValueError, ArithmeticError) as exc:
        return f"unreadable: {type(exc).__name__}"
    return ""


def fold_story(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A story the job wrote for a lead (``gm_story``), checked and folded in all or nothing, or refused; a failed
    job's record only uses the lead up (section 1)."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    lead_id = _s(payload.get("lead_id"))
    lead = leads(simulation).get(lead_id)
    if lead is None or lead.get("status") != "pending":
        return refused("its lead is not noted, or already used")  # an undone lead turn, or a second package
    if payload.get("failed") is True:
        return Folded([LeadUsed(lead_id=lead_id, outcome="failed")])
    if not generation_on(simulation):
        return refused("the world's author switched the game master's stories off")
    if stories_today(simulation) >= STORIES_PER_DAY:
        return refused("the day's new story is made already")
    try:
        changes = _story_changes(document, lead_id, lead, _d(payload.get("package")))
        weave = _s(payload.get("weave"))  # asked to tie into a story thread: the thread's rule judges it (main-story.md, 5)
        if weave:
            from app.apps.rpg.rules.arc.growth import weave_free

            weave = weave if weave_free(simulation, weave, changes) else ""
        if weave:
            changes = [change.model_copy(update={"quest": {**change.quest, "weave": weave}})
                       if isinstance(change, QuestAdded) else change for change in changes]
        return Folded(changes)
    except Refused as exc:
        return refused(str(exc))
    except (TypeError, ValueError, ArithmeticError) as exc:  # a number no story holds (1e999, Infinity)
        return refused(f"unreadable: {type(exc).__name__}")


def fold_chapter(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A story's next chapter (``gm_chapter``): the next number, for a story waiting for it, its stages checked as
    a package's (section 5)."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    quest_id, chapter = _s(payload.get("quest_id")), int(payload.get("chapter") or 0)
    quest = next((row for row in story_quests(simulation) if _s(row.get("quest_id")) == quest_id), None)
    if quest is None or quest.get("status") != "awaiting_chapter":
        return refused("no story waits for a chapter")
    if chapter != int(quest.get("chapter") or 1) + 1 or chapter > int(quest.get("chapters") or 1):
        return refused(f"chapter {chapter} is not the next")
    try:
        package = Package(document, quest_id)
        stages = checked_stages(package, _l(payload.get("stages")), chapter=chapter)
        # The truth came out in the first chapter; a world's secret may still not be told.
        refuse_secrets(package, texts_of(stages))
    except Refused as exc:
        return refused(str(exc))
    except (TypeError, ValueError, ArithmeticError) as exc:  # a number no story holds (1e999, Infinity)
        return refused(f"unreadable: {type(exc).__name__}")
    return Folded([QuestChapterAdded(quest_id=quest_id, chapter=chapter, steps=stages)])


# -- in play --------------------------------------------------------------------------------------------------

def ending_of(quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The ending the facts select: the first whose ``when`` holds, else the last."""
    endings = [_d(row) for row in _l(quest.get("endings"))]
    return next((row for row in endings if _d(row.get("when")) and _facts_hold(_d(row.get("when")), facts)),
                endings[-1] if endings else {})


def ending_reached(quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    """Whether the facts already select an ending other than the last (the story need not go on)."""
    return any(_d(row.get("when")) and _facts_hold(_d(row.get("when")), facts) for row in _l(quest.get("endings")))


def ending_changes(simulation: Mapping[str, Any], quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]
                   ) -> tuple[list[StateChange], list[str]]:
    """A story's ending taken: the fact naming it (its effects hold on it), the facts it sets, and its line."""
    quest_id = _s(quest.get("quest_id"))
    ending = ending_of(quest, facts)
    told = _s(ending.get("told"))
    named, _ = later.write(simulation, ending_fact(quest_id), _s(ending.get("key")) or "e1", source=quest_id, told=told)
    made, said = later.sort_rows(simulation, map(_d, _l(ending.get("sets"))), source=quest_id, known=True)
    return [*named, *made], [*([told] if told else []), *later.claims_told(made, said)]


def reveal_changes(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[StateChange]:
    """The hidden truth comes out (section 4): the keeper's secret becomes theirs to share, the hero knows it, and a
    known fact says it, which the narrator may then tell."""
    quest_id, keeper, truth = _s(quest.get("quest_id")), _s(quest.get("keeper_id")), _s(quest.get("truth"))
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(keeper))
    if not truth or truth not in [_s(secret) for secret in _l(person.get("secrets"))]:
        return []
    fact_id = f"story:{quest_id}:truth"
    return [SecretRevealed(npc_id=keeper, secret=truth, quest_id=quest_id, fact_id=fact_id),
            KnowledgeShared(npc_id=keeper, fact_id=fact_id),
            *later.write(simulation, revealed_fact(quest_id), True, source=quest_id, told=truth)[0]]


def is_reveal_way(quest: Mapping[str, Any], stage: int) -> bool:
    return quest.get("story") is True and _given_int(quest.get("reveal_stage"), -1) == stage


def story_turn(simulation: Mapping[str, Any], applied: Sequence[StateChange],
               whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """What the clock and the hero's company do to the game master's stories this turn (sections 1, 3, 5, 6): a held
    story offered when its giver is with the hero (or expired, when its failure already holds, or when two days pass
    unoffered); an offer untaken for a day expired; a story whose next chapter has not come in a day ended as its
    facts select; a lead whose story never came lapsed. An act, or a quest that opens to the hero alone, stays held while
    its giver takes the hero for somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.quest.arrival import rewarder
    from app.apps.rpg.rules.quest.progress import QuestNotice, giver_thanks
    from app.apps.rpg.rules.routines import clock

    now = clock(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    _, present = present_now(simulation)
    facts = world_facts(simulation)
    ended = {change.quest_id for change in applied if isinstance(change, QuestStatusChanged)}
    reward = rewarder(simulation)  # quests ending together give one unique once (gear-and-items.md section 5)
    for quest in story_quests(simulation):
        quest_id, status = _s(quest.get("quest_id")), _s(quest.get("status"))
        if quest_id in ended:
            continue
        if _s(quest.get("director")):  # a director's quest never lapses; it ends only if its giver is gone
            from app.apps.rpg.rules.quest.director import held_turn

            more, said = held_turn(simulation, quest, present, facts, whom)
            changes += more
            lines += said
            continue
        act = isinstance(quest.get("arc"), Mapping)  # a story thread's act never lapses (main-story.md, 3)
        if act and status in {"held", "available", "active", "inactive"}:
            # Its thread ended without it: lost to the force (failed, no regard lost), or faded or merged (expired).
            ended_as = _thread_ended(simulation, _s(_d(quest.get("arc")).get("id")))
            if ended_as:
                changes.append(QuestStatusChanged(quest_id=quest_id, status=ended_as))  # type: ignore[arg-type]
                continue
        if status == "held":
            by_word = act and now >= int(quest.get("added_at_minute") or 0) + ACT_BY_WORD_DAYS * MINUTES_PER_DAY
            if not act and now >= int(quest.get("added_at_minute") or 0) + HELD_DAYS * MINUTES_PER_DAY:
                changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
            elif by_word and _s(quest.get("giver_id")) not in present:
                # Its giver sends for the hero: offered by word, naming whom to see and where.
                changes += [QuestStatusChanged(quest_id=quest_id, status="available"),
                            QuestOffered(quest_id=quest_id, npc_id=_s(quest.get("giver_id")))]
                lines.append(QuestNotice(f"Word comes from {_s(quest.get('giver_name')) or 'someone'}"
                                         f"{keeps_at(simulation, _s(quest.get('giver_id')))}: they would see you about "
                                         f"{_s(quest.get('title'))}."))
            elif _s(quest.get("giver_id")) in present:
                if _facts_hold(_d(quest.get("fail_when")), facts):
                    changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
                    continue
                if act or layered(quest):
                    if takes_for_another(simulation, _s(quest.get("giver_id")), whom):
                        continue
                    changes += show_first(simulation, _s(quest.get("giver_id")), whom)
                changes += [QuestStatusChanged(quest_id=quest_id, status="available"),
                            QuestOffered(quest_id=quest_id, npc_id=_s(quest.get("giver_id")))]
                lines.append(QuestNotice(f"{_s(quest.get('giver_name')) or 'Someone'} has a request: "
                                         f"{_s(quest.get('title'))}."))
        elif status == "available" and not act and quest.get("offered_at_minute") is not None \
                and now >= int(quest["offered_at_minute"]) + OFFER_DAYS * MINUTES_PER_DAY:
            changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))  # no regard lost (Q-24)
        elif status == "awaiting_chapter" and quest.get("awaiting_since_minute") is not None \
                and now >= int(quest["awaiting_since_minute"]) + CHAPTER_DAYS * MINUTES_PER_DAY:
            ending, said = ending_changes(simulation, quest, facts)
            paid, reward_line = reward(quest)
            changes += [*ending, QuestStatusChanged(quest_id=quest_id, status="completed"), *paid,
                        *giver_thanks(simulation, quest)]
            lines += [*said, QuestNotice(f"Quest complete: {_s(quest.get('title'))}." + (f" {reward_line}" if reward_line else ""))]
    for lead_id, row in leads(simulation).items():
        if row.get("status") == "pending" and now >= int(row.get("minute") or 0) + LEAD_DAYS * MINUTES_PER_DAY:
            changes.append(LeadUsed(lead_id=lead_id, outcome="lapsed"))
    return changes, lines


def _thread_ended(simulation: Mapping[str, Any], thread_id: str) -> str:
    """How an act's thread ending ends the act still open (main-story.md, 4 and 7): "failed" when its force won,
    "expired" when the thread faded or merged; "" while it runs, or when it ended by its own finale."""
    status = _s(_d(thread(simulation, thread_id)).get("status"))
    return "failed" if status == "lost" else "expired" if status in {"faded", "merged"} else ""


def keeps_at(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where a person keeps, as a notice says it (" in Starfall Village"); "" when nowhere the world names."""
    world = _d(_sections.world_model_of(simulation))
    moved = moved_people(simulation).get(npc_id)
    place = moved[0] if moved else _s(_d(_d(world.get("npcs")).get(npc_id)).get("location_id"))
    name = _s(_d(_d(world.get("locations")).get(place)).get("name"))
    return f" in {name}" if name else ""


# -- what leaves the server --------------------------------------------------------------------------------------

def public_row(row: Mapping[str, Any], simulation: Mapping[str, Any] | None = None, *,
               played: int = 0) -> dict[str, Any] | None:
    """A quest row as it may leave the server (section 4): an authored quest as it is; a story quest with only its
    title, premise, giver, places, the stages done and the current one (its summary and its ways' labels), and a
    deadline once it runs; a held one not at all. An authored quest's ways marked with a conduct stay behind: the
    player hears of one by its card, and nobody else does (conduct-and-character.md, 5). A quest with layers, whoever
    wrote it, shows its log and no more (quest/log.py): ``simulation`` is the campaign its buttons are worked out from,
    ``played`` its turns so far. The time a flood or a fire held it stays behind, since the hero may know of neither;
    its line says so when they do (``held_by``, quest/held.py). ``due``: until when they have for the step it is at."""
    from app.apps.rpg.rules.quest.held import held_line

    shown = _public_row(row, simulation, played=played)
    if shown is None:
        return None
    line = held_line(simulation, row) if simulation else ""
    until = due_told(row, routines.clock(simulation)) if simulation and row.get("status") in {"active", "inactive"} else ""
    return {**{key: value for key, value in shown.items() if key not in _HELD_KEYS}, **({"held_by": line} if line else {}),
            **({"due": until} if until else {})}


def _public_row(row: Mapping[str, Any], simulation: Mapping[str, Any] | None, *, played: int) -> dict[str, Any] | None:
    from app.apps.rpg.rules.quest import log

    if layered(row) and row.get("status") != "held":
        return log.row(row, simulation, played=played)
    if row.get("story") is not True and not layered(row):
        return _without_marked_ways(row)
    if row.get("status") == "held":
        if _s(row.get("director")):  # a director's quest waits for its giver in the log (director-quests.md)
            from app.apps.rpg.rules.quest.director import held_row

            return held_row(row)
        return None
    steps = [_d(step) for step in _l(row.get("steps"))]
    stage = int(_d(row.get("progress")).get("stage") or 0)
    shown = {key: row[key] for key in _PUBLIC_KEYS if key in row}
    done: list[dict[str, Any]] = [{"summary": _s(step.get("summary"))} for step in steps[:stage]]
    current = steps[stage] if stage < len(steps) and row.get("status") in {"active", "inactive", "available"} else None
    if current is not None:
        from app.apps.rpg.rules.quest.progress import left_behind, step_ways

        ways = [_d(way) for way in (_l(current.get("any_of")) or [current])]
        if simulation:  # a way an earlier choice closed is no way through (all of them closed, none is)
            ways = [way for way, (asks, _) in zip(ways, step_ways(current)) if not left_behind(simulation, current, asks)] or ways
        done.append({"summary": _s(current.get("summary")), "ways": [_s(way.get("label")) for way in ways if _s(way.get("label"))],
                     **({"deadline_hours": stage_hours(steps, stage)} if current.get("deadline_hours")
                        and row.get("status") in {"active", "inactive"} else {})})
    shown["steps"] = done
    shown["progress"] = {"stage": stage}
    # Only the places of the stages shown: a later stage's hideout stays unnamed until the hero comes to it.
    names = _d(row.get("place_names"))
    seen = steps[:stage + 1] if current is not None else steps[:stage]
    shown["places"] = list(dict.fromkeys(
        _s(names.get(_s(condition.get("reach")))) for step in seen
        for way in (_l(step.get("any_of")) or [step]) for condition in map(_d, _l(_d(way).get("all_of")))
        if _s(names.get(_s(condition.get("reach"))))))
    return shown


def _without_marked_ways(row: Mapping[str, Any]) -> dict[str, Any]:
    """An authored quest without the ways its author marked with a conduct; the branches taken are numbered as the ways
    left are, and one taken by a marked way isn't among them."""
    quest = {key: value for key, value in row.items() if key != "promises"}  # they name its endings and what each pays
    left: dict[int, list[int]] = {}  # by step: the ways that stay
    steps = []
    for stage, step in enumerate(map(_d, _l(row.get("steps")))):
        ways = _l(step.get("any_of"))
        stay = [index for index, way in enumerate(ways) if "conduct" not in _d(way)]
        if len(stay) < len(ways):
            left[stage] = stay
            step = {**step, "any_of": [ways[index] for index in stay]}
        steps.append(step)
    if not left:
        return quest
    quest["steps"] = steps
    progress = _d(row.get("progress"))
    if _l(progress.get("branches")):
        quest["progress"] = {**progress, "branches": [
            {**taken, "branch": left[stage].index(branch)} if stage in left else taken
            for taken in map(_d, _l(progress["branches"]))
            for stage, branch in [(int(taken.get("stage") or 0), int(taken.get("branch") or 0))]
            if stage not in left or branch in left[stage]]}
    return quest


# An overheard conversation's plan as a turn's report carries it: its speakers, kind and gist, not its lists.
_HEARD_PUBLIC = ("speakers", "lead_speaker", "kind", "gist", "gave", "hushed")


def public_change(change: StateChange) -> StateChange:
    """A change as a turn's report may carry it (section 4): a story's private changes by their type and ids only;
    what the hero hasn't heard of without what it says;
    every other change as it is."""
    from app.apps.rpg.rules.quest import log

    # Which way of a step it was goes unsaid: a number with a gap before it would tell of a way the author marked with
    # a conduct (conduct-and-character.md, section 5). The quest's own row carries the ways left, numbered as shown.
    if isinstance(change, QuestStepCompleted):
        return change.model_copy(update={"branch": None})
    if isinstance(change, DialogueExchanged):
        return change.model_copy(update={"step": change.step.rpartition("|")[0]}) if change.step else change
    if isinstance(change, QuestOffered):  # a quest that comes with its offer
        return change.model_copy(update={"quest": public_row(change.quest) or {}}) if change.quest else change
    if isinstance(change, QuestAdded):
        return change.model_copy(update={"quest": {}})
    if isinstance(change, tuple(log.SENT)):
        return log.change(change)
    change = log.unmarked(change)  # a thing in it that holds a clue doesn't say so (deep-quests.md, 6)
    if isinstance(change, QuestChapterAdded):
        return change.model_copy(update={"steps": []})
    if isinstance(change, (SecretAdded, SecretRevealed)):
        return change.model_copy(update={"secret": "(kept)"})
    if isinstance(change, GoalAdded):
        return change.model_copy(update={"goal": {key: change.goal[key] for key in ("goal_id", "quest_id")
                                                  if key in change.goal}})
    if isinstance(change, KnowledgeAdded):
        return change.model_copy(update={"facts": [{"fact_id": _s(_d(fact).get("fact_id"))} for fact in change.facts]})
    if isinstance(change, FactEffectsAdded):
        return change.model_copy(update={"effects": []})
    if isinstance(change, InventionAdded) and _s(change.provenance.get("package")):
        return change.model_copy(update={"row": {}, "play": {}, "provenance": {}})
    if isinstance(change, BeatAdvanced) and change.goal_id.startswith("story-"):
        return change.model_copy(update={"location_id": "", "activity": ""})
    if isinstance(change, (FactSet, FactClaimed)) and not change.known:  # what the hero hasn't heard of
        return change.model_copy(update={"value": "", "told": "", "because": ""})
    if isinstance(change, RevisionRestored):  # the whole earlier game, the world's private parts with it
        return change.model_copy(update={"document": {}})
    if isinstance(change, ConversationHeard):  # who talked of what, never what each may say (ambient-talk.md, 5)
        return change.model_copy(update={"plan": {key: change.plan[key] for key in _HEARD_PUBLIC if key in change.plan}})
    if isinstance(change, PopulationFolded):  # a made town's people, their jobs and wants with them: ids only
        return change.model_copy(update={"people": [{"npc": {"id": _s(_d(_d(row).get("npc")).get("id"))}}
                                                    for row in change.people], "crowd": {}})
    if change.type == "person_profiled":  # a whole character (npc-lives.md, section 10): the id only
        return change.model_copy(update={"profile": {}})
    if change.type == "profile_extended":
        return change.model_copy(update={"fields": {}})
    if change.type.startswith("arc_"):
        from app.apps.rpg.rules.arc.view import public_arc_change

        return public_arc_change(change)
    return change


def public_rows(rows: Any, simulation: Mapping[str, Any] | None = None, *, played: int = 0) -> list[Any]:
    """The log's rows as they may leave the server."""
    if not isinstance(rows, list):
        return rows
    shown = []
    for row in rows:
        if isinstance(row, Mapping):
            public = public_row(row, simulation, played=played)
            if public is not None:
                shown.append(public)
        else:
            shown.append(row)
    return shown


__all__ = ["CHAPTER_DAYS", "HELD_DAYS", "LEAD_DAYS", "OFFER_DAYS", "STORIES_PER_DAY",
           "STORY_BEATS_PER_DAY", "STORY_BEATS_PER_STORY", "ending_changes", "ending_fact", "ending_of",
           "ending_reached", "fold_chapter", "fold_story", "generation_on", "is_reveal_way", "keeps_at", "leads", "pending_lead",
           "public_row", "public_rows", "reveal_changes", "revealed_fact", "stories_today", "story_fact", "story_refusal",
           "story_quests", "story_turn"]
