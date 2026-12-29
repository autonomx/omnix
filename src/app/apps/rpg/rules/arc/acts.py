"""A story thread's act (docs/rpg/design/main-story.md, 2 to 3; 7's crossings). Pure.

An act is a story quest (``rules/quest/story.py``) with ``arc: {id, act}``: the act writer's package is checked as a
story's is, all or nothing, and more. ``fold_act`` folds the next act of a thread (``gm_arc_act``); ``fold_start``
folds a premise's first call (``gm_arc_start``): the throughline and act 1 together. On top of the story package's
checks an act is held to:

- its facts: the story's own (``quest:<id>:<name>``), its thread's (``thread:<name>``, kept as ``arc:<thread>:<name>``,
  which outlive it), another thread's only through a crossing that names them, and an author's epic facts only in the
  main thread's finale (Q-119);
- the scope ladder (Q-104, Q-106, Q-110): act 1's scope, one tier an act, a smaller act tied to the story, what a scope
  allows (each change judged by its kind and target, a fact by what reads it), the finale's bounds and the runway;
- the throughline (section 2): an unrevealed title or force named nowhere but in the told line of the way that
  reveals it; from act 2, ties to the story; a returning person carries a change (section 2a);
- its routes (Q-122): every stage has a way the hero can take, every item a way holds is given earlier or lies
  somewhere, every fact it needs is set earlier or holds, every person it reads has a whereabouts;
- its crossings (Q-114): each names a change the package makes that touches the other thread's record.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.reads import campaign_key
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.politics_book import polities
from app.apps.rpg.foundation.state.quest_layers import layers_of
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.foundation.state.changes import (
    ArcActLinked,
    ArcCrossed,
    ArcFormed,
    ArcMerged,
    ArcResumed,
    FactEffectsAdded,
    GoalAdded,
    InventionAdded,
    KnowledgeAdded,
    QuestAdded,
    SecretAdded,
    StateChange,
)
from app.apps.rpg.rules.arc.clock import stalled
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.consequences import fact_effects, moved_people
from app.apps.rpg.rules.hero_knowledge import world_entries
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.foundation.state import arc_book as _threads
from app.apps.rpg.rules import story_moves as moves
from app.apps.rpg.rules.places.authored import section_of
from app.apps.rpg.rules.quest import story as _story
from app.apps.rpg.rules.quest import story_package as _package
from app.apps.rpg.rules.routines import hero_location

ACT_LIMITS = _story.Limits(creatures=0)  # an act invents no creature: it names one of the bestiary's (Q-87)
NOTES_MOST = 3  # the loose ends an act leaves (section 2)
DEADLINE_MOST_HOURS = 24 * 30
HISTORY_TOPICS = frozenset({"history", "cosmology", "ancient", "origins"})  # knowledge an Ancient act may add
_Refused = _package.Refused


# -- the facts an act may write and read ----------------------------------------------------------------------

class _ActPackage(_package.Package):
    """A package being checked as an act of ``thread``: its facts are named as section 3 says."""

    def __init__(self, document: Mapping[str, Any], quest_id: str, thread: Mapping[str, Any], *, finale: bool,
                 scope: str, crossing_facts: set[str]) -> None:
        super().__init__(document, quest_id, ACT_LIMITS)
        self.thread = thread
        self.thread_id = _s(thread.get("id"))
        epic = {_s(name) for name in _l(_d(thread.get("throughline")).get("epic_facts")) if _s(name)}
        self.epic_names = epic
        # Q-119: only the main thread's finale, at Epic, sets an epic fact.
        self.epic_allowed = epic if finale and thread.get("main") is True and scope == "epic" else set()
        self.crossing_facts = crossing_facts
        self.written: list[tuple[str, Any]] = []
        self.read: set[str] = set()  # the facts its conditions and endings read (``ties_to_the_story``)

    def fact(self, name: Any, *, reading: bool = False) -> str:
        made = self._named(name, reading=reading)
        if reading:
            self.read.add(made)
        return made

    def _named(self, name: Any, *, reading: bool) -> str:
        raw = _s(name)
        if raw.startswith("thread:"):
            local = raw.removeprefix("thread:")
            if not _package.LOCAL_FACT.match(local):
                raise _Refused(f"{raw!r} is no thread fact's name")
            return _threads.thread_fact(self.thread_id, local)
        if raw.startswith("arc:"):
            parts = raw.split(":")
            if len(parts) != 3 or not _package.LOCAL_FACT.match(parts[2]):
                raise _Refused(f"{raw!r} is no thread fact")
            if parts[1] == self.thread_id:
                return raw
            if reading:
                if raw in self.held:
                    return raw
                raise _Refused(f"it reads {raw}, another thread's fact that does not hold")
            if raw in self.crossing_facts:
                return raw
            raise _Refused(f"it sets {raw}, another thread's fact, without a crossing that names it")
        if raw in self.epic_names:
            if reading and raw in self.held:
                return raw
            if raw in self.epic_allowed:
                return raw
            raise _Refused(f"only the main story's finale, at Epic, sets {raw} (Q-119)")
        return super().fact(name, reading=reading)

    def sets(self, value: Any) -> list[dict[str, Any]]:
        rows = []
        for row in map(_d, _l(value)[:_story.SETS_MOST]):
            fact = self.fact(row.get("fact"))
            held = self.held.get(fact)
            written = _package.fact_value(row.get("value", True))
            # A thread's facts move on with its story; any other fact that holds is not contradicted.
            if held is not None and held.get("value") != written and not fact.startswith("arc:"):
                raise _Refused(f"it contradicts {fact}, which holds")
            self.written.append((fact, written))
            rows.append({"fact": fact, "value": written,
                         **({"told": _package.text_of(row.get("told"))} if _s(row.get("told")) else {})})
        return rows


# -- what a scope allows (section 2b) ------------------------------------------------------------------------

def _leaders(simulation: Mapping[str, Any]) -> set[str]:
    groups = _d(_d(_sections.world_model_of(simulation)).get("groups"))
    return {_s(_d(row).get("leader")) for row in groups.values() if _s(_d(row).get("leader"))}


def effect_scope(simulation: Mapping[str, Any], effect: Mapping[str, Any], epic: set[str] = frozenset(),
                 *, seen: frozenset[str] = frozenset()) -> int:
    """The lowest scope a fact effect's change needs, as a rank on the ladder (section 2b's table)."""
    rank = _threads.rank
    if isinstance(effect.get("whereabouts"), Mapping):
        return rank("national") if _s(_d(effect["whereabouts"]).get("npc")) in _leaders(simulation) else rank("personal")
    if isinstance(effect.get("standing"), Mapping):
        return rank("national")
    if isinstance(effect.get("price"), Mapping):
        return rank("regional") if _s(_d(effect["price"]).get("region")) else rank("personal")
    if isinstance(effect.get("closes"), Mapping) or isinstance(effect.get("waive"), Mapping):
        return rank("personal")
    if isinstance(effect.get("place"), Mapping) or isinstance(effect.get("quest"), Mapping):
        return rank("local")
    if isinstance(effect.get("pressure"), Mapping):
        return rank("regional") if abs(int(_d(effect["pressure"]).get("delta") or 0)) <= 10 else rank("national")
    return rank("personal")


def fact_scope(simulation: Mapping[str, Any], fact: str, value: Any, epic: set[str]) -> int:
    """A fact is judged by what reads it (section 2b): the highest scope among the fact effects, the world's and the
    packages', whose ``when`` it could satisfy; an epic fact is Epic."""
    if fact in epic:
        return _threads.rank("epic")
    found = _threads.rank("personal")
    for row in fact_effects(simulation):
        when = _d(row.get("when"))
        if when.get(fact, object()) == value:
            found = max(found, effect_scope(simulation, row, epic))
    for row in map(_d, _l(section_of(simulation).get("place_outcomes"))):  # a building it breaks or mends
        if _d(row.get("when")).get(fact, object()) == value:
            found = max(found, _threads.rank("local"))
    return found


