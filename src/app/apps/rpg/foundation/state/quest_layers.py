"""A deep quest's layers on its row, and how each change moves them (docs/rpg/design/deep-quests.md, sections 2 and 8).

The state machine of section 2's table, on the quest's row alone: a layer is undisclosed (""), ``open``, ``answered``,
``settled``, ``lost`` or ``closed``. The reducer calls ``apply`` for every one of these changes and refuses what the
table refuses; the rule that decides them is ``rules/quest/layers.py``. Pure: rows in, rows out.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ClueFound,
    ClueLost,
    EndingShut,
    LayerAdded,
    LayerSettled,
    LayerWriting,
    LooseEndCold,
    LooseEndTaken,
    MarkSeen,
    OfferMoved,
    PushedBack,
    QuestBottomReached,
    QuestionAnswered,
    QuestionHeard,
    QuestionLetLie,
    QuestionLost,
    QuestionOpened,
    QuestPaid,
    StateChange,
)

MOST_LAYERS = 4
OPEN, ANSWERED, SETTLED, LOST, CLOSED = "open", "answered", "settled", "lost", "closed"
STANDING = frozenset({OPEN, ANSWERED, LOST})  # a question in the log that nothing has closed
ASKED = "asked|"  # word that the hero asks a question, as the world's people pass it on (``asked_word``)
# A loose end: ``shown`` in the log, ``taken`` up and waiting for its layer, ``followed`` (its layer opened), ``cold``
# (nobody knows more) or ``gone`` (its way down closed, by an ending or the world).
SHOWN, TAKEN, FOLLOWED, COLD, GONE = "shown", "taken", "followed", "cold", "gone"

LAYER_CHANGES = (QuestionOpened, ClueFound, ClueLost, QuestionAnswered, QuestionLost, QuestionLetLie, LooseEndTaken,
                 LooseEndCold, LayerAdded, LayerSettled, EndingShut, QuestBottomReached, QuestPaid,
                 QuestionHeard, PushedBack, MarkSeen, OfferMoved, LayerWriting)


class LayerRefused(ValueError):
    """A change section 2's table doesn't allow."""


def layers_of(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(layer) for layer in _l(row.get("layers")) if isinstance(layer, Mapping)]


def writing_under(row: Mapping[str, Any], layer_id: str) -> dict[str, Any]:
    """How the writing of the layer under ``layer_id`` stands: when it was last ``asked`` for, the ``days`` it failed
    on, ``n`` drafts dropped, a ``draft`` waiting; {} when nobody has asked."""
    kept = _d(row.get("writing"))
    return kept if layer_id and _s(kept.get("under")) == layer_id else {}


def _writing(row: dict[str, Any], layers: list[dict[str, Any]], change: LayerWriting) -> dict[str, Any]:
    if not 0 < len(layers) < MOST_LAYERS or _s(layers[-1].get("id")) != change.under or row.get("bottom"):
        raise LayerRefused(f"nothing is written under {change.under} of {change.quest_id}")
    kept = writing_under(row, change.under) or {"under": change.under}
    if change.state in {"asked", "drafted"} and kept.get("draft"):
        raise LayerRefused(f"a layer waits under {change.under} already")
    if change.state == "asked":
        return {**row, "writing": {**kept, "asked": {"day": change.day, "revision": change.revision}}}
    without = {key: value for key, value in kept.items() if key not in {"draft", "asked"}}
    if change.state == "drafted":
        if not change.draft:
            raise LayerRefused("a draft with nothing in it")
        return {**row, "writing": {**without, "draft": dict(change.draft)}}
    if change.state == "dropped":
        return {**row, "writing": {**without, "n": int(kept.get("n") or 0) + 1, "why": change.reason}}
    return {**row, "writing": {**without, "days": sorted({*_l(kept.get("days")), change.day}), "why": change.reason}}


def begun(row: dict[str, Any], minute: int) -> dict[str, Any]:
    """A quest under way from the opening, with its first question asked: no turn opens it, and the hero's first line
    may already be about it."""
    first = next(iter(layers_of(row)), {})
    if not first or _s(first.get("state")):
        return row
    opened = QuestionOpened(quest_id=_s(row.get("quest_id")), layer_id=_s(first.get("id")), question=_s(first.get("question")))
    return apply(row, opened, minute=minute, turn=0)


def layered(row: Mapping[str, Any]) -> bool:
    return bool(layers_of(row))


def layer_index(row: Mapping[str, Any], layer_id: str) -> int:
    """Where the layer is, from the top; -1 when the quest has none of that name."""
    return next((at for at, layer in enumerate(layers_of(row)) if _s(layer.get("id")) == layer_id), -1)


def asked_word(quest_id: str, layer: Mapping[str, Any]) -> str:
    """What word of the hero's asking is about: a new matter each time whoever minds has done something, so that the
    hero asking on after it is news again."""
    return f"{ASKED}{quest_id}|{_s(layer.get('id'))}|{len(_l(layer.get('pushed')))}"


def last_push(layer: Mapping[str, Any]) -> int:
    """The minute whoever minds a question last did something about it; -1 before they did."""
    return max((int(_d(row).get("minute") or 0) for row in _l(layer.get("pushed"))), default=-1)


def loose_state(layer: Mapping[str, Any]) -> str:
    return _s(_d(layer.get("loose_end")).get("state"))


def standing(row: Mapping[str, Any]) -> bool:
    """Whether a question of the quest is still open, answered or lost, or one taken up is still to come."""
    return any(_s(layer.get("state")) in STANDING or loose_state(layer) == TAKEN for layer in layers_of(row))


def _loose(layer: dict[str, Any], state: str) -> dict[str, Any]:
    end = _d(layer.get("loose_end"))
    return {**layer, "loose_end": {**end, "state": state}} if end else layer


def closed_down(row: Mapping[str, Any]) -> dict[str, Any]:
    """The row with every unsettled question closed and every loose end gone: the quest given up, or failed."""
    layers = []
    for layer in layers_of(row):
        if _s(layer.get("state")) in STANDING:
            layer = {**layer, "state": CLOSED}
        layers.append(_loose(layer, GONE) if loose_state(layer) in {SHOWN, TAKEN} else layer)
    return {**row, "layers": layers}


def thing_gone(row: Mapping[str, Any], key: str, act: str, by_hero: bool, minute: int, name: str = "") -> dict[str, Any]:
    """The row with the thing ``key`` recorded as out of reach, in every layer that names it."""
    layers = [_gone(layer, key, act, by_hero, minute, name) if key in named_things(layer) else layer
              for layer in layers_of(row)]
    return {**row, "layers": layers}


def named_things(layer: Mapping[str, Any]) -> set[str]:
    """The things a layer's clues and endings name, by the key each carries on its own row."""
    clues = [_d(clue) for clue in _l(layer.get("clues"))]
    found = {_s(_d(source).get("id")) for clue in clues for source in _l(clue.get("sources"))
             if _s(_d(source).get("kind")) == "thing"}
    found |= {_s(clue.get("proof")) for clue in clues}
    found |= {_s(_d(clue.get("gives")).get("clue")) for clue in clues}
    for ending in _l(layer.get("endings")):
        needs = _d(_d(ending).get("needs"))
        found |= {_s(key) for key in [*_l(needs.get("things")), *_l(_d(ending).get("gives_up"))]}
    return found - {""}


