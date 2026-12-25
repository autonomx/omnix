"""Abilities that last: readied and sustained ones (docs/rpg/design/edge-reactions-and-sustain.md, 4).

An ability that helps a check for a turn is **readied**: it waits, up to an hour of game time, for the hero's next check
of its kind, and is spent by it. One whose help lasts (its author says so, or an effect on checks or the hero's own
blows runs two turns or more) is **sustained**: it lasts while the hero holds it, and they hold one at a time, for an
hour at most and in a fight ten of the hero's turns. What no rule keeps is the story's (``Uses.story``).

Pure: what is held is the hero's own (``player_state.held_abilities``), and each starts and ends by a change
(``AbilityHeld``, ``AbilityEnded`` with its cause). Nothing piles up: a check or a blow takes the largest of a boost, a
rite, a readied ability and the sustained one (``check_help``, ``blow_help``).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import AbilityEnded, AbilityHeld, EffectGained, EndedBy, StateChange
from app.apps.rpg.rules.combat import quickened
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules import check_kinds
from app.apps.rpg.rules.powers import contract

HELD_MINUTES = 60  # how long one waits, or is held, at most: an hour of game time (Q-629)
HELD_TURNS = 10  # and in a fight, of the hero's turns after the one it was used in
BLOWS = (growth_tree.MELEE_BLOW, growth_tree.RANGED_BLOW)
CHECK_WORDS = {  # what an ability's help to a check is called
    "persuade": "persuading", "deceive": "deceiving", "intimidate": "intimidating", "haggle": "haggling",
    "pick_lock": "picking locks", "search": "searching", "sneak": "sneaking and stealing", "steal": "stealing",
    "climb": "climbing", "recall_lore": "recalling lore", "notice": "noticing", "check": "any check",
    "medicine": "treating the hurt and sick", "handle": "handling beasts",
    growth_tree.MELEE_BLOW: "blows up close", growth_tree.RANGED_BLOW: "shots", "blows": "blows of any kind"}
ENDED_WORDS = {
    "let_go": "You let go of {}.", "replaced": "{} ends as you turn to another.", "stunned": "You lose hold of {}, stunned.",
    "downed": "{} ends as you fall.", "heavy_blow": "The blow is too heavy: {} ends.", "fight_over": "The fight is over, and {} with it.",
    "silenced": "You are silenced, and lose {}.", "shock": "The shock breaks your hold: {} ends.", "rested": "{} ends as you rest.", "ran_out": "{} runs out.", "spent": "{} is spent."}


@dataclass(frozen=True)
class Uses:
    """What an ability's effects come to at play."""

    readied: dict[str, int] = field(default_factory=dict)  # a check's name (``sneak`` for ``stealth``): its help
    sustained: dict[str, int] = field(default_factory=dict)  # each check kind or kind of blow it helps while held
    story: tuple[int, ...] = ()  # the effects (by their place) no rule of the game keeps
    counts: bool = False  # whether any effect counts at all


def _turns(op: Mapping[str, Any]) -> int:
    return int(op.get("duration_turns") or 1)


