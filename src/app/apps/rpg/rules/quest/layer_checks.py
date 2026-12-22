"""Whether a deep quest's layers can be played as written (docs/rpg/design/deep-quests.md, sections 2, 5 and 9).

The checks code can make, the same for an author's layers when a world is published and for a layer a model wrote:
every name is of something there is, every part of every answer can be learned from more than one person or spot, and
every ending can be reached and does something. Whether a clue really shows the part it lists is a person's judgement,
so each says why. Pure: it reads the rows and names what is wrong, "" of nothing.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.quest_layers import MOST_LAYERS, layers_of
from app.apps.rpg.rules import later
from app.apps.rpg.rules.player.tree import CHECK_KINDS
from app.apps.rpg.rules.quest.arrival import _reward_xp

FEWEST_PARTS, MOST_PARTS = 2, 4
MOST_CLUES = 10
MOST_ENDINGS = 6
MOST_MOVES = 2
ACTS = frozenset({"warn", "offer", "threaten", "away", "destroy"})
WAYS = {"person": frozenset({"talk"}), "spot": frozenset({"search"}), "thing": frozenset({"look", "hold"}),
        "place": frozenset({"notice", "reach"}),
        "known": frozenset({"known"})}  # something the hero learned before its question was asked, word for word
SHARES = frozenset({"freely", "when_trusted", "for_price", "never"})
PAYS = frozenset({"full", "experience", "none"})
EFFECTS = frozenset({"regard", "learns", "forgets", "remembers"})
_ID = re.compile(r"^[a-z0-9][a-z0-9:_-]{0,79}$")


@dataclass(frozen=True)
class Known:
    """What there is for a quest's layers to name: people and places by id, the spots, and the things a clue is in."""

    people: frozenset[str] = frozenset()
    places: frozenset[str] = frozenset()
    spots: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    things: Mapping[str, str] = field(default_factory=dict)  # a thing's key: the spot it lies in ("" in the open)
    learned: frozenset[str] = frozenset()  # what the hero knows already: only a layer written in play has any