def _scope_of_changes(package: _ActPackage, effects: Sequence[Mapping[str, Any]], knowledge: Mapping[str, Any],
                      opposition: Sequence[GoalAdded]) -> tuple[int, str]:
    """The highest scope the act's changes need, and the first that needs it (for the refusal)."""
    simulation, epic = package.simulation, package.epic_names
    needs: list[tuple[int, str]] = [(effect_scope(simulation, effect, epic), "an ending's effect") for effect in effects]
    needs += [(fact_scope(simulation, fact, value, epic), f"setting {fact}") for fact, value in package.written]
    for facts in knowledge.values():
        for fact in map(_d, facts):
            if {_s(topic).casefold() for topic in _l(fact.get("topics"))} & HISTORY_TOPICS:
                needs.append((_threads.rank("ancient"), "knowledge of the world's history"))
    leaders = _leaders(simulation)
    for goal in opposition:
        for beat in map(_d, _l(_d(goal.goal).get("beats"))):
            if isinstance(beat.get("move"), Mapping) and goal.npc_id in leaders:
                needs.append((_threads.rank("national"), "moving a faction's leader"))
    return max(needs, default=(_threads.rank("personal"), ""))


# -- the act's cast, and what it changes of them (section 2a) ------------------------------------------------

def _cast(giver: str, keeper: str, entries: Sequence[InventionAdded], opposition: Sequence[GoalAdded],
          knowledge: Mapping[str, Any], stages: Sequence[Mapping[str, Any]]) -> list[str]:
    people = [giver, keeper, *(change.entry_id for change in entries if change.family == "person"),
              *(goal.npc_id for goal in opposition), *knowledge]
    for stage in stages:
        for way in (_l(stage.get("any_of")) or [stage]):
            for condition in map(_d, _l(_d(way).get("all_of"))):  # a check's or a give's target is a person
                people += [_s(condition.get(key)) for key in ("talk", "regard", "target", "companion")
                           if _s(condition.get(key)) and _s(condition.get(key)) != "anyone"]
    return [person for person in dict.fromkeys(people) if person]