def _gone(layer: dict[str, Any], source_id: str, act: str, by_hero: bool, minute: int, name: str = "") -> dict[str, Any]:
    gone = {key: dict(_d(value)) for key, value in _d(layer.get("gone")).items()}
    gone[source_id] = {"act": act, "by_hero": by_hero, "minute": minute, "opened": bool(_s(layer.get("state"))),
                       **({"name": name} if name else {})}
    return {**layer, "gone": gone}


def _finished(row: dict[str, Any]) -> dict[str, Any]:
    """Finishing again: a quest that has finished before goes back to ``completed`` without a word."""
    return {**row, "status": "completed"} if row.get("finished") is True else row


def _pushed(layer: dict[str, Any], state: str, change: StateChange, minute: int) -> dict[str, Any]:
    """The layer after one of the changes of somebody who minds its question (section 2, People push back): who knows
    it is asked (``asked``: person to minute, the last time), and what was done about it (``pushed``, in order)."""
    if isinstance(change, QuestionHeard):
        if state not in STANDING:
            raise LayerRefused(f"{change.layer_id} isn't being asked")
        return {**layer, "asked": {**_d(layer.get("asked")), **dict.fromkeys(change.npc_ids, minute)}}
    done = [dict(_d(row)) for row in _l(layer.get("pushed"))]
    if isinstance(change, PushedBack):
        minder = _d(next(iter(_l(layer.get("minds"))), None))
        move = next((_d(row) for row in _l(minder.get("moves")) if _s(_d(row).get("id")) == change.move_id), {})
        if state not in STANDING or _s(minder.get("npc")) != change.npc_id or _s(move.get("do")) != change.act:
            raise LayerRefused(f"{change.npc_id} has no such thing to do about {change.layer_id}")
        if any(row.get("move") == change.move_id for row in done):
            raise LayerRefused(f"{change.move_id} was done before")
        done.append({"move": change.move_id, "npc": change.npc_id, "act": change.act, "minute": minute,
                     **({"whom": change.whom} if change.whom else {})})
        return {**layer, "pushed": done}
    row = next((row for row in done if row.get("move") == change.move_id), None)  # type: ignore[attr-defined]
    if isinstance(change, MarkSeen):
        if row is None or row.get("seen") is not None:
            raise LayerRefused(f"nothing new was done about {change.layer_id}")
        row["seen"] = minute
        return {**layer, "pushed": done}
    assert isinstance(change, OfferMoved)
    if row is None or row.get("act") != "offer" or _s(row.get("offer")) != ("" if change.state == "taken" else "taken"):
        raise LayerRefused(f"no such offer stands under {change.layer_id}")
    row.update(offer=change.state, offer_at=minute)
    return {**layer, "pushed": done}


