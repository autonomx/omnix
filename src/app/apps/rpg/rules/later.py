"""World facts written now, later or again (docs/rpg/design/delayed-consequences.md): the one place that decides what a
write makes. Pure: it returns the changes, and the reducer gives the numbers (``foundation/state/facts_book.py``).

- :func:`write` and :func:`sort_rows`: a value the fact has already is a ``FactClaimed``, a row with ``after_days`` a
  ``LaterFactSet``, everything else a ``FactSet``. Every writer of facts asks one of them.
- :func:`landings`: what comes due as a day begins, before anything else that day: the deeds', then one of the game
  master's (``rules/later_game_master.py``).
- :class:`FactPass`: the turn's contract for what facts lead to. It holds the facts as the pass before left them and
  the changes since, and only :meth:`FactPass.run` fires the one-time effects and the ``fact:`` levers between them.
- :func:`causes_learned`: why, for the hero alone, on the turn they learn it: a :class:`Cause`, which is kept out of
  all that another person is told.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, MutableMapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book, word_book as words
from app.apps.rpg.foundation.state.changes import (
    FactClaimed,
    FactLearned,
    FactSet,
    LaterFactSet,
    LaterFactSettled,
    StateChange,
    WordHeard,
    WordMade,
)
from app.apps.rpg.foundation.state.reads import today

HERO = "hero"  # ``told_at`` for what comes to the hero wherever they are
WORD = "later:"  # a landing's word: this and its row's id
LANDING_REACH = 2  # how far a landing's word travels, as a beat's
MINUTES_PER_DAY = 1440

Step = tuple[list[StateChange], list[str]]
Fold = Callable[[Mapping[str, Any], list[StateChange]], Mapping[str, Any]]


def _facts(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_facts_of(simulation))


def rows_waiting(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The facts that wait for their day, the newest deed first."""
    return list(facts_book.waiting(_d(_sections.later_facts_of(simulation)).get(facts_book.ROWS)))


# -- writing -----------------------------------------------------------------------------------------------------


def write(simulation: Mapping[str, Any], fact_id: str, value: Any, *, source: str, known: bool = True,
          told: str = "", because: str = "", order: int | None = None, day: int | None = None,
          facts: Mapping[str, Any] | None = None) -> Step:
    """What a write of ``value`` makes, and what the hero is told of it: the fact set, or a claim when it holds. A claim
    says its line only when it teaches the hero, and then counts as hearing the landing's word they had not heard.
    ``facts``: the facts as the caller's own writes so far leave them."""
    held = _d((facts if facts is not None else _facts(simulation)).get(fact_id))
    if not facts_book.holds_already(held, value):
        return ([FactSet(fact_id=fact_id, value=value, source=source, known=known, told=told, because=because,
                         order=order)], [told] if known and told else [])
    teaches = known and not facts_book.known_as_it_is(held)
    changes: list[StateChange] = [FactClaimed(fact_id=fact_id, value=value, source=source, known=teaches, told=told,
                                              because=because, order=order)]
    if not teaches:
        return changes, []
    line = _s(held.get("told")) or told
    return [*changes, *_heard_by_doing(simulation, fact_id, held, today(simulation) if day is None else day)], (
        [line] if line else [])


def _heard_by_doing(simulation: Mapping[str, Any], fact_id: str, held: Mapping[str, Any], day: int) -> list[StateChange]:
    """The landing's word that tells the fact as it is, unheard until now: the hero knows what it tells by their own
    deed, so nobody brings it to them as news, and the chronicle shows it."""
    return [WordHeard(word_id=word_id, band="here", named=True, day=day, settlement=_s(row.get("settlement")),
                      how="own_deed")
            for word_id, row in sorted(words.words(simulation).items())
            if not words.heard(simulation, word_id) and _tells_as_it_is(word_id, row, fact_id, held)]


def _tells_as_it_is(word_id: str, word: Mapping[str, Any], fact_id: str, held: Mapping[str, Any]) -> bool:
    """Whether a landing's word tells the fact as it is: the value it tells has held ever since."""
    return word_id.startswith(WORD) and any(
        _s(_d(entry).get("fact")) == fact_id
        and int(_d(entry).get("fact_order_at_creation", -1)) >= int(held.get("value_order") or 0)
        for entry in _l(word.get("facts")))