def spots_and_things(places: Iterable[Mapping[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The spots of a world's places, and the things with a clue in them that lie there, as an author wrote them."""
    spots: dict[str, dict[str, Any]] = {}
    things: dict[str, str] = {}
    for place in places:
        for spot in map(_d, _l(place.get("spots"))):
            spots[_s(spot.get("id"))] = spot
            things |= {_s(_d(row).get("clue")): _s(spot.get("id")) for row in _l(spot.get("things")) if _s(_d(row).get("clue"))}
    return spots, things


def spot_problems(place_id: str, rows: Any, known: Known) -> list[str]:
    """What is wrong with one place's spots, as an author wrote them."""
    found: list[str] = []
    seen: set[str] = set()
    for spot in map(_d, _l(rows)):
        spot_id = _s(spot.get("id"))
        if not _ID.match(spot_id) or spot_id in seen:
            found.append(f"{place_id}: a spot needs an id of its own, not {spot_id!r}")
            continue
        seen.add(spot_id)
        if not _s(spot.get("name")):
            found.append(f"{spot_id}: a spot needs a name")
        difficulty = spot.get("check_difficulty")
        if not isinstance(difficulty, int) or isinstance(difficulty, bool) or not 1 <= difficulty <= 30:
            found.append(f"{spot_id}: how hard it is to search is a number from 1 to 30")
        found += [f"{spot_id}: nobody is called {_s(spot[key])}" for key in ("owner", "with")
                  if _s(spot.get(key)) and _s(spot[key]) not in known.people]
        for thing in map(_d, _l(spot.get("things"))):
            found += _thing_problems(spot_id, thing)
    return found


def _thing_problems(where: str, row: Mapping[str, Any]) -> list[str]:
    key, item_id = _s(row.get("clue")), _s(row.get("item_id") or row.get("id"))
    found = [] if _s(row.get("name")) and item_id else [f"{where}: a thing needs a name and an id"]
    if key and not _ID.match(key):
        found.append(f"{where}: {key!r} is no key for a thing")
    if key and "clue" in item_id:  # a thing's id is sent to the player, and must not say that something is in it
        found.append(f"{where}: {item_id} says in its id that a clue is in it")
    return found


class _Quest:
    """The layers of one quest, and what each of their clues hangs on."""

    def __init__(self, quest: Mapping[str, Any], known: Known):
        self.quest, self.known, self.layers = quest, known, layers_of(quest)
        self.clues = [(n, layer, _d(clue)) for n, layer in enumerate(self.layers) for clue in _l(layer.get("clues"))]
        self.givers: dict[str, list[dict[str, Any]]] = {}
        for _, _, clue in self.clues:
            if key := _s(_d(clue.get("gives")).get("clue")):
                self.givers.setdefault(key, []).append(clue)

    def things(self) -> set[str]:
        return {*self.known.things, *self.givers}

    def lost_with(self, layer: Mapping[str, Any], takes: str) -> list[Any]:
        """The clues of a layer that nobody could find any more with a spot or a thing gone."""
        return [clue for clue in _l(layer.get("clues"))
                if _s(_d(_d(clue).get("gives")).get("clue")) == takes or not self.can_come(_d(clue), takes)]

    def can_come(self, clue: Mapping[str, Any], without: str = "", through: frozenset[str] = frozenset()) -> bool:
        """Whether a clue can be found with one person or spot (``without``) gone."""
        return any(self._source(_d(source), without, through) for source in _l(clue.get("sources")))

    def _source(self, source: Mapping[str, Any], without: str, through: frozenset[str]) -> bool:
        kind, source_id = _s(source.get("kind")), _s(source.get("id"))
        if not source_id or source_id == without:
            return False
        if kind == "person":  # one who would never tell, and whom nothing opens, is nobody's source
            return source_id in self.known.people and (_s(source.get("shares")) != "never" or bool(_d(source.get("opens"))))
        if kind == "spot":
            spot = self.known.spots.get(source_id)
            return spot is not None and (not without or _s(spot.get("with")) != without)
        if kind in {"place", "known"}:
            return source_id in (self.known.places if kind == "place" else self.known.learned)
        if kind != "thing" or source_id in through:
            return False
        if source_id in self.known.things:
            lies_in = self.known.things[source_id]
            return not lies_in or self._source({"kind": "spot", "id": lies_in}, without, through)
        return any(self.can_come(clue, without, through | {source_id}) for clue in self.givers.get(source_id, ()))

    def holders(self) -> set[str]:
        """Everybody and every spot that a clue could hang on."""
        out = {_s(_d(source).get("id")) for _, _, clue in self.clues for source in _l(clue.get("sources"))
               if _s(_d(source).get("kind")) in {"person", "spot", "place"}}
        out |= set(self.known.things.values())
        out |= {_s(spot.get("with")) for spot in self.known.spots.values()}
        return out - {""}

    def showing(self, at: int, part: str) -> Iterator[Mapping[str, Any]]:
        """The true clues that show one part of a layer's answer, by the time its question is asked."""
        layer_id = _s(self.layers[at].get("id"))
        for n, _, clue in self.clues:
            if clue.get("false") is True or n > at:
                continue
            if part in (_d(clue.get("shows")) if n == at else _d(_d(clue.get("also_shows")).get(layer_id))):
                yield clue


def layer_problems(quest: Mapping[str, Any], known: Known) -> list[str]:
    """What is wrong with a quest's layers; [] when they can be played."""
    of = _Quest(quest, known)
    found: list[str] = []
    if len(of.layers) != len(_l(quest.get("layers"))) or not 1 <= len(of.layers) <= MOST_LAYERS:
        return [f"a quest has 1 to {MOST_LAYERS} layers"]
    if _l(quest.get("steps")):
        found.append("a quest has steps or layers, not both")
    if not _reward_xp(quest):
        found.append("a quest with layers names the experience it pays")
    ids = [_s(layer.get("id")) for layer in of.layers]
    found += [f"{layer_id!r} is no layer's id of its own" for layer_id in ids
              if not _ID.match(layer_id) or ids.count(layer_id) > 1]
    clue_ids = [_s(clue.get("id")) for _, _, clue in of.clues]
    found += [f"{clue_id!r} is no clue's id of its own" for clue_id in clue_ids
              if not _ID.match(clue_id) or clue_ids.count(clue_id) > 1]
    if found:
        return list(dict.fromkeys(found))
    for at, layer in enumerate(of.layers):
        found += [f"{ids[at]}: {problem}" for problem in [*_said(of, at, layer), *_clues(of, at, layer),
                                                          *_parts(of, at, layer), *_endings(of, at, layer)]]
    return list(dict.fromkeys(found))


def _said(of: _Quest, at: int, layer: Mapping[str, Any]) -> list[str]:
    found = [f"it needs its {what}" for what in ("question", "about", "answer") if not _s(layer.get(what))]
    parts = _d(layer.get("parts"))
    if not FEWEST_PARTS <= len(parts) <= MOST_PARTS or any(not _s(text) or key not in "ABCD" for key, text in parts.items()):
        found.append(f"an answer has {FEWEST_PARTS} to {MOST_PARTS} parts, A to D")
    end = _d(layer.get("loose_end"))
    if at + 1 < len(of.layers) and not _s(end.get("line")):
        found.append("a layer with another under it leaves a loose end")
    if end:
        if not _s(end.get("line")):
            found.append("a loose end needs its line")
        found += [f"its loose end is about {who}, who is nobody" for who in map(_s, _l(end.get("about")))
                  if who not in of.known.people]
        found += [f"its loose end points at {where}, which is nowhere" for where in map(_s, _l(end.get("at")))
                  if where not in of.known.places and where not in of.known.spots and where not in of.things()]
    return found + _minds(of, layer)


def _minds(of: _Quest, layer: Mapping[str, Any]) -> list[str]:
    """What is wrong with who minds a layer's question, and what they may do about it (minding.py)."""
    rows = [_d(row) for row in _l(layer.get("minds"))]
    if not rows:
        return []
    who, moves = rows[0], [_d(move) for move in _l(rows[0].get("moves"))]
    found = [] if len(rows) == 1 else ["one person minds a question, and no more"]
    if _s(who.get("npc")) not in of.known.people:
        found.append(f"{_s(who.get('npc'))} minds it, who is nobody")
    if _s(who.get("until")) and _s(who.get("until")) not in {_s(_d(clue).get("id")) for clue in _l(layer.get("clues"))}:
        found.append(f"{_s(who.get('until'))} ends it, which is none of its clues")
    ids = [_s(move.get("id")) for move in moves]
    if not 1 <= len(moves) <= MOST_MOVES or len(set(ids)) != len(ids) or not all(map(_ID.match, ids)):
        found.append(f"who minds a question does 1 to {MOST_MOVES} things about it, each with an id of its own")
    if sum(1 for move in moves if _s(move.get("do")) == "destroy") > 1:
        found.append("who minds a question puts away one clue of it, and no more")
    for move in moves:
        found += [f"{_s(move.get('id'))}: {problem}" for problem in _move_problems(of, layer, move)]
    return found


# A layer's rows are no part of the world's checked later facts (delayed-consequences.md, 7): they come at once.
_AT_ONCE = "a layer's fact comes at once: leave after_days out"


def _move_problems(of: _Quest, layer: Mapping[str, Any], move: Mapping[str, Any]) -> list[str]:
    act, at, whom, takes = (_s(move.get(key)) for key in ("do", "at", "whom", "takes"))
    found = [] if act in ACTS else [f"{act!r} is nothing they can do"]
    if not _s(move.get("line")):
        found.append("every act leaves a mark, and this has no line")
    if at and at not in of.known.places:
        found.append(f"its mark is at {at}, which is nowhere")
    if act == "warn" and not any(_s(_d(source).get("id")) == whom and _s(_d(source).get("kind")) == "person"
                                 for clue in _l(layer.get("clues")) for source in _l(_d(clue).get("sources"))):
        found.append(f"it warns {whom or 'nobody'}, who could tell nothing of it")
    silver = move.get("silver")
    if act == "offer" and (not isinstance(silver, int) or isinstance(silver, bool) or silver <= 0):
        found.append("an offer names what is offered, a whole number")
    if act == "away" and (not at or not _l(move.get("sets"))):
        found.append("whoever moves away leaves a mark at a place (at), and a fact that says where they are (sets)")
    found += ["a fact needs its name and its value" for row in map(_d, _l(move.get("sets")))
              if not _s(row.get("fact")) or "value" not in row]
    found += [_AT_ONCE for row in map(_d, _l(move.get("sets"))) if later.is_later(row)]
    if act == "destroy":
        if takes not in of.known.spots and takes not in of.things():
            found.append(f"it puts away {takes or 'nothing'}, which is nowhere")
        for row in of.layers:
            if len(of.lost_with(row, takes)) > 1:
                found.append(f"with {takes} gone, more than one clue of {_s(row.get('id'))} would be lost")
            shown = {_s(part) for clue in _l(row.get("clues")) if clue not in of.lost_with(row, takes)
                     and _d(clue).get("false") is not True for part in _d(_d(clue).get("shows"))}
            found += [f"with {takes} gone, nothing would show {part} of {_s(row.get('id'))}"
                      for part in sorted(set(_d(row.get("parts"))) - shown)]
    elif takes:
        found.append("only a destroy takes anything")
    return found


def _clues(of: _Quest, at: int, layer: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    rows = [_d(clue) for clue in _l(layer.get("clues"))]
    if not rows or len(rows) > MOST_CLUES:
        found.append(f"a layer has 1 to {MOST_CLUES} clues")
    true_ids = {_s(clue.get("id")) for _, _, clue in of.clues if clue.get("false") is not True}
    for clue in rows:
        clue_id, problems = _s(clue.get("id")), []
        if not _s(clue.get("line")):
            problems.append("it needs its line")
        if not _l(clue.get("sources")):
            problems.append("it comes from nobody and nothing")
        elif not of.can_come(clue):
            problems.append("nothing it comes from can be reached")
        for source in map(_d, _l(clue.get("sources"))):
            problems += _source_problems(of, source)
        come = [tuple(_s(source.get(key)) for key in ("kind", "id", "way"))
                for source in map(_d, _l(clue.get("sources")))]
        problems += [f"it comes from {row[1]} twice in the same way" for row in dict.fromkeys(come) if come.count(row) > 1]
        shown = {(at, _s(part)): why for part, why in _d(clue.get("shows")).items()}
        for layer_id, parts in _d(clue.get("also_shows")).items():
            other = next((n for n, row in enumerate(of.layers) if _s(row.get("id")) == layer_id), -1)
            if other < 0:
                problems.append(f"it shows something of {layer_id}, which is no layer")
            shown |= {(other, _s(part)): why for part, why in _d(parts).items()} if other >= 0 else {}
        for (n, part), why in shown.items():
            if part not in _d(of.layers[n].get("parts")):
                problems.append(f"it shows {part!r}, which is no part of the answer")
            elif not _s(why):
                problems.append(f"it doesn't say why it shows {part}")
        if clue.get("false") is True:
            if shown:
                problems.append("a false clue shows no part of an answer")
            against = {_s(row) for row in (_l(clue.get("contradicted_by")) or [clue.get("contradicted_by")])}
            if not against or not against <= true_ids:
                problems.append("a false clue names the true clue that contradicts it")
        proof = _s(clue.get("proof"))
        if proof and proof not in of.known.people | set(of.known.spots) and proof not in of.things():
            problems.append(f"its proof {proof} is nothing there is")
        if gives := _d(clue.get("gives")):
            problems += _thing_problems("what it gives", gives)
            if not _s(gives.get("clue")) or _s(gives.get("clue")) in of.known.things:
                problems.append("the thing it gives needs a key of its own")
        found += [f"{clue_id}: {problem}" for problem in problems]
    return found


def _source_problems(of: _Quest, source: Mapping[str, Any]) -> list[str]:
    kind, source_id = _s(source.get("kind")), _s(source.get("id"))
    if _s(source.get("way")) not in WAYS.get(kind, frozenset()):
        return [f"{kind or 'nothing'} by {_s(source.get('way')) or 'no way'} is no way to find something"]
    there = {"person": of.known.people, "spot": of.known.spots, "place": of.known.places, "thing": of.things(),
             "known": of.known.learned}[kind]
    if source_id not in there:
        return [f"it comes from {kind} {source_id}, which isn't there"]
    if kind != "person":
        return []
    shares, opens = _s(source.get("shares")) or "freely", _d(source.get("opens"))
    if shares not in SHARES:
        return [f"{source_id} can't share it {shares}"]
    if shares == "for_price" and not any(isinstance(n, int) and n > 0 for n in _d(source.get("price")).values()):
        return [f"{source_id} names no price"]
    if shares == "when_trusted" and not isinstance(source.get("trust_needed"), int):
        return [f"{source_id} doesn't say how far they must trust"]
    if opens and opens.get("pressed") is not True and not (isinstance(opens.get("clues"), int) and opens["clues"] > 0):
        return [f"nothing says what opens {source_id}"]
    return []


def _parts(of: _Quest, at: int, layer: Mapping[str, Any]) -> list[str]:
    """Principle 3, no single lock: with any one person or spot gone, every part can still be learned."""
    found = []
    for part in _d(layer.get("parts")):
        clues = list(of.showing(at, part))
        locks = [holder for holder in sorted(of.holders()) if not any(of.can_come(clue, holder) for clue in clues)]
        if len(clues) < 2 or locks:
            found.append(f"part {part} is shown by {'one clue' if len(clues) == 1 else 'no clue'}" if len(clues) < 2 else
                         f"part {part} can't be learned without {locks[0]}")
    return found


def _endings(of: _Quest, at: int, layer: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    rows = [_d(ending) for ending in _l(layer.get("endings"))]
    ids = [_s(ending.get("id")) for ending in rows]
    if not rows or len(rows) > MOST_ENDINGS or any(not _ID.match(one) or ids.count(one) > 1 for one in ids):
        found.append(f"a layer has 1 to {MOST_ENDINGS} endings, each with an id of its own")
    clue_rows = {_s(clue.get("id")): clue for _, _, clue in of.clues}
    settled = {(_s(row.get("id")), _s(_d(ending).get("id"))) for row in of.layers for ending in _l(row.get("endings"))}
    for ending in rows:
        problems: list[str] = []
        needs, tried, failure = _d(ending.get("needs")), _d(ending.get("check")), _d(ending.get("failure"))
        if not _s(ending.get("label")) or not _s(ending.get("told")):
            problems.append("it needs a label and what is told of it")
        people = [*_l(needs.get("people")), *_l(needs.get("here")), *_d(needs.get("regard"))]
        problems += [f"it needs {who}, who is nobody" for who in map(_s, people) if who not in of.known.people]
        problems += [f"it needs {key}, which is nothing there is" for key in map(_s, [*_l(needs.get("things")),
                                                                                     *_l(ending.get("gives_up"))])
                     if key not in of.things()]
        problems += [f"the trust it needs of {who} is a whole number" for who, least in _d(needs.get("regard")).items()
                     if not isinstance(least, int) or isinstance(least, bool)]
        show = [_s(row) for row in _l(needs.get("show"))]
        problems += [f"it shows {row}, which is no clue with proof" for row in show
                     if not _s(_d(clue_rows.get(row)).get("proof"))]
        if tried:
            if _s(tried.get("kind")) not in CHECK_KINDS:
                problems.append(f"{_s(tried.get('kind')) or 'nothing'} is no check")
            if _s(failure.get("as")) not in {"settled", "shut"} or not _s(failure.get("told")):
                problems.append("an ending that can fail says what failing comes to")
        elif failure:
            problems.append("an ending with no check can't fail")
        problems += [f"{list(map(_s, pair))} is no ending it could rule out" for pair in map(_l, _l(ending.get("rules_out")))
                     if tuple(map(_s, pair)) not in settled or _s(pair[0]) == _s(layer.get("id"))]
        for outcome in (ending, failure) if failure else (ending,):
            if _s(outcome.get("pays")) not in PAYS and not (outcome is failure and not _s(failure.get("pays"))):
                problems.append(f"it can't pay {_s(outcome.get('pays')) or 'nothing said'}")
            problems += _effect_problems(of, outcome)
        found += [f"{_s(ending.get('id'))}: {problem}" for problem in problems]
    return found


def _effect_problems(of: _Quest, outcome: Mapping[str, Any]) -> list[str]:
    found = [f"a fact it sets needs its name: {row}" for row in map(_d, _l(outcome.get("sets"))) if not _s(row.get("fact"))]
    found += [_AT_ONCE for row in map(_d, _l(outcome.get("sets"))) if later.is_later(row)]
    for effect in map(_d, _l(outcome.get("effects"))):
        found += [f"{kind} is no effect" for kind in effect if kind not in EFFECTS]
        found += [f"it changes {_s(_d(row).get('npc'))}, who is nobody" for kind, row in effect.items()
                  if kind in EFFECTS and _s(_d(row).get("npc")) not in of.known.people]
        forgets = _d(effect.get("forgets"))
        if forgets and forgets.get("quest") is not True and not _l(forgets.get("facts")):
            found.append(f"{_s(forgets.get('npc'))} forgets nothing it names")
    return found


__all__ = ["Known", "MOST_CLUES", "layer_problems", "spot_problems", "spots_and_things"]
