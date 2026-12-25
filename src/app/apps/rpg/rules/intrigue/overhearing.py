"""What two people keep between them, heard from hiding (docs/rpg/design/stealth-and-intrigue.md, section 12). Pure.

Two awake in one place who both hold the same guarded fact (``when_trusted`` or ``never``) speak of it only where they
think nobody hears: the hero must be hidden there. Code picks the fact, the hero rolls ``notice``, and only a roll that
was won gives it: ``KnowledgeShared`` for each of the two, marked ``overheard``, and only then to the writer of their
lines. Won or lost, the two are marked for the day (``Overheard``), and nothing is picked for them again before the next.

A fact is not picked while the hero knows it already, where it tells a secret somebody else keeps (one of the two's own
may be the very thing they both know: the author gave it to them as a fact), or while a thread of the story keeps back a
name in it. The lightest goes first: by the trust it needs, then what is never told.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import KnowledgeShared, LeadNoted, Overheard, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue import state as S

DIFFICULTY = {"when_trusted": 13, "never": 16}  # by how it is guarded; one of them cautious makes it harder
CAUTIOUS, CAUTIOUS_FROM = 2, 4
WON = ("strong", "success", "cost")


@dataclass(frozen=True)
class Shared:
    """A guarded fact two people here both hold: whose words it is told in (``lead``), and how hard it is guarded."""

    lead: str
    other: str
    fact_id: str
    text: str
    guarded: str
    trust: int = 0
    hook: bool = False
    subjects: frozenset[str] = frozenset()

    @property
    def pair(self) -> tuple[str, str]:
        return self.lead, self.other


@dataclass(frozen=True)
class Heard:
    """What listening to the two came to."""

    won: bool
    changes: list[StateChange]
    lines: list[str]
    rolls: tuple[dict[str, Any], ...] = ()
    lead_id: str = ""


def pair_key(one: str, other: str) -> str:
    return "|".join(sorted((one, other)))


def marked(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """Whether the hero has listened to these two already today."""
    return _d(S.part_of(simulation).get("overheard")).get(pair_key(one, other)) == L.today(simulation)


def never_told(simulation: Mapping[str, Any], npc_id: str) -> frozenset[str]:
    """What the hero overheard of ``npc_id``'s, who has told them none of it and doesn't know they heard."""
    return frozenset(_s(fact) for fact in _l(_d(_d(_sections.dialogue_of(simulation)).get("overheard")).get(npc_id)))


def _guarded(world: Mapping[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """Each person's guarded facts, by person and fact."""
    held: dict[str, dict[str, dict[str, Any]]] = {}
    for entry in map(_d, _l(world.get("knowledge"))):
        for fact in map(_d, _l(entry.get("facts"))):
            if _s(fact.get("shares")) in DIFFICULTY and _s(fact.get("fact_id")) and _s(fact.get("text")):
                held.setdefault(_s(entry.get("npc_id")), {})[_s(fact.get("fact_id"))] = fact
    return held


def _kept_back(simulation: Mapping[str, Any], text: str, pair: tuple[str, str]) -> bool:
    """Whether it tells a secret of anybody but the two, or a name a thread of the story hasn't brought out."""
    from app.apps.rpg.rules.arc import threads
    from app.apps.rpg.rules.secrets import names_a_secret, secrets_held

    others = {npc: row for npc, row in _d(L.world_of(simulation).get("npcs")).items() if npc not in pair}
    return names_a_secret(text, secrets_held(others)) or any(
        threads.names_in(text, threads.unrevealed_names(simulation, row)) for row in threads.unresolved(simulation))


