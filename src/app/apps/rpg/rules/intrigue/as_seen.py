"""What the turn's changes are to somebody who hasn't shown the hero that they know them (stealth-and-intrigue.md,
section 7): the regard and the memories a rule wrote of "the hero" are of the guise they saw. The turn calls ``as_seen``
on what the mechanics made and on what each consequence step makes, before it is reduced, so none of the writers asks.

- **Seen now, the hero's own, or a quest's end** (``basis``): which of the three a ``RegardChanged`` is, by its reason
  alone. What was seen now goes by the turn's one ``reading``; the hero's own is never of a guise; a quest's end goes
  by the look it was taken in, unless its giver was there when it was done.
- **Marks.** ``guise`` (the look, and the name this person was given) and, where they have seen through it, ``held`` on a
  regard and ``knew`` on a memory. A memory's words say whom they saw.
- **Found out.** Somebody who dealt with a look and learns whose it was: ``found_out``, open or kept to themself.
- **Shown.** ``shown`` writes out what belongs to the moment somebody lets the hero see that they know.

Pure."""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import (
    AskMet,
    CheckResolved,
    DialogueExchanged,
    GuiseLooked,
    ItemRemoved,
    MemoryNoted,
    QuestOffered,
    QuestStatusChanged,
    RegardChanged,
    StateChange,
    TakenFor,
    ThreatAnswered,
    TradeRemembered,
    YieldedSettled,
)
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import THE_HERO, Reading, Taken, in_look, read, went

SEEN_NOW, HEROS_OWN, QUESTS_END = "seen_now", "heros_own", "quests_end"
DONE = "completed"
QUEST_ENDS = (DONE, "failed", "abandoned", "withdrawn")
SEEN_THROUGH = "seen_through"  # the reducer clears what they kept back on this reason and on no other
FOUND_OUT = "found_out"
# Reasons that aren't about what this person has just seen (their first word, before a colon): a loan's, a companion's
# judgement, what kin heard or feel for each other. Every other reason is of whom they saw do it.
OWN = frozenset({"fought_beside", "a debt seized", "a debt unpaid", "collectors sent", "marriage_left", "funeral",
                 "child_taken_in", "kin_word", "kin_death", "kin_attacked", "kin_quest", "in_law", "politics",
                 "unpaid", "going_without", "left_waiting", "deed", "joined", "breaking_deed", "turn_cap",
                 "personal_step", "personal_story", "left_captive", "ending", SEEN_THROUGH, FOUND_OUT})
LOSS, LOSS_HELPED, LOSS_TOLD, HELPED = 15, 5, 5, 10
MEMORY_IMPORTANCE = 4
_HERO = re.compile(r"\b(the|The) hero\b(?!:)")


def basis(reason: str) -> str:
    """Which of the three a regard's ``reason`` is."""
    first = reason.split(":", 1)[0]
    if first in QUEST_ENDS and ":" in reason:
        return QUESTS_END
    return HEROS_OWN if first in OWN or first.startswith("kin_") else SEEN_NOW


def _words(simulation: Mapping[str, Any], whom: Taken) -> str:
    """Whoever they took the hero for, in words: a name, else the look."""
    return whom.name or S.words(simulation, whom.look) or "a stranger"


