"""What the world's people remember of the hero (docs/rpg/design/memory.md; owner decisions Q-68 to Q-75). Pure.

A person keeps what the hero confided, promised, lied about, asked or did in talk with them, and what they saw the
hero do, for the whole campaign, in the campaign document (``simulation_state.people_memory``), so Undo, transfer and
replay keep it as they keep everything else. Nothing fades with time (Q-70).

- **Proposed (the line writer).** Answering the hero, the writer may propose up to 2 memories of the exchange in a
  ``REMEMBERS:`` line after its ``OFFERS:`` line (Q-71). ``read_memories`` reads them; ``remembered`` decides: a
  known kind, a subject the line was about (or the hero), a sentence of at most 160 characters that names none of
  the speaker's secrets and is about what was said, its importance clamped to 1 to 5. What is kept is a
  ``MemoryNoted`` change, so a replay never asks the model again.
- **Witnessed (the rules, no model).** ``witnessed`` reads what the turn's rules already decided (Q-74): an attack on
  the person or seen by them, a fight the hero won in their sight, a lock forced in their sight, a gift to them, a
  quest of theirs done, a persuasion that won them over. A quest of theirs ending settles the promises made on it: kept, or broken. The members
  travelling with the hero see each of the turn's deeds (party.md, 2): an attack, and the others as ``deed`` memories,
  which ``rules/party/deeds.party_deeds`` judges.
- **Kept (Q-68, Q-69, Q-73).** Each change carries the campaign's memories per person (Settings, default 50); the
  reducer cuts a person's list to it when they gain a memory, least important first. A lowered limit drops nothing
  until then.
- **Recalled (Q-72).** ``recall`` gives the line writer up to 5 memories (on the line's topics first, then of the
  hero), each with its day, and up to 2 open promises.

The engine has no rule for healing another or for a rescue, and no theft but a lock forced: those are remembered
when a rule decides them.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, tries_book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted, CheckResolved, CombatAdvanced, CombatEnded, CompanionDied, ItemRemoved, MemoryNoted, PersonFinished,
    PurseChanged, QuestStatusChanged, QuestStepCompleted, RegardChanged, StateChange, TabooBroken, ThreatAnswered,
)
from app.apps.rpg.rules import noticing, routines
from app.apps.rpg.rules.belief import creeds as C, world as W
from app.apps.rpg.rules.crafts.orders import SOURCE as ORDER
from app.apps.rpg.rules.crafts.repute import witnessed as crafts_seen
from app.apps.rpg.rules.intrigue.esteem import of_the_guise, of_the_hero, seen
from app.apps.rpg.rules.intrigue.rows import same_one
from app.apps.rpg.rules.noticing import unaware_of
from app.apps.rpg.rules.party.deeds import deed_memory_text, deed_subject, deeds_in, judged
from app.apps.rpg.rules.quest.layers import kept_from_giver, served
from app.apps.rpg.rules.quest.marks import way_row
from app.apps.rpg.rules.secrets import meaning_words, names_a_secret
from app.apps.rpg.rules.settings import memory_per_person
from app.apps.rpg.rules.stamp import stamped
from app.apps.rpg.rules.word.deeds import presence
from app.apps.rpg.rules.wording import the

HERO = "hero"  # a memory of the hero themself, on no topic of the speaker's
KINDS = ("confided", "promised", "lied", "asked", "did")  # what the line writer may propose
MAX_PROPOSED = 2
MAX_TEXT = 160
RECALLED, PROMISES_RECALLED = 5, 2
MINUTES_PER_DAY = 24 * 60
_SETTLED = ("kept", "broken")  # how a promise the line writer saw settled may stand
_PROMISE_SETTLED = {"completed": "kept", "failed": "broken", "abandoned": "broken", "expired": "broken"}
# What the rules saw the hero do, and how much it matters to the one who saw it.
ATTACKED, SAW_ATTACK, WON_A_FIGHT, FORCED_A_LOCK, GIFT, QUEST_DONE = (
    "attacked", "saw_attack", "won_a_fight", "forced_a_lock", "gift", "quest_done")
FREED = "freed"  # somebody the hero freed from those who held them (stealth-and-intrigue.md, 15)
THREATENED, SAW_THREAT = "threatened", "saw_threat"  # a threat that went wrong (real-people.md, 4, Q-137)
DEED = "deed"  # a deed a member saw (party.md, 2): its subject carries the turn and the kind
SAW_KILLING = "saw_killing"  # a person who had yielded, finished in their sight (Q-182): its subject is the victim
SAW_DEATH = "saw_death"  # a companion who died of a fight's wounds (Q-183): its subject is the dead
# Another romance of the hero's, seen by a partner who'd want to be the only one (party.md, 10); noted by
# ``rules/party/romance``: its subject is the thing seen.
SAW_ROMANCE = "saw_romance"
# belief-and-culture.md, sections 5.1 and 7.2: a taboo broken in sight (its subject is the act's key), and a deed seen
# by someone not of the party (its subject as a member's deed memory's): what belief's judging reads.
SAW_PROFANED, SAW_DEED = "profaned", "saw_deed"
CRAFT = "craft"  # what the hero can make (professions.md, 9): its event is ``craft:<trade>`` (``rules/crafts/repute``)
WON_OVER = "won_over"  # talked round by the hero (checks.md), its event ``won_over:<the quest's step, or what it was about>``
PAID = "paid"  # coin they asked of the hero and were given (real-people.md, 2), its event ``paid:<the ask>``
GAME = "game"  # the first game with somebody in seven days (leisure.md, 2.7)
IMPORTANCE = {GAME: 1, PAID: 3, WON_OVER: 3, FREED: 5, ATTACKED: 5, SAW_KILLING: 5, SAW_DEATH: 5, SAW_ATTACK: 4, SAW_ROMANCE: 4, QUEST_DONE: 4, GIFT: 3, FORCED_A_LOCK: 3, THREATENED: 3, WON_A_FIGHT: 2,
              SAW_THREAT: 2, DEED: 2, SAW_PROFANED: 4, SAW_DEED: 2, CRAFT: 4}
# What the hero did to somebody else in their sight: it colours any talk with the hero, whoever its subject is.
_SEEN_DONE = frozenset({SAW_ATTACK, SAW_KILLING, SAW_THREAT})
SETTLED_TAG = "settled:"  # a promise a quest's end settled, by the rules: its memory id's tag


def memory_id(revision: int, npc_id: str, tag: str) -> str:
    """A memory's id holds the revision that noted it (revisions never go back) and what noted it in the turn."""
    return stamped(f"memory:{int(revision)}:{npc_id}:{tag}"[:200], revision)


