"""The chronicle's selector (docs/rpg/design/living-world.md, section 5; Q-459, Q-460). Pure.

It reads every owner's changes and belongs to none of them: run on a turn's **whole** applied list (the world's tick
and folded proposals included), it returns the rows the turn's commit stores outside the document
(``omnix_rpg_chronicle``). Nothing reads them back into a rule.

**``witnessed`` is evidence, never inference.** It is set only where code recorded the hero at the event: the hero's
own deed, quest or story step; a word made by the hero's deeds step (``source == "seen"``) on a turn whose presence
was taken before the world's tick; a word the hero heard where it was made (``WordHeard`` ``how`` ``there``). Never
from where the hero ends the turn.

**A row says what happened.** A word's own line, or the deed told plainly (``telling.plain``), the hero as "the
hero"; never the word's ``described``, which is only what a telling calls a doer it doesn't name. A lie
(``true`` False) is no event: it makes no row, and its exposure's word does; nor is an old win told again. An event its own word tells of is one
row, with that word's id, so hearing the word makes the event known.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.later import WORD as LANDED
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.world_view import world_view

# the ids of the hero's lies, and of an old win of theirs told again, whose day is the telling's (``word/tales.py``)
TOLD_ONLY = ("tale:", "claim:", "own:")
_OFFENCES = ("crime:", "attack:", "death:", "profaned:")  # the hero's deeds that are laid at a door or not
HERO_IDS = frozenset({"hero", "player"})
WORD_WEIGHT = 2  # a word counts at this release weight, or when the hero is its actor or subject
# words an event row below already records (its ``word_id``), and a landing's, a claim's too: nothing changed by one
_EVENT_WORDS = ("family:", "death:", LANDED)


def _name(simulation: Mapping[str, Any], npc: str) -> str:
    if npc in HERO_IDS:
        return "The hero"
    return world_view(simulation).person(npc).called("Someone")


def _settlement(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.word.travel import unit

    return unit(_world(simulation), place) if place else ""


def _clock(simulation: Mapping[str, Any]) -> tuple[int, int]:
    from app.apps.rpg.rules.word.records import day_of, minute_of

    return day_of(simulation), minute_of(simulation)


def _row(simulation: Mapping[str, Any], kind: str, act: str, text: str, *, subjects: Sequence[str] = (),
         place: str = "", weight: int = 1, word_id: str = "", source: str = "", witnessed: bool = False,
         day: int | None = None) -> dict[str, Any]:
    today, minute = _clock(simulation)
    return {"day": today if day is None else int(day), "minute": minute, "kind": kind, "act": act,
            "subjects": [subject for subject in subjects if subject and subject not in HERO_IDS],
            "settlement": _settlement(simulation, place), "text": text, "weight": weight, "word_id": word_id,
            "source": source, "witnessed": witnessed}


def _release_weight(word: Mapping[str, Any]) -> int:
    weights = [int(_d(row).get("weight") or 0) for row in [*_l(word.get("transmissions"))]]
    return max([*weights, int(word.get("base_weight") or 1)])


def _made(changes: Sequence[StateChange]) -> dict[str, dict[str, Any]]:
    from app.apps.rpg.foundation.state.changes import WordMade

    return {_s(_d(change.word).get("id")): _d(change.word) for change in changes if isinstance(change, WordMade)}


def _word_text(simulation: Mapping[str, Any], word: Mapping[str, Any]) -> str:
    """What happened, from its word: its own line, else the deed told plainly. An office's
    line calls the hero "the stranger", so theirs is told plainly too. A crime of theirs only found out later names
    no one: nobody saw who."""
    from app.apps.rpg.rules.word.telling import plain

    act, actor, text = (_s(word.get(key)) for key in ("act", "actor", "text"))
    hero = actor in HERO_IDS
    if text and not (hero and act in ("took_office", "lost_office")):
        return text
    if not act or act == "told":
        return ""
    return plain(simulation, act=act, actor="" if hero and _s(word.get("source")) == "crime" else actor,
                 subjects=[_s(who) for who in _l(word.get("subjects"))], contest=_s(word.get("contest")))


def _words(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: set[str], there: set[str],
           told: set[str]) -> list[dict[str, Any]]:
    """The turn's words that count; ``told``: those an event row of the turn already records."""
    rows = []
    for word_id, word in _made(changes).items():
        if word.get("true") is False or word_id.startswith(TOLD_ONLY) or word_id in told:
            continue
        hero = _s(word.get("actor")) in HERO_IDS or bool(set(map(_s, _l(word.get("subjects")))) & HERO_IDS)
        weight = _release_weight(word)
        if not word_id or word_id.startswith(_EVENT_WORDS) or (weight < WORD_WEIGHT and not hero):
            continue
        text = _word_text(simulation, word)
        if not text:
            continue
        rows.append(_row(simulation, "word", _s(word.get("act")), text,
                         subjects=[_s(word.get("actor")), *map(_s, _l(word.get("subjects")))],
                         place=_s(word.get("place")) or _s(word.get("settlement")), weight=weight, word_id=word_id,
                         source=_s(word.get("source")), witnessed=word_id in seen or word_id in there,
                         day=int(word.get("day") or 0) or None))
    return rows