def uses(ability: Mapping[str, Any]) -> Uses:
    """What each of the ability's effects is at play: helps a check (readied or sustained), or is the story's."""
    ops = [_d(op) for op in _l(ability.get("effect_ops"))]
    passive = _s(ability.get("kind") or "active") != "active"
    strikes = growth_tree.strikes(ability)
    own = {index: growth_tree.counts_on(_s(op.get("check"))) for index, op in enumerate(ops)
           if _s(op.get("op")) == "modify_next_check" and int(op.get("amount") or 0) > 0
           and growth_tree.FOE_BLOW not in growth_tree.counts_on(_s(op.get("check")))}
    lasts = bool(own) and (ability.get("sustained") is True or any(_turns(ops[index]) >= 2 for index in own))
    readied: dict[str, int] = {}
    sustained: dict[str, int] = {}
    story: list[int] = []
    for index, op in enumerate(ops):
        kind, amount = _s(op.get("op")), int(op.get("amount") or 0)
        if kind == "resource_delta":
            kept = (amount > 0 if _s(op.get("target")) not in {"target", "enemy"} else amount < 0 and _s(op.get("resource")) == "hp")
        elif kind == "modify_next_check" and index in own and own[index]:
            kept = True
            if lasts:
                for helped in own[index]:
                    sustained[helped] = max(sustained.get(helped, 0), amount)
            elif set(own[index]) <= set(BLOWS):
                kept = strikes  # it sharpens the ability's own blow, and there is none
            else:
                name = "sneak" if _s(op.get("check")) == "stealth" else _s(op.get("check"))
                readied[name] = max(readied.get(name, 0), amount)
        elif kind == "modify_next_check":
            kept = amount < 0 and growth_tree.FOE_BLOW in growth_tree.counts_on(_s(op.get("check")))
        elif kind == "quicken":
            kept = amount > 0  # points in a fight's turns (combat/quickened.py)
        elif kind == "clear_status":
            # A wound closed or a dose for an illness (disease-and-medicine.md, 8), or a fight's condition ended.
            kept = bool(growth_tree.clears(op)) or contract.kept_effect(ability, op)
        else:
            kept = contract.kept_effect(ability, op)  # a weakness, a condition laid, and what a power finds or opens
        if passive or not kept:
            story.append(index)
    return Uses(readied={} if passive else readied, sustained={} if passive else sustained, story=tuple(story),
                counts=len(story) < len(ops) or strikes)


def story_only(ability: Mapping[str, Any]) -> bool:
    """Whether no effect of it counts at play: it costs nothing and has no cooldown (Q-631)."""
    return bool(_l(ability.get("effect_ops"))) and not uses(ability).counts and not (ability.get("leaves") or ability.get("pushes"))


def _held(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.player_state_of(simulation)).get("held_abilities"))


def _now(simulation: Mapping[str, Any], now: int | None) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation) if now is None else now


def sustained(simulation: Mapping[str, Any], now: int | None = None) -> dict[str, Any]:
    """The ability the hero holds, as stored; {} with none, or one whose hour is up."""
    row = _d(_held(simulation).get("sustained"))
    return row if row and int(row.get("ends_at") or 0) > _now(simulation, now) else {}


def readied(simulation: Mapping[str, Any], now: int | None = None) -> dict[str, dict[str, Any]]:
    """The abilities waiting for a check, by the check's name, those whose hour is up left out."""
    at = _now(simulation, now)
    return {name: _d(row) for name, row in sorted(_d(_held(simulation).get("readied")).items())
            if int(_d(row).get("ends_at") or 0) > at}


def ended(row: Mapping[str, Any], cause: EndedBy, *, now: int, on: str = "", helped: str = "",
          counted: bool = False) -> AbilityEnded:
    return AbilityEnded(ability_id=_s(row.get("ability_id")), name=_s(row.get("name")), on=on, cause=cause, helped=helped,
                        counted=counted,
                        minutes=max(0, now - int(row.get("started_at") or now)))


def started(simulation: Mapping[str, Any], ability: Mapping[str, Any], *, cooldown: int) -> list[StateChange]:
    """What using the ability readies, or begins to hold: the one it replaces ends first (Q-628)."""
    what, now = uses(ability), _now(simulation, None)
    ability_id, name = _s(ability.get("ability_id")), _s(ability.get("name"))
    changes: list[StateChange] = []
    for check, amount in sorted(what.readied.items()):
        waiting = readied(simulation, now).get(check)
        changes += [ended(waiting, "replaced", now=now, on=check)] if waiting else []
        changes.append(AbilityHeld(ability_id=ability_id, name=name, on=check, helps={check: amount}, started_at=now,
                                   ends_at=now + HELD_MINUTES, power=contract.is_power(ability)))
    if what.sustained:
        before = sustained(simulation, now)
        changes += [ended(before, "replaced", now=now)] if before else []
        changes.append(AbilityHeld(ability_id=ability_id, name=name, helps=dict(sorted(what.sustained.items())),
                                   started_at=now, ends_at=now + HELD_MINUTES, cooldown=cooldown, power=contract.is_power(ability)))
    return changes


