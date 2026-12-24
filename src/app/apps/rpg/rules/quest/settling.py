"""What the hero does about a deep quest's questions: settle one, let one lie, take up what never added up
(docs/rpg/design/deep-quests.md, sections 2, 3 and 8).

Settling is one of a layer's endings, from the log's button or in words that plainly close the matter; it stands for
good. An ending's facts are written where every quest's are (``rules/consequences.turn_facts``); what it does to one
person's regard, knowledge or memory is done here, and so is the quest's one payment. Pure: a rule reads the campaign
and returns the changes.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ClueLost,
    EndingShut,
    ItemRemoved,
    KnowledgeAdded,
    KnowledgeForgotten,
    LayerSettled,
    LooseEndCold,
    LooseEndTaken,
    MemoryNoted,
    PurseChanged,
    QuestionLetLie,
    QuestPaid,
    QuestStatusChanged,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules.quest import layers as L, spots

MINUTES = 10  # a matter settled is a talk, not a day
NOBODY_KNOWS_MORE = "Nobody you've found knows more."
MEANS_TO_FIND_OUT = "You mean to find out."


@dataclass(frozen=True)
class Settled:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 0
    rolls: tuple[dict[str, Any], ...] = ()
    asks: str = ""  # the ending that is asked about first, since it can't be taken back


def _refused(line: str) -> Settled:
    return Settled(lines=[line], refused=True)


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("npcs"))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_people(simulation).get(npc_id)).get("name")) or npc_id


# -- pay ---------------------------------------------------------------------------------------------------------------


def paid(simulation: Mapping[str, Any], quest: Mapping[str, Any], profile: str) -> tuple[list[StateChange], list[str]]:
    """The quest's one payment, by its ending's profile: ``full``, ``experience``, ``none`` or ``half``. A quest pays
    once; a giver who is gone or set against the hero gives nothing, and the experience comes all the same."""
    from app.apps.rpg.rules.interactions.gear_cards import named as named_item
    from app.apps.rpg.rules.player import progression
    from app.apps.rpg.rules.quest import arrival

    if profile not in {"full", "experience", "half"} or quest.get("paid"):
        return [], []
    quest_id, half = L.quest_id_of(quest), profile == "half"
    changes: list[StateChange] = [QuestPaid(quest_id=quest_id, profile=profile)]  # type: ignore[arg-type]
    received: list[str] = []
    if profile != "experience" and L.giver_stands(simulation, quest):
        coin = arrival._reward_coins(simulation, quest) // (2 if half else 1)
        purse: list[PurseChanged] = arrival._reward_paid(simulation, quest, coin, _s(quest.get("title"))) if coin else []
        items = [] if half else arrival._reward_items(simulation, quest, [_s(row) for row in _l(quest.get("rewards"))])
        changes += [*purse, *items]
        got = sum(change.delta_copper for change in purse)
        received = [*([arrival._said(simulation, got)] if got > 0 else []),
                    *(named_item(item.name, item.gear) for item in items)]
    gained, xp_lines = progression.gain(simulation, arrival._reward_xp(quest) // (2 if half else 1))
    return [*changes, *gained], [*([f"You receive {', '.join(received)}."] if received else []), *xp_lines]


def finished(simulation: Mapping[str, Any], quest: Mapping[str, Any], *, served: bool) -> list[StateChange]:
    """A quest that finishes for the first time: its one ``completed``, and its giver's thanks when they were served
    and are there to give them."""
    from app.apps.rpg.rules.quest.progress import giver_thanks

    if L.ever_finished(quest):
        return []
    return [QuestStatusChanged(quest_id=L.quest_id_of(quest), status="completed"),
            *(giver_thanks(simulation, quest) if served and L.giver_stands(simulation, quest) else [])]


# -- an ending's effects on people --------------------------------------------------------------------------------------


def _forgotten(quest: Mapping[str, Any], npc: str) -> list[StateChange]:
    """What a person knew of this quest, gone from their head: the hero's act, whatever the ending called it."""
    return [ClueLost(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), source_id=npc, act="forgot", by_hero=True)
            for layer in L.layers_of(quest)
            if npc not in _d(layer.get("gone"))
            and any(_s(_d(source).get("id")) == npc for clue in L.clues_of(layer) for source in _l(clue.get("sources")))]