def today(simulation: Mapping[str, Any]) -> int:
    """The campaign day as the player sees it (day 1 is the first)."""
    return routines.clock(simulation) // MINUTES_PER_DAY + 1


def memories_kept(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Everything ``npc_id`` keeps, oldest first: of the hero, and of anybody they took the hero for."""
    return [_d(row) for row in _l(_d(_sections.people_memory_of(simulation)).get(npc_id)) if _d(row)]


def memories_of(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """What ``npc_id`` remembers of the hero, oldest first: only what they know to be the hero's
    (stealth-and-intrigue.md, 7), so Tam's gift is never the hero's."""
    return [row for row in memories_kept(simulation, npc_id)
            if "guise" not in row or of_the_hero(simulation, npc_id, row)]


def memories_met(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """What ``npc_id`` remembers of whoever they take the hero for now (the line writer's): a guise's own, or the
    hero's."""
    whom = seen(simulation, npc_id)
    if not whom.fooled:
        return memories_of(simulation, npc_id)
    return [row for row in memories_kept(simulation, npc_id) if of_the_guise(whom, row)]


def memories_shown(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """What they remember of the hero as the hero could know it: never one of a guise, whoever it is known to be."""
    return [row for row in memories_kept(simulation, npc_id) if not row.get("guise")]


def _when(day: int, now: int) -> str:
    ago = max(0, now - day)
    return f"day {day}, " + ("today" if ago == 0 else "yesterday" if ago == 1 else f"{ago} days ago")


def _told(row: Mapping[str, Any], now: int) -> str:
    status = _s(row.get("status"))
    said = f"{_when(int(row.get('day') or 1), now)}: {_s(row.get('text'))}"
    if _s(row.get("kind")) == "promised":
        standing = "still open" if status in {"", "open"} else "came to nothing" if status == "void" else status
        return f"{said} (a promise the hero made, on {_s(row.get('subject'))}: {standing})"
    return said


def recall(simulation: Mapping[str, Any], npc_id: str, topics: Iterable[str]) -> tuple[str, ...]:
    """What reaches ``npc_id``'s line (Q-72): up to 5 memories, those on the line's ``topics`` first, then those of the
    hero themself and of the harm they saw the hero do, each ranked by importance and then the newest; and up to 2 open promises not among them. A memory
    on another topic waits for the talk to turn to it. By day, oldest first, each with its day (a promise with its
    subject, which the writer names to settle it)."""
    rows = memories_met(simulation, npc_id)
    asked = set(topics)

    def ranked(indexes: list[int]) -> list[int]:
        return sorted(indexes, key=lambda index: (-int(rows[index].get("importance") or 0), -index))

    chosen = ranked([index for index, row in enumerate(rows) if _s(row.get("subject")) in asked])[:RECALLED]
    chosen += ranked([index for index, row in enumerate(rows)
                      if (_s(row.get("subject")) == HERO or _s(row.get("event")) in _SEEN_DONE) and index not in chosen])[: RECALLED - len(chosen)]
    promises = [index for index in reversed(range(len(rows))) if index not in chosen
                and _s(rows[index].get("kind")) == "promised" and _s(rows[index].get("status")) in {"", "open"}]
    now = today(simulation)
    told = sorted([*chosen, *promises[:PROMISES_RECALLED]], key=lambda index: (int(rows[index].get("day") or 1), index))
    return tuple(_told(rows[index], now) for index in told)


def subjects(simulation: Mapping[str, Any], speaker_id: str, topics: Iterable[str],
             secrets: Iterable[str] = ()) -> dict[str, str]:
    """What a memory of this line may be about, as the writer is told it: each of the line's topics with what it is,
    the quests of the speaker's the hero has taken up, the subjects of the promises they keep open, and the hero. Never a secret: a topic whose name would tell one
    is named by its id."""
    world = _d(_sections.world_model_of(simulation))
    secrets = tuple(secrets)
    names: dict[str, str] = {}
    for family in ("locations", "npcs", "groups"):
        names.update({_s(key): _s(_d(row).get("name")) for key, row in _d(world.get(family)).items()})
    for entry in _l(world.get("knowledge")):
        if _s(_d(entry).get("npc_id")) == speaker_id:
            names.update({_s(_d(fact).get("fact_id")): ", ".join(_s(topic) for topic in _l(_d(fact).get("topics")))
                          for fact in _l(_d(entry).get("facts"))})
    from app.apps.rpg.rules.aspirations.view import goals_told

    names.update({f"goal:{_s(goal.get('goal_id'))}": _s(goal.get("summary")) for goal in goals_told(simulation, speaker_id)})
    quests = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    names.update({_s(row.get("quest_id") or row.get("id")): _s(row.get("title")) for row in quests})
    names.update({_s(key): _s(_d(row).get("title")) for key, row in _d(world.get("quests")).items()})
    found = {_s(topic): names.get(_s(topic), "") for topic in topics if _s(topic)}
    found.update({_s(row.get("quest_id") or row.get("id")): _s(row.get("title")) for row in quests
                  if _s(row.get("giver_id") or row.get("offered_by")) == speaker_id
                  and _s(row.get("status")) in {"active", "inactive"} and same_one(simulation, speaker_id, row)})
    for row in memories_met(simulation, speaker_id):  # a promise still open, which the hero's words may settle
        if _s(row.get("kind")) == "promised" and _s(row.get("status")) in {"", "open"} and _s(row.get("subject")):
            found.setdefault(_s(row.get("subject")), names.get(_s(row.get("subject")), ""))
    found = {key: (label if label and not names_a_secret(label, secrets) else key) for key, label in found.items() if key}
    return {**found, HERO: "the hero themself"}


def read_memories(raw: Any) -> list[dict[str, Any]] | None:
    """The writer's ``REMEMBERS:`` reading, ``{"memories": [{"kind", "subject", "text", "importance"}]}``, as a list
    (the first 2), or the list alone; ``None`` when it is not one. Only the first JSON value is read: whatever follows
    it (another line the writer added) is not the reading's."""
    text = _s(raw)
    found = re.search(r"[\{\[]", text)
    try:
        answer = json.JSONDecoder().raw_decode(text, found.start())[0] if found else None
    except ValueError:
        return None
    memories = answer if isinstance(answer, list) else _d(answer).get("memories")
    if not isinstance(memories, list):
        return None
    return [dict(row) for row in memories if isinstance(row, dict)][:MAX_PROPOSED]


def _importance(value: Any) -> int:
    try:
        return max(1, min(5, int(value)))
    except (TypeError, ValueError, OverflowError):  # not a number, NaN, or an infinity the JSON reader allows
        return 2


def remembered(simulation: Mapping[str, Any], speaker_id: str, proposals: Sequence[Mapping[str, Any]], *,
               about: Mapping[str, str], secrets: Iterable[str], said: str, revision: int,
               forgets: Callable[[str, str], bool] | None = None) -> list[StateChange]:
    """The memories the writer proposed that ``speaker_id`` keeps (memory.md, "Decision"): a known kind, a subject of
    ``about`` (``subjects``), one sentence of at most 160 characters that names none of ``secrets`` and shares a word
    of meaning with what the hero ``said`` (every kind is of the hero's words or deeds: a memory is of this exchange,
    never of something the turn did not have, nor of what only the speaker said). A new promise is open; a promise
    proposed as ``kept`` or ``broken`` settles the open promise the speaker keeps on its subject, its words and day
    as they were, and is dropped when they keep none (a quest of theirs ending settles one too: ``witnessed``).
    ``forgets``: whether a memory, by its kind and words, is only of small talk (``dialogue/small_talk.forgets``)."""
    secrets = tuple(secrets)
    spoken = meaning_words(said)
    keep = memory_per_person(simulation)
    promises = {_s(row.get("subject")): row for row in memories_met(simulation, speaker_id)
                if _s(row.get("kind")) == "promised" and _s(row.get("status")) in {"", "open"}}
    changes: list[StateChange] = []
    for row in proposals[:MAX_PROPOSED]:
        kind, subject = _s(row.get("kind")).strip(), _s(row.get("subject")).strip()
        text = " ".join(_s(row.get("text")).split())
        if (kind not in KINDS or subject not in about or not text or len(text) > MAX_TEXT
                or names_a_secret(text, secrets) or not meaning_words(text) & spoken
                or (forgets is not None and forgets(kind, text))):
            continue
        settled = _s(row.get("status")).strip().casefold() if kind == "promised" else ""
        settled = settled if settled in _SETTLED else ""
        if settled and subject not in promises:
            continue
        held = promises.get(subject, {}) if settled else {}
        changes.append(MemoryNoted(npc_id=speaker_id, memory_id=memory_id(revision, speaker_id, f"said{len(changes)}"),
                                   day=int(held.get("day") or today(simulation)), kind=kind,  # type: ignore[arg-type]
                                   subject=subject, text=_s(held.get("text")) or text,
                                   importance=_importance(held.get("importance") or row.get("importance")),
                                   status=settled or ("open" if kind == "promised" else ""),  # type: ignore[arg-type]
                                   keep=keep, **_as_made(held)))
    return changes


def _as_made(row: Mapping[str, Any]) -> dict[str, Any]:
    """A promise settled is still the one they were made: by the guise that made it (stealth-and-intrigue.md, 7)."""
    return {**({"guise": dict(_d(row.get("guise")))} if row.get("guise") else {}), **({"knew": True} if row.get("knew") else {})}


def _people(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in _d(_d(_sections.world_model_of(simulation)).get("npcs")).items()
            if _s(_d(row).get("name"))}


def _fallen(changes: Sequence[StateChange]) -> list[dict[str, Any]]:
    """The foes a fight won this turn left fallen: the fight rule's last blow ends it with the foes' side defeated (a
    fight's ``CombatAdvanced``, ``active`` false; ``rules/exploration._won`` reads it the same way)."""
    fight = next((change for change in reversed(changes) if isinstance(change, CombatAdvanced)), None)
    state = _d(fight.combat_state) if fight is not None else {}
    won = (state.get("active") is False and _s(state.get("ended_reason")) == "enemy_side_defeated") or any(
        isinstance(change, CombatEnded) and change.outcome == "victory" for change in changes)
    if not won:
        return []
    return [_d(row) for row in _d(state.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy" and int(_d(row).get("hp") or 0) <= 0]


def _assault(changes: Sequence[StateChange]) -> bool:
    """Whether the fight won this turn was the hero's assault, as crime charged it: ``charged`` with no ``law`` (an
    assault is recorded when the fight starts, ``rules/crime/acts.fight_offences``; resisting the watch is charged with
    a law). Its win is then never told in company (ambient-talk.md, 3)."""
    fight = next((change for change in reversed(changes) if isinstance(change, CombatAdvanced)), None)
    state = _d(fight.combat_state) if fight is not None else {}
    return state.get("charged") is True and not _s(state.get("law"))


def _item_name(simulation: Mapping[str, Any], item_id: str) -> str:
    for row in _l(_d(_sections.world_model_of(simulation)).get("items")):
        if _s(_d(row).get("id")) == item_id and _s(_d(row).get("name")):
            return _s(_d(row).get("name"))
    return item_id.rsplit(":", 1)[-1].replace("-", " ").replace("_", " ")


def _step_done(simulation: Mapping[str, Any], changes: Sequence[StateChange]
               ) -> tuple[QuestStepCompleted | None, Mapping[str, Any]]:
    """The first quest step the turn did, and its row."""
    step = next((change for change in changes if isinstance(change, QuestStepCompleted)), None)
    if step is None:
        return None, {}
    quest = next((row for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
                  if _s(row.get("quest_id") or row.get("id")) == step.quest_id), {})
    steps = _l(quest.get("steps"))
    return step, _d(steps[step.stage - 1]) if step.stage <= len(steps) else {}


def _settled_by(simulation: Mapping[str, Any], step: QuestStepCompleted | None, row: Mapping[str, Any]) -> str:
    """What a person says of what the hero had of them by that step: given, and paid for in full (a sounder talked out
    of his sheet asked four gold for it on the next line)."""
    if step is None:
        return ""
    given = [_item_name(simulation, _s(item)) for item in _l(way_row(row, step.branch or 0).get("gives")) if _s(item)]
    return f" I gave them {' and '.join(given) or 'what they came for'}, and I ask nothing more for it."


def _talked_round(simulation: Mapping[str, Any], check: CheckResolved, changes: Sequence[StateChange],
                  secrets: Iterable[str]) -> tuple[str, str]:
    """A persuasion that won a person over, as they remember it: its event, and its words. What it was for is the step of
    a quest it did this turn, when it did one; its words are left out when they would name a secret of theirs."""
    kept = "The hero talked me round, though I was loath to be." if check.band == "cost" else "The hero talked me round."
    step, row = _step_done(simulation, changes)
    if step is None:
        return f"{WON_OVER}:{check.about}", kept
    told, kept = _s(row.get("summary")), kept + _settled_by(simulation, step, row)
    event = f"{WON_OVER}:{step.quest_id}|{step.step_id}"
    if not told or names_a_secret(told, tuple(secrets)):
        return event, kept
    return event, f'{kept} They were out to: "{told}"'


def witnessed(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, revision: int,
              seen: Mapping[str, Any] | None = None) -> list[StateChange]:
    """What the people of the world saw the hero do this turn, as the rules decided it (Q-74), and the promises a quest
    of theirs ending settles. ``simulation`` is as the turn leaves it; ``seen`` is who was there and awake as it was
    resolved (``rules/word/deeds.presence``; none, as they are now): nobody remembers seeing what they slept through or
    missed (``rules/noticing.py``)."""
    from app.apps.rpg.rules.dialogue import asks
    from app.apps.rpg.rules.economy.trade import coins

    onlookers = noticing.onlookers(simulation, changes, presence(simulation) if seen is None else seen)
    people = _people(simulation)
    keep = memory_per_person(simulation)
    day = today(simulation)
    noted: list[StateChange] = []

    def note(npc_id: str, event: str, subject: str, text: str, *, tag: str = "", assault: bool = False) -> None:
        if npc_id in people:
            noted.append(MemoryNoted(npc_id=npc_id, memory_id=memory_id(revision, npc_id, tag or event), day=day, kind="saw",
                                     subject=subject, event=event, text=text[:MAX_TEXT], importance=IMPORTANCE[event.partition(":")[0]],
                                     keep=keep, assault=assault))

    attacked = [change.npc_id for change in changes if isinstance(change, RegardChanged) and change.reason == "attacked"]
    for change in changes:
        if isinstance(change, RegardChanged) and change.reason == "attacked":
            note(change.npc_id, ATTACKED, HERO, "The hero attacked me.")
        elif isinstance(change, RegardChanged) and change.reason == "saw_an_attack" and attacked:
            victim = _s(people.get(attacked[0], {}).get("name")) or "someone"
            note(change.npc_id, SAW_ATTACK, attacked[0], f"I saw the hero attack {victim}.")
        elif isinstance(change, RegardChanged) and change.reason == "pick_lock:noticed":
            note(change.npc_id, FORCED_A_LOCK, HERO, "I saw the hero try to force a lock.")
        elif isinstance(change, RegardChanged) and change.reason == "rescued":
            note(change.npc_id, FREED, HERO, "The hero freed me from those who held me.")
        elif isinstance(change, ItemRemoved) and change.to_npc:
            note(change.to_npc, GIFT, HERO, f"The hero gave me {_item_name(simulation, change.definition_id or change.item_id)}.")
        elif isinstance(change, PurseChanged) and change.reason.startswith(asks.PAY_REASON):
            # A wake-broker paid two silver to read his slate said, once he had read it, that the reading costs two silver.
            asked = asks.ask(simulation, change.reason.removeprefix(asks.PAY_REASON))
            had = _settled_by(simulation, *_step_done(simulation, changes))
            note(_s(asked.get("npc_id")), f"{PAID}:{_s(asked.get('ask_id'))}", HERO,
                 f"The hero paid me the {coins(-change.delta_copper, simulation)} I asked for.{had} It was over this: {_s(asked.get('about'))}")
        elif (isinstance(change, CheckResolved) and change.kind == "persuade" and change.band != "failure"
              and change.about != tries_book.JOIN):  # who joins remembers it as the party does (party.md, 2)
            event, told = _talked_round(simulation, change, changes, _l(people.get(change.target_id, {}).get("secrets")))
            note(change.target_id, event, HERO, told)
        elif isinstance(change, ThreatAnswered):  # one witnessed event: the person, and each who saw it
            note(change.npc_id, THREATENED, HERO, "The hero threatened me.")
            threatened = _s(people.get(change.npc_id, {}).get("name")) or "someone"
            party = set(routines.companions(simulation))
            for other in onlookers:
                if other != change.npc_id and other not in party:
                    note(other, SAW_THREAT, change.npc_id, f"I saw the hero threaten {threatened}.")
        elif isinstance(change, CompanionDied):  # the party and those there saw a companion fall for good (Q-183)
            for other in dict.fromkeys([*routines.with_hero(simulation), *onlookers]):
                if other != change.npc_id:
                    note(other, SAW_DEATH, change.npc_id, f"I saw {change.name or 'a companion'} die beside the hero.")
        elif isinstance(change, PersonFinished):  # everyone there saw it, the party too (Q-182)
            victim = change.name or _s(people.get(change.npc_id, {}).get("name")) or "someone"
            for other in dict.fromkeys([*routines.with_hero(simulation), *onlookers]):
                if other != change.npc_id:
                    note(other, SAW_KILLING, change.npc_id, f"I saw the hero kill {victim}, who had yielded.")
    fallen = _fallen(changes)
    assault = _assault(changes)
    if fallen:
        names = ", ".join(dict.fromkeys(name if _s(row.get("kind")) == "person" else the(name)
                                        for row in fallen if (name := _s(row.get("name")))))
        beaten = {_s(row.get("npc_id")) for row in fallen if _s(row.get("kind")) == "person"}
        beside = routines.with_hero(simulation)  # their own fight too, and never of one left waiting elsewhere
        for npc_id in dict.fromkeys([*beside, *onlookers]):
            if names and npc_id and npc_id not in beaten:
                told = (f"I fought at the hero's side, and we beat {names}." if npc_id in beside
                        else f"I saw the hero win a fight against {names}.")
                note(npc_id, WON_A_FIGHT, HERO, told, assault=assault)

    quests = {_s(_d(row).get("quest_id") or _d(row).get("id")): _d(row)
              for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    for change in changes:
        if not isinstance(change, QuestStatusChanged) or change.status not in _PROMISE_SETTLED:
            continue
        quest = quests.get(change.quest_id, {})
        giver = _s(quest.get("giver_id") or quest.get("offered_by"))
        if giver not in people:
            continue
        helped = served(quest)  # a deep quest's ending may finish it against its giver (deep-quests.md, 8)
        if change.status == "completed" and helped:
            note(giver, QUEST_DONE, change.quest_id, f"The hero did {_s(quest.get('title')) or 'what I asked'} for me.")
        on = {change.quest_id, _s(quest.get("lead_topic"))} - {""}
        settled = _PROMISE_SETTLED[change.status] if helped else "broken"
        if change.status == "completed" and kept_from_giver(quest):  # they don't know how it ended
            settled = "void"
        if _s(quest.get("source")) == ORDER and change.status == "expired":  # nobody broke it (professions.md, 9)
            settled = "void"
        for row in memories_kept(simulation, giver):  # whomever it was made to
            if (_s(row.get("kind")) == "promised" and _s(row.get("subject")) in on
                    and _s(row.get("status")) in {"", "open"}):
                noted.append(MemoryNoted(
                    npc_id=giver, memory_id=memory_id(revision, giver, f"{SETTLED_TAG}{_s(row.get('subject'))}"),
                    day=int(row.get("day") or day), kind="promised", subject=_s(row.get("subject")),
                    text=_s(row.get("text"))[:MAX_TEXT] or "The hero promised.", importance=_importance(row.get("importance")),
                    status=settled, keep=keep,  # type: ignore[arg-type]
                    **_as_made(row)))
    _members_saw(simulation, [*changes, *noted], attacked, note, revision=revision)
    _profaned_seen(simulation, changes, note, onlookers)
    # with the promises just settled: strangers judge the deeds the members do (belief-and-culture.md, 7.2)
    _strangers_saw(simulation, [*changes, *noted], note, onlookers, revision=revision)
    for npc_id, trade, text in crafts_seen(simulation, changes, [*routines.with_hero(simulation), *onlookers]):
        note(npc_id, f"{CRAFT}:{trade}", HERO, text)
    return noted


def _sight(simulation: Mapping[str, Any], changes: Sequence[StateChange], act: str, onlookers: Sequence[str]) -> list[str]:
    """Who saw a taboo's act (belief-and-culture.md, 5.1): crime's noticers for a crime act; else those there and awake
    (``onlookers``) and the members with the hero."""
    kind, _, key = act.partition(":")
    for change in changes:
        if isinstance(change, ActCommitted) and ((kind == "theft" and change.act_id == key) or (
                kind == "person" and change.victim_id == key and change.kind in ("killing", "assault")
                and not any(isinstance(other, PersonFinished) and other.npc_id == key for other in changes))):
            return list(dict.fromkeys(_s(_d(row).get("npc_id")) for row in change.decisions if _s(_d(row).get("npc_id"))))
    return list(dict.fromkeys([*routines.with_hero(simulation), *onlookers]))


def _profaned_seen(simulation: Mapping[str, Any], changes: Sequence[StateChange], note: Any,
                   onlookers: Sequence[str]) -> None:
    """A ``profaned`` memory, from the turn's ``TabooBroken``, for each person who saw the act: belief and party read
    these, and neither keeps its own list of witnesses."""
    for change in changes:
        if isinstance(change, TabooBroken):
            victim = change.act.removeprefix("person:")
            for npc_id in _sight(simulation, changes, change.act, onlookers):
                if npc_id != victim:
                    note(npc_id, SAW_PROFANED, change.act, "I saw the hero break what is held sacred.",
                         tag=f"{SAW_PROFANED}:{change.act}")


def _strangers_saw(simulation: Mapping[str, Any], changes: Sequence[StateChange], note: Any,
                   onlookers: Sequence[str], *, revision: int) -> None:
    """A ``saw_deed`` memory for each non-member there and awake (``onlookers``) who saw a deed party's judging reads,
    not one they missed, only where their creed's tenets alone give the deed a sign (belief-and-culture.md, 7.2)."""
    if not W.creeds(simulation) or not W.judging_on(simulation):  # Light: nobody is moved, so nothing to note
        return
    party = set(routines.companions(simulation)) | set(routines.with_hero(simulation))
    strangers = [npc_id for npc_id in onlookers if npc_id not in party]
    if not strangers:
        return
    for deed in deeds_in(simulation, changes):
        if deed.kind in {"attack", "finished"}:  # remembered as their victim's already
            continue
        missed = unaware_of(simulation, deed.kind, deed.target, changes, here=strangers)
        for npc_id in strangers:
            if npc_id in missed:
                continue
            creed_id = C.creed_of(simulation, npc_id)
            if npc_id != deed.target and creed_id and judged(W.tenets(simulation, creed_id), deed.kind)[0]:
                note(npc_id, SAW_DEED, deed_subject(revision, deed.kind), deed_memory_text(simulation, deed, npc_id),
                     tag=f"{SAW_DEED}:{deed.kind}")


def _members_saw(simulation: Mapping[str, Any], changes: Sequence[StateChange], attacked: Sequence[str], note: Any, *,
                 revision: int) -> None:
    """What the members travelling with the hero saw (party.md, 2): an attack, as anyone who saw it remembers it
    (they gain no regard for it as others do: they judge it as a deed), and each of the turn's other deeds, as its
    own memory. ``rules/party/deeds.party_deeds`` reads who saw what from these."""
    members = routines.with_hero(simulation)  # a member left waiting elsewhere saw nothing (party.md, 3)
    if not members:
        return
    people = _people(simulation)
    if attacked:
        victim = _s(people.get(attacked[0], {}).get("name")) or "someone"
        for npc_id in members:
            note(npc_id, SAW_ATTACK, attacked[0], f"I saw the hero attack {victim}.")
    for deed in deeds_in(simulation, changes):
        if deed.kind in {"attack", "finished"}:  # remembered as their victim's (``SAW_ATTACK``, ``SAW_KILLING``)
            continue
        for npc_id in members:
            note(npc_id, DEED, deed_subject(revision, deed.kind), deed_memory_text(simulation, deed, npc_id),
                 tag=f"{DEED}:{deed.kind}")


__all__ = ["CRAFT", "DEED", "HERO", "IMPORTANCE", "SAW_ATTACK", "SAW_DEED", "SAW_PROFANED", "SAW_DEATH", "SAW_KILLING", "SAW_ROMANCE", "SAW_THREAT", "SETTLED_TAG", "THREATENED", "WON_OVER", "KINDS", "MAX_PROPOSED", "MAX_TEXT", "PROMISES_RECALLED", "RECALLED",
           "memories_kept", "memories_met", "memories_of", "memories_shown",
           "memory_id", "read_memories", "recall", "remembered", "subjects", "today", "witnessed"]