def helps_words(helps: Mapping[str, Any]) -> str:
    """What help is called: "+3 to persuading", "+5 to any check", "+2 to blows up close and +3 to shots"."""
    rows = {name: int(amount) for name, amount in helps.items()}
    for group, whole in ((check_kinds.CHECK_KINDS, "check"), (BLOWS, "blows")):
        if all(kind in rows for kind in group) and len({rows[kind] for kind in group}) == 1:
            rows[whole] = rows[group[0]]
            rows = {name: amount for name, amount in rows.items() if name not in group}
    if "sneak" in rows and rows.get("steal") == rows["sneak"]:
        del rows["steal"]
    said = [f"+{amount} to {CHECK_WORDS.get(name, name.replace('_', ' '))}" for name, amount in rows.items()]
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}" if said else ""


def told(changes: Iterable[StateChange]) -> list[str]:
    """What started and what ended, in the game's words."""
    lines = []
    for change in changes:
        if isinstance(change, AbilityHeld):
            lines.append(f"{change.name} is ready: {helps_words(change.helps)}, for your next try." if change.on
                         else f"You hold {change.name}: {helps_words(change.helps)}, while it lasts.")
        elif isinstance(change, AbilityEnded) and change.cause != "spent":  # a check's own line names what helped it
            lines.append(ENDED_WORDS[change.cause].format(change.name))
        elif isinstance(change, EffectGained) and change.kind == quickened.KIND:
            lines.append(f"You are quickened: {quickened.words(change.amount)}.")
    return lines


@dataclass(frozen=True)
class Help:
    amount: int = 0
    name: str = ""
    spent: tuple[StateChange, ...] = ()  # the readied ability it uses up


def check_help(simulation: Mapping[str, Any], kind: str, *, running: int, now: int | None = None) -> Help:
    """What a readied or the held ability adds to a check of ``kind``, when it is more than what is ``running`` (a
    boost or a rite): the largest alone counts, and a readied one is spent only when it is the one that did."""
    at = _now(simulation, now)
    holding = sustained(simulation, at)
    best = Help(int(_d(holding.get("helps")).get(kind) or 0), _s(holding.get("name")))
    waiting = [(int(amount), check, row) for check, row in readied(simulation, at).items()
               for amount in _d(row.get("helps")).values() if kind in growth_tree.counts_on(check)]
    if waiting:
        amount, check, row = min(waiting, key=lambda entry: (-entry[0], int(entry[2].get("started_at") or 0), entry[1]))
        if amount > max(best.amount, running):
            return Help(amount, _s(row.get("name")), (ended(row, "spent", now=at, on=check, helped=kind),))
    return best if best.amount > running else Help()


def blow_help(simulation: Mapping[str, Any], combat: Mapping[str, Any], *, ranged: bool) -> tuple[int, str]:
    """What the held ability adds to a blow of the hero's, and its name; nothing once this fight ended it."""
    if _s(_d(combat.get("held")).get("ended")):
        return 0, ""
    row = sustained(simulation)
    return int(_d(row.get("helps")).get(BLOWS[1] if ranged else BLOWS[0]) or 0), _s(row.get("name"))


# -- in a fight --------------------------------------------------------------------------------------------------------
# The fight keeps its own count on its section (``held``: the ability, the hero's turns left, and why it ended); the
# hour stands on the ability itself. A fight that ends drops the note.
def enter(simulation: Mapping[str, Any], combat: dict[str, Any], *, used: str = "") -> None:
    """The held ability as this turn of the fight finds it: ten turns from here, or after the turn it was ``used`` in."""
    row = sustained(simulation)
    note = _d(combat.get("held"))
    if not row:
        combat.pop("held", None)
    elif _s(note.get("ability_id")) != _s(row.get("ability_id")) or int(note.get("started_at") or 0) != int(row.get("started_at") or 0):
        mine = used == _s(row.get("name"))
        combat["held"] = {"ability_id": _s(row.get("ability_id")), "started_at": int(row.get("started_at") or 0),
                          "turns_left": HELD_TURNS + (1 if mine else 0)}


def lose_hold(combat: Mapping[str, Any], cause: EndedBy) -> None:
    """What the hero holds ends in the fight, for its first cause."""
    note = combat.get("held")
    if isinstance(note, dict) and not note.get("ended"):
        note["ended"] = cause