def story_cast(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """A story quest's cast and places, as its row and the world hold them (for weaving and growing, sections 5 and
    7): its giver, keeper, the people its ways read, its opposition, and the people it made."""
    quest_id = _s(quest.get("quest_id"))
    stages = [_d(step) for step in _l(quest.get("steps"))]
    people = [_s(quest.get("giver_id")), _s(quest.get("keeper_id"))]
    world = _d(_sections.world_model_of(simulation))
    for routine in map(_d, _l(world.get("routines"))):
        if any(_s(_d(goal).get("quest_id")) == quest_id for goal in _l(routine.get("goals"))):
            people.append(_s(routine.get("npc_id")))
    made = [entry_id for entry_id, row in world_entries(simulation).items()
            if _s(_d(row.get("provenance")).get("package")) == quest_id and row.get("family") == "person"]
    for layer in layers_of(quest):  # a deep quest's people: who its questions the hero met rest on
        if _s(layer.get("state")):
            people += [_s(_d(source).get("id")) for clue in _l(layer.get("clues")) for source in _l(_d(clue).get("sources"))
                       if _s(_d(source).get("kind")) == "person"]
    cast = _cast(people[0], people[1], [], [], {}, stages) + [person for person in people[2:] + made if person]
    places = [*_places([], stages), *(_s(place) for place in _l(quest.get("locations")) if _s(place))]
    return list(dict.fromkeys(person for person in cast if person)), list(dict.fromkeys(places))


def _places(entries: Sequence[InventionAdded], stages: Sequence[Mapping[str, Any]]) -> list[str]:
    places = [change.entry_id for change in entries if change.family == "place"]
    for stage in stages:
        for way in (_l(stage.get("any_of")) or [stage]):
            places += [_s(_d(condition).get("reach")) for condition in _l(_d(way).get("all_of")) if _s(_d(condition).get("reach"))]
    return list(dict.fromkeys(places))


def _changed_people(changes: Sequence[StateChange], effects: Sequence[Mapping[str, Any]],
                    members: Mapping[str, str]) -> set[str]:
    """The people the package changes by a change of section 2a: a goal, knowledge or a secret, a fact effect on
    their whereabouts, or on their group's standing."""
    changed = {change.npc_id for change in changes if isinstance(change, (GoalAdded, KnowledgeAdded, SecretAdded))}
    for effect in effects:
        if isinstance(effect.get("whereabouts"), Mapping):
            changed.add(_s(_d(effect["whereabouts"]).get("npc")))
        if isinstance(effect.get("standing"), Mapping):
            group = _s(_d(effect["standing"]).get("group"))
            changed |= {npc for npc, member_of in members.items() if member_of == group}
    return changed


# -- the routes (Q-122) -------------------------------------------------------------------------------------------

def _whereabouts(simulation: Mapping[str, Any], entries: Sequence[InventionAdded]) -> dict[str, str]:
    world = _d(_sections.world_model_of(simulation))
    found = {str(npc_id): _s(_d(row).get("location_id")) for npc_id, row in _d(world.get("npcs")).items()}
    for routine in map(_d, _l(world.get("routines"))):
        steps = [_s(_d(step).get("location_id")) for step in _l(routine.get("schedule")) if _s(_d(step).get("location_id"))]
        if steps and not found.get(_s(routine.get("npc_id"))):
            found[_s(routine.get("npc_id"))] = steps[0]
    found.update({npc: place for npc, (place, _) in moved_people(simulation).items()})
    for change in entries:  # a new person's home is in their row; their day, if any, in their play
        if change.family == "person":
            steps = [_s(_d(step).get("location_id")) for step in _l(change.play.get("schedule"))]
            found[change.entry_id] = _s(change.row.get("location_id")) or next((step for step in steps if step), "")
    return found


def _routes(package: _ActPackage, stages: Sequence[Mapping[str, Any]], entries: Sequence[InventionAdded],
            opposition: Sequence[GoalAdded], endings: Sequence[Mapping[str, Any]], reveal: int) -> None:
    """The act's static walk (Q-122): refused when a stage has no way the hero can take, or an ending but the last
    can never be reached. The rules' own fact that the truth came out holds once the reveal stage is done."""
    simulation = package.simulation
    lying = {change.entry_id for change in entries if change.family == "item" and _s(change.play.get("location_id"))}
    own_items = {change.entry_id for change in entries if change.family == "item"}
    pack = {definition_id_of(_d(item))  # by what each was made from (gear-and-items.md section 3)
            for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))}
    where = _whereabouts(simulation, entries)
    held = {fact: _d(row).get("value") for fact, row in package.held.items()}
    set_before: set[tuple[str, Any]] = {(fact, value) for fact, value in held.items()}
    for goal in opposition:  # an opposition beat may set a fact at any time
        for beat in map(_d, _l(_d(goal.goal).get("beats"))):
            set_before |= {(_s(_d(row).get("fact")), _d(row).get("value")) for row in _l(beat.get("sets"))}
    given: set[str] = set()

    def takeable(way: Mapping[str, Any], failing: set[tuple[str, Any]]) -> str:
        for condition in map(_d, _l(way.get("all_of"))):
            item = _s(condition.get("hold") or condition.get("give"))
            if item and item in own_items and item not in given and item not in lying and item not in pack:
                return f"it needs {item}, which no earlier way gives and which lies nowhere"
            if _s(condition.get("fact")):
                need = (_s(condition["fact"]), condition.get("value", True))
                if need not in set_before and need not in failing:
                    return f"it needs {need[0]}, which nothing sets first"
            for key in ("talk", "regard", "target"):
                person = _s(condition.get(key))
                if person and key == "target" and not condition.get("check") and not condition.get("give"):
                    continue
                if person and person in where and not where[person]:
                    return f"{person} is nowhere the hero can find them"
        return ""

    for index, stage in enumerate(stages):
        ways = [_d(way) for way in (_l(stage.get("any_of")) or [stage])]
        failing = {(_s(_d(row).get("fact")), _d(row).get("value")) for way in ways
                   for row in _l(_d(way.get("on_failure")).get("sets"))}
        why = [takeable(way, failing) for way in ways]
        if all(why):
            raise _Refused(f"stage {index + 1} has no way the hero can take: {why[0]}")
        for way in ways:  # what any way of the stage leaves, for the stages after
            given |= {_s(item) for item in _l(way.get("gives"))}
            set_before |= {(_s(_d(row).get("fact")), _d(row).get("value")) for row in _l(way.get("sets"))}
        set_before |= failing
        if index == reveal:
            set_before.add((_story.revealed_fact(package.quest_id), True))
    for ending in endings[:-1]:
        for fact, value in _d(ending.get("when")).items():
            if (fact, value) not in set_before:
                raise _Refused(f"ending {_s(ending.get('title'))!r} reads {fact}, which no way of the act can set so")


def _endings_reachable(package: _ActPackage, stages: Sequence[Mapping[str, Any]], opposition: Sequence[GoalAdded],
                       endings: Sequence[Mapping[str, Any]]) -> None:
    """The story's own reachability (one way a stage), with a way's ``on_failure`` facts counted as set (section 3)."""
    widened = [{**stage, **({"any_of": [{**_d(way), "sets": [*_l(_d(way).get("sets")), *_l(_d(_d(way).get("on_failure")).get("sets"))]}
                                        for way in _l(stage.get("any_of"))]} if _l(stage.get("any_of")) else
                            {"sets": [*_l(stage.get("sets")), *_l(_d(stage.get("on_failure")).get("sets"))]})}
               for stage in stages]
    _package.endings_reachable(package.quest_id, widened, opposition, endings)


# -- the throughline check (section 2) ----------------------------------------------------------------------------

def _throughline_free(package: _ActPackage, raw_title: str, stages: Sequence[Mapping[str, Any]],
                      texts: Sequence[str], throughline: Mapping[str, Any], *, truth: str = "",
                      reveal: int = -1) -> None:
    """No unrevealed title or force named anywhere but the told line of the way that reveals it, and the act's truth
    (told whole when its reveal stage is taken) only when a way of that stage reveals the part."""
    row = package.thread
    known = set(_threads.revealed(row))
    guarded: list[tuple[str, list[str]]] = []
    if "title" not in known and _s(throughline.get("title")):
        guarded.append(("title", [_s(throughline["title"])]))
    if "force" not in known:
        guarded.append(("force", _threads.force_names(package.simulation, {**row, "throughline": throughline})))
    if not guarded:
        return
    told: list[tuple[str, set[str]]] = []
    for stage in stages:
        for way in (_l(stage.get("any_of")) or [stage]):
            way = _d(way)
            if _s(way.get("told")):
                told.append((_s(way["told"]), set(_l(way.get("reveals")))))
    exempt = {text for text, parts in told}
    for text in [raw_title, *(text for text in texts if text not in exempt)]:
        for part, names in guarded:
            if _threads.names_in(text, names):
                raise _Refused(f"it names the story's {part} before a way reveals it")
    for text, parts in told:
        for part, names in guarded:
            if part not in parts and _threads.names_in(text, names):
                raise _Refused(f"a told line names the story's {part}, and its way does not reveal it")
    if truth:
        # Whichever way of the reveal stage the hero takes tells the truth whole, so each of them reveals the part.
        ways = [_d(way) for way in (_l(stages[reveal].get("any_of")) or [stages[reveal]])] if 0 <= reveal < len(stages) else []
        revealing = set.intersection(*({_s(part) for part in _l(way.get("reveals"))} for way in ways)) if ways else set()
        for part, names in guarded:
            if part not in revealing and _threads.names_in(truth, names):
                raise _Refused(f"its truth names the story's {part}, and not every way of its reveal stage reveals it")


# -- the act -------------------------------------------------------------------------------------------------------