def _effects(simulation: Mapping[str, Any], quest: Mapping[str, Any], outcome: Mapping[str, Any],
             cause: str, label: str) -> list[StateChange]:
    """What an ending does to the people it names, for those who are there to feel it. Whoever thinks better or worse
    of the hero for it remembers why, whether or not its author wrote them a line for it."""
    from app.apps.rpg.rules.people_memory import MAX_TEXT, today
    from app.apps.rpg.rules.settings import memory_per_person

    changes: list[StateChange] = []
    for n, effect in enumerate(map(_d, _l(outcome.get("effects")))):
        for kind in ("regard", "learns", "forgets", "remembers"):
            row = _d(effect.get(kind))
            npc = _s(row.get("npc"))
            if not npc or npc not in _people(simulation) or L.out_of_world(simulation, npc):
                continue
            if kind == "regard" and int(row.get("delta") or 0):
                changes.append(RegardChanged(npc_id=npc, name=_name(simulation, npc), delta=int(row["delta"]), reason=cause))
            elif kind == "learns" and _s(row.get("text")):
                changes.append(KnowledgeAdded(npc_id=npc, facts=[{
                    "shares": "freely", "weight": 3, **row, "fact_id": _s(row.get("fact")) or f"{cause}:{npc}:{n}"}]))
            elif kind == "forgets":
                changes += _forgotten(quest, npc) if row.get("quest") is True else []
                if _l(row.get("facts")):
                    changes.append(KnowledgeForgotten(npc_id=npc, fact_ids=[_s(fact) for fact in _l(row["facts"])]))
            elif kind == "remembers" and _s(row.get("line")):
                changes.append(MemoryNoted(
                    npc_id=npc, memory_id=f"{cause}:{npc}:{n}"[:200], day=today(simulation), kind=_s(row.get("kind")) or "did",  # type: ignore[arg-type]
                    subject="hero", event=cause[:200], text=_s(row["line"])[:MAX_TEXT], importance=4,
                    keep=memory_per_person(simulation)))
    # Sefa was given her night back and, asked an hour later how she was, had nothing of it to go on.
    remembering = {change.npc_id for change in changes if isinstance(change, MemoryNoted)}
    told = f'The hero did this, in the matter of "{_s(quest.get("title"))}": {label}.'
    changes += [MemoryNoted(npc_id=npc, memory_id=f"{cause}:{npc}"[:200], day=today(simulation), kind="did", subject="hero",
                            event=cause[:200], text=told[:MAX_TEXT], importance=4, keep=memory_per_person(simulation))
                for npc in dict.fromkeys(change.npc_id for change in changes if isinstance(change, RegardChanged))
                if label and npc not in remembering]
    return changes


# -- settling ----------------------------------------------------------------------------------------------------------


_NOT_NOW = {"never": "That can't be done any more.",
            "show": "You know it, but you have nothing to put in front of anybody.",
            "things": "You don't have in hand what that needs."}


def _cant(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any], ending: Mapping[str, Any],
          why: str) -> str:
    if _s(layer.get("state")) in {"", L.OPEN, L.LOST}:
        return "You don't know enough yet to settle that."
    if why in _NOT_NOW:
        return _s(ending.get("lacking")) if why == "show" and _s(ending.get("lacking")) else _NOT_NOW[why]
    needs = _d(ending.get("needs"))
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.disposition import trust_of

    if why == "trust":
        who = next(npc for npc, least in _d(needs.get("regard")).items() if trust_of(simulation, npc) < int(least))
        return f"{_name(simulation, who)} doesn't trust you enough for that."
    present = routines.present_now(simulation)[1]
    away = next((npc for npc in map(_s, _l(needs.get("here"))) if npc not in present), "")
    return f"{_name(simulation, away)} isn't here."


def _by_a_stranger(simulation: Mapping[str, Any], ending: Mapping[str, Any]) -> str:
    """Why nobody an ending is told to will hear it from whoever they take the hero for ("" when they would): a deep
    quest is between them and the hero (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.gate import only_knows

    needs, present = _d(ending.get("needs")), routines.present_now(simulation)[1]
    asked = dict.fromkeys([*map(_s, _l(needs.get("here"))), *map(_s, _d(needs.get("regard")))])
    return next((why for npc in asked if npc in present and (why := only_knows(simulation, npc))), "")


def settle(simulation: Mapping[str, Any], quest_id: str, layer_id: str, ending_id: str, *, turn_key: str) -> Settled:
    """One of a layer's endings taken. An ending that hangs on a check is tried once, whichever way it falls: only the
    worst band is its failure, and then its author says whether the layer is settled all the same or this ending is
    shut for good."""
    from app.apps.rpg.rules.checks import check

    quest = L.quest_named(simulation, quest_id)
    layer = L.layer_named(quest, layer_id)
    ending = next((row for row in L.endings_of(layer) if ending_id and _s(row.get("id")) == ending_id), {})
    if not ending or _s(quest.get("status")) not in {*L.RUNNING, "completed"}:
        return _refused("There is nothing like that to settle.")
    why = L.missing_for(simulation, quest, layer, ending)
    if why in {"", "trust"} and (stranger := _by_a_stranger(simulation, ending)):
        return _refused(stranger)
    if why:
        return _refused(_cant(simulation, quest, layer, ending, why))
    tried = _d(ending.get("check"))
    changes: list[StateChange] = []
    lines: list[str] = []
    rolls: tuple[dict[str, Any], ...] = ()
    band = ""
    if tried:
        difficulty = tried.get("difficulty")
        rolled = check(simulation, _s(tried.get("kind")), _s(tried.get("target")), turn_key=turn_key,
                       difficulty=int(difficulty) if isinstance(difficulty, int) else None, bare=True)
        band, rolls = rolled.band, rolled.rolls
        changes += rolled.changes
        lines += rolled.lines
    failed = band == "failure"
    outcome = _d(ending.get("failure")) if failed else ending
    told, label = _s(outcome.get("told")), _s(ending.get("label"))
    cause = f"ending:{quest_id}:{layer_id}:{ending_id}"
    given_up = _given_up(simulation, ending)
    if failed and _s(outcome.get("as")) == "shut":
        changes.append(EndingShut(quest_id=quest_id, layer_id=layer_id, ending_id=ending_id, label=label, told=told))
        return Settled([*changes, *given_up, *_effects(simulation, quest, outcome, cause, label)], [*lines, *([told] if told else [])],
                       minutes=MINUTES, rolls=rolls)
    served = outcome.get("served") is not False
    changes.append(LayerSettled(quest_id=quest_id, layer_id=layer_id, ending_id=ending_id, label=label, told=told,
                                band=band, failed=failed, served=served))
    pay, pay_lines = paid(simulation, quest, _s(outcome.get("pays")) or "full")
    changes += [*given_up, *finished(simulation, {**quest, "served": served}, served=served), *pay,
                *_effects(simulation, quest, outcome, cause, label)]
    return Settled(changes, [*lines, *([told] if told else []), *pay_lines], minutes=MINUTES, rolls=rolls)


def _given_up(simulation: Mapping[str, Any], ending: Mapping[str, Any]) -> list[StateChange]:
    """The things an ending parts with, out of the hero's hands: whichever way its check fell."""
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    rows = [spots.thing(simulation, _s(key)) for key in _l(ending.get("gives_up"))]
    return [ItemRemoved(item_id=_s(row.get("item_id") or row.get("id")), quantity=1, act="gave",
                        definition_id=definition_id_of(row)) for where, row in rows if where == "carried"]