def words_kept(simulation: Mapping[str, Any]) -> set[str]:
    """The landings' words no clock drops: each still tells its fact as it is, and the hero does not know it."""
    unknown = {fact: _d(row) for fact, row in _facts(simulation).items() if not facts_book.known_as_it_is(row)}
    return {word_id for word_id, word in words.words(simulation).items() if word_id.startswith(WORD)
            and any(_tells_as_it_is(word_id, word, fact, held) for fact, held in unknown.items())}


def claims_told(changes: Iterable[StateChange], lines: Iterable[str]) -> list[str]:
    """Of :func:`sort_rows`'s lines, those of no fact it set: for a writer that tells its deed in a line of its own."""
    told = {change.told for change in changes if isinstance(change, FactSet) and change.told}
    return [line for line in lines if line not in told]


def is_later(row: Mapping[str, Any]) -> bool:
    return row.get("after_days") is not None


def row_id(source: str, row: Mapping[str, Any]) -> str:
    """A row's id in the campaign: its source's address and the author's name for it."""
    return f"{source}#{_s(row.get('id'))}"


def days_of(row: Mapping[str, Any]) -> tuple[int, int]:
    """The least and the most days a row waits."""
    after = row.get("after_days")
    if isinstance(after, int) and not isinstance(after, bool):
        return after, after
    pair = [day for day in _l(after) if isinstance(day, int)]
    return (min(pair), max(pair)) if pair else (1, 1)


def sort_rows(simulation: Mapping[str, Any], rows: Iterable[Mapping[str, Any]], *, source: str, known: bool,
              address: str = "", day: int | None = None, facts: dict[str, Any] | None = None) -> Step:
    """What the rows of one ``sets`` make, in their order: each written now, claimed, or left for its day; and what the
    hero is told: the lines of what they learn, and a later row's hint. ``known``: the hero did it. ``address``: where
    a later row comes from, when that is not ``source`` (a beat's). ``day``: the day it happened on. ``facts``: the
    facts as the caller's rows so far leave them, carried on here."""
    made = {_s(row) for row in _l(_d(_sections.later_facts_of(simulation)).get(facts_book.MADE))}
    so_far = dict(_facts(simulation)) if facts is None else facts
    began = today(simulation) if day is None else day
    changes: list[StateChange] = []
    lines: list[str] = []
    for row in map(_d, rows):
        fact_id = _s(row.get("fact"))
        if not fact_id:
            continue
        value = row.get("value", True)
        if is_later(row):
            later = _later(simulation, row, fact_id, value, source=address or source, day=began)
            if later.row_id not in made:
                made.add(later.row_id)
                changes.append(later)
                lines += [_s(row.get("hint"))] if _s(row.get("hint")) else []
            continue
        wrote, said = write(simulation, fact_id, value, source=source, known=known, told=_s(row.get("told")),
                            day=began, facts=so_far)
        so_far[fact_id] = facts_book.written(so_far.get(fact_id), wrote[0], order=0, tick=0)  # type: ignore[arg-type]
        changes += wrote
        lines += said
    return changes, lines


def _later(simulation: Mapping[str, Any], row: Mapping[str, Any], fact_id: str, value: Any, *, source: str,
           day: int) -> LaterFactSet:
    identity = row_id(source, row)
    least, most = days_of(row)
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    waits = rng_for(seed, 0, "later_fact", stable_sub_index(identity)).randint(least, most)
    silent = row.get("silent") is True
    told_at = row.get("told_at")
    return LaterFactSet(
        row_id=identity, source=source, fact_id=fact_id, value=value, due=day + waits, silent=silent,
        told="" if silent else _s(row.get("told")), because="" if silent else _s(row.get("because")),
        told_at=[] if silent else HERO if told_at == HERO else [_s(place) for place in _l(told_at) if _s(place)],  # type: ignore[arg-type]
        unless=dict(_d(row.get("unless"))), needs_alive=_s(row.get("needs_alive")))


# -- landing -----------------------------------------------------------------------------------------------------


