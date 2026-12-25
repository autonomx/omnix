"""Covering who one is (stealth-and-intrigue.md, section 4): what the hero can put on here, putting it on, and its end.

The scene lists the choices (``guise:<way>:<item>``, ``guise:off``); ``act`` carries one out. A face covered needs no
check; a dress and a made-up face are a ``deceive`` check whose band is the guise's hold. The same clothes and kit are
the same look. Whoever is awake and watches the hero change knows from then on who is under it. Pure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import (
    CompanionLevelled, DeviceUsed, ExperienceGained, GuiseDropped, GuiseMade, GuiseWorn, ItemRemoved, LevelReached,
    RegardChanged, SkillProgressed, StateChange,
)
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import Looked, written
from app.apps.rpg.rules.intrigue.seen_as import knows_whom

PREFIX = "guise:"
OFF = "guise:off"
NONE = "guise:none"  # a way to cover oneself that the pack has nothing for
MINUTES = {B.COVERED: 1, B.DRESSED: 5, B.MADE_UP: 20, B.BOTH: 25}
DIFFICULTY = {B.DRESSED: 10, B.MADE_UP: 13, B.BOTH: 13}
FACE_SLOTS = frozenset({"head", "cloak"})
NEVER_BACK = 10 ** 12  # a kit's use is paint and hair, and no dawn brings it back
CHILD = "It wouldn't fool a child."
# What a check earns, which the same look put on again the same day does not.
_EARNED = (ExperienceGained, LevelReached, SkillProgressed, CompanionLevelled)


@dataclass(frozen=True)
class Done:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def _refused(line: str) -> Done:
    return Done(lines=[line], refused=True)


def _row(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """The thing's own row over its definition's: a guise's fields are the definition's, a kit's uses its own."""
    from app.apps.rpg.rules.interactions.gear_items import definition, definition_id_of

    return {**definition(simulation, definition_id_of(item), item), **{key: value for key, value in item.items()
                                                                      if value not in (None, "")}}


def group_name(simulation: Mapping[str, Any], group: str) -> str:
    from app.apps.rpg.rules.crime.law import world_of

    world = world_of(simulation)
    return _s(_d(_d(world.get("groups")).get(group)).get("name")) or _s(_d(_d(world.get("factions")).get(group)).get("name"))


def passing_words(simulation: Mapping[str, Any], passes_for: str) -> str:
    """Whom a dress passes for, in words: ``a porter``, ``one of the Harbor Watch``."""
    name = group_name(simulation, passes_for)
    if name:
        return f"one of {name if name.casefold().startswith('the ') else 'the ' + name}"
    trade = passes_for.replace("_", " ").strip()
    return f"{'an' if trade[:1].casefold() in 'aeiou' else 'a'} {trade}"


