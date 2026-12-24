"""What a turn did to the hero's deep quests (docs/rpg/design/deep-quests.md, sections 2, 7 and 8).

``layer_turn`` runs after the quests of steps: the hero's killing of somebody a question needed is kept with it, a clue
somebody told is found, and then every question is judged against the campaign as the turn leaves it: opened, answered,
lost or back, and the quest finished or failed once everything in it was let lie. ``bottoms`` runs after the turn's last
change to a quest and says, once in a quest's life, that nothing is left in it and nothing more can come. Both are
worked out from the document, so what a background job or a later step changed is found by the next turn. Pure.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, quest_layers as _rows
from app.apps.rpg.foundation.state.changes import (
    ClueFound,
    ClueLost,
    KnowledgeShared,
    LooseEndCold,
    PersonFinished,
    QuestBottomReached,
    QuestionAnswered,
    QuestionLost,
    QuestionOpened,
    QuestStatusChanged,
    StateChange,
)
from app.apps.rpg.rules.quest import layers as L, spots
from app.apps.rpg.rules.quest.deeper import exhausted, grows_by_writing, kept_short, may_write, written_here
from app.apps.rpg.rules.quest.progress import QuestNotice, giver_failed

CLUE_FACT = "told:"  # a clue as something a person knows


def clue_fact(quest_id: str, layer_id: str, clue_id: str) -> str:
    """The id of a clue as a fact somebody knows. It reaches the player on what that person asks for it, before the
    clue is found, so it says nothing of the quest, the layer or the clue (section 6)."""
    named = "|".join((quest_id, layer_id, clue_id)).encode()
    return f"{CLUE_FACT}{hashlib.sha256(named).hexdigest()[:16]}"


def clue_named(simulation: Mapping[str, Any], fact_id: str) -> tuple[str, str, str] | None:
    """The quest, layer and clue a fact's id is of, when it is a clue's."""
    if not fact_id.startswith(CLUE_FACT):
        return None
    ids = ((L.quest_id_of(quest), _s(layer.get("id")), _s(clue.get("id"))) for quest in L.quests(simulation)
           if L.layered(quest) for layer in L.layers_of(quest) for clue in L.clues_of(layer))
    return next((named for named in ids if clue_fact(*named) == fact_id), None)


def _title(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("title")) or L.quest_id_of(quest)


def clue_met(quest: Mapping[str, Any], layer: Mapping[str, Any], clue: Mapping[str, Any], *, said_by: str = "",
             from_id: str = "", at: str = "", shown: bool = False) -> tuple[ClueFound, QuestNotice]:
    """A clue the hero comes on, and what the log says of it. ``at``: the place it lies at from now on, when it is a
    thing. ``shown``: the act that found it tells it in full, so the notice doesn't tell it again."""
    given = {key: value for key, value in _d(clue.get("gives")).items()}
    log = _s(clue.get("log")) or _s(clue.get("line"))
    return (ClueFound(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), clue_id=_s(clue.get("id")), line=log,
                      said_by=said_by or _s(clue.get("said_by")), from_id=from_id, gives=given, at=at if given else ""),
            QuestNotice(f"{_title(quest)}: {'you make a note of it.' if shown else log}"))


# -- the turn ----------------------------------------------------------------------------------------------------------


def _told(simulation: Mapping[str, Any], applied: Sequence[StateChange], whom: Any = None
          ) -> tuple[list[StateChange], list[str]]:
    """The clues people told the hero this turn, or handed over for what they asked."""
    changes: list[StateChange] = _handed_over(simulation, applied, whom)
    lines: list[str] = []
    seen: set[str] = set()
    for shared in [*applied, *changes]:
        if not isinstance(shared, KnowledgeShared) or shared.fact_id in seen:
            continue
        seen.add(shared.fact_id)
        quest_id, layer_id, clue_id = clue_named(simulation, shared.fact_id) or ("", "", "")
        quest = L.quest_named(simulation, quest_id)
        layer = L.layer_named(quest, layer_id)
        clue = next((row for row in L.clues_of(layer) if clue_id and _s(row.get("id")) == clue_id), {})
        if clue and not _s(layer.get("state")) and _taken_above(quest, layer):  # the line that asked it was answered
            question = _s(layer.get("question"))
            if not any(isinstance(row, QuestionOpened) and row.layer_id == layer_id for row in changes):
                changes.append(QuestionOpened(quest_id=quest_id, layer_id=layer_id, question=question))
                lines.append(QuestNotice(f"{_title(quest)}: {question}"))
        elif not _s(layer.get("state")):
            continue
        if clue and not L.found(clue):
            change, line = clue_met(quest, layer, clue, said_by=shared.npc_id, from_id=shared.npc_id)
            changes.append(change)
            lines.append(line)
    return changes, lines


