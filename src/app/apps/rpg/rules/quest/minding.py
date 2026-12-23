"""Who minds the hero asking, and what they do about it (docs/rpg/design/deep-quests.md, section 2, People push back).

A layer names at most one person with something to lose (``minds``: ``npc``, ``moves``, ``aside``, ``until``): what they
may do, in order, and never more than two things. A move: ``id``, ``do`` (warn, offer, threaten, away, destroy),
``line`` (the mark: what the hero sees or hears of it), ``at`` (the place its mark is seen), ``whom`` (who is warned),
``silver`` (what is offered), ``takes`` (the spot or thing put away) and ``sets`` (the facts it leaves behind; the
world's own ``fact_effects`` say who has moved for it). ``until`` is the clue that ends it: the one they told
themselves.

They act once they could know: they were asked, or stood by, or somebody who was told them (``rules/social/telling.py``
carries it). The first move answers the asking, the second the hero's asking on after it. An offer or a threat is made
face to face, and to the hero alone: who takes them for somebody else lets it wait, and what somebody was asked by a
guise isn't the hero's asking (stealth-and-intrigue.md, 7). The rest is done when the hero is away from it, and its mark
is there when they come back. Nothing they do may leave a question without an answer: the code works that out before the
act, and an act it refuses isn't done. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    CheckResolved,
    KnowledgeShared,
    MarkSeen,
    OfferMoved,
    PurseChanged,
    PushedBack,
    QuestionHeard,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.foundation.state.quest_layers import asked_word, last_push
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.rules import later
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.quest import layers as L, spots
from app.apps.rpg.rules.quest.layer_steps import clue_named
from app.apps.rpg.rules.quest.progress import QuestNotice

AWAY_MINUTES = 60  # what is done behind the hero's back takes an hour from the asking
THREAT_REGARD = -10
BROKEN_REGARD = -15  # their coin taken, and asked on
FACE_TO_FACE = frozenset({"offer", "threaten"})
Pushed = tuple[list[StateChange], list[str]]


def minder(layer: Mapping[str, Any]) -> dict[str, Any]:
    """Who minds a layer's question, with what they may do; {} when nobody does."""
    return _d(next(iter(_l(layer.get("minds"))), None))


def _moves(layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(move) for move in _l(minder(layer).get("moves"))]


def _done(layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(layer.get("pushed"))]


def _move(layer: Mapping[str, Any], move_id: str) -> dict[str, Any]:
    return next((move for move in _moves(layer) if _s(move.get("id")) == move_id), {})


def _present(simulation: Mapping[str, Any]) -> tuple[str, list[str]]:
    from app.apps.rpg.rules import routines

    return routines.present_now(simulation)


def _clock(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return int(routines.clock(simulation))


# -- who knows the hero asks -------------------------------------------------------------------------------------------


def heard(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
          *npc_ids: str) -> list[StateChange]:
    """The question asked in front of people: those named, and whoever minds it when they stand by."""
    from app.apps.rpg.rules.intrigue.quests import takes_for_another

    if _s(layer.get("state")) not in L.STANDING:
        return []
    minds = _s(minder(layer).get("npc"))
    those = dict.fromkeys([*filter(None, npc_ids), *([minds] if minds and minds in _present(simulation)[1] else [])])
    those = [npc for npc in those if not takes_for_another(simulation, npc)]
    return [QuestionHeard(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), npc_ids=tuple(those))] if those else []