def told_as(simulation: Mapping[str, Any], text: str, whom: Taken) -> str:
    """A memory's ``text`` as they saw it: "the hero" is the name they were given, or the look; for one who knew, the
    hero under it."""
    words = _words(simulation, whom)
    if whom.knew:
        covered = S.guise(simulation, whom.look).get("kind") == B.COVERED
        under = f"as {whom.name}" if whom.name else "with their face covered" if covered else "in disguise"
        first, later = f"the hero, {under}", "the hero"
    else:
        first = words
        later = words if whom.name else re.sub(r"^an? ", "the ", words)
    count = 0

    def one(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        said = first if count == 1 else later
        # "the hero, as Tam, gave me": the words set in are closed before a verb, and not before a stop or an 's
        rest = match.string[match.end():]
        if whom.knew and count == 1 and rest[:1] == " ":
            said += ","
        return said[:1].upper() + said[1:] if match.group(1) == "The" else said

    return _HERO.sub(one, text)[:160]


def _quest(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    return next((_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                 if quest_id and _s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id), {})


def of_a_quest(simulation: Mapping[str, Any], npc_id: str, quest_id: str, reading: Reading, *, done: bool) -> Taken:
    """Whom a quest's giver thinks did it, or failed them (section 7, "A quest's end"): done while they were there,
    whoever they take the hero for; else whoever they gave it to."""
    if done and npc_id in reading.present and reading.disguised:
        return reading.of(simulation, npc_id)
    if done and npc_id in reading.present:
        return THE_HERO
    look = _d(_quest(simulation, quest_id).get("look"))
    return in_look(simulation, npc_id, _s(look.get("look")), _s(look.get("name")))


def dealt_with(simulation: Mapping[str, Any], npc_id: str, look: str, name: str = "") -> bool:
    """Whether they have had to do with somebody in ``look``: they took the hero for them, spoke, or remember them. A
    bare face is somebody else by each ``name``."""
    def theirs(guise: Any) -> bool:
        row = _d(guise)
        return _s(row.get("look")) == look and (look != B.FACE or _s(row.get("name")) == name)

    if theirs(S.taken(simulation, npc_id)):
        return True
    from app.apps.rpg.rules.people_memory import memories_kept

    said = _l(_d(_d(_sections.dialogue_of(simulation)).get("exchanges")).get(npc_id))
    return any(theirs(_d(row).get("look")) for row in said) or any(
        theirs(row.get("guise")) and row.get("knew") is not True for row in memories_kept(simulation, npc_id))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or npc_id


def _found_out(simulation: Mapping[str, Any], npc_id: str, whom: Taken, *, quiet: bool) -> MemoryNoted:
    """What they remember, once, of having learnt who it was; kept to themself, it is marked as they knew it."""
    from app.apps.rpg.rules.people_memory import HERO, memory_per_person, today

    words = _words(simulation, whom)
    words = words if whom.name else re.sub(r"^an? ", "the ", words)
    return MemoryNoted(npc_id=npc_id, memory_id=f"memory:found_out:{npc_id}:{whom.look}"[:200], day=today(simulation),
                       kind="saw", subject=(whom.look or HERO)[:200], event=FOUND_OUT,
                       text=f"{words[:1].upper()}{words[1:]} was the hero."[:160], importance=MEMORY_IMPORTANCE,
                       keep=memory_per_person(simulation), guise=whom.guise if quiet else {}, knew=quiet)


def _unshown(simulation: Mapping[str, Any], npc_id: str) -> list[str]:
    """The looks they have found out and not let the hero see that they have."""
    looks = _d(S.part_of(simulation).get("looks"))
    return sorted(look for look, people in looks.items() if look != B.FACE
                  and _d(_d(people).get(npc_id)).get("seen") == B.KNOWS and not _d(_d(people).get(npc_id)).get("told"))


def keeps_quiet(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether they know something of the hero that they haven't shown."""
    return bool(S.held(simulation, npc_id) or _unshown(simulation, npc_id))


def shown(simulation: Mapping[str, Any], npc_id: str, *, loss: int = 0) -> list[StateChange]:
    """What belongs to the moment they let the hero see that they know (section 7, "Showing it"): it is told on their
    looks, the open memory of finding out takes the place of the kept one, and what they kept back is written out.
    ``loss``: what finding out just now costs."""
    from app.apps.rpg.rules.people_memory import memories_kept, today

    out: list[StateChange] = []
    looks = _unshown(simulation, npc_id)
    out += [GuiseLooked(npc_id=npc_id, look=look, seen=B.KNOWS, day=today(simulation), told=True) for look in looks]
    for row in memories_kept(simulation, npc_id):
        if _s(row.get("event")) == FOUND_OUT and row.get("knew") is True:
            guise = _d(row.get("guise"))
            out.append(_found_out(simulation, npc_id, Taken(_s(guise.get("look")), _s(guise.get("name"))), quiet=False))
    held = S.held(simulation, npc_id)
    if held or loss:
        out.append(RegardChanged(npc_id=npc_id, name=_name(simulation, npc_id), delta=held - loss, reason=SEEN_THROUGH))
    return out


def _learnt(simulation: Mapping[str, Any], change: GuiseLooked) -> list[StateChange]:
    """What it does to somebody to learn that a look they dealt with was the hero."""
    row = S.looked(simulation, change.npc_id, change.look)
    kept = _s(_d(row.get("names")).get(change.name)) if change.look == B.FACE else _s(row.get("seen"))
    if change.seen != B.KNOWS or kept == B.KNOWS:
        return shown(simulation, change.npc_id) if change.told and change.seen == B.KNOWS and _unshown(
            simulation, change.npc_id) else []
    if not dealt_with(simulation, change.npc_id, change.look, change.name):
        return []
    from app.apps.rpg.rules.intrigue.reading import heard

    taken = S.taken(simulation, change.npc_id)
    trust = int(taken.get("trust") or 0) if _s(taken.get("look")) == change.look else 0
    loss = (0 if trust >= HELPED else LOSS_TOLD) if change.owned else LOSS_HELPED if trust >= HELPED else LOSS
    whom = Taken(change.look, change.name or heard(simulation, change.npc_id, change.look))
    if change.told or change.look == B.FACE:  # a false name has no coat to be quiet about
        return [_found_out(simulation, change.npc_id, whom, quiet=False), *shown(simulation, change.npc_id, loss=loss)]
    return [_found_out(simulation, change.npc_id, whom, quiet=True),
            *([RegardChanged(npc_id=change.npc_id, name=_name(simulation, change.npc_id), delta=-loss, reason=FOUND_OUT,
                             held=True)] if loss else [])]


def _dealt(simulation: Mapping[str, Any], change: StateChange) -> str:
    """The person the hero dealt with by ``change``, or ""."""
    if isinstance(change, (DialogueExchanged, ThreatAnswered)):
        return change.npc_id
    if isinstance(change, TradeRemembered):
        return change.provider_id
    if isinstance(change, ItemRemoved):
        return change.to_npc
    if isinstance(change, CheckResolved) and change.target_id in _d(_d(_sections.world_model_of(simulation)).get("npcs")):
        return change.target_id
    return ""


def has_dealt(simulation: Mapping[str, Any], changes: Sequence[StateChange], npc_id: str) -> bool:
    """Whether the hero spoke, traded or tried something with them this turn."""
    return any(_dealt(simulation, change) == npc_id for change in changes)


def _mark(simulation: Mapping[str, Any], change: StateChange, reading: Reading) -> StateChange:
    """One change as the person it is about saw it."""
    if isinstance(change, RegardChanged):
        asked = basis(change.reason)
        if asked == HEROS_OWN or change.guise or change.held:
            return change
        if asked == QUESTS_END:
            end, quest_id = change.reason.split(":", 1)
            whom = of_a_quest(simulation, change.npc_id, quest_id, reading, done=end == DONE)
        else:
            whom = reading.of(simulation, change.npc_id)
        if whom.openly:
            return change
        return change.model_copy(update={"guise": {**whom.guise, "words": S.words(simulation, whom.look)}, "held": whom.knew})
    if isinstance(change, MemoryNoted):
        from app.apps.rpg.rules.people_memory import HERO, QUEST_DONE

        settled = change.kind == "promised" and change.status in ("kept", "broken")  # as it was made
        if change.guise or settled or change.kind == "heard" or change.event == FOUND_OUT:
            return change
        whom = (of_a_quest(simulation, change.npc_id, change.subject, reading, done=True) if change.event == QUEST_DONE
                else reading.of(simulation, change.npc_id))
        if whom.openly:
            return change
        return change.model_copy(update={"guise": whom.guise, "knew": whom.knew,
                                         "text": told_as(simulation, change.text, whom),
                                         "subject": whom.look[:200] if change.subject == HERO else change.subject})
    npc = ""
    if isinstance(change, (DialogueExchanged, YieldedSettled)):
        npc = change.npc_id
    elif isinstance(change, TradeRemembered):
        npc = change.provider_id
    elif isinstance(change, AskMet):
        npc = _s(_d(_d(_sections.npc_asks_of(simulation)).get(change.ask_id)).get("npc_id"))
    elif isinstance(change, QuestOffered) and change.npc_id in reading.present:
        from app.apps.rpg.rules.intrigue.seen_as import knows_whom

        npc = "" if knows_whom(simulation, change.npc_id) else change.npc_id
    look = went(simulation, npc) if npc and not change.look else {}
    return change.model_copy(update={"look": look}) if look else change


_MARKED = (RegardChanged, MemoryNoted, DialogueExchanged, YieldedSettled, TradeRemembered, AskMet, QuestOffered)


def as_seen(simulation: Mapping[str, Any], changes: Sequence[StateChange], reading: Reading, *,
            left: Mapping[str, Any] | None = None) -> list[StateChange]:
    """``changes`` of one list, not reduced yet, as those they are about saw them; ``simulation`` is the campaign before
    them. For the mechanics' own, ``left`` is the campaign as they leave it: ``reading`` is of it, and a quest's giver
    there looks at the hero first."""
    if not S.part_of(simulation) and not reading.disguised:
        return list(changes)
    now = simulation if left is None else left
    out: list[StateChange] = []
    let_known: set[str] = set()
    written_out = {change.npc_id for change in changes  # a step that had them show it has it all in its own list
                   if isinstance(change, GuiseLooked) and change.told and change.seen == B.KNOWS}
    written_out &= {change.npc_id for change in changes if isinstance(change, RegardChanged) and change.reason == SEEN_THROUGH
                    or isinstance(change, MemoryNoted) and change.event == FOUND_OUT}
    learnt: set[tuple[str, str, str]] = set()
    for change in changes:
        if left is not None and reading.disguised and isinstance(change, QuestStatusChanged) and change.status == DONE:
            out += _giver_looks(now, change.quest_id, reading)
        if isinstance(change, GuiseLooked):
            key = (change.npc_id, change.look, change.name if change.look == B.FACE else "")
            made = _learnt(simulation, change) if key not in learnt and change.npc_id not in written_out else []
            if change.seen == B.KNOWS:
                learnt.add(key)
            out += [change, *made]
            if any(isinstance(one, RegardChanged) and one.reason == SEEN_THROUGH for one in made) or (
                    change.told and change.seen == B.KNOWS):
                let_known.add(change.npc_id)
            _update(now, change, reading)
            continue
        if isinstance(change, TakenFor):
            _update(now, change, reading)
        dealt = _dealt(simulation, change)
        if dealt and dealt not in let_known and keeps_quiet(simulation, dealt) and reading.of(now, dealt).openly:
            out += shown(simulation, dealt)
            let_known.add(dealt)
        out.append(_mark(now, change, reading) if isinstance(change, _MARKED) else change)
    return _with_room(simulation, out)


def _giver_looks(simulation: Mapping[str, Any], quest_id: str, reading: Reading) -> list[StateChange]:
    """The giver of a quest done where they stand looks at the hero who brings it (section 5)."""
    from app.apps.rpg.rules.intrigue.looks import look, written

    quest = _quest(simulation, quest_id)
    giver = _s(quest.get("giver_id") or quest.get("offered_by"))
    if giver not in reading.present or not S.worn(simulation) or reading.of(simulation, giver).openly:
        return []
    found = look(simulation, giver)
    made: list[StateChange] = []
    for change in written(simulation, found, told=not found.quiet):
        made.append(change)
        if isinstance(change, GuiseLooked):
            made += _learnt(simulation, change)
        _update(simulation, change, reading)
    return made


def _update(simulation: Mapping[str, Any], change: GuiseLooked | TakenFor, reading: Reading) -> None:
    """The reading after a look of the same list: the one place besides ``shown`` where it changes in a turn."""
    if not reading.disguised or change.look and change.look != S.look_now(simulation):
        return
    before = reading.of(simulation, change.npc_id)
    if isinstance(change, TakenFor):
        if not change.gone and not before.knew and (not before.openly or change.look == B.FACE):
            reading.whom[change.npc_id] = Taken(change.look, change.name)
        return
    if change.seen == B.KNOWS:
        if change.told or change.look == B.FACE:
            reading.whom[change.npc_id] = THE_HERO
        elif not before.openly:
            reading.whom[change.npc_id] = Taken(before.look, before.name, knew=True)
    elif change.seen == B.WARY and not before.openly and not change.name:
        reading.whom[change.npc_id] = Taken(before.look)


def _with_room(simulation: Mapping[str, Any], changes: list[StateChange]) -> list[StateChange]:
    """``changes`` with the rows put out that make room for a guise's new acquaintances (section 16)."""
    from app.apps.rpg.rules.intrigue.looks import _put_out

    old = _d(S.part_of(simulation).get("taken"))
    new = {change.npc_id for change in changes if isinstance(change, RegardChanged) and change.guise and not change.held
           and change.npc_id not in old}
    if not new or len(old) + len(new) <= B.TAKEN_MOST:
        return changes
    named = {change.npc_id for change in changes if isinstance(change, (RegardChanged, TakenFor))}
    return [*_put_out(simulation, len(new), named), *changes]


def show_first(simulation: Mapping[str, Any], npc_id: str, reading: Reading | None) -> list[StateChange]:
    """Before a step has them say or do what tells that they know: ``shown``, and the reading with it."""
    if not keeps_quiet(simulation, npc_id):
        return []
    if reading is not None:
        reading.whom[npc_id] = THE_HERO
    return shown(simulation, npc_id)


def names_heard(simulation: Mapping[str, Any]) -> list[StateChange]:
    """Whoever takes the hero for a look whose name is out where they live, or with the watch they serve: they learn
    that it was the hero (section 7, "Being found out"), and keep it until they meet. What it does to them is
    ``as_seen``'s."""
    from app.apps.rpg.rules.crime.law import law_of_guard, world_of
    from app.apps.rpg.rules.people_memory import today
    from app.apps.rpg.rules.word.reputation import person_settlement

    out: list[StateChange] = []
    for npc, row in sorted(_d(S.part_of(simulation).get("taken")).items()):
        look = _s(_d(row).get("look"))
        tied = _d(S.guise(simulation, look).get("tied")) if look != B.FACE else {}
        if tied and (law_of_guard(world_of(simulation), npc) in tied or person_settlement(simulation, npc) in tied):
            out += [GuiseLooked(npc_id=npc, look=look, seen=B.KNOWS, day=today(simulation)), TakenFor(npc_id=npc, gone=True)]
    return out


__all__ = ["FOUND_OUT", "HEROS_OWN", "QUESTS_END", "SEEN_NOW", "SEEN_THROUGH", "as_seen", "basis", "dealt_with",
           "keeps_quiet", "has_dealt", "names_heard", "of_a_quest", "read", "show_first", "shown", "told_as"]