def shared(simulation: Mapping[str, Any], people: Sequence[str], *, present: frozenset[str] = frozenset()
           ) -> list[Shared]:
    """What any two of ``people`` (awake, and none of the hero's party) could be heard speaking of now, one for each
    pair, by who they are: nothing about somebody in ``present`` but the two."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.ambient_talk_topics import _named_in, _people_named
    from app.apps.rpg.rules.routines import with_hero

    world = _d(_sections.world_model_of(simulation))
    held = _guarded(world)
    among = sorted(npc for npc in set(people) if npc in held)
    if len(among) < 2:
        return []
    young = K.minors(simulation)
    out_of_it = set(with_hero(simulation)) | set(young)
    among = [npc for npc in among if npc not in out_of_it]
    known = {_s(fact) for facts in _d(_d(_sections.dialogue_of(simulation)).get("known_facts")).values()
             for fact in _l(facts)}
    found = []
    for one, other in combinations(among, 2):
        if marked(simulation, one, other):
            continue
        both = []
        for fact_id in sorted((set(held[one]) & set(held[other])) - known):
            rows = held[one][fact_id], held[other][fact_id]
            text = _s(rows[0].get("text"))
            named = [value for key in ("topics", "concerns") for value in _l(rows[0].get(key))]
            subjects = frozenset(_people_named(world, named)) | frozenset(_named_in(world, text))
            if (subjects - {one, other}) & (present | set(young)) or _kept_back(simulation, text, (one, other)):
                continue
            guarded = "never" if "never" in {_s(row.get("shares")) for row in rows} else "when_trusted"
            both.append(Shared(one, other, fact_id, text, guarded,
                               max(int(row.get("trust_needed") or 0) for row in rows),
                               any(row.get("hook") is True for row in rows), subjects))
        if both:
            found.append(min(both, key=lambda fact: (DIFFICULTY[fact.guarded], fact.trust, fact.fact_id)))
    return found


def between(simulation: Mapping[str, Any], speakers: Sequence[str]) -> Shared | None:
    """What these two could be heard speaking of now, by a hero hidden from them; None for nothing."""
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.intrigue.hiding import concealed

    if len(set(speakers)) != 2 or concealed(simulation) is None:
        return None
    here = ambient_talk.people_here(simulation, routines.hero_location(simulation), routines.clock(simulation),
                                    hearing="room", addressee="")
    if not set(speakers) <= set(here.pool):
        return None
    return next(iter(shared(simulation, speakers, present=frozenset(here.present))), None)


def hear(simulation: Mapping[str, Any], fact: Shared, *, turn_key: str, revision: int = 0) -> Heard:
    """The hero listens to the two from hiding: the roll decides whether the fact is theirs."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime.notice import named
    from app.apps.rpg.rules.quest.leads import note_lead
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.rules.undertakings.bent import character_of

    careful = any(character_of(simulation, npc).trait("caution") >= CAUTIOUS_FROM for npc in fact.pair)
    tried = check(simulation, "notice", fact.lead, turn_key=turn_key,
                  difficulty=DIFFICULTY[fact.guarded] + (CAUTIOUS if careful else 0),
                  second_chance=True)
    won = tried.band in WON
    who = named(L.world_of(simulation), list(fact.pair))
    made: list[StateChange] = [*tried.changes, Overheard(
        pair=pair_key(*fact.pair), place_id=hero_location(simulation), day=L.today(simulation), won=won)]
    if not won:
        return Heard(False, made, [*tried.lines, f"{who} lower their voices, too low for you to hear."],
                     tuple(tried.rolls))
    told = [KnowledgeShared(npc_id=npc, fact_id=fact.fact_id, overheard=True) for npc in fact.pair]
    noted = note_lead(simulation, fact.lead, told[:1], pledge=False, topics=(), revision=revision) if fact.hook else []
    lead_id = next((change.lead_id for change in noted if isinstance(change, LeadNoted)), "")
    return Heard(True, [*made, *told, *noted],
                 [*tried.lines, f"From hiding you hear {who} speak of something they keep between them."],
                 tuple(tried.rolls), lead_id)


def day_over(simulation: Mapping[str, Any], *, minute: int) -> list[StateChange]:
    """The tick's part: whom the hero listened to on days gone by is forgotten."""
    today = minute // L.MINUTES_PER_DAY
    kept = _d(S.part_of(simulation).get("overheard"))
    return [Overheard(day=today)] if any(day != today for day in kept.values()) else []


__all__ = ["DIFFICULTY", "Heard", "Shared", "between", "day_over", "hear", "marked", "never_told", "pair_key", "shared"]