def landings(look: Callable[[], Mapping[str, Any]], day: int, *, hero_at: str | None = None) -> Iterator[Step]:
    """What comes due as ``day`` begins, the newest deed first (section 3, Landing): each step is to be folded before
    the next is asked for, and ``look`` gives the world as folded. ``hero_at``: where the hero counts as being
    (``""``: on the road, nowhere)."""
    from app.apps.rpg.rules import later_game_master

    began = look()
    before = _facts(began)
    before = {fact: _d(row).get("value") for fact, row in before.items()}
    for identity, row in rows_waiting(began):
        if row.get("source") == facts_book.GAME_MASTER or int(row.get("due") or 0) > day or \
                identity not in dict(rows_waiting(look())):
            continue  # the game master's, not yet, or dropped with an earlier one of its source
        reason = _stopped(began, before, row)
        held = _d(_facts(look()).get(_s(row.get("fact"))))
        if not reason and int(held.get("order") or 0) > int(row.get("order") or 0):
            reason = "a newer deed"
        if reason:
            yield _drop(look(), identity, row, reason, day), []
            continue
        yield from _land(look, identity, row, held, day, hero_at=hero_at)
    for identity, row, reason in later_game_master.due(look, day):
        if reason:
            yield [LaterFactSettled(row_id=identity, outcome="dropped", reason=reason, day=day)], []
        else:
            yield from _land(look, identity, row, {}, day, hero_at=hero_at)