def _overheard(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> list[StateChange]:
    """The asking the turn's own changes show: a clue somebody told, and a search of one of a question's spots gone
    wrong in front of people."""
    known = {(change.quest_id, change.layer_id) for change in applied if isinstance(change, QuestionHeard)}
    out: list[StateChange] = []
    for change in applied:
        told: list[tuple[str, str, list[str]]] = []
        if isinstance(change, KnowledgeShared):
            named = clue_named(simulation, change.fact_id)
            told = [(named[0], named[1], [change.npc_id])] if named else []
        elif isinstance(change, CheckResolved) and change.band == "failure" and change.target_id:
            told = [(L.quest_id_of(quest), _s(layer.get("id")), _present(simulation)[1])
                    for quest in L.layered_quests(simulation) for layer in L.layers_of(quest)
                    if any(_s(_d(source).get("id")) == change.target_id for clue in L.clues_of(layer)
                           for source in _l(clue.get("sources")))]
        for quest_id, layer_id, npc_ids in told:
            quest = L.quest_named(simulation, quest_id)
            if (quest_id, layer_id) not in known:
                known.add((quest_id, layer_id))
                out += heard(simulation, quest, L.layer_named(quest, layer_id), *npc_ids)
    return out


def words(simulation: Mapping[str, Any], teller: str) -> list[dict[str, Any]]:
    """The hero's asking as something ``teller`` could pass on: every standing question they were asked, or heard
    asked, since whoever minds it last did anything."""
    return [{"about": asked_word(L.quest_id_of(quest), layer), "what": "asked", "subject": "hero", "need": 1,
             "knows": ["name"], "sure": "saw"}
            for quest in L.layered_quests(simulation) for layer in L.layers_of(quest)
            if minder(layer) and _s(layer.get("state")) in L.STANDING
            and int(_d(layer.get("asked")).get(teller, -1)) > last_push(layer)]


def word_stands(simulation: Mapping[str, Any], about: str) -> bool:
    """Whether word of the hero's asking is still about anything."""
    return any(asked_word(L.quest_id_of(quest), layer) == about and _s(layer.get("state")) in L.STANDING
               for quest in L.layered_quests(simulation) for layer in L.layers_of(quest))


def _knows_since(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> int | None:
    """The minute whoever minds came to know the hero asks (on, after what they did last); None while they don't. What
    they were told by others is old enough by the time it reaches them."""
    from app.apps.rpg.rules.social.telling import heard_by

    npc = _s(minder(layer).get("npc"))
    asked = int(_d(layer.get("asked")).get(npc, -1))
    if asked > last_push(layer):
        return asked
    about = asked_word(L.quest_id_of(quest), layer)
    return 0 if any(_s(row.get("about")) == about for row in heard_by(simulation, npc)) else None


# -- what they may do --------------------------------------------------------------------------------------------------


def _lost_with(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any], takes: str
               ) -> list[str]:
    """The clues of a layer not found yet that could still be, and couldn't without what is taken."""
    now, after = L.Reach(simulation), L.Reach(simulation, lost=takes)
    return [_s(clue.get("id")) for clue in L.clues_of(layer)
            if not L.found(clue) and now.clue(quest, layer, clue) and not after.clue(quest, layer, clue)]


def _took_before(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """Whether an act of whoever minds has already cost a layer one of its clues."""
    taken = {_s(_move(other, _s(row.get("move"))).get("takes")) for other in L.layers_of(quest) for row in _done(other)
             if row.get("act") == "destroy"}
    return any(not L.found(clue) and taken & {_s(_d(clue.get("gives")).get("clue")),
                                              *(_s(_d(source).get("id")) for source in _l(clue.get("sources")))}
               for clue in L.clues_of(layer))


def spared(simulation: Mapping[str, Any], takes: str) -> bool:
    """Whether what is taken may go: the hero doesn't hold it, nor the law for them, nor a member they lent it to, no layer
    loses more than one clue in all, and every question that has an answer, and every one with a way to settle it, keeps it."""
    where, thing = spots.thing(simulation, takes)
    if where in spots.KEPT or (_s(thing.get("spot")) and spots.spot_named(simulation, _s(thing.get("spot")))[1] == {}):
        return False
    for quest in L.quests(simulation):
        for layer in L.layers_of(quest):
            if _s(layer.get("state")) in {L.SETTLED, L.CLOSED}:
                continue
            lost = _lost_with(simulation, quest, layer, takes)
            if len(lost) > 1 or (lost and _took_before(quest, layer)):
                return False
            if (not L.answered(quest, layer) and L.answerable(simulation, quest, layer)
                    and not L.answerable(simulation, quest, layer, lost=takes)):
                return False
            ways = [ending for ending in L.endings_of(layer) if L.possible(simulation, quest, layer, ending)]
            if ways and not any(L.possible(simulation, quest, layer, ending, lost=takes) for ending in ways):
                return False
    return True


def _place_of(simulation: Mapping[str, Any], takes: str) -> str:
    """The place what is taken is at; "" for what somebody carries about with them, or what isn't lying anywhere yet."""
    place, spot = spots.spot_named(simulation, takes)
    if spot:
        return "" if _s(spot.get("with")) else place
    place, thing = spots.thing(simulation, takes)
    kept = spots.spot_named(simulation, _s(thing.get("spot")))[1]
    return "" if _s(kept.get("with")) else place


def _seen_here(simulation: Mapping[str, Any], npc: str, move: Mapping[str, Any]) -> bool:
    """Whether the hero is where a move's mark is: its own place, or by those it was done by and to."""
    here, present = _present(simulation)
    at = _s(move.get("at"))
    return here == at if at else bool({npc, _s(move.get("whom"))} & set(present))


def _can(simulation: Mapping[str, Any], npc: str, move: Mapping[str, Any], since: int) -> bool:
    """Whether a move can be made now."""
    here, present = _present(simulation)
    act = _s(move.get("do"))
    if act in FACE_TO_FACE:
        return npc in present and _d(_sections.combat_state_of(simulation)).get("active") is not True
    if npc in present or _clock(simulation) - since < AWAY_MINUTES or _seen_here(simulation, npc, move):
        return False
    if act == "warn":
        return not L.out_of_world(simulation, _s(move.get("whom")))
    if act == "destroy":
        takes = _s(move.get("takes"))
        return _place_of(simulation, takes) != here and L.Reach(simulation).person(npc) and _still(simulation, takes) \
            and spared(simulation, takes)
    return True


def _still(simulation: Mapping[str, Any], takes: str) -> bool:
    """Whether there is anything left to take: a spot standing, a thing lying somewhere, or one nobody has found."""
    if spots.spot_named(simulation, takes)[1]:
        return True
    return any(L.Reach(simulation).thing(quest, takes) for quest in L.quests(simulation) if L.layered(quest))


def _calmed(layer: Mapping[str, Any]) -> bool:
    """Whether whoever minds has told the hero themselves, and does nothing more about it."""
    until = _s(minder(layer).get("until"))
    return any(L.found(clue) for clue in L.clues_of(layer) if until and _s(clue.get("id")) == until)


def _facts(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any], move: Mapping[str, Any]) -> list[StateChange]:
    cause = "|".join((L.quest_id_of(quest), _s(layer.get("id")), _s(move.get("id"))))
    rows = [row for row in map(_d, _l(move.get("sets"))) if _s(row.get("fact")) and "value" in row]
    return later.sort_rows(simulation, rows, source=cause, known=False)[0]


def _name(simulation: Mapping[str, Any], npc: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc)).get("name")) or npc


