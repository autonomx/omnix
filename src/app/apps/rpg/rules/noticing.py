"""Who was there in a turn, and who missed something in it (docs/rpg/design/conduct-and-character.md, step 1b). Pure.

A person knows what they witnessed, and what they have learned since; that the player's turn held it is no reason for
anyone to know it. So each turn keeps two lists (``kept``): who was there, and who of them missed something. Those
there are the people awake and present when it was resolved (``rules/word/deeds.presence``), whoever was spoken to and
the companions with the hero. To miss something is to be there without noticing what a rule committed as unnoticed:

- a theft, a picked pocket, a break-in, a trespass or a fire set whose ``ActCommitted`` leaves them out of its ``decisions``;
- a passed ``sneak``, ``pick_lock`` or ``burn``, by anyone who noticed no act of the turn's;
- a step of somebody's plan the hero spoiled unseen;
- another person's crime where the hero is, by whoever isn't in its ``seen``, but its ``doers``;
- a lie that worked: they heard it, and don't know that it was one (``fooled``).

Every other act is done in the open. A companion with the hero misses nothing. What is one text a turn (its telling,
its row in the journal's ``happened``) goes whole or not at all: ``may_have`` says to whom. A row that keeps nobody
(a turn the world took by itself, or one from before this) was seen by the hero alone.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    ActNoticed,
    BribeTaken,
    CheckResolved,
    ConversationJoined,
    HeroFound,
    DialogueExchanged,
    LieExposed,
    OtherActCommitted,
    RegardChanged,
    StateChange,
    StepTaken,
    ThreatAnswered,
    WordMade,
    WordTransmitted,
)
from app.apps.rpg.foundation.state.witnesses import WITNESSED

UNNOTICED_KINDS = frozenset({"theft", "pickpocket", "break_in", "trespass", "burn", "jailbreak", "cheat"})  # an act of these says who noticed it
PASSED = frozenset({"strong", "success", "cost"})
DEED, LIE = "deed", "lie"  # what a turn may hold that someone there can miss
_QUIET_CHECKS = frozenset({"sneak", "pick_lock", "burn"})


def _ids(rows: Iterable[Any]) -> set[str]:
    return {_s(row) for row in rows} - {""}


def deciders(act: ActCommitted) -> set[str]:
    """Who noticed the hero's act as it was done."""
    return _ids(_d(row).get("npc_id") for row in act.decisions)


def _noticers(changes: Sequence[StateChange]) -> set[str]:
    """Who noticed the hero at something this turn: an act, a check that went wrong, or an act come on later."""
    found: set[str] = set()
    for change in changes:
        if isinstance(change, ActCommitted):
            found |= deciders(change)
        elif isinstance(change, ActNoticed):
            found.add(change.npc_id)
        elif isinstance(change, HeroFound):  # hiding, and seen at it
            found |= set(change.by)
        elif isinstance(change, RegardChanged) and (change.reason.endswith(":noticed") or change.reason == "attacked"):
            found.add(change.npc_id)
    return found