def _family(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: set[str],
            there: set[str]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state import kinship as K

    rows = []
    for change in changes:
        if isinstance(change, (c.PersonFinished, c.CompanionDied, c.PersonDied)):
            npc = change.npc_id
            killed = isinstance(change, c.PersonFinished)
            word_id = f"family:died:{npc}" if isinstance(change, c.PersonDied) else f"death:{npc}"
            row = _d(K.people(simulation).get(npc))
            place = _s(getattr(change, "place", "")) or _s(row.get("location_id"))
            text = f"{_name(simulation, npc)} was killed by the hero." if killed else f"{_name(simulation, npc)} died."
            rows.append(_row(simulation, "death", "killed" if killed else "died", text, subjects=[npc], place=place,
                             word_id=word_id, source="family", witnessed=killed or word_id in seen or word_id in there,
                             day=getattr(change, "day", None)))
        elif isinstance(change, c.Wed):
            tie = _d(K.ties(simulation, include_ended=True).get(change.tie_id))
            pair = [_s(tie.get("a")), _s(tie.get("b"))]
            word_id = f"family:wed:{change.tie_id}"
            rows.append(_row(simulation, "wedding", "wed", f"{_name(simulation, pair[0])} and "
                             f"{_name(simulation, pair[1])} were wed.", subjects=pair, place=change.place,
                             word_id=word_id, source="family", day=change.day,
                             witnessed=bool(set(pair) & HERO_IDS) or word_id in there))
        elif isinstance(change, c.MatchMade):
            pair = [_s(change.tie.get("a")), _s(change.tie.get("b"))]
            word_id = f"family:wed:{_s(change.tie.get('id'))}"
            rows.append(_row(simulation, "match", "match", f"{_name(simulation, pair[0])} and "
                             f"{_name(simulation, pair[1])} were wed by match.", subjects=pair, day=change.day,
                             word_id=word_id, source="family",
                             witnessed=bool(set(pair) & HERO_IDS) or word_id in there))
        elif isinstance(change, (c.ChildBorn, c.PersonBorn)):
            child = _s(change.person.get("id"))
            parents = sorted({_s(tie.get("a")) for tie in change.ties} - {child, ""})
            word_id = f"family:born:{child}"
            born = _d(change.person.get("born")).get("day")
            rows.append(_row(simulation, "birth", "born", "A child was born to "
                             f"{' and '.join(_name(simulation, parent) for parent in parents)}.",
                             subjects=[*parents, child], place=_s(change.person.get("location_id")),
                             word_id=word_id, source="family", day=born if isinstance(born, int) else None,
                             witnessed=isinstance(change, c.ChildBorn) or word_id in there))
    return rows


def _politics(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange],
              there: set[str]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state import politics_book as P
    from app.apps.rpg.rules.politics.war import wars
    from app.apps.rpg.rules.word.world import sitting_line

    made = _made(changes)

    def polity_name(polity_id: str) -> str:
        return _s(P.polity(simulation, polity_id).get("name")) or "a realm"

    def event(act: str, text: str, word_id: str, *, weight: int, witnessed: bool = False, **extra: Any) -> dict:
        """The event's row; where the turn made its word, that word's id, its weight when higher, and its hearing."""
        word = made.get(word_id)
        if word is None:
            return _row(simulation, "politics", act, text, weight=weight, source="politics", witnessed=witnessed, **extra)
        return _row(simulation, "politics", act, text, weight=max(weight, _release_weight(word)), source="politics",
                    witnessed=witnessed or word_id in there, word_id=word_id,
                    place=_s(word.get("place")) or _s(word.get("settlement")), **extra)

    rows = []
    for change in changes:
        # a regent named or a term come to its end keeps the office's holder: nobody took it
        if isinstance(change, c.OfficeFilled) and change.holder and change.how not in ("regent", "came_of_age"):
            office = _d(_d(P.polity(simulation, change.polity_id).get("offices")).get(change.office_id))
            title = _s(office.get("name")) or _s(office.get("title")) or "office"
            rows.append(event("office_filled", f"{_name(simulation, change.holder)} became {title} of "
                              f"{polity_name(change.polity_id)}.",
                              f"office:took_office:{change.polity_id}:{change.office_id}:{change.holder}:{change.day}",
                              subjects=[change.holder], weight=3, day=change.day,
                              witnessed=change.holder in HERO_IDS))
        elif isinstance(change, c.PolicyDecided) and change.decision:
            text = sitting_line(simulation, change.polity_id, change.decision)
            if text:  # a sitting with nothing before it decided nothing
                rows.append(event("decision", text, f"politics:sitting:{change.polity_id}:{change.day}", weight=2,
                                  day=change.day))
    had, has = wars(before), wars(simulation)
    kept = P.part(simulation, P.WARS)

    def day_in(row: Mapping[str, Any], key: str) -> int | None:  # the war's own day: a turn can cross several
        return row[key] if isinstance(row.get(key), int) else None

    for war_id in sorted(set(has) - set(had)):
        row = has[war_id]
        rows.append(event("war", f"{polity_name(_s(row.get('a')))} went to war with "
                          f"{polity_name(_s(row.get('b')))}.", f"war:declared:{war_id}", weight=3, day=day_in(row, "since")))
    for war_id in sorted(set(had) - set(has)):
        row = had[war_id]
        rows.append(_row(simulation, "politics", "peace", f"{polity_name(_s(row.get('a')))} and "
                         f"{polity_name(_s(row.get('b')))} made peace.", weight=3, source="politics",
                         day=day_in(_d(kept.get(war_id)), "ended")))
    return rows


def _quests(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import changes as c

    quests = {_s(_d(row).get("quest_id")): _d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    rows = []
    for change in changes:
        if isinstance(change, c.QuestStatusChanged) and change.status in ("completed", "failed") and not change.by_log:
            title = _s(quests.get(change.quest_id, {}).get("title")) or "A quest"
            rows.append(_row(simulation, "quest", change.status, f"{title}: {change.status}.", weight=2,
                             source="quest", witnessed=True))
        elif isinstance(change, (c.LayerSettled, c.EndingShut)):  # a deep quest's ending taken, or one tried and shut
            title = _s(quests.get(change.quest_id, {}).get("title")) or "A quest"
            rows.append(_row(simulation, "quest", "settled" if isinstance(change, c.LayerSettled) else "shut",
                             f"{title}: {change.told or change.label}", weight=2, source="quest", witnessed=True))
        elif isinstance(change, c.ArcActLinked):
            title = change.title or f"Act {change.act}"
            rows.append(_row(simulation, "story", "act", f"{title} began.", weight=2, source="story",
                             witnessed=True))
        elif isinstance(change, c.ArcEnded):
            rows.append(_row(simulation, "story", change.outcome, "The story ended: "
                             f"{'its threat overcome' if change.outcome == 'resolved' else 'its threat prevailed'}.",
                             weight=3, source="story", witnessed=True))
    return rows


def _economy(before: Mapping[str, Any], simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import events

    def under_way(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        day, _ = _clock(document)
        # a flood or a wildfire is told by its word, where that is heard (living-nature.md, 4.3)
        return {key: row for key, row in events.running(_d(_d(_sections.world_economy_of(document)).get(
            coin_book.EVENTS)), day).items() if row.get("source") != events.DISASTER}

    had, has = under_way(before), under_way(simulation)
    rows = []
    for act, ids, table in (("begun", sorted(set(has) - set(had)), has), ("ended", sorted(set(had) - set(has)), had)):
        for event_id in ids:
            row = table[event_id]
            what = events.NAMES.get(_s(row.get("kind")), _s(row.get("kind")).replace("_", " ")) or "an event"
            where = events.place_name(simulation, _s(row.get("scope")), _s(row.get("place")))
            text = f"{what[:1].upper() + what[1:]} {'began' if act == 'begun' else 'ended'}" + (
                f" in {where}." if where else ".")
            rows.append(_row(simulation, "economy", act, text, weight=2, source="economy"))
    return rows


def _landed(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange]
            ) -> list[dict[str, Any]]:
    """What came of a deed on its day (delayed-consequences.md, section 3): a landing with a line, under the day it
    landed, with why. Told at places, it is known once its word is heard; told to the hero, at once."""
    from app.apps.rpg.foundation.state.changes import LaterFactSet, LaterFactSettled
    from app.apps.rpg.rules.later import HERO, rows_waiting

    waited = {identity: (row.get("told"), row.get("because"), row.get("told_at")) for identity, row in rows_waiting(before)}
    waited.update({change.row_id: (change.told, change.because, change.told_at) for change in changes
                   if isinstance(change, LaterFactSet)})
    rows = []
    for change in changes:
        if not isinstance(change, LaterFactSettled) or change.outcome != "landed" or change.row_id not in waited:
            continue
        told, because, told_at = waited[change.row_id]
        if _s(told):
            to_hero = told_at == HERO
            row = _row(simulation, "fact", "landed", _s(told), place="" if to_hero else _s(next(iter(_l(told_at)), "")),
                       weight=WORD_WEIGHT, word_id="" if to_hero else LANDED + change.row_id, source="later",
                       witnessed=to_hero, day=change.day)
            rows.append({**row, "minute": change.day * 1440, "cause": _s(because)})
    return rows


def select(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
           seen_taken: bool) -> list[dict[str, Any]]:
    """The turn's chronicle rows, in order: events, then words. ``before``: the turn-start simulation; ``simulation``:
    as the turn leaves it; ``seen_taken``: the hero's presence was captured before the world's tick (never on a
    world tick's own turn). A rewind or a restore is no event: it makes none (Q-459, Q-462)."""
    from app.apps.rpg.foundation.state.changes import RevisionRestored, WordHeard, WordMade

    if any(isinstance(change, RevisionRestored) for change in changes):
        return []
    seen = {_s(_d(change.word).get("id")) for change in changes
            if seen_taken and isinstance(change, WordMade) and _s(_d(change.word).get("source")) == "seen"}
    there = {change.word_id for change in changes if isinstance(change, WordHeard) and change.how == "there"}
    politics = _politics(before, simulation, changes, there)
    return [*_family(simulation, changes, seen, there), *politics, *_quests(simulation, changes),
            *_economy(before, simulation), *_landed(before, simulation, changes),
            *_words(simulation, changes, seen, there, {row["word_id"] for row in politics} - {""})]


def as_read(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Stored rows as every reader takes them, those of the first build put right: the hero's deed was stored as "a
    stranger", their office as "The stranger ...", and a lie or an old win told again as an event. A row keeps its act and
    subjects, which is enough to tell the deed; those ``TOLD_ONLY`` are left out."""
    from app.apps.rpg.rules.word.telling import plain

    read = []
    for row in rows:
        word_id, text = _s(row.get("word_id")), _s(row.get("text"))
        if word_id.startswith(TOLD_ONLY):
            continue
        if text == "a stranger" or (text.startswith("The stranger ") and word_id.startswith("office:")):
            text = plain(simulation, act=_s(row.get("act")), actor="hero",
                         subjects=[_s(who) for who in _l(row.get("subjects"))])
        read.append({**row, "text": text})
    return read


def as_the_world_knows(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Rows for the game master, whose proposals people speak and act on: an offence of the hero's that no telling names
    them for is told with no doer. The hero's own words are never dropped, so the word says who has been named."""
    from app.apps.rpg.foundation.state import word_book as S
    from app.apps.rpg.rules.word.telling import plain

    out = []
    for row in rows:
        word_id, text = _s(row.get("word_id")), _s(row.get("text"))
        if word_id.startswith(_OFFENCES) and not any(
                item.get("named") is True for item in S.transmissions(S.word(simulation, word_id))):
            if text.startswith("The hero "):
                text = plain(simulation, act=_s(row.get("act")), actor="", subjects=[_s(who) for who in _l(row.get("subjects"))])
            else:
                text = text.replace(" was killed by the hero.", " was killed.")
        out.append({**row, "text": text})
    return out


def known(rows: Sequence[Mapping[str, Any]], heard: set[str], *, ended: bool) -> list[dict[str, Any]]:
    """The rows the hero knows (Q-460): heard (``word.heard``), witnessed, or their own quest or story; all of them
    once the campaign has ended."""
    return [dict(row) for row in rows if ended or row.get("witnessed") is True or _s(row.get("word_id")) in heard
            or _s(row.get("kind")) in ("quest", "story")]


__all__ = ["HERO_IDS", "WORD_WEIGHT", "as_read", "as_the_world_knows", "known", "select"]