def _crossings(package: _ActPackage, raw: Sequence[Any]) -> tuple[list[dict[str, Any]], set[str]]:
    """The crossings an act names (``crosses: [{thread, through, changes}]``), read before the package (their
    facts may be set) and checked after it (``_check_crossings``)."""
    crossings, facts = [], set()
    for row in map(_d, raw[:2]):
        other = _threads.thread(package.simulation, _s(row.get("thread")))
        if other is None or _s(other.get("status")) not in _threads.UNRESOLVED or _s(other.get("id")) == package.thread_id:
            raise _Refused(f"{_s(row.get('thread'))!r} is no other story thread under way")
        changes = [_d(change) for change in _l(row.get("changes"))[:4]]
        if not changes:
            raise _Refused("a crossing names what it changes")
        facts |= {_s(change.get("fact")) for change in changes if _s(change.get("fact")).startswith(f"arc:{_s(other['id'])}:")}
        crossings.append({"thread": _s(other["id"]), "through": _package.text_of(row.get("through"), 200), "changes": changes})
    return crossings, facts


def _crossings_free(simulation: Mapping[str, Any], crossings: Sequence[Mapping[str, Any]]) -> None:
    """What a crossing says the threads share is shown on the player's cards (section 7), so it names neither
    thread's unrevealed title or force (the act's own are checked with its other texts)."""
    for crossing in crossings:
        other = _threads.thread(simulation, _s(crossing.get("thread"))) or {}
        if _threads.names_in(_s(crossing.get("through")), _threads.unrevealed_names(simulation, other)):
            raise _Refused(f"a crossing names what the hero does not know of {_s(crossing.get('thread'))}")


def _check_crossings(package: _ActPackage, crossings: Sequence[Mapping[str, Any]], changes: Sequence[StateChange],
                     effects: Sequence[Mapping[str, Any]], members: Mapping[str, str]) -> tuple[list[ArcCrossed], list[dict[str, Any]]]:
    """Each named change is in the package and touches the other thread's record (Q-114): its facts, the condition it
    sleeps on, its people, its places, or its held or offered act closed (Q-120). Those that work toward a sleeping
    thread's condition are recorded when it wakes; the rest now."""
    simulation = package.simulation
    written = dict(package.written)
    changed_people = _changed_people(changes, effects, members)
    place_lines = {_s(_d(effect["place"]).get("location")) for effect in effects if isinstance(effect.get("place"), Mapping)}
    closes = {_s(_d(effect["quest"]).get("closes")) for effect in effects if isinstance(effect.get("quest"), Mapping)}
    pressures = {_s(_d(effect["pressure"]).get("id")): int(_d(effect["pressure"]).get("delta") or 0)
                 for effect in effects if isinstance(effect.get("pressure"), Mapping)}
    moved = {_s(_d(effect["whereabouts"]).get("npc")): _s(_d(effect["whereabouts"]).get("location"))
             for effect in effects if isinstance(effect.get("whereabouts"), Mapping)}
    now, later = [], []
    for crossing in crossings:
        other = _threads.thread(simulation, crossing["thread"]) or {}
        until = _d(other.get("dormant_until"))
        said, waking = [], False
        for change in crossing["changes"]:
            fact, person, place = _s(change.get("fact")), _s(change.get("person")), _s(change.get("place"))
            pressure, quest = _s(change.get("pressure")), _s(change.get("act"))
            if fact:
                if fact not in written:
                    raise _Refused(f"a crossing names {fact}, which the act does not set")
                if fact.startswith(f"arc:{crossing['thread']}:"):
                    said.append(f"{fact} = {written[fact]}")
                elif _s(until.get("fact") or until.get("thread_fact")) == fact and until.get("value", True) == written[fact]:
                    said.append(f"{fact} = {written[fact]}")
                    waking = True
                else:
                    raise _Refused(f"{fact} touches nothing of {crossing['thread']}'s")
            elif person:
                if person not in _threads.cast_of(other) and _s(until.get("person")) != person:
                    raise _Refused(f"{person} is no one of {crossing['thread']}'s")
                if _s(until.get("person")) == person and moved.get(person) == _s(until.get("at")):
                    said.append(f"{person} moved")
                    waking = True
                elif person in changed_people:
                    said.append(f"{person} changed")
                else:
                    raise _Refused(f"a crossing names {person}, whom the act does not change")
            elif place:
                if place not in _threads.places_of(other) or place not in place_lines:
                    raise _Refused(f"a crossing names {place}, which the act does not change for {crossing['thread']}")
                said.append(f"{place} changed")
            elif pressure:
                if _s(until.get("pressure")) != pressure:
                    raise _Refused(f"{crossing['thread']} does not wait on {pressure}")
                if pressures.get(pressure, 0) <= 0:
                    raise _Refused(f"the act does not raise {pressure} toward what {crossing['thread']} waits on")
                said.append(f"{pressure} raised")
                waking = True
            elif quest:
                act = _threads.current_act(other)
                status = _s(_threads.quest_row(simulation, quest).get("status"))
                if _s(act.get("quest_id")) != quest or status not in {"held", "available"} or quest not in closes:
                    raise _Refused(f"a crossing closes {quest}, which is not {crossing['thread']}'s held or offered act")
                said.append(f"{quest} closed")
            else:
                raise _Refused("a crossing's change names a fact, a person, a place, a pressure or an act")
        if waking:
            later.append({"thread": crossing["thread"], "through": crossing["through"], "changes": said})
        else:
            now.append(ArcCrossed(thread_ids=[package.thread_id, crossing["thread"]], through=crossing["through"],
                                  quest_id=package.quest_id, changes=said))
    named_closes = {_s(change.get("act")) for crossing in crossings for change in crossing["changes"]}
    for closing in closes:
        owner = _threads.thread_of_quest(simulation, closing)
        if owner is not None and _s(owner.get("id")) != package.thread_id and closing not in named_closes:
            raise _Refused(f"it closes {closing}, another thread's act, without a crossing that names it")
    return now, later


HERO_OWN = frozenset({"pledge", "director"})  # the hero's own threads (section 7)