def _notice(quest: Mapping[str, Any], line: str) -> str:
    return QuestNotice(f"{_s(quest.get('title')) or L.quest_id_of(quest)}: {line}")


def _next(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
          whom: Reading | None) -> Pushed:
    """What whoever minds a question does about it this turn, when it is time for it."""
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.intrigue.quests import takes_for_another

    who, done = minder(layer), _done(layer)
    npc, waiting = _s(who.get("npc")), _moves(layer)[len(done):]
    if (not waiting or _s(layer.get("state")) not in {L.OPEN, L.ANSWERED} or _calmed(layer)
            or L.out_of_world(simulation, npc)):
        return [], []
    since = _knows_since(simulation, quest, layer)
    if since is None or not _can(simulation, npc, waiting[0], since):
        return [], []
    move = waiting[0]
    ids = {"quest_id": L.quest_id_of(quest), "layer_id": _s(layer.get("id")), "move_id": _s(move.get("id"))}
    act = _s(move.get("do"))
    if act in FACE_TO_FACE and takes_for_another(simulation, npc, whom):
        return [], []
    changes: list[StateChange] = [PushedBack(**ids, npc_id=npc, act=act, takes=_s(move.get("takes")),  # type: ignore[arg-type]
                                             whom=_s(move.get("whom"))), *_facts(simulation, quest, layer, move)]
    if act not in FACE_TO_FACE:
        return changes, []
    changes[:0] = show_first(simulation, npc, whom)
    changes.append(MarkSeen(**ids, line=_s(move.get("line"))))
    if act == "threaten":
        changes.append(RegardChanged(npc_id=npc, name=_name(simulation, npc), delta=THREAT_REGARD, reason=f"minds:{ids['quest_id']}"))
    return changes, [_notice(quest, _s(move.get("line")))]