def _spoken_to(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> set[str]:
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    found: set[str] = set()
    for change in changes:
        if isinstance(change, (DialogueExchanged, ThreatAnswered, BribeTaken)):
            found.add(change.npc_id)
        elif isinstance(change, ConversationJoined):
            found.add(change.also_by)
        elif isinstance(change, CheckResolved) and change.target_id in people:
            found.add(change.target_id)
    return found - {""}


def there(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: Mapping[str, Any]) -> set[str]:
    """Who was there and awake, the companions with the hero among them. ``seen``: ``rules/word/deeds.presence`` as
    the turn was resolved."""
    from app.apps.rpg.rules import routines

    return {*awake(simulation, seen), *_spoken_to(simulation, changes), *_noticers(changes),
            *routines.with_hero(simulation)}


def awake(simulation: Mapping[str, Any], seen: Mapping[str, Any]) -> list[str]:
    """Those awake where the turn was resolved, in the order of their ids: ``presence``'s, and a member told to wait
    just there, whom it leaves out with the party."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep

    world, minute = _d(_sections.world_model_of(simulation)), int(seen.get("minute") or routines.clock(simulation))
    waiting = {npc_id for npc_id, place in routines.waiting(simulation).items()
               if place and place == _s(seen.get("place")) and not asleep(world, npc_id, minute)}
    return sorted({*_ids(_l(seen.get("awake"))), *waiting})


def onlookers(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: Mapping[str, Any]) -> list[str]:
    """Those awake there (``awake``), and whoever an act done in the open woke: it says itself who noticed it
    (crime-and-law.md, 7: sleepers wake to such an act, where a law holds)."""
    woken = {npc_id for change in changes if isinstance(change, ActCommitted) and change.kind not in UNNOTICED_KINDS
             for npc_id in deciders(change)}
    return sorted({*awake(simulation, seen), *woken})


def lies_that_worked(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """The turn's lies nobody saw through: a passed deception, and a false tale of the hero's put about or told again
    (telling one again makes no check, so it worked unless it was found out this turn)."""
    from app.apps.rpg.rules.deeds import read

    exposed = {change.lie_id for change in changes if isinstance(change, LieExposed)}
    found: list[StateChange] = [change for change in changes if isinstance(change, CheckResolved)
                                and change.kind == "deceive" and change.band in PASSED]
    for deed in read(simulation, changes):
        change = deed.change
        if deed.kind != "lied" or isinstance(change, LieExposed):
            continue
        word_id = (_s(_d(change.word).get("id")) if isinstance(change, WordMade)
                   else change.word_id if isinstance(change, WordTransmitted) else "")
        if word_id not in exposed:
            found.append(change)
    return found


def missed_by(simulation: Mapping[str, Any], change: StateChange, changes: Sequence[StateChange], *,
              here: Iterable[str], place: str = "") -> set[str]:
    """Who of those ``here`` missed ``change`` itself, a lie apart (``lies_that_worked``)."""
    from app.apps.rpg.rules import routines

    around = set(here) - set(routines.with_hero(simulation))
    if isinstance(change, ActCommitted) and change.kind in UNNOTICED_KINDS:
        later = {other.npc_id for other in changes if isinstance(other, ActNoticed) and other.act_id == change.act_id}
        return around - deciders(change) - later
    if isinstance(change, CheckResolved) and change.kind in _QUIET_CHECKS and change.band in PASSED:
        return around - _noticers(changes)
    if isinstance(change, StepTaken) and change.by_hero and change.state == "spoiled":
        return around
    if isinstance(change, OtherActCommitted) and place and _s(change.act.get("place_id")) == place:
        saw = _ids(_d(row).get("npc_id") for row in _l(change.act.get("seen")))
        return around - saw - _ids(_l(change.act.get("doers")))
    return set()


def unaware_of(simulation: Mapping[str, Any], kind: str, target: str, changes: Sequence[StateChange], *,
               here: Iterable[str]) -> set[str]:
    """Who of those ``here`` missed the hero's deed of ``kind`` (``rules/deeds``) done to ``target``: every time it was
    done this turn, when it was done more than once."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.deeds import read

    here = set(here)
    worked = {id(change) for change in lies_that_worked(simulation, changes)}
    missed: set[str] | None = None
    for deed in read(simulation, changes):
        if (deed.kind, deed.target) != (kind, target):
            continue
        without = (here - set(routines.with_hero(simulation)) if id(deed.change) in worked
                   else missed_by(simulation, deed.change, changes, here=here))
        missed = without if missed is None else missed & without
    return missed or set()


def kept(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: Mapping[str, Any]) -> dict[str, Any]:
    """What a turn keeps of it: ``there``, ``missed`` (of anything in it) and ``fooled`` (those of them who missed only
    that a lie was one); a list with nobody in it is left out. ``hidden`` says what in it could be missed (``DEED``,
    ``LIE``), for whoever comes in with the turn's end."""
    from app.apps.rpg.rules import routines

    around = there(simulation, changes, seen)
    place = _s(seen.get("place"))
    unseen: set[str] = set()
    for change in changes:  # with nobody's id among them, whom nothing done unnoticed was ever seen by
        unseen |= missed_by(simulation, change, changes, here={*around, ""}, place=place)
    hidden = [DEED] if "" in unseen else []
    unseen.discard("")
    fooled: set[str] = set()
    if lies_that_worked(simulation, changes):
        hidden.append(LIE)
        fooled = around - set(routines.with_hero(simulation)) - unseen
    lists = {"there": sorted(around), "missed": sorted(unseen | fooled), "fooled": sorted(fooled), "hidden": hidden}
    return {key: value for key, value in lists.items() if value}


def may_have(row: Mapping[str, Any], people: Iterable[str]) -> bool:
    """Whether what ``row`` tells of a turn whole may be given to all of ``people``: each was there and missed nothing
    in it. With nobody named it may (the hero was there)."""
    lists = _d(row.get(WITNESSED))
    knowing = _ids(_l(lists.get("there"))) - _ids(_l(lists.get("missed")))
    return _ids(people) <= knowing


def here_now(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """The scene as the campaign stands: the people ``awake`` in it, the companions with the hero and a family scene's
    people among them, and those ``asleep``."""
    from app.apps.rpg.foundation.state import kinship
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import present
    from app.apps.rpg.rules.word.deeds import presence

    family = _ids(_l(_d(kinship.family_of(simulation).get("scene")).get("residents")))
    up = {*awake(simulation, presence(simulation)), *routines.with_hero(simulation), *family}
    place = routines.hero_location(simulation)
    waiting = {npc_id for npc_id, where in routines.waiting(simulation).items() if where and where == place}
    return {"awake": sorted(up), "asleep": sorted({*present(simulation).sleepers, *waiting} - up)}


def in_the_dark(simulation: Mapping[str, Any], lists: Mapping[str, Any]) -> dict[str, list[str]]:
    """Who in the scene now missed something in the turn that kept ``lists``, for its own telling: ``unaware`` of a
    deed, and ``fooled``, who don't know that a lie was one. Whoever came in only as the turn ended missed both."""
    from app.apps.rpg.rules import routines

    now = set(here_now(simulation)["awake"]) - set(routines.with_hero(simulation))
    came, hidden = now - _ids(_l(lists.get("there"))), _ids(_l(lists.get("hidden")))
    fooled = _ids(_l(lists.get("fooled")))
    unaware = (_ids(_l(lists.get("missed"))) - fooled) & now | (came if DEED in hidden else set())
    return {"unaware": sorted(unaware), "fooled": sorted((fooled & now | (came if LIE in hidden else set())) - unaware)}


def heard(row: Mapping[str, Any], npc_id: str, person: str) -> bool:
    """Whether ``person`` was there for an exchange with ``npc_id``: always for their own; a row that doesn't say who
    was there was heard by the two of them alone."""
    return person == npc_id or person in _ids(_l(row.get("present")))


__all__ = ["PASSED", "UNNOTICED_KINDS", "awake", "deciders", "heard", "here_now", "in_the_dark", "kept", "lies_that_worked", "may_have",
           "missed_by", "onlookers", "there", "unaware_of"]