def _merge(simulation: Mapping[str, Any], row: Mapping[str, Any], raw: Any, scope: str) -> str:
    """The thread an act merges into its own (Q-114), checked, or none: never the hero's own, never the main thread
    into another, the older side thread surviving, the two at most a tier apart, and the act carrying the other's
    stakes. Its open act ends as its thread does (``story_turn``: a merged thread's act expires)."""
    other_id = _s(raw)
    if not other_id:
        return ""
    thread_id = _s(row.get("id"))
    rows = _threads.threads(simulation)
    order = [_s(item.get("id")) for item in rows]
    other = next((item for item in rows if _s(item.get("id")) == other_id), None)
    if other is None or other_id == thread_id or _s(other.get("status")) not in _threads.UNRESOLVED:
        raise _Refused(f"an act merges an unresolved story thread, not {other_id!r}")
    if _s(other.get("source")) in HERO_OWN or _s(row.get("source")) in HERO_OWN:
        raise _Refused("the hero's own story threads never merge")
    if other.get("main") is True:
        raise _Refused("the main thread keeps its identity: a side thread merges into it, never the other way")
    if row.get("main") is not True and order.index(other_id) < order.index(thread_id):
        raise _Refused("of two side threads, the older survives a merge")
    if abs(_threads.rank(row.get("scope")) - _threads.rank(other.get("scope"))) > 1:
        raise _Refused("threads more than a tier apart cross and stay separate; they never merge")
    if _threads.rank(scope) < _threads.rank(other.get("scope")):
        raise _Refused(f"the merging act carries the other thread's stakes ({_s(other.get('scope')).title()})")
    return other_id


def _dormant_until(package: _ActPackage, raw: Mapping[str, Any]) -> dict[str, Any]:
    """The condition an act may put its thread to sleep on (section 7): one the rules already judge."""
    if not raw:
        return {}
    if _s(raw.get("fact")):
        fact = _s(raw["fact"])
        key = "thread_fact" if fact.startswith("arc:") else "fact"
        return {key: fact, "value": _package.fact_value(raw.get("value", True))}
    if _s(raw.get("pressure")):
        known = {_s(_d(row).get("pressure_id")) for row in _l(_d(_d(package.simulation.get("causal_world_runtime"))
                                                                   .get("pressure_plan")).get("pressures"))}
        if _s(raw["pressure"]) not in known:
            raise _Refused(f"{_s(raw['pressure'])!r} is no pressure of the world's")
        return {"pressure": _s(raw["pressure"])}
    if _s(raw.get("reach")):
        return {"reach": package.ref(raw["reach"], "place")}
    if _s(raw.get("person")):
        return {"person": package.ref(raw["person"], "person"), "at": package.ref(raw.get("at"), "place")}
    raise _Refused("a thread sleeps until a fact holds, a pressure escalates, the hero reaches a place, or someone is "
                   "at a place")


def _scope_rules(package: _ActPackage, row: Mapping[str, Any], act: int, scope: str, finale: bool,
                 replaces: bool) -> None:
    """The ladder (section 2b): act 1's start, one tier an act, the outer limits, the finale's bounds, the runway."""
    rank = _threads.rank
    if rank(scope) < 0:
        raise _Refused(f"an act's scope is one of {', '.join(_threads.SCOPES)}")
    established = rank(row.get("scope"))
    source = _s(row.get("source"))
    if act > _threads.MAX_ACTS:
        raise _Refused(f"a thread has at most {_threads.MAX_ACTS} acts")
    if act == 1 and established < 0:
        if source in {"author", "premise"} and rank(scope) > rank("local"):
            raise _Refused("a main story's act 1 is Personal or Local: the hero is nobody yet (Q-108)")
        if source == "sequel":
            began = rank(_d(row.get("throughline")).get("began_at") or "personal")
            if not began - 1 <= rank(scope) <= began:
                raise _Refused("a sequel's act 1 starts at the old story's scope, or one tier below")
    elif rank(scope) > established + 1:
        raise _Refused(f"the stakes rise at most one tier an act ({_threads.SCOPES[max(0, established)]} now)")
    main = row.get("main") is True
    if finale and main and scope != "epic":
        raise _Refused("a main story's finale comes only at Epic scope (Q-110)")
    if finale and source == "sequel" and act < 3:
        raise _Refused("a sequel's finale comes no sooner than its act 3")
    if main and act == _threads.MAX_ACTS and not finale:
        raise _Refused("a main story's act 20 is its finale")
    if main and not finale and not replaces:
        tiers_left = rank("epic") - max(established, 0)
        acts_left = _threads.MAX_ACTS - act + 1  # with the one being written
        if acts_left <= tiers_left and rank(scope) != max(established, 0) + 1:
            raise _Refused("the runway: every act left must climb a tier to reach Epic by act 20")
        after = max(established, rank(scope))
        if _threads.MAX_ACTS - act < rank("epic") - after:  # the invariant, asserted after every fold
            raise _Refused("the runway's invariant: too few acts left to reach Epic")


def story_ties(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[set[str], set[str]]:
    """Whose and what place's part in an act ties it to the thread (section 2): the force, its people and its seat, and
    everyone and everywhere of an earlier act. The writer is told them (the Hollowmere playthrough: an act about the
    force's own hall was refused twice, and the main story stood still)."""
    from app.apps.rpg.rules.consequences import group_members

    force_id = _s(_d(_d(row.get("throughline")).get("force")).get("id"))
    people = {npc for npc, group in group_members(simulation).items() if force_id and group == force_id}
    leader = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("groups")).get(force_id)).get("leader"))
    seat = _s(_d(polities(simulation).get(force_id)).get("seat"))
    return ((people | {force_id, leader} | _threads.cast_of(row)) - {""}, (_threads.places_of(row) | {seat}) - {""})


def ties_to_the_story(simulation: Mapping[str, Any], row: Mapping[str, Any], cast: Sequence[str],
                      places: Sequence[str], facts: Sequence[str]) -> bool:
    """``ties_to_the_story`` (section 2): the force, one of its people, its seat, or someone, somewhere or a fact of an
    earlier act of this thread is in the act (or the story being woven, section 5)."""
    people, grounds = story_ties(simulation, row)
    if set(cast) & people or set(places) & grounds:
        return True
    own = _threads.thread_fact(_s(row.get("id")), "")
    return any(str(fact).startswith(own) for fact in facts)