def let_lie(simulation: Mapping[str, Any], quest_id: str, layer_id: str) -> Settled:
    """One question closed without an ending: a lost one, or an answered one nothing can be done about any more. What
    it does to the quest is judged after (``layer_steps.judged``)."""
    quest = L.quest_named(simulation, quest_id)
    layer = L.layer_named(quest, layer_id)
    if not layer or not L.can_let_lie(simulation, quest, layer):
        return _refused("That question isn't done with you yet." if layer else "There is no such question in your log.")
    line = _s(_d(layer.get("let_lie")).get("line")) or "You let it lie."
    return Settled([QuestionLetLie(quest_id=quest_id, layer_id=layer_id, question=_s(layer.get("question")), line=line)],
                   [line])


# -- going on ----------------------------------------------------------------------------------------------------------


def take_up(simulation: Mapping[str, Any], quest_id: str, layer_id: str = "") -> Settled:
    """What never added up under a layer, followed: the hero's own act, from the log's button, by asking somebody about
    it, or by searching where it points. The next question then opens. With no layer that can come of it, it says so and
    changes nothing."""
    from app.apps.rpg.rules.player.requests import no_room
    from app.apps.rpg.rules.quest.deeper import kept_short

    quest = L.quest_named(simulation, quest_id)
    ends = L.loose_ends(quest)
    layer = next((row for row in ends if not layer_id or _s(row.get("id")) == layer_id), {})
    if not layer or _s(quest.get("status")) not in {*L.RUNNING, "completed"} or kept_short(simulation):
        return _refused("There is nothing left there to look into.")
    if not L.leads_down(simulation, quest, layer):
        return Settled(lines=[NOBODY_KNOWS_MORE])
    changes: list[StateChange] = []
    if _s(quest.get("status")) != "active":
        full = no_room(simulation, quest)
        if full:
            return _refused(full)
        changes.append(QuestStatusChanged(quest_id=quest_id, status="active", by_log=True))
    changes.append(LooseEndTaken(quest_id=quest_id, layer_id=_s(layer.get("id"))))
    return Settled(changes, [] if L.later_layer(quest, layer) else [MEANS_TO_FIND_OUT])


def closed_by_world(quest: Mapping[str, Any]) -> list[StateChange]:
    """What the world's closing a layered quest does (an effect's ``closes``): one that never finished fails; one that
    has keeps what it settled, and what was left under it is closed, its loose ends gone."""
    quest_id = L.quest_id_of(quest)
    if not L.ever_finished(quest):
        return [QuestStatusChanged(quest_id=quest_id, status="failed")]
    ends: list[StateChange] = [LooseEndCold(quest_id=quest_id, layer_id=_s(layer.get("id")), by_world=True)
                               for layer in L.layers_of(quest)
                               if L.loose_state(layer) in {"shown", "taken"} and _s(layer.get("state")) not in L.STANDING]
    return [*ends, *(QuestionLetLie(quest_id=quest_id, layer_id=_s(layer.get("id")), question=_s(layer.get("question")),
                                    by_world=True)
                     for layer in L.layers_of(quest) if _s(layer.get("state")) in L.STANDING)]


__all__ = ["MEANS_TO_FIND_OUT", "MINUTES", "NOBODY_KNOWS_MORE", "Settled", "closed_by_world", "finished", "let_lie",
           "paid", "settle", "take_up"]