def apply(row: Mapping[str, Any], change: StateChange, *, minute: int, turn: int) -> dict[str, Any]:
    """The quest's row after one of its layers' changes; ``LayerRefused`` for what the table doesn't allow."""
    row = dict(row)
    layers = layers_of(row)
    if isinstance(change, LayerAdded):
        if len(layers) >= MOST_LAYERS or not layers:
            raise LayerRefused(f"{change.quest_id} takes no further layer")
        if layer_index(row, _s(change.layer.get("id"))) >= 0 or not _s(change.layer.get("id")):
            raise LayerRefused("a layer needs an id of its own")
        if _s(change.layer.get("state")):
            raise LayerRefused("a layer joins undisclosed")
        if loose_state(layers[-1]) != TAKEN:
            raise LayerRefused(f"nobody took up what is under {_s(layers[-1].get('id'))}")
        return {**{key: value for key, value in row.items() if key != "writing"}, "layers": [*layers, dict(change.layer)]}
    if isinstance(change, LayerWriting):
        return _writing(row, layers, change)
    if isinstance(change, QuestBottomReached):
        if row.get("bottom"):
            raise LayerRefused(f"{change.quest_id} reached its bottom before")
        return {**row, "bottom": change.reason}
    if isinstance(change, QuestPaid):
        if row.get("paid"):
            raise LayerRefused(f"{change.quest_id} was paid before")
        if change.profile == "none":
            raise LayerRefused("paying nothing isn't paying")
        return {**row, "paid": change.profile, **({"paid_for": {"step": change.step, "way": change.way}} if change.step else {})}
    at = layer_index(row, change.layer_id)
    if at < 0:
        raise LayerRefused(f"{change.quest_id} has no layer {change.layer_id}")
    layer, state = dict(layers[at]), _s(layers[at].get("state"))

    def put(new: dict[str, Any]) -> dict[str, Any]:
        return {**row, "layers": [*layers[:at], new, *layers[at + 1:]]}

    if isinstance(change, (QuestionHeard, PushedBack, MarkSeen, OfferMoved)):
        return put(_pushed(layer, state, change, minute))
    if isinstance(change, QuestionOpened):
        if state or (at and loose_state(layers[at - 1]) not in {SHOWN, TAKEN}):
            raise LayerRefused(f"{change.layer_id} can't open now")
        layers[at] = {**layer, "state": OPEN, "opened_at": minute}
        if at:
            layers[at - 1] = _loose(layers[at - 1], FOLLOWED)
        # Every reader of a quest's objective reads the question it is on, as a step's summary is for the others.
        return {**row, "layers": layers, "clue_turn": turn, "objective": _s(layer.get("question"))}
    if isinstance(change, ClueFound):
        clues = [_d(clue) for clue in _l(layer.get("clues"))]
        found = next((n for n, clue in enumerate(clues) if _s(clue.get("id")) == change.clue_id), -1)
        if found < 0 or state not in STANDING | {SETTLED, CLOSED}:
            raise LayerRefused(f"{change.clue_id} can't be found now")
        if clues[found].get("found") is not None:
            raise LayerRefused(f"{change.clue_id} was found before")
        clues[found] = {**clues[found], "found": minute, "said_by": change.said_by or _s(clues[found].get("said_by")),
                        "from": change.from_id}
        return {**put({**layer, "clues": clues}), "clue_turn": turn}
    if isinstance(change, ClueLost):
        if change.source_id in _d(layer.get("gone")):
            raise LayerRefused(f"{change.source_id} was lost before")
        return put(_gone(layer, change.source_id, change.act, change.by_hero, minute, change.name))
    if isinstance(change, QuestionAnswered):
        if state not in {OPEN, LOST}:
            raise LayerRefused(f"{change.layer_id} isn't open")
        new = {**layer, "state": ANSWERED, "answered_at": minute}
        return put(_loose(new, SHOWN))
    if isinstance(change, QuestionLost):
        if state != (LOST if change.back else OPEN):
            raise LayerRefused(f"{change.layer_id} isn't {'lost' if change.back else 'open'}")
        return put({**layer, "state": OPEN if change.back else LOST})
    if isinstance(change, QuestionLetLie):
        if state not in (STANDING if change.by_world else {LOST, ANSWERED}):
            raise LayerRefused(f"{change.layer_id} can't be let lie")
        new = {**layer, "state": CLOSED, "let_lie_at": minute, "answered": state == ANSWERED}
        if change.by_world and loose_state(new) in {SHOWN, TAKEN}:
            new = _loose(new, GONE)
        after = put(new)
        return after if standing(after) else _finished(after)
    if isinstance(change, LooseEndTaken):
        if loose_state(layer) != SHOWN:
            raise LayerRefused(f"nothing is left to take up under {change.layer_id}")
        return put(_loose(layer, TAKEN))
    if isinstance(change, LooseEndCold):
        if loose_state(layer) not in {SHOWN, TAKEN}:
            raise LayerRefused(f"nothing was taken up under {change.layer_id}")
        after = put(_loose(layer, GONE if change.by_world else COLD))
        return after if standing(after) else _finished(after)
    ending = next((_d(end) for end in _l(layer.get("endings")) if _s(_d(end).get("id")) == change.ending_id), None)
    if ending is None or change.ending_id in _l(layer.get("shut")):
        raise LayerRefused(f"{change.ending_id} can't be taken")
    if state != ANSWERED or any(_s(below.get("state")) == SETTLED for below in layers[at:]):
        raise LayerRefused(f"{change.layer_id} can't be settled now")
    if isinstance(change, EndingShut):
        return put({**layer, "shut": [*(_s(end) for end in _l(layer.get("shut"))), change.ending_id]})
    assert isinstance(change, LayerSettled)
    new = {**layer, "state": SETTLED, "settled_by": change.ending_id, "settled_at": minute,
           **({"settled_failed": True} if change.failed else {})}
    if ending.get("closes_way") is True and loose_state(new) in {SHOWN, TAKEN}:
        new = _loose(new, GONE)
    layers[at] = new
    for above in range(at):  # section 2: a deeper ending closes what was left unsettled above it
        if _s(layers[above].get("state")) in STANDING:
            layers[above] = {**layers[above], "state": CLOSED, "passed_over": True}
    return _finished({**row, "layers": layers, "served": change.served})


__all__ = ["ANSWERED", "ASKED", "CLOSED", "COLD", "FOLLOWED", "GONE", "LAYER_CHANGES", "LOST", "LayerRefused", "MOST_LAYERS", "OPEN",
           "SETTLED", "SHOWN", "STANDING", "TAKEN", "apply", "asked_word", "begun", "closed_down", "last_push", "layer_index", "layered", "layers_of",
           "loose_state", "named_things", "standing", "thing_gone", "writing_under"]