def uses_left(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> int:
    row = _row(simulation, item)
    return max(0, int(row.get("disguise_kit") or 0) - int(_d(item.get("device")).get("gone") or 0))


def _things(simulation: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """What the pack holds that covers a face, passes for somebody, or makes one up."""
    from app.apps.rpg.rules.interactions.items import inventory_items, wearing_slot

    covers, dress, kits = [], [], []
    for item in inventory_items(simulation):
        row = _row(simulation, item)
        if row.get("covers") and wearing_slot(simulation, item) in FACE_SLOTS:
            covers.append(item)
        if _s(row.get("passes_for")) and wearing_slot(simulation, item) == "body":
            dress.append(item)
        if row.get("disguise_kit") and uses_left(simulation, item):
            kits.append(item)
    return covers, dress, kits


def _name(item: Mapping[str, Any]) -> str:
    return _s(item.get("name")) or _id(item)


def _id(item: Mapping[str, Any]) -> str:
    return _s(item.get("item_id") or item.get("id") or item.get("name"))


def _definition(item: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    return definition_id_of(item) or _id(item)


def look_id(kind: str, items: Iterable[Mapping[str, Any]]) -> str:
    """The same clothes and kit are the same look, whichever row of the pack they are."""
    return f"look:{kind}:" + "+".join(_definition(item) for item in items)


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero can put on or take off now: (id, words). Only what they carry."""
    out: list[tuple[str, str]] = []
    if S.worn(simulation):
        out.append((OFF, f"take off the guise ({S.words(simulation, S.worn(simulation))})"))
    covers, dress, kits = _things(simulation)
    out += [(f"{PREFIX}{B.COVERED}:{_id(item)}", f"cover your face with the {_name(item)}") for item in covers]
    for item in dress:
        words = passing_words(simulation, _s(_row(simulation, item).get("passes_for")))
        out.append((f"{PREFIX}{B.DRESSED}:{_id(item)}", f"dress as {words} in the {_name(item)}"))
        if kits:
            out.append((f"{PREFIX}{B.BOTH}:{_id(item)}", f"dress as {words} in the {_name(item)} and make up your face"))
    out += [(f"{PREFIX}{B.MADE_UP}:{_id(item)}", f"make up your face with the {_name(item)}") for item in kits[:1]]
    shown = S.guise(simulation, S.worn(simulation))
    now = {f"{PREFIX}{B.COVERED}:{item}" for item in _l(shown.get("items"))} if shown.get("kind") == B.COVERED else set()
    return [row for row in out if row[0] not in now]


def _look_words(simulation: Mapping[str, Any], kind: str, item: Mapping[str, Any], passes_for: str) -> str:
    if kind == B.COVERED:
        return f"a stranger with their face covered, in the {_name(item)}"
    if kind == B.MADE_UP:
        return "a stranger with a face nobody knows"
    words = f"a stranger dressed as {passing_words(simulation, passes_for)}"
    return f"{words}, with a face nobody knows" if kind == B.BOTH else words


def watchers(simulation: Mapping[str, Any]) -> list[str]:
    """Who sees the hero change: anybody awake here who isn't of the party, unless the hero is hidden from them."""
    from app.apps.rpg.rules.crime.notice import present

    from app.apps.rpg.rules.intrigue.hiding import concealed

    if concealed(simulation) is not None:
        return []
    return [npc for npc in present(simulation).awake if not knows_whom(simulation, npc)]


def _place(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _names(simulation: Mapping[str, Any], npc_ids: Sequence[str]) -> str:
    from app.apps.rpg.rules.crime.law import world_of
    from app.apps.rpg.rules.crime.notice import named

    return named(world_of(simulation), npc_ids)


def _watched(simulation: Mapping[str, Any], looks: Iterable[str]) -> tuple[list[StateChange], list[str]]:
    """The change made in front of people: each knows that the looks and the hero are one."""
    seen = watchers(simulation)
    changes = [change for look in looks if look and look != B.FACE for npc in seen
               if S.looked(simulation, npc, look).get("seen") != B.KNOWS
               for change in written(simulation, Looked(npc, B.KNOWS, new=True), at=look, told=True)]
    line = f"{_names(simulation, seen)} {'see' if len(seen) > 1 else 'sees'} you do it, and will know you in it."
    return changes, [line] if seen else []


def referred(simulation: Mapping[str, Any]) -> set[str]:
    """The looks something still speaks of: somebody's belief, an open case or word, a quest not done, news to kin."""
    from app.apps.rpg.rules.intrigue.kept import looks_named

    return looks_named(simulation)


def _forget(simulation: Mapping[str, Any], new: str) -> list[str]:
    """The looks beyond the last five that nothing refers to."""
    rows = {look: _d(row) for look, row in _d(S.part_of(simulation).get("guises")).items() if look != new}
    newest = sorted(rows, key=lambda look: (-int(rows[look].get("made") or 0), look))
    kept = {S.worn(simulation), *referred(simulation)}
    return [look for look in newest[B.GUISES_KEPT - 1:] if look not in kept]


def _clock(simulation: Mapping[str, Any]) -> tuple[int, int]:
    from app.apps.rpg.rules.crime.law import now, today

    return today(simulation), now(simulation)


def _spend(simulation: Mapping[str, Any], kit: Mapping[str, Any]) -> list[StateChange]:
    left = uses_left(simulation, kit)
    if left <= 1:
        return [ItemRemoved(item_id=_id(kit), quantity=1, definition_id=_definition(kit))]
    return [DeviceUsed(item_id=_id(kit), name=_name(kit), gone=int(_d(kit.get("device")).get("gone") or 0) + 1,
                       back_at=NEVER_BACK)]


def _off(simulation: Mapping[str, Any]) -> Done:
    look = S.worn(simulation)
    if not look:
        return _refused("You wear nothing that hides who you are.")
    seen, told = _watched(simulation, [look])
    return Done([*seen, GuiseDropped(look=look, reason="taken_off")], ["You show your own face again.", *told], minutes=1)


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str = "") -> Done:
    """Put on or take off what the reading chose, by the ids ``choices`` lists."""
    from app.apps.rpg.rules.interactions.items import equip_item, is_worn

    if target_id == OFF:
        return _off(simulation)
    if target_id == NONE:
        return _refused("You carry nothing that would do for that: a hood, a mask, somebody else's clothes, or what "
                        "it takes to make up a face.")
    way, _, item_id = target_id.removeprefix(PREFIX).partition(":")
    covers, dress, kits = _things(simulation)
    among = {B.COVERED: covers, B.DRESSED: dress, B.BOTH: dress, B.MADE_UP: kits}.get(way)
    item = next((one for one in among or [] if _id(one) == item_id), None)
    if item is None or (way == B.BOTH and not kits):
        return _refused("You carry nothing that would do for that.")
    kit = kits[0] if way == B.BOTH else item if way == B.MADE_UP else None
    parts = [item, kit] if way == B.BOTH and kit else [item]
    look, passes = look_id(way, parts), _s(_row(simulation, item).get("passes_for")) if way in (B.DRESSED, B.BOTH) else ""
    changes: list[StateChange] = []
    lines: list[str] = []
    if way != B.MADE_UP and not is_worn(simulation, item):
        on = equip_item(simulation, item_id)
        if on.refused:
            return _refused(on.lines[0] if on.lines else "You can't put that on.")
        changes += on.changes
        lines += on.lines
    hold, rolls = B.SUCCESS, ()
    if way in DIFFICULTY:
        rolled = _tried(simulation, way, look, turn_key)
        hold, rolls = rolled.band, tuple(rolled.rolls)
        changes += [*rolled.changes, *(_spend(simulation, kit) if kit else [])]
        lines += rolled.lines
    if hold not in B.HOLDS:
        return Done(changes, [*lines, CHILD], minutes=MINUTES[way], rolls=rolls)
    seen, told = _watched(simulation, [S.worn(simulation), look])
    day, minute = _clock(simulation)
    made = GuiseMade(look=look, kind=way, words=_look_words(simulation, way, item, passes)[:160],
                     passes_for=[passes] if passes else [],
                     items=[_id(one) for one in ([] if way == B.MADE_UP else [item])], hold=hold, day=day, minute=minute,
                     forget=_forget(simulation, look))
    return Done([*changes, made, *seen], [*lines, _put_on(way, _name(item), hold), *told], minutes=MINUTES[way], rolls=rolls)


@dataclass(frozen=True)
class _Tried:
    band: str
    changes: list[StateChange]
    lines: list[str]
    rolls: tuple[dict[str, Any], ...]


def _tried(simulation: Mapping[str, Any], way: str, look: str, turn_key: str) -> _Tried:
    """The one check of a dress and a made-up face; the two together hold one band better."""
    from app.apps.rpg.rules.checks import check

    rolled = check(simulation, "deceive", "", turn_key=turn_key, difficulty=DIFFICULTY[way], subject=look, bare=True)
    band = rolled.band
    if way == B.BOTH and band in B.HOLDS:
        band = B.HOLDS[max(0, B.HOLDS.index(band) - 1)]
    before = S.guise(simulation, look)
    if before and int(before.get("made") or 0) == _clock(simulation)[0]:  # the same look again the same day: no practice
        return _Tried(band, [change for change in rolled.changes if not isinstance(change, (RegardChanged, *_EARNED))],
                      list(rolled.lines[:1]), tuple(rolled.rolls))
    return _Tried(band, [change for change in rolled.changes if not isinstance(change, RegardChanged)],
                  [*rolled.lines[:1], *rolled.lines[2:]], tuple(rolled.rolls))  # this rule says what it came to


def _put_on(way: str, name: str, hold: str) -> str:
    from app.apps.rpg.rules.intrigue.view import HOLDS

    if way == B.COVERED:
        return f"With the {name} up, nobody sees your face."
    return HOLDS[hold]


# --- its end --------------------------------------------------------------------------------------------------------

def ended(simulation: Mapping[str, Any], reason: str) -> list[StateChange]:
    """The look worn gone, for ``reason``; nothing where none is worn."""
    look = S.worn(simulation)
    return [GuiseDropped(look=look, reason=reason)] if look else []


def slept(simulation: Mapping[str, Any]) -> list[StateChange]:
    """A night slept takes a made-up face off; a coat is put on again in the morning."""
    kind = S.guise(simulation, S.worn(simulation)).get("kind")
    return ended(simulation, "slept") if kind in (B.MADE_UP, B.BOTH) else []


def fought(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A fight costs a dress or a made-up face one band; below ``cost`` it is gone."""
    look = S.worn(simulation)
    row = S.guise(simulation, look)
    if not look or row.get("kind") == B.COVERED:
        return [], []
    at = B.HOLDS.index(row["hold"]) + 1 if row.get("hold") in B.HOLDS else len(B.HOLDS)
    if at >= len(B.HOLDS):
        return [GuiseDropped(look=look, reason="fight")], ["Nothing is left of your guise after the fight."]
    return ([GuiseWorn(look=look, hold=B.HOLDS[at], minute=int(_d(S.part_of(simulation).get("worn")).get("minute") or 0))],
            ["Your guise has suffered in the fight."])


def item_gone(simulation: Mapping[str, Any]) -> list[StateChange]:
    """The piece the look rests on is no longer worn: taken off, dropped, sold, given, taken from them."""
    from app.apps.rpg.rules.interactions.items import inventory_items, is_worn

    look = S.worn(simulation)
    items = [_s(one) for one in _l(S.guise(simulation, look).get("items"))]
    if not look or not items:
        return []
    on = {_id(item) for item in inventory_items(simulation) if is_worn(simulation, item)}
    return [] if all(one in on for one in items) else [GuiseDropped(look=look, reason="item_gone")]


def ends(simulation: Mapping[str, Any], applied: Iterable[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The turn's step (section 4): the look worn ends where the turn took it off the hero, last of what the turn led
    to, so everything else reads the hero as they went when it happened."""
    from app.apps.rpg.foundation.state.changes import CombatEnded, Jailed, RestTaken

    if not S.worn(simulation):
        return [], []
    happened = list(applied)
    if any(isinstance(change, Jailed) for change in happened):
        return ended(simulation, "custody"), ["They take your guise from you."]
    if gone := item_gone(simulation):
        seen, told = _watched(simulation, [S.worn(simulation)])
        return [*seen, *gone], ["Without it, you go as yourself again.", *told]
    if any(isinstance(change, RestTaken) for change in happened) and (gone := slept(simulation)):
        return gone, ["The paint on your face hasn't lasted the night."]
    if any(isinstance(change, CombatEnded) for change in happened):
        from app.apps.rpg.rules.intrigue.arrests import came_off

        lost, told = fought(simulation)
        if any(isinstance(change, GuiseDropped) for change in lost):  # the watch that was arresting it sees who it is
            lost = [*came_off(simulation, happened), *lost]
        return lost, told
    return [], []


def passes_for(simulation: Mapping[str, Any]) -> tuple[str, ...]:
    """The groups and trades the look worn passes for; a hero who goes as themself passes for nobody."""
    return tuple(_s(one) for one in _l(S.guise(simulation, S.worn(simulation)).get("passes_for")))


__all__ = ["DIFFICULTY", "Done", "MINUTES", "NONE", "OFF", "PREFIX", "act", "choices", "ended", "ends", "fought", "group_name",
           "item_gone", "look_id", "passes_for", "passing_words", "referred", "slept", "uses_left", "watchers"]