def _come_upon(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> Pushed:
    """The marks of what was done behind the hero's back, seen where the hero is now."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for row in _done(layer):
        move = _move(layer, _s(row.get("move")))
        if row.get("seen") is not None or not _seen_here(simulation, _s(row.get("npc")), move):
            continue
        changes.append(MarkSeen(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), move_id=_s(move.get("id")),
                                line=_s(move.get("line"))))
        lines.append(_notice(quest, _s(move.get("line"))))
    return changes, lines


def _broken(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> list[StateChange]:
    """An offer taken, and the one who made it asked on: they know what the hero's word is worth, once."""
    npc = _s(minder(layer).get("npc"))
    return [change for row in _done(layer) if row.get("offer") == "taken"
            and int(_d(layer.get("asked")).get(npc, -1)) > int(row.get("offer_at") or 0)
            for change in (OfferMoved(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")),
                                      move_id=_s(row.get("move")), state="broken"),
                           RegardChanged(npc_id=npc, name=_name(simulation, npc), delta=BROKEN_REGARD,
                                         reason=f"minds:{L.quest_id_of(quest)}"))]


def minding(simulation: Mapping[str, Any], applied: Sequence[StateChange], whom: Reading | None = None) -> Pushed:
    """The turn's asking as people heard it, what whoever minds does about it, and the marks the hero comes on. While
    a quest is finished or set aside nobody starts anything new; a mark left before is there all the same."""
    changes = _overheard(simulation, applied)  # what they make of it starts with the next turn
    lines: list[str] = []
    for quest in L.layered_quests(simulation):
        for layer in L.layers_of(quest):
            if not _s(layer.get("state")) or not minder(layer):
                continue
            made, said = _come_upon(simulation, quest, layer)
            changes += made
            lines += said
            if _s(quest.get("status")) != "active":
                continue
            changes += _broken(simulation, quest, layer)
            pushed, said = _next(simulation, quest, layer, whom)
            changes += pushed
            lines += said
    return changes, lines


# -- the hero's side of it ---------------------------------------------------------------------------------------------


def offers(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The coin offered for leaving a question alone that the hero can still take: whoever offers it is here."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    npc = _s(minder(layer).get("npc"))
    if (_s(quest.get("status")) != "active" or _s(layer.get("state")) not in L.STANDING
            or npc not in _present(simulation)[1] or only_knows(simulation, npc)):
        return []
    return [_move(layer, _s(row.get("move"))) for row in _done(layer)
            if row.get("act") == "offer" and row.get("seen") is not None and not row.get("offer")]


def _coin(move: Mapping[str, Any]) -> int:
    return copper_in({"silver": int(move.get("silver") or 0)})


def offer_label(simulation: Mapping[str, Any], layer: Mapping[str, Any], move: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.economy.trade import coins

    return f"Take {coins(_coin(move), simulation)} from {_name(simulation, _s(minder(layer).get('npc')))} to leave it alone"


def take(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]
         ) -> tuple[list[StateChange], list[str]]:
    """The offer taken: the coin changes hands. The question stays where it is, for the hero to leave alone or not."""
    from app.apps.rpg.rules.economy.trade import coins

    move = next(iter(offers(simulation, quest, layer)), None)
    if move is None:
        return [], []
    npc = _s(minder(layer).get("npc"))
    return ([OfferMoved(quest_id=L.quest_id_of(quest), layer_id=_s(layer.get("id")), move_id=_s(move.get("id"))),
             PurseChanged(delta_copper=_coin(move), reason="an offer taken", counterparty=npc)],
            [f"You take {coins(_coin(move), simulation)} from {_name(simulation, npc)}. They take it that you'll leave it "
             "alone."])


def aside(layer: Mapping[str, Any], npc_id: str) -> str:
    """What whoever minds says instead of an answer, once they have done something about the asking."""
    who = minder(layer)
    return _s(who.get("aside")) if _s(who.get("npc")) == npc_id and _done(layer) else ""


def wary(simulation: Mapping[str, Any], npc_id: str) -> set[tuple[str, str]]:
    """The questions somebody was warned not to talk about: (quest, layer)."""
    return {(L.quest_id_of(quest), _s(layer.get("id"))) for quest in L.quests(simulation) for layer in L.layers_of(quest)
            if any(row.get("act") == "warn" and row.get("whom") == npc_id for row in _done(layer))}


__all__ = ["AWAY_MINUTES", "BROKEN_REGARD", "THREAT_REGARD", "aside", "heard", "minder", "minding", "offer_label",
           "offers", "spared", "take", "wary", "word_stands", "words"]
