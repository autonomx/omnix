"""What kin do (docs/rpg/design/family.md, section 5). Pure.

- **Word passes** (Q-390): the first turn the hero is present with someone or talks with them, their close kin's
  regard of the hero passes to them once (``kin_word``: the furthest-from-0 trust ÷ 5, toward 0, held to −10..+10).
- **News reaches kin on a fixed day** (Q-389): a death (``DEATH_CHANGES``), the hero's attack, or a quest done for
  someone is sent to their close kin (at most 12, closest first), each record decided at the event, once: the place,
  the recipient's home, the tie of that moment, whom they blame and the due day (the day after within one settlement,
  else the law's word's days, ``NO_ROUTE_DAYS`` where no road joins them). For a death the list is read before its
  ties end: the records first, then ``KinUntied`` (``death``) for each standing tie of the dead.
- **On the due day** (the day rule, ``family_day``) the news lands: ``KinLearned``, the regard of the table when the
  hero is blamed, grief, and a feud's seeded roll; a recipient who died first never hears (``undelivered``). The
  ``heard`` memory is written the next time the hero is with them (``heard_memories``). News of what a guise did
  names the guise (``told_of``), and becomes the hero's once it turns out (stealth-and-intrigue.md, section 7).
- **A feud** (one avenger per death) ends when the avenger dies, forgives (trust above 40) or a year of the world
  passes.
- **Estates** (Q-401): the dead person's account goes to the first heir of ``estate_heirs_of``; the economy executes it
  (``EstateSettled``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged, EstateSettled, FeudEnded, FeudSworn, KinLearned, KinNewsNamed, KinNewsSent, KinUntied, MemoryNoted,
    PresenceChanged, QuestStatusChanged, RegardChanged, StallKept, StateChange, WordPassed,
)
from app.apps.rpg.foundation.state.family_book import DEATH_CHANGES
from app.apps.rpg.rules.family.kin import lineage_of
from app.apps.rpg.rules.family.told_of import (
    Told, heard_as, its_id, of_a_killing, of_a_quest_done, of_a_rescue, of_an_attack, turned_out,
)
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.quest.layers import served

WORD_SHARE, WORD_MOST = 5, 10
HEARERS_MOST = 12
GRIEF_DAYS = 30
FORGIVES_AT = 40
FEUD_CHANCE = {"hot": 30, "even": 10, "meek": 0}
# Regard when the hero is blamed (section 5's table): by the event and the tie of that moment.
KILLED_REGARD = {"partner": -40, "parent": -40, "child": -40, "sibling": -25}
ATTACKED_REGARD = -10
RESCUE_REGARD = 10  # one of theirs freed from those who held them (stealth-and-intrigue.md, 15)
QUEST_REGARD = 5
_ORDER = {"partner": 0, "parent": 1, "child": 2, "sibling": 3}


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return K.people(simulation)


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(_people(simulation).get(person)).get("name")) or person


def _trust(simulation: Mapping[str, Any], person: str) -> int | None:
    row = _d(simulation.get("relationship_state")).get(person)
    if not isinstance(row, Mapping):
        return None
    value = row.get("trust", row.get("score"))
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _family(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return K.family_of(simulation)


# --- word passing ----------------------------------------------------------------------------------------------------


def _met(changes: Sequence[StateChange]) -> list[str]:
    found: list[str] = []
    for change in changes:
        named = (change.present_npc_ids if isinstance(change, PresenceChanged)
                 else (change.npc_id,) if isinstance(change, DialogueExchanged) else ())
        found += [person for person in named if person and person not in found]
    return found


def word_passing(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """Each person met or spoken with this turn, not yet in ``word_passed``: the kin's word of the hero, once."""
    passed = set(_family(simulation).get("word_passed") or ())
    people = _people(simulation)
    made: list[StateChange] = []
    fresh = [person for person in _met(changes) if person in people and person not in passed]
    for person in fresh:
        known = [(trust, kin) for kin in K.close_kin(simulation, person)
                 if (trust := _trust(simulation, kin)) is not None and kin != K.HERO]
        if not known:
            continue
        trust, kin = sorted(known, key=lambda row: (-abs(row[0]), -row[0], row[1]))[0]
        delta = max(-WORD_MOST, min(WORD_MOST, int(trust / WORD_SHARE)))
        if delta:
            made.append(RegardChanged(npc_id=person, name=_name(simulation, person), delta=delta, reason="kin_word",
                                      deed=kin))
    if fresh:
        made.insert(0, WordPassed(npc_ids=tuple(sorted(fresh))))
    return made