def _stopped(simulation: Mapping[str, Any], before: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why a row is stopped by the world as its day begins ("" when nothing stops it)."""
    from app.apps.rpg.foundation.state.kinship import alive

    if any(fact in before and before[fact] == value for fact, value in _d(row.get("unless")).items()):
        return "unless"
    needs = _s(row.get("needs_alive"))
    return "needs_alive" if needs and not alive(simulation, needs) else ""


def _drop(simulation: Mapping[str, Any], identity: str, row: Mapping[str, Any], reason: str, day: int
          ) -> list[StateChange]:
    """A row dropped, with the later rows of its source about the same fact."""
    also = [other_id for other_id, other in reversed(rows_waiting(simulation))
            if other_id != identity and other.get("source") == row.get("source") and other.get("fact") == row.get("fact")
            and int(other.get("order") or 0) > int(row.get("order") or 0)]
    return [LaterFactSettled(row_id=identity, outcome="dropped", reason=reason, day=day),
            *(LaterFactSettled(row_id=other_id, outcome="dropped", reason=f"with {identity}", day=day)
              for other_id in also)]


def _land(look: Callable[[], Mapping[str, Any]], identity: str, row: Mapping[str, Any], held: Mapping[str, Any],
          day: int, *, hero_at: str | None) -> Iterator[Step]:
    fact_id, told, places = _s(row.get("fact")), _s(row.get("told")), row.get("told_at")
    claim = facts_book.holds_already(held, row.get("value"))
    wrote, said = write(look(), fact_id, row.get("value"), source=_s(row.get("source")), known=places == HERO,
                        told=told, because=_s(row.get("because")), order=int(row.get("order") or 0), day=day)
    yield [LaterFactSettled(row_id=identity, outcome="claimed" if claim else "landed", day=day), *wrote], said
    if not told or places == HERO or claim and _s(held.get("told")):
        return  # silent, said to the hero, or a claim of a fact whose line is already told
    from app.apps.rpg.rules.word.records import told as word_told

    # the word is made from the world with the fact in it, and teaches the fact however far off it is heard
    yield word_told(look(), WORD + identity, told, _l(places), source=_s(row.get("source")), weight=LANDING_REACH,
                    facts=[{"fact": fact_id, "to": "distant"}], day=day, minute=day * MINUTES_PER_DAY, hero_at=hero_at)


# -- what facts lead to --------------------------------------------------------------------------------------------


class FactPass:
    """The facts as the last pass left them, and the turn's changes since (section 3, Effects on the day). The load
    makes one, the turn and the tick note their changes on it, and :meth:`run` is the only pass there is."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.first = _picture(simulation)
        self.knew = facts_book.facts_as_known(_facts(simulation))  # by the hero, as the turn found them
        self._before, self._known_before = self.first, _known(simulation)
        self._since: list[StateChange] = []

    @classmethod
    def after(cls, simulation: Mapping[str, Any], applied: Iterable[StateChange]) -> "FactPass":
        """One made late, for a caller with only what was applied: the facts ``applied`` wrote count as new."""
        applied = list(applied)
        written = {change.fact_id for change in applied if isinstance(change, FactSet)}
        learned = written | {change.fact_id for change in applied if isinstance(change, (FactClaimed, FactLearned))}
        made = cls(simulation)
        made.first = made._before = {fact: row for fact, row in made.first.items() if fact not in written}
        made.knew = {fact: row for fact, row in made.knew.items() if fact not in learned}
        made.note(applied)
        return made

    def copy(self) -> "FactPass":
        """The same pass as it stands now: a turn that may be played again (disease-and-medicine.md, 3) plays on a
        copy, so that nothing the first playing noted is there for the second."""
        made = FactPass({})
        made.first, made.knew, made._since = self.first, self.knew, list(self._since)
        made._before, made._known_before = self._before, self._known_before
        return made

    def note(self, changes: Iterable[StateChange]) -> None:
        self._since.extend(changes)

    def run(self, simulation: Mapping[str, Any], *, pull: Any, fold: Fold,
            groups: Mapping[str, Any] | None = None) -> Step:
        """What the facts changed since the last pass lead to, once: the one-time effects whose condition came to
        hold, the ``fact:`` levers and the pressures' fact effects. A fact that changed twice since then had both
        values, so what the first led to comes first, and ``fold`` gives the world with it for the second to be judged
        by (``_moments``). The caller folds and notes what it returns."""
        from app.apps.rpg.rules.consequences import effects_come
        from app.apps.rpg.rules.pressures import fact_pulls

        since, knew, now = self._since, self._known_before, _picture(simulation)
        before: Mapping[str, Mapping[str, Any]] = self._before
        self._before, self._since, self._known_before = now, [], _known(simulation)
        if before == now and not any(isinstance(change, FactSet) for change in since):
            return [], []
        changes: list[StateChange] = []
        lines: list[str] = []
        moments = _moments(before, since, now, knew, _known(simulation))
        for at, moment in enumerate(moments):
            come, told = effects_come(simulation, before, after=moment.facts, known=moment.known, groups=groups)
            moved, said = fact_pulls(simulation, moment.changes, before=before, after=moment.facts, known=moment.known,
                                     pull=pull)
            changes += [*come, *moved]
            lines += [*told, *said]
            before = moment.facts
            if at + 1 < len(moments):
                simulation = fold(simulation, [*come, *moved])
        return changes, lines


@dataclass(frozen=True)
class _Moment:
    """A stretch of the turn's changes in which no fact changed twice: they are one moment, as a deed's rows are."""

    facts: Mapping[str, Mapping[str, Any]]  # as it left them
    changes: Sequence[StateChange]
    knew: Mapping[str, bool]  # whether the hero knew each fact as it then was

    def known(self, fact_ids: Iterable[str]) -> bool:
        return all(self.knew.get(fact, False) for fact in fact_ids)


def _moments(before: Mapping[str, Mapping[str, Any]], since: Sequence[StateChange], now: Mapping[str, Mapping[str, Any]],
             knew: Mapping[str, bool], knows: Mapping[str, bool]) -> list[_Moment]:
    """The changes since a pass, parted where a fact that changed changes again: calm, then angry, then calm is two
    moments, though the facts end as they began. The last one is the world as it stands. ``knew`` and ``knows``:
    whether the hero knew each fact as it was at the pass before, and knows it as it is."""
    picture, then = dict(before), dict(knew)
    parted: list[tuple[dict[str, Mapping[str, Any]], list[StateChange], dict[str, bool], set[str]]] = []
    changes: list[StateChange] = []
    changed: set[str] = set()
    tells: dict[str, dict[str, Mapping[str, Any]]] = {}  # each word made since, with the facts it was made from
    for change in since:
        held = dict(picture)
        if changed_by(change, picture):
            assert isinstance(change, FactSet)
            if change.fact_id in changed:
                parted.append((held, changes, dict(then), changed))
                changes, changed = [], set()
            changed.add(change.fact_id)
            then[change.fact_id] = change.known
        elif isinstance(change, (FactSet, FactClaimed)) and change.known:
            then[change.fact_id] = True
        elif isinstance(change, WordMade):
            tells[_s(change.word.get("id"))] = held
        elif isinstance(change, FactLearned) and (
                not change.word_id or _d(tells.get(change.word_id)).get(change.fact_id) == held.get(change.fact_id)):
            then[change.fact_id] = True
        changes.append(change)
    moments = [_Moment(now, changes, knows)]
    for facts, made, known_then, own in reversed(parted):
        # a fact that changes again later was known, or not, as it then was; of any other, as it is
        moments.insert(0, _Moment(facts, made, {**knows, **{fact: known_then.get(fact, False) for fact in changed}}))
        changed = changed | own
    return moments


def _known(simulation: Mapping[str, Any]) -> dict[str, bool]:
    return {_s(fact): facts_book.known_as_it_is(row) for fact, row in _facts(simulation).items()}


def _picture(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(fact): {"value": _d(row).get("value")} for fact, row in _facts(simulation).items()}


def changed_by(change: StateChange, picture: MutableMapping[str, Any]) -> bool:
    """Whether a change of the turn's list gave its fact another value than the picture has; the picture then has it."""
    if not isinstance(change, FactSet) or facts_book.holds_already(picture.get(change.fact_id), change.value):
        return False
    picture[change.fact_id] = {"value": change.value}
    return True


def known_all(simulation: Mapping[str, Any], fact_ids: Iterable[str]) -> bool:
    """Whether the hero knows every one of these facts as it is."""
    facts = _facts(simulation)
    return all(facts_book.known_as_it_is(facts.get(fact)) for fact in fact_ids)


class Cause(str):
    """Why a fact came about, as the hero is told it: theirs alone, so what the people here are told of the turn
    leaves it out (``session/turn/run.py``). ``of``: the news it is the reason for, when the turn told that already."""

    of: tuple[str, ...] = ()

    @classmethod
    def why(cls, text: str, of: Iterable[str] = ()) -> Cause:
        cause = cls(text)
        cause.of = tuple(of)
        return cause


def causes_learned(simulation: Mapping[str, Any], knew: Mapping[str, Mapping[str, Any]],
                   said: Iterable[str] | None = None) -> list[str]:
    """Why each fact came about that the hero knows otherwise than they ``knew`` it as the turn began, and only then:
    the same news heard again, or old news of what they know better, tells no cause. It is theirs alone: no word tells
    it, and no one in the scene knows it. A fact ``said`` (the turn's lines) doesn't tell, learned from talk within
    earshot, is told with its cause: alone, the cause read as the reason for whatever line came before it."""
    held = _facts(simulation)
    causes: dict[str, Any] = {}
    news: dict[str, list[str]] = {}
    for fact, row in facts_book.facts_as_known(held).items():
        if row["because"] and not _known_so(_d(knew.get(fact)), row):
            told = _s(_d(held.get(fact)).get("told"))
            alone = said is not None and told and not any(told in line for line in said)
            causes.setdefault(row["because"], f"{told} " if alone else "")
            if told and not alone:
                news.setdefault(row["because"], []).append(told)
    return [Cause.why(f"{told}You know why: {cause}", () if told else news.get(cause, ())) for cause, told in causes.items()]


def beside_their_news(*told: Iterable[str]) -> list[list[str]]:
    """The parts of what a turn tells, each cause moved to stand straight after the news it is the reason for, in
    whichever part told it (the Hollowmere playtest: a lamp's price, a wage paid, two words of other troubles, and only
    then "You know why", which read as the reason for the last of them)."""
    parts = [list(part) for part in told]
    for cause in [line for part in parts for line in part if isinstance(line, Cause) and line.of]:
        places = [(part, at) for part in parts for at, line in enumerate(part)
                  if line is not cause and any(news in line for news in cause.of)]
        if not places:
            continue
        part, at = places[-1]
        beside = part[at]
        for other in parts:
            other[:] = [line for line in other if line is not cause]
        at = next(index for index, line in enumerate(part) if line is beside)
        part.insert(at + 1, cause)
    return parts


def _known_so(before: Mapping[str, Any], now: Mapping[str, Any]) -> bool:
    return bool(before) and facts_book.same_value(before.get("value"), now.get("value")) \
        and before.get("because") == now.get("because")


__all__ = ["Cause", "FactPass", "HERO", "WORD", "beside_their_news", "causes_learned", "changed_by", "claims_told", "days_of", "is_later",
           "known_all", "landings", "row_id", "rows_waiting", "sort_rows", "words_kept", "write"]