def _sender(simulation: Mapping[str, Any]) -> Callable[[str, Sequence[InventionAdded]], bool]:
    """Whether the hero can be sent to a place: one they know, or one in their region that is not kept from them (a
    hidden place until found, EV-10); a new place lies in the region its roads lead to."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    locations = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    here = _s(_d(locations.get(hero_location(simulation))).get("region_id"))
    known = known_entries(simulation)

    def sendable(place: str, entries: Sequence[InventionAdded]) -> bool:
        if not place or place in known:
            return bool(place)
        row = _d(locations.get(place))
        if row.get("hidden") is True:
            return False
        region = _s(row.get("region_id"))
        new_place = next((change for change in entries if change.entry_id == place), None)
        if new_place is not None:
            roads = [_s(_d(road).get("to")) for road in _l(new_place.play.get("roads"))]
            region = next((_s(_d(locations.get(road)).get("region_id")) for road in roads if road in locations), region)
        return bool(region) and region == here

    return sendable


def act_givers(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The people already in the world who may offer ``row``'s next act (its writer's choice of giver, Q-122): ones
    the hero can be sent to, never kept from the hero, never the force the hero has not learned."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    guarded, sendable = _threads.unrevealed_names(simulation, row), _sender(simulation)
    found = []
    for npc, place in _whereabouts(simulation, ()).items():
        person = _d(people.get(npc))
        name = _s(person.get("name"))
        if (name and person.get("hidden") is not True and person.get("secret") is not True
                and not _threads.names_in(name, guarded) and sendable(place, ())):
            found.append(npc)
    return found


def _giver_reachable(package: _ActPackage, giver: str, entries: Sequence[InventionAdded]) -> None:
    """The giver is in the hero's region or at a place the hero knows, so the card or log can say whom to see."""
    if not _sender(package.simulation)(_whereabouts(package.simulation, entries).get(giver, ""), entries):
        raise _Refused("the giver keeps somewhere the hero cannot be sent to (their region or a place they know)")