def _handed_over(simulation: Mapping[str, Any], applied: Sequence[StateChange], whom: Any = None) -> list[StateChange]:
    """What a person asked a price for and the turn met, when it is a thing: it changes hands at once. A hero who had
    paid for a reel was told that they had only to ask for it, and stood there without it. What somebody only knows is
    told on the next line, as ever."""
    from app.apps.rpg.rules.dialogue import asks

    shared: list[StateChange] = []
    for ask_id in asks.met_by(simulation, applied, whom):
        row = asks.ask(simulation, ask_id)
        fact_id = _s(row.get("subject")) if row.get("kind") == "fact" else ""
        quest_id, layer_id, clue_id = clue_named(simulation, fact_id) or ("", "", "")
        layer = L.layer_named(L.quest_named(simulation, quest_id), layer_id)
        if any(_s(clue.get("id")) == clue_id and _d(clue.get("gives")) and not L.found(clue) and _s(layer.get("state"))
               for clue in L.clues_of(layer)):
            shared.append(KnowledgeShared(npc_id=_s(row.get("npc_id")), fact_id=fact_id))
    return shared


def _taken_above(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    layers = L.layers_of(quest)
    return any(L.loose_state(above) == "taken" and _s(below.get("id")) == _s(layer.get("id"))
               for above, below in zip(layers, layers[1:]))


def _here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules import routines

    return routines.hero_location(simulation)


def _at_hand(simulation: Mapping[str, Any], layer: Mapping[str, Any]) -> Iterator[tuple[dict[str, Any], str]]:
    """The clues of an open question that being where the hero is, having what they carry, or what they knew already is
    enough to find."""
    here = _here(simulation)
    for clue in L.clues_of(layer):
        for source in () if L.found(clue) or L.put_away(layer, clue) else map(_d, _l(clue.get("sources"))):
            way, source_id = _s(source.get("way")), _s(source.get("id"))
            if way == "known":
                yield clue, _s(source.get("from"))
                break
            if (way == "reach" and source_id == here) or (
                    way == "hold" and spots.thing(simulation, source_id)[0] == "carried"):
                yield clue, source_id
                break


def _names(simulation: Mapping[str, Any], layer: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a question or one of its endings needs somebody, or what they carry about with them."""
    theirs = {npc_id, *(_s(spot.get("id")) for _, spot in spots.every_spot(simulation) if _s(spot.get("with")) == npc_id)}
    if any(_s(_d(source).get("id")) in theirs for clue in L.clues_of(layer) for source in _l(clue.get("sources"))):
        return True
    if any(_s(clue.get("proof")) == npc_id for clue in L.clues_of(layer)):
        return True
    return any(npc_id in [*map(_s, _l(needs.get("people"))), *map(_s, _l(needs.get("here")))]
               for needs in (_d(ending.get("needs")) for ending in L.endings_of(layer)))


def _killed(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> list[StateChange]:
    """The people the hero finished this turn, kept with every question that needs them: whose act a loss was is read
    from it (section 8)."""
    return [ClueLost(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), source_id=change.npc_id, act="killed",
                     by_hero=True, name=change.name)
            for change in applied if isinstance(change, PersonFinished)
            for quest in L.quests(simulation) if L.layered(quest)
            for layer in L.layers_of(quest)
            if change.npc_id not in _d(layer.get("gone")) and _names(simulation, layer, change.npc_id)]


class _Working:
    """A quest's row as the turn's own changes leave it, each applied as the reducer will."""

    def __init__(self, simulation: Mapping[str, Any], quest: dict[str, Any]):
        self.simulation, self.quest = simulation, quest
        self.changes: list[StateChange] = []
        self.lines: list[str] = []

    def add(self, change: StateChange, line: str = "") -> None:
        self.quest = _rows.apply(self.quest, change, minute=0, turn=0)
        self.changes.append(change)
        if line:
            self.lines.append(QuestNotice(f"{_title(self.quest)}: {line}"))


def _judge(work: _Working) -> bool:
    """One change that follows from how the quest stands now, made; whether there was one."""
    quest, simulation = work.quest, work.simulation
    quest_id, layers = L.quest_id_of(quest), L.layers_of(quest)
    for at, layer in enumerate(layers):
        layer_id, state, question = _s(layer.get("id")), _s(layer.get("state")), _s(layer.get("question"))
        if not state:
            above = L.loose_state(layers[at - 1]) if at else ""
            if above == "taken" or (not at and _s(quest.get("status")) == "active"):
                work.add(QuestionOpened(quest_id=quest_id, layer_id=layer_id, question=question), question)
                return True
            break
        at_hand = next(_at_hand(simulation, layer), None) if state != L.CLOSED else None
        if at_hand:
            clue, source_id = at_hand
            met, line = clue_met(quest, layer, clue, from_id=source_id, at=_here(simulation))
            work.add(met)
            work.lines.append(line)
            return True
        if state in {L.OPEN, L.LOST}:
            if L.answered(quest, layer):
                loose = "" if kept_short(simulation) else _s(_d(layer.get("loose_end")).get("line"))
                work.add(QuestionAnswered(quest_id=quest_id, layer_id=layer_id, question=question, loose_end=loose),
                         _s(layer.get("answer")))
                if loose:
                    work.lines.append(loose)
                return True
            can = L.answerable(simulation, quest, layer)
            if can is (state == L.LOST):
                work.add(QuestionLost(quest_id=quest_id, layer_id=layer_id, question=question, back=can),
                         f"it can be found out after all. {question}" if can else
                         f"nobody and nothing is left that could answer it. {question}")
                return True
        if L.loose_state(layer) == "taken" and at + 1 == len(layers) and not may_write(simulation, quest, layer):
            work.add(LooseEndCold(quest_id=quest_id, layer_id=layer_id), "nobody you've found knows more.")
            return True
    return False


_DID = {"killed": "You killed {}", "sold": "You sold {}", "gave": "You gave away {}", "used": "You used up {}",
        "destroyed": "You destroyed {}"}


def _blame(simulation: Mapping[str, Any], quest: Mapping[str, Any],
           blamed: list[tuple[dict[str, Any], str, dict[str, Any]]]) -> str:
    """Which act of the hero's lost it, and never what the lost source would have told."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    acts = []
    for _, key, act in blamed:
        name = _s(_d(people.get(key)).get("name")) or _s(act.get("name")) or "something it needed"
        acts.append(_DID[_s(act.get("act"))].format(name))
    layer = blamed[0][0]
    after = _s(_d(layer.get("let_lie")).get("without")) or (
        "nothing could be done about it after that" if L.answered(quest, layer) else
        "after that nobody could answer it")
    return f"{', and '.join([acts[0], *(act[0].lower() + act[1:] for act in acts[1:])])}, and {after}."


def _concluded(work: _Working) -> tuple[list[StateChange], list[str]]:
    """A quest with nothing left standing and no ending ever taken: it pays half, or it has failed when the hero's own
    act made the difference (section 8)."""
    from app.apps.rpg.rules.quest.settling import finished, paid

    quest, simulation = work.quest, work.simulation
    if (_s(quest.get("status")) not in L.RUNNING or quest.get("finished") is True or L.standing(quest)
            or not _s(_d(L.layers_of(quest)[0]).get("state"))):
        return [], []
    blamed = L.blamed(simulation, quest)
    if blamed:
        return ([QuestStatusChanged(quest_id=L.quest_id_of(quest), status="failed"),
                 *giver_failed(simulation, quest, "failed")],
                [f"{_title(quest)} has failed.", _blame(simulation, quest, blamed)])
    pay, said = paid(simulation, quest, "half")
    return ([*finished(simulation, quest, served=True), *pay],
            [QuestNotice(" ".join([f"{_title(quest)}: you did what could be done.", *said]))])


def judged(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Every layered quest's questions, as the campaign stands now."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for quest in L.layered_quests(simulation):
        work = _Working(simulation, quest)
        while _judge(work):
            pass
        ended, said = _concluded(work)
        changes += [*work.changes, *ended]
        lines += [*work.lines, *said]
    return changes, lines


def layer_turn(simulation: Mapping[str, Any], applied: Sequence[StateChange], whom: Any = None
               ) -> tuple[list[StateChange], list[str]]:
    """What the turn did to the hero's deep quests, before they are judged: see ``judged``. ``whom``: whom each person
    took the hero for."""
    found, lines = _told(simulation, applied, whom)
    return [*_killed(simulation, applied), *found], lines


# -- the bottom --------------------------------------------------------------------------------------------------------


def _bottom(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Why nothing more can come of a quest ("" while something can)."""
    if quest.get("bottom") or _s(quest.get("status")) != "completed" or L.standing(quest):
        return ""
    opened = [layer for layer in L.layers_of(quest) if _s(layer.get("state"))]
    if not opened:
        return ""
    last = opened[-1]
    loose = L.loose_state(last)
    if loose == "gone":
        return "closed"
    if loose == "cold":
        return "cold"
    if not loose:  # let lie without an answer: no loose end ever came of it
        return "let_lie" if last.get("let_lie_at") is not None else "last"
    if L.later_layer(quest, last) or kept_short(simulation):  # the player can change that back
        return ""
    if len(L.layers_of(quest)) >= _rows.MOST_LAYERS:
        return "fourth"
    if not grows_by_writing(quest):
        return "last"
    return "" if written_here(simulation) and not exhausted(quest, last) else "cold"


def bottoms(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The quests that reached their bottom, each said once in its life (section 7). It is told to no one."""
    return [QuestBottomReached(quest_id=L.quest_id_of(quest), reason=reason)  # type: ignore[arg-type]
            for quest in L.layered_quests(simulation) if (reason := _bottom(simulation, quest))], []


__all__ = ["CLUE_FACT", "bottoms", "clue_fact", "clue_met", "clue_named", "judged", "layer_turn"]