# --- news ------------------------------------------------------------------------------------------------------------


def _hero_place(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def due_day(simulation: Mapping[str, Any], day: int, place: str, home: str) -> int:
    """The day news of an event on ``day`` at ``place`` reaches someone whose home is ``home`` (section 5): the day
    after within one settlement, else the days word takes between them by the messengers (at least 1), on word's one
    rule (news-and-reputation.md, section 4: ``word.travel.arrival_days`` with ``messengers``), ``NO_ROUTE_DAYS``
    where no open path joins them."""
    from app.apps.rpg.rules.word import travel as T

    if not (place and home):
        return day + 1
    return day + max(1, T.days_to(simulation, place, home, messengers=True))  # a home in no settlement by its path


def _hearers(simulation: Mapping[str, Any], person: str) -> list[tuple[str, str]]:
    """Close kin who hear, closest first (partner, parents, children, siblings; ties by id), at most 12."""
    close = [(other, word) for other, word in K.close_kin(simulation, person).items() if other != K.HERO]
    return sorted(close, key=lambda row: (_ORDER.get(row[1], 9), row[0]))[:HEARERS_MOST]


def _witnesses(simulation: Mapping[str, Any], changes: Sequence[StateChange], victim: str,
               seen: Mapping[str, Any] | None) -> list[str]:
    """Who saw the hero do it (a witness's memory names them): those there and awake besides the victim, not of the
    party (``seen``: as in ``people_memory.witnessed``)."""
    from app.apps.rpg.rules.noticing import onlookers
    from app.apps.rpg.rules.routines import companions
    from app.apps.rpg.rules.word.deeds import presence

    party = set(companions(simulation))
    return [other for other in onlookers(simulation, changes, presence(simulation) if seen is None else seen)
            if other not in party and other != victim]


def _events(simulation: Mapping[str, Any], changes: Sequence[StateChange], seen: Mapping[str, Any] | None,
            whom: Reading) -> list[tuple[str, str, Told]]:
    """The turn's news: (person, event, of whom it is told), each person once, a death first."""
    found: dict[str, tuple[str, Told]] = {}
    for change in changes:
        if change.type in DEATH_CHANGES:
            person = _s(getattr(change, "npc_id", ""))
            saw = _witnesses(simulation, changes, person, seen) if change.type == "person_finished" else []
            found[person] = ("killed" if change.type == "person_finished" else "died",
                             of_a_killing(simulation, saw, whom))
    for change in changes:
        if isinstance(change, RegardChanged) and change.reason == "attacked" and change.npc_id not in found:
            found[change.npc_id] = ("attacked", of_an_attack(simulation, change.npc_id, whom))
        elif isinstance(change, RegardChanged) and change.reason == "rescued" and change.npc_id not in found:
            found[change.npc_id] = ("rescued", of_a_rescue(simulation, change.npc_id, whom))
        elif isinstance(change, QuestStatusChanged) and change.status == "completed":
            quests = _d(_sections.quest_state_of(simulation)).get("quests") or ()
            quest = next((_d(row) for row in quests if _s(_d(row).get("quest_id")) == change.quest_id), {})
            giver = _s(quest.get("giver_id") or quest.get("offered_by")) if served(quest) else ""
            if giver and giver in _people(simulation) and giver not in found:
                found[giver] = ("quest", of_a_quest_done(simulation, giver, change.quest_id, whom))
    return [(person, event, told) for person, (event, told) in found.items() if person]


def news_of(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
            seen: Mapping[str, Any] | None = None, whom: Reading | None = None) -> list[StateChange]:
    """The turn's news sent to kin, then the dead's ties ended (``simulation`` as the turn leaves it: a death's ties
    still stand, since only family's own changes end them). A death that carries where and when it happened
    (``PersonDied``, living-world.md section 4) is dated from them, not from the hero's place at the turn's end.
    ``seen`` is who was there and awake as the turn was resolved, who alone can say whose doing a killing was;
    ``whom`` is whom each of them took the hero for."""
    today, here = K.today(simulation), _hero_place(simulation)
    where = {_s(change.npc_id): (_s(getattr(change, "place", "")) or here, int(getattr(change, "day", today)))
             for change in changes if change.type == "person_died"}
    records: list[dict[str, Any]] = []
    untied: list[StateChange] = []
    sent = {record_id: _d(row) for record_id, row in _d(_family(simulation).get("news")).items()}
    whom = whom or Reading()
    ending: set[str] = set()  # two deaths in a turn that share a tie end it once
    for person, event, told in _events(simulation, changes, seen, whom):
        place, day = where.get(person, (here, today))
        for other, tie in _hearers(simulation, person):
            of = told.to(other)
            # one record an event a day: a second the same day adds nothing, but one of somebody else
            record_id = its_id(sent, f"news:{event}:{person}:{other}:{day}", of)
            if not K.alive(simulation, other) or not record_id:
                continue
            sent[record_id] = of
            home = _s(_d(_people(simulation).get(other)).get("location_id"))
            records.append({"id": record_id, **of, "about": person, "event": event,
                            "day": day, "place": place, "to": other, "home": home, "tie": tie,
                            "due": due_day(simulation, day, place, home)})
        if event in ("killed", "died"):
            for tie in K.ties_of(simulation, person):
                if _s(tie.get("id")) not in ending:
                    ending.add(_s(tie.get("id")))
                    untied.append(KinUntied(tie_id=_s(tie.get("id")), day=day, why="death"))
                    if tie.get("kind") == "partner":
                        from app.apps.rpg.rules.family.matches import ended

                        untied += ended(simulation, tie)
    return ([KinNewsSent(records=records)] if records else []) + untied


def heard_memories(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                   revision: int) -> list[StateChange]:
    """Landed news written as a ``heard`` memory when the hero is with its recipient, once."""
    from app.apps.rpg.foundation.state.changes import NewsHeard
    from app.apps.rpg.rules.people_memory import memory_id, memory_per_person, today
    from app.apps.rpg.rules.routines import present_now

    here = set(present_now(simulation)[1]) | set(_met(changes))
    due = [(record_id, _d(row)) for record_id, row in sorted(_d(_family(simulation).get("news")).items())
           if _d(row).get("status") == "delivered" and not _d(row).get("heard") and _s(_d(row).get("to")) in here]
    if not due:
        return []
    made: list[StateChange] = []
    for record_id, row in due:
        about, event = _s(row.get("about")), _s(row.get("event"))
        guise = {} if row.get("blamed") else _d(row.get("guise"))
        text = heard_as(simulation, row, _name(simulation, about))
        made.append(MemoryNoted(npc_id=_s(row.get("to")), memory_id=memory_id(revision, _s(row.get("to")), record_id),
                                day=today(simulation), kind="heard", guise=guise,
                                subject=K.HERO if row.get("blamed") else _s(guise.get("look"))[:200] or about,
                                text=f"I heard {text}."[:160],
                                importance=4 if event in ("killed", "died") else 2,
                                keep=memory_per_person(simulation)))
    return [*made, NewsHeard(record_ids=tuple(record_id for record_id, _ in due))]


# --- the day rule ----------------------------------------------------------------------------------------------------


def _temper(simulation: Mapping[str, Any], person: str) -> str:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    value = profile_of(simulation, person).trait("temper")
    return "hot" if value >= 4 else "even" if value == 3 else "meek"


def _landing(simulation: Mapping[str, Any], record_id: str, row: Mapping[str, Any], day: int,
             sworn: set[str]) -> tuple[list[StateChange], list[str]]:
    to, about, event = _s(row.get("to")), _s(row.get("about")), _s(row.get("event"))
    from app.apps.rpg.rules.family.funerals import remembered

    if not K.alive(simulation, to):
        return [KinLearned(record_id=record_id, delivered=False, day=day),
                *remembered(simulation, row, day, delivered=False)], []
    guise = _d(row.get("guise"))
    named = [KinNewsNamed(record_id=record_id, day=day)] if turned_out(simulation, row) else []
    blamed = row.get("blamed") is True or bool(named)
    death = event in ("killed", "died")
    angry = event == "killed" and (blamed or bool(guise))  # with whoever they were told of: ``at`` is that look
    grief = {"since": day, "until": day + GRIEF_DAYS, "angry": angry, "for": about,
             **({"at": guise} if guise and not blamed else {})} if death else {}
    # the hero at the death's funeral, remembered as the news reaches them (belief-and-culture.md, 11, Q-549)
    made: list[StateChange] = [*named, KinLearned(record_id=record_id, day=day, grief=grief),
                               *remembered(simulation, row, day, delivered=True)]
    if not blamed:
        return made, []
    moved, lines = _blamed(simulation, row, day, sworn)
    return made + moved, lines


def _blamed(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int,
            sworn: set[str]) -> tuple[list[StateChange], list[str]]:
    """What it does to somebody to learn that it was the hero: their regard, and for a killing the feud's roll and the
    price. One who knew it and kept it to themself shows it first."""
    from app.apps.rpg.rules.intrigue.as_seen import show_first

    to, about, event, tie = _s(row.get("to")), _s(row.get("about")), _s(row.get("event")), _s(row.get("tie"))
    angry = event == "killed"
    made: list[StateChange] = []
    if angry and f"shown:{to}" not in sworn:
        sworn.add(f"shown:{to}")
        made += show_first(simulation, to, None)
    delta = (KILLED_REGARD.get(tie, 0) if event == "killed" else ATTACKED_REGARD if event == "attacked"
             else RESCUE_REGARD if event == "rescued" else QUEST_REGARD if event == "quest" else 0)
    if delta:
        made.append(RegardChanged(npc_id=to, name=_name(simulation, to), delta=delta, reason=f"kin_{event}",
                                  deed=about))
    from app.apps.rpg.rules.settings import family_on

    # One feud a victim, and one an avenger at a time: two kin's deaths landing the same day swear one, and post one
    # price (a second on the same head is refused by the law). No new feud with Family Off (Q-395).
    if (angry and about not in sworn and f"by:{to}" not in sworn and tie in KILLED_REGARD
            and not K.is_minor(simulation, to) and family_on(simulation)):
        seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
        roll = rng_for(seed, day, "family:feud", stable_sub_index(f"{to}:{about}")).randrange(100)
        if roll < FEUD_CHANCE[_temper(simulation, to)]:
            from app.apps.rpg.rules.crime.bounties import private_posted

            sworn.update({about, f"by:{to}"})
            priced = private_posted(simulation, to)  # a price on the hero's head, if they can pay (crime's)
            from app.apps.rpg.rules.family.matches import feud_rival

            feud = {"id": f"feud:{about}", "avenger": to, "victim": about, "since": day,
                    "until": day + K.year_days(simulation), "means": "bounty" if priced else "road"}
            made.append(FeudSworn(feud=feud))
            made += [*priced, *feud_rival(simulation, feud, open_=True)]
            if priced:
                return made, [f"Word reaches you: {_name(simulation, to)} has put a price on your head, for "
                              f"{_name(simulation, about)}."]
    return made, []


def family_day(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """The day rule, at each midnight crossed: news due by the day lands (ids in order), and feuds end."""
    day = after // K.MINUTES_PER_DAY
    family = _family(simulation)
    sworn = {_s(_d(row).get("victim")) for row in _d(family.get("feuds")).values()}
    sworn |= {f"by:{_s(_d(row).get('avenger'))}" for row in _d(family.get("feuds")).values()
              if _d(row).get("status") == "open"}  # an avenger with an open feud swears no second
    made: list[StateChange] = []
    lines: list[str] = []
    for record_id, row in sorted(_d(family.get("news")).items()):
        row = _d(row)
        if row.get("status") == "due" and int(row.get("due") or 0) <= day:
            landed, said = _landing(simulation, record_id, row, day, sworn)
            made += landed
            lines += said
        elif (_d(row.get("guise")) and row.get("status") == "delivered" and row.get("event") in ("killed", "attacked")
              and day - int(row.get("landed") or 0) <= K.year_days(simulation)
              and K.alive(simulation, _s(row.get("to"))) and turned_out(simulation, row)):
            moved, said = _blamed(simulation, row, day, sworn)  # as though the news had come today, once
            made += [KinNewsNamed(record_id=record_id, day=day), *moved]
            lines += said
    for feud_id, row in sorted(_d(family.get("feuds")).items()):
        row = _d(row)
        if row.get("status") != "open":
            continue
        avenger = _s(row.get("avenger"))
        why = ("died" if not K.alive(simulation, avenger) else
               "forgave" if (_trust(simulation, avenger) or 0) > FORGIVES_AT else
               "lapsed" if day >= int(row.get("until") or 0) else "")
        if why:
            from app.apps.rpg.rules.crime.bounties import private_withdrawn

            from app.apps.rpg.rules.family.matches import feud_rival

            priced = private_withdrawn(simulation, avenger) if row.get("means") == "bounty" else []  # its own only
            made += [FeudEnded(feud_id=feud_id, why=why, day=day), *priced,
                     *feud_rival(simulation, {**row, "id": feud_id}, open_=False)]
    from app.apps.rpg.rules.family.home import home_day

    household, said = home_day(simulation, day)  # births, care, milestones, requests, expenses (sections 6 to 8)
    del before
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.family.lives import lives_day

    # the world's people's own lives (living-world.md, section 4), on the day as the steps above leave it
    after_home = simulation
    if made or household:
        document, _ = reduce({"simulation_state": dict(simulation)}, [*made, *household])
        after_home = _d(_sections.simulation_state_of(document))
    return made + household + lives_day(after_home, day), lines + said


# --- estates ---------------------------------------------------------------------------------------------------------


def estate_heirs_of(simulation: Mapping[str, Any], person: str) -> list[str]:
    """The estate's order (section 5, Q-401), living heirs first in each group: the wed partner (a ``couple`` one only
    where the customs say ``couple_inherits``), the line (``lineage_of`` under the estate rule), the parents, the
    siblings then their lines, the grandparents then their lines; never a partner's kin or an in-law."""
    from app.apps.rpg.rules.belief.cultures import family_custom

    rule = _s(family_custom(simulation, person, "estate_lineage")) or "blood_and_adoption"
    every = K.ties_of(simulation, person, include_ended=True)
    order: list[str] = []
    partners = [tie for tie in every if tie.get("kind") == "partner" and tie.get("ended") in (None, "")
                and (tie.get("state") == "wed" or (tie.get("state") == "couple"
                                                 and family_custom(simulation, person, "couple_inherits")))]
    order += [K.other_end(tie, person) for tie in partners]
    line = lineage_of(simulation, person, rule)
    parents = sorted(K.other_end(tie, person) for tie in every
                     if tie.get("kind") == "parent" and _s(tie.get("b")) == person)
    siblings_and_lines = [other for other in line if other not in _descendants(simulation, person, rule)]
    descendants = [other for other in line if other not in siblings_and_lines]
    order += descendants + parents + siblings_and_lines
    for parent in parents:
        for grand in sorted(K.other_end(tie, parent) for tie in K.ties_of(simulation, parent, include_ended=True)
                            if tie.get("kind") == "parent" and _s(tie.get("b")) == parent):
            order += [grand, *(other for other in lineage_of(simulation, grand, rule)
                               if other not in (parent, person) and other not in _descendants(simulation, parent, rule))]
    seen: set[str] = set()
    heirs = []
    for other in order:
        if other and other != person and other not in seen:
            seen.add(other)
            heirs.append(other)
    return heirs


def _descendants(simulation: Mapping[str, Any], person: str, rule: str) -> set[str]:
    line, found = lineage_of(simulation, person, rule), set()
    stack = [person]
    while stack:
        at = stack.pop()
        for tie in K.ties_of(simulation, at, include_ended=True):
            child = _s(tie.get("b"))
            if tie.get("kind") == "parent" and _s(tie.get("a")) == at and child in line and child not in found:
                found.add(child)
                stack.append(child)
    return found


def estates(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[StateChange]:
    """Each dead person's estate this turn, to its first living heir (the same settlement first), else the
    settlement's treasury; held for a child heir."""
    from app.apps.rpg.rules.crime.law import settlement_of

    book = _d(_sections.world_economy_of(simulation))
    world = _d(_sections.world_model_of(simulation))
    day = K.today(simulation)
    done = set(_d(_family(simulation).get("estates")))
    made: list[StateChange] = []
    for change in changes:
        dead = _s(getattr(change, "npc_id", "")) if change.type in DEATH_CHANGES else ""
        if not dead or dead in done or not coin_book.part_of(book, dead):
            continue
        from app.apps.rpg.rules.crime.bounties import open_record, private_law, private_withdrawn

        withdrawn = private_withdrawn(simulation, dead)  # a price they put on the hero returns into their estate
        made += withdrawn
        record = open_record(simulation, private_law(dead))
        amount = coin_book.cash_of(book, dead) + (  # back to the dead's own account only (a household's stays there)
            int(record.get("amount") or 0) if withdrawn and _s(record.get("from")) == dead else 0)
        home = settlement_of(world, _s(_d(_people(simulation).get(dead)).get("location_id")))
        living = [heir for heir in estate_heirs_of(simulation, dead) if K.alive(simulation, heir) and heir != K.HERO]
        near = [heir for heir in living if settlement_of(world, _s(_d(_people(simulation).get(heir)).get(
            "location_id"))) == home]
        heir = (near or living or [""])[0]
        held = bool(heir) and K.is_minor(simulation, heir)
        made.append(EstateSettled(npc_id=dead, heir=heir, treasury="" if heir else coin_book.treasury_of(home),
                                  amount=amount, day=day, held=held))
        if held:
            runner = stall_runner(simulation, heir, dead)
            made += [StallKept(provider_id=provider_id, heir=heir, runner=runner, day=day)
                     for provider_id in stalls_of(simulation, dead)]
        done.add(dead)
    return made


def stalls_of(simulation: Mapping[str, Any], person: str) -> list[str]:
    """The sellers ``person`` kept (a provider that is them, or that they keep), in id order."""
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    return [provider_id for provider_id, row in sorted(providers.items())
            if person in (provider_id, _s(_d(row).get("npc_id")))]


def stall_runner(simulation: Mapping[str, Any], child: str, dead: str) -> str:
    """Who runs a dead seller's stall for their child heir (section 5): the child's guardian, else the grown close
    kin they live with (where the child is), never the hero; "" when no one can, and the stall closes."""
    people = _people(simulation)
    where = _s(_d(people.get(child)).get("location_id"))

    def able(person: str) -> bool:
        return person not in ("", dead, K.HERO) and K.alive(simulation, person) and not K.is_minor(simulation, person)

    guardians = [K.other_end(tie, child) for tie in K.ties_of(simulation, child)
                 if tie.get("kind") == "guardian" and _s(tie.get("b")) == child]
    kin = [person for person in K.close_kin(simulation, child)
           if where and _s(_d(people.get(person)).get("location_id")) == where]
    return next((person for person in [*sorted(guardians), *kin] if able(person)), "")