def check_act(document: Mapping[str, Any], row: Mapping[str, Any], raw: Mapping[str, Any], *, act: int,
              revision: int, replaces: bool = False, throughline: Mapping[str, Any] | None = None) -> list[StateChange]:
    """An act of ``row``'s thread, checked all or nothing: the changes that fold it in, ``held`` until its giver is
    with the hero."""
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    throughline = _d(throughline if throughline is not None else row.get("throughline"))
    thread_id = _s(row.get("id"))
    title = _package.text_of(raw.get("title"), 120)
    if not title:
        raise _Refused("an act has a title")
    scope, finale = _s(raw.get("scope")).casefold(), raw.get("finale") is True
    quest_id = f"gm:{campaign_key(document)}:act-{_package.slug(thread_id)}-{act}-{revision}"
    logged = {_s(_d(item).get("quest_id") or _d(item).get("id")) for item in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    if quest_id in logged:
        raise _Refused(f"{title!r} is already in the log")
    probe = _ActPackage(document, quest_id, {**row, "throughline": throughline}, finale=finale, scope=scope,
                        crossing_facts=set())
    crossings, crossing_facts = _crossings(probe, _l(raw.get("crosses")))
    package = _ActPackage(document, quest_id, {**row, "throughline": throughline}, finale=finale, scope=scope,
                          crossing_facts=crossing_facts)
    _scope_rules(package, row, act, scope, finale, replaces)
    if title.casefold() in {_s(entry.get("title")).casefold() for entry in package.entries.values() if _s(entry.get("title"))}:
        raise _Refused(f"{title!r} clashes with an entry the world has")
    truth = _package.text_of(raw.get("truth"))
    if not truth:
        raise _Refused("an act has a hidden truth")
    entries = _package.checked_entries(package, raw)
    keeper = package.ref(raw.get("keeper"), "person")
    giver = package.ref(raw.get("giver"), "person")
    stages = _package.checked_stages(package, _package.rules_reveal_dropped(_l(raw.get("stages")), raw.get("reveal_stage")),
                                     chapter=1, act=True)
    reveal = int(raw.get("reveal_stage") if raw.get("reveal_stage") is not None else -1)
    if not 0 <= reveal < len(stages):
        raise _Refused("an act names the stage that reveals its truth")
    opposition = _package.checked_opposition(package, _l(raw.get("opposition")))
    if not opposition:
        raise _Refused("someone works against the hero")
    creatures = {_s(_d(condition).get("defeat")) for stage in stages for way in (_l(stage.get("any_of")) or [stage])
                 for condition in _l(_d(way).get("all_of")) if _s(_d(condition).get("defeat"))}
    if len(creatures) > 1:
        raise _Refused("an act names at most one creature of the bestiary")
    # A returning person's entry may carry their change itself (Q-109): {"line", "knows", "topics"}, its "knows" what
    # they know now, folded as their knowledge row unless the act already gives them one. The finale gate
    # (2026-12-09) saw the writer give the line and forget the row, act after act; the change is still the writer's.
    earlier = _threads.cast_of(row)

    def named(value: Any) -> str:  # as the package names a person (``oren`` for ``npc:oren``), or "" for no one
        try:
            return package.ref(value, "person")
        except _Refused:
            return ""

    known = [_d(entry) for entry in _l(raw.get("knowledge"))]
    told = {named(entry.get("npc")) for entry in known}
    # A returning person the package can no longer name (since hidden) gains no row; their return is checked below.
    carried = [{"npc": who, "text": _d(value).get("knows"), "topics": _d(value).get("topics") or []}
               for key, value in _d(raw.get("returning")).items()
               if (who := named(key)) in earlier and who not in told and _package.text_of(_d(value).get("knows"))]
    if carried and len(known) + len(carried) > package.limits.knowledge:
        raise _Refused(f"at most {package.limits.knowledge} things people know, a returning person's \"knows\" "
                       "included: write fewer knowledge rows, or give a returning person a goal instead")
    knowledge = _package.checked_knowledge(package, [*known, *carried], truth)
    endings, effects = _package.checked_endings(package, _l(raw.get("endings")), act=True)
    _endings_reachable(package, stages, opposition, endings)
    _routes(package, stages, entries, opposition, endings, reveal)
    fail_when = package.when(raw.get("fail_when")) if _d(raw.get("fail_when")) else {}
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    reward, rewards = _d(raw.get("reward")), budget(simulation, level).quest_reward
    xp, copper = int(reward.get("xp") or 0), int(reward.get("copper") or 0)
    if not rewards.xp.holds(xp) or not rewards.copper.holds(copper):
        raise _Refused(f"its reward is outside the level's budget ({rewards.xp.low}-{rewards.xp.high} xp, "
                       f"{rewards.copper.low}-{rewards.copper.high} copper)")
    hours = raw.get("deadline_hours")
    if hours is not None and (not isinstance(hours, (int, float)) or not 1 <= float(hours) <= DEADLINE_MOST_HOURS):
        raise _Refused("an act's deadline is 1 hour to 30 days")
    # A returning person's line (section 2a): what they have become, written by the act, recorded when it ends.
    returning = {person: _package.text_of(line, 200) for person, value in _d(raw.get("returning")).items()
                 if person in earlier
                 and _package.text_of(line := (_d(value).get("line") if isinstance(value, Mapping) else value), 200)}
    # The story's own secret checks: its truth is told only in the reveal stage's ways and the keeper's secret.
    reveal_tells = {_s(way.get("told")) for way in ([stages[reveal]] if "all_of" in stages[reveal]
                                                    else _l(stages[reveal].get("any_of")))}
    # The link shows when a way that reveals it is taken: one revealed only in the reveal stage may tell the truth.
    linking = [index for index, stage in enumerate(stages)
               for way in ([stage] if "all_of" in stage else _l(stage.get("any_of")))
               if "link" in _l(_d(way).get("reveals"))]
    link_text = _package.text_of(raw.get("link"), 300)
    if linking and link_text and all(index == reveal for index in linking):
        reveal_tells.add(link_text)
        link_text = ""
    told_elsewhere = [_package.text_of(raw.get("premise")), _package.text_of(raw.get("stakes")), link_text,
                      *(text for change in entries for text in _package.texts_of([change.row, change.play])),
                      *_package.texts_of([goal.goal for goal in opposition]), *_package.texts_of(knowledge),
                      *_package.texts_of(endings), *(_s(crossing["through"]) for crossing in crossings),
                      *returning.values()]
    texts = [*told_elsewhere, _package.text_of(raw.get("link"), 300), *(text for stage in stages
                                                                     for text in _package.texts_of(stage))]
    _package.refuse_secrets(package, [title, *told_elsewhere, *(text for index, stage in enumerate(stages)
                                                                for text in _package.texts_of(stage)
                                                                if index != reveal or text not in reveal_tells)], truth=truth)
    _package.refuse_secrets(package, [*reveal_tells, truth])
    _throughline_free(package, title, stages, texts, throughline, truth=truth, reveal=reveal)
    _crossings_free(simulation, crossings)
    # Q-119's epic facts, set only by the main thread's finale at Epic (``_ActPackage.fact``), and what scope allows.
    members = group_members(simulation)
    need, why = _scope_of_changes(package, effects, knowledge, opposition)
    epic = package.epic_names
    allowed = _threads.rank(scope) if epic or scope != "epic" else _threads.rank("ancient")
    if need > allowed:
        raise _Refused(f"{why} needs {_threads.SCOPES[need].title()} stakes; the act is {scope.title()}")
    cast = _cast(giver, keeper, entries, opposition, knowledge, stages)
    places = _places(entries, stages)
    facts = [*(fact for fact, _ in package.written), *package.read]
    if act > 1 and not replaces and not ties_to_the_story(simulation, row, cast, places, facts):
        people, grounds = story_ties(simulation, row)
        raise _Refused("it does not tie to the story: none of the force's people or places, nor anyone, anywhere or "
                       f"any fact of an earlier act; have in it one of {', '.join([*sorted(grounds), *sorted(people)][:4])}")
    pre = [*entries, *opposition, *(KnowledgeAdded(npc_id=npc, facts=facts) for npc, facts in knowledge.items())]
    if not any(change.entry_id == keeper for change in entries):
        pre.append(SecretAdded(npc_id=keeper, secret=truth, quest_id=quest_id))
    changed = _changed_people(pre, effects, members)
    unchanged = [person for person in cast if person in earlier and person not in changed]
    if unchanged:
        # Said as the writer can mend it (a "returning" line alone changes no one): the 2026-12-09 finale gate saw the
        # writer keep the giver from act 1 three times with only that line.
        # Named once, so the whole reason fits the stall's cut (clock.stalled) with an invented person's long id.
        raise _Refused(f"{unchanged[0]} comes back unchanged: a returning person needs a new goal, knowledge, "
                       "secret, whereabouts or standing (Q-109); a \"returning\" line changes no one, so add a "
                       "\"knowledge\" row ({\"npc\": their id, \"text\": \"what they know now\", \"topics\": [...]}) "
                       "or leave them out of the act")
    _giver_reachable(package, giver, entries)
    crossed, waiting = _check_crossings(package, crossings, pre, effects, members)
    merges = _merge(simulation, row, raw.get("merges"), scope)
    named = {_s(change.get("person")) for crossing in crossings for change in crossing["changes"]}
    if why := moves.of_package(simulation, "act", moves.moved_by(opposition, effects),
                               threads=(package.thread_id, merges), needed=named):
        raise _Refused(why)
    dormant = _dormant_until(package, _d(raw.get("dormant_until")))
    notes = [_package.text_of(note, 300) for note in _l(raw.get("notes"))[:NOTES_MOST] if _s(note)]
    link = _package.text_of(raw.get("link"), 300)
    if any("link" in _l(_d(way).get("reveals")) for stage in stages for way in (_l(stage.get("any_of")) or [stage])) and not link:
        raise _Refused("an act that reveals the link writes its working premise (link)")
    now = clock(simulation)
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    giver_name = _s(_d(people.get(giver)).get("name")) or next(
        (_s(change.name) for change in entries if change.entry_id == giver), "")
    names = {entry_id: _s(package.entries.get(entry_id, {}).get("name")) for entry_id in places}
    back = [{"person": person, "name": _s(_d(people.get(person)).get("name")) or _s(package.entries.get(person, {}).get("name")),
             **({"line": returning[person]} if person in returning else {})}
            for person in cast if person in earlier]
    # The giver's name goes on the card and in the log; a returning force stays in the cast (the record's player view
    # drops it until the force is revealed).
    if not giver_name:
        raise _Refused("the giver has no name the hero could be told")
    if _threads.names_in(giver_name, _threads.unrevealed_names(simulation, {**row, "throughline": throughline})):
        raise _Refused("its giver is the story's force, which the hero has not learned")
    quest = {"title": title, "objective": stages[0]["summary"], "description": _package.text_of(raw.get("premise")),
             "premise": _package.text_of(raw.get("premise")), "stakes": _package.text_of(raw.get("stakes")),
             "giver_id": giver, "giver_name": giver_name, "tier": "side", "story": True,
             "arc": {"id": thread_id, "act": act, "scope": scope, **({"link": link} if link else {})},
             **({"finale": True} if finale else {}), "added_at_minute": now, "chapter": 1, "chapters": 1,
             "steps": stages, "reveal_stage": reveal, "keeper_id": keeper, "truth": truth, "endings": endings,
             **({"fail_when": fail_when} if fail_when else {}),
             **({"deadline_hours": float(hours)} if hours is not None else {}),
             **({"crosses": [dict(item) for item in crossings]} if crossings else {}),
             **({"crossings_waiting": waiting} if waiting else {}),
             **({"dormant_until": dormant} if dormant else {}), **({"returning": back} if back else {}),
             "locations": places,
             "place_names": {entry_id: name for entry_id, name in names.items() if name},
             "reward": {"xp": xp, "currency": Purse.of_copper(copper).model_dump()}}
    source = {"quest_id": quest_id, "thread_id": thread_id}
    changes: list[StateChange] = []
    for change in entries:
        if change.family == "person" and change.entry_id == keeper:
            change = change.model_copy(update={"row": {**change.row, "secrets": [truth]}})
        changes.append(change)
    if not any(change.entry_id == keeper for change in entries):
        changes.append(SecretAdded(npc_id=keeper, secret=truth, quest_id=quest_id))
    changes += opposition
    changes += [KnowledgeAdded(npc_id=npc, facts=facts) for npc, facts in knowledge.items()]
    if effects:
        changes.append(FactEffectsAdded(quest_id=quest_id, effects=[{**effect, "source": source} for effect in effects]))
    changes.append(QuestAdded(quest_id=quest_id, quest=quest))
    if _s(row.get("status")) == "stalled":
        changes.append(ArcResumed(thread_id=thread_id))
    changes.append(ArcActLinked(thread_id=thread_id, quest_id=quest_id, act=act, scope=scope, notes=notes,
                                finale=finale, replaces=replaces, title=title, cast=cast, places=places))
    changes += crossed
    if merges:
        changes.append(ArcMerged(from_thread=merges, into=thread_id, quest_id=quest_id))
    return changes


def _wanted(row: Mapping[str, Any], job: str) -> dict[str, Any]:
    return _d(_d(row.get("wanted")).get(job))


def fold_act(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A thread's next act (``gm_arc_act``): for the act the thread waits for, from this timeline (its revision is
    the one the thread asked at), checked all or nothing; a failed job's record stalls the thread (section 3)."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    row = _threads.thread(simulation, _s(payload.get("thread_id")))
    wanted = _wanted(row or {}, "act")
    if row is None or _s(row.get("status")) not in {"running", "stalled", "dormant"} or not wanted:
        return refused("no story thread waits for an act")
    act, revision = int(payload.get("act") or 0), int(payload.get("revision") if payload.get("revision") is not None else -1)
    if act != int(wanted.get("act") or 0) or revision != int(wanted.get("revision") or 0):
        return refused("an act asked for in another timeline, or not the next")  # the lead_id rule (section 3)
    if payload.get("failed") is True:
        return Folded(stalled(simulation, row))
    replaces = act <= _threads.act_number(row)
    try:
        return Folded(check_act(document, row, _d(payload.get("package")), act=act, revision=revision,
                                replaces=replaces))
    except (_Refused, TypeError, ValueError, ArithmeticError) as exc:  # also a number no act holds (1e999, Infinity)
        # The act this timeline waits for, refused: a failed job, which stalls the thread and is retried daily,
        # never a thread left waiting on a key already used (Q-115). The next try is told why.
        return Folded(stalled(simulation, row, refused=_why(exc)))


# -- a premise's first call (section 1) ------------------------------------------------------------------------

def check_throughline(simulation: Mapping[str, Any], raw: Mapping[str, Any]) -> dict[str, Any]:
    """A throughline the game master wrote (a premise's first call, a sequel, a growth): a title, premise and
    question, and a force that is one of the world's groups, people or pressures, or a new person (Q-87)."""
    world = _d(_sections.world_model_of(simulation))
    title, premise, question = (_package.text_of(raw.get(key), limit) for key, limit in
                                (("title", 120), ("premise", 600), ("question", 300)))
    if not title or not premise or not question:
        raise _Refused("a throughline has a title, a premise and a question")
    force = _d(raw.get("force"))
    force_id, name = _s(force.get("id")), _package.text_of(force.get("name"), 120)
    pressures = _threads.pressures(simulation)
    if force_id in _d(world.get("groups")):
        kind = "group"
    elif force_id in _d(world.get("npcs")):
        kind = "person"
    elif force_id in pressures:
        kind = "pressure"
    elif not force_id and name and force.get("new") is True:
        kind = "new_person"  # a person the story brings in later, by this name (Q-87: never a new faction)
    else:
        raise _Refused("the force is one of the world's groups, people or pressures, or a new person")
    tone = _package.text_of(raw.get("tone"), 200)
    return {"title": title, "premise": premise, "question": question,
            "force": {"kind": kind, "id": force_id, "name": (_threads.force_name(simulation, force_id) if force_id else "")
                      or name,
                      "aims": _package.text_of(force.get("aims"), 300), "hidden_aims": _package.text_of(force.get("hidden_aims"), 300)},
            **({"tone": tone} if tone else {})}


def fold_start(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A premise's first call (``gm_arc_start``): the throughline and act 1, folded together (``ArcFormed``), for the
    forming thread that asked, from this timeline; a failed call stalls it as an act job's does (section 1)."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    row = _threads.thread(simulation, _s(payload.get("thread_id")))
    wanted = _wanted(row or {}, "start")
    if row is None or not wanted or (_s(row.get("status")) not in {"forming", "stalled"} or row.get("throughline")):
        return refused("no premise waits for its story")
    revision = int(payload.get("revision") if payload.get("revision") is not None else -1)
    if revision != int(wanted.get("revision") or 0):
        return refused("a start asked for in another timeline")
    if payload.get("failed") is True:
        return Folded(stalled(simulation, row))
    try:
        throughline = {**check_throughline(simulation, _d(payload.get("throughline"))),
                       "premise_given": _s(row.get("premise_given"))}
        notes = [_package.text_of(note, 300) for note in _l(payload.get("notes"))[:NOTES_MOST] if _s(note)]
        formed = ArcFormed(thread_id=_s(row["id"]), throughline=throughline, notes=notes)
        package = _d(payload.get("package"))  # the first call's loose ends are act 1's notes, unless it wrote its own
        act = check_act(document, {**row, "status": "running"}, {**package, "notes": package.get("notes") or notes},
                        act=1, revision=revision, throughline=throughline)
        if _s(row.get("status")) == "stalled":  # resumed (forming again) before it forms
            return Folded([ArcResumed(thread_id=_s(row["id"])), formed, *act])
        return Folded([formed, *act])
    except (_Refused, TypeError, ValueError, ArithmeticError) as exc:  # a failed first call, as an act's (section 1)
        return Folded(stalled(simulation, row, refused=_why(exc)))


def _why(exc: Exception) -> str:
    """A refusal as the next try is told it: the checks' own words, or that the reply could not be read."""
    return str(exc) if isinstance(exc, _Refused) else "the reply could not be read as an act"


__all__ = ["ACT_LIMITS", "act_givers", "check_act", "check_throughline", "effect_scope", "fact_scope", "fold_act", "fold_start",
           "story_cast", "story_ties", "ties_to_the_story"]