def silenced(simulation: Mapping[str, Any], combat: dict[str, Any]) -> None:
    """The hero is silenced (powers.md, 5): the power they hold ends, and so does each they had readied."""
    if sustained(simulation).get("power"):
        lose_hold(combat, "silenced")
    combat["readied_lost"] = sorted(check for check, row in readied(simulation).items() if row.get("power"))


def hero_turn_over(combat: Mapping[str, Any]) -> None:
    note = combat.get("held")
    if isinstance(note, dict) and not note.get("ended"):
        note["turns_left"] = int(note.get("turns_left") or 0) - 1
        if note["turns_left"] <= 0:
            note["ended"] = "ran_out"


def leave(simulation: Mapping[str, Any], combat: dict[str, Any], *, over: bool) -> list[StateChange]:
    """The end of the held ability, when this turn of the fight brought it; one that helps only blows ends with the
    fight, and one that helps checks goes on until its hour."""
    note, row = _d(combat.get("held")), sustained(simulation)
    cause = _s(note.get("ended"))
    if row and not cause and over and set(_d(row.get("helps"))) <= set(BLOWS):
        cause = "fight_over"
    if over or cause:
        combat.pop("held", None)
    waiting, lost = readied(simulation), _l(combat.pop("readied_lost", None))
    return [*([ended(row, cause, now=_now(simulation, None))] if row and cause else []),  # type: ignore[arg-type]
            *(ended(waiting[check], "silenced", now=_now(simulation, None), on=check) for check in lost if check in waiting)]


def lived(simulation: Mapping[str, Any], applied: Iterable[StateChange], *, resting: bool,
          counted: bool = True) -> list[StateChange]:
    """What a turn's time ended, on the campaign after it: the hour up, a rest, or a fall outside a fight. ``counted``:
    the turn is among those played already (not while the hero's turn in a fight goes on)."""
    from app.apps.rpg.foundation.state.changes import DefeatRecorded, RestTaken

    now, happened = _now(simulation, None), list(applied)
    changes: list[StateChange] = [ended(_d(row), "ran_out", now=now, on=check)
                                  for check, row in sorted(_d(_held(simulation).get("readied")).items())
                                  if int(_d(row).get("ends_at") or 0) <= now]
    row = _d(_held(simulation).get("sustained"))
    if row:
        cause: EndedBy | None = ("downed" if any(isinstance(change, DefeatRecorded) for change in happened)
                                 else "rested" if resting or any(isinstance(change, RestTaken) for change in happened)
                                 else "ran_out" if int(row.get("ends_at") or 0) <= now else None)
        changes += [ended(row, cause, now=now, counted=counted)] if cause else []
    return changes


def let_go(simulation: Mapping[str, Any], ref: str = "") -> tuple[list[StateChange], list[str]]:
    """The hero lets go of what they hold: no turn and no time. ``ref`` is its id or name, or empty for the one held."""
    row = sustained(simulation)
    if not row or (ref and ref.casefold() not in {_s(row.get("ability_id")).casefold(), _s(row.get("name")).casefold()}):
        return [], ["You are not holding anything to let go of."]
    changes: list[StateChange] = [ended(row, "let_go", now=_now(simulation, None), counted=True)]
    return changes, told(changes)


def view(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What is held and what waits, for the play screen: each with its help in words and the minutes left."""
    now = _now(simulation, None)

    def shown(row: Mapping[str, Any]) -> dict[str, Any]:
        return {"ability_id": _s(row.get("ability_id")), "name": _s(row.get("name")), "helps": helps_words(_d(row.get("helps"))),
                "minutes_left": max(0, int(row.get("ends_at") or 0) - now)}

    holding = sustained(simulation, now)
    note = _d(_d(_sections.combat_state_of(simulation)).get("held"))
    return {"sustained": {**shown(holding), **({"turns_left": int(note.get("turns_left") or 0)} if note else {})} if holding else None,
            "readied": [shown(row) for row in readied(simulation, now).values()]}


__all__ = ["BLOWS", "HELD_MINUTES", "HELD_TURNS", "Help", "Uses", "blow_help", "check_help", "ended", "enter", "helps_words",
           "hero_turn_over", "leave", "let_go", "lived", "lose_hold", "readied", "silenced", "started", "story_only", "sustained", "told",
           "uses", "view"]
