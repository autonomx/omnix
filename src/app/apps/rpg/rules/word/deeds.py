"""The hero's deeds as word (news-and-reputation.md, section 3; Q-410, Q-411, Q-422). Pure.

The step of ``turn_consequences`` before the talk around the hero reads every change the turn committed by then and makes a word for each deed
the acts table names, with who was present captured after the resolution and before the world's tick (``presence``,
by crime's own ``notice.present``) and dated by the resolution's day and minute. Every deed is a word, whoever saw it:
one only the party saw, or out of every settlement's reach, is a **record**, never released. A fight's subjects are its
every foe down or yielded; a subject is a witness for naming and the one-witness penalty, never toward the crowd. An
offence's word is held while crime's answer can still change (``crime/record.answer_open``), struck when no report is
due (``report_due``), else released; an attack's living victim talks, so its word is released whatever was decided.
A quest done away from its giver is released at the giver's settlement when word of it would get there.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CaptiveFreed,
    CombatAdvanced,
    CombatEnded,
    CompanionDied,
    ContestResolved,
    ItemRemoved,
    Jailed,
    MemoryNoted,
    OfficeFilled,
    PersonFinished,
    QuestStatusChanged,
    StateChange,
    TradeChanged,
    TreatmentGiven,
    YieldedSettled,
)
from app.apps.rpg.rules.deeds import ROBBING, spared
from app.apps.rpg.rules.intrigue import fame as F
from app.apps.rpg.rules.intrigue.seen_as import THE_HERO, Seen, seen_in
from app.apps.rpg.rules.intrigue.state import look_now, words
from app.apps.rpg.rules.noticing import UNNOTICED_KINDS, deciders
from app.apps.rpg.rules.quest.layers import served
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.foundation.state.settlements import settlement_of

HERO = S.HERO
DESCRIBED = "a stranger"  # the hero, where a telling doesn't name them (looks.md keeps no look for the hero)
NOT_OFFENCE_WORD = frozenset({"assault", "killing"})  # an attack and a killing have words of their own


def presence(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Who was present at the resolution's minute, awake by crime's own test, and when: captured in ``run.py`` from the
    document the resolution left, before the world's tick moves anyone (section 3)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import present
    from app.apps.rpg.rules.intrigue.hiding import concealed

    who = present(simulation, "")
    awake = sorted(who.awake) if concealed(simulation) is None else []  # nobody knows the hero is there
    return {"place": routines.hero_location(simulation), "day": R.day_of(simulation),
            "minute": R.minute_of(simulation), "awake": awake}


def witnesses(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange]) -> dict[str, Any]:
    """``presence`` for the turn's deeds: as the resolution left it (``after``), but for a turn that carried the hero
    off, out of a fight that ended or to the cells. Its deeds were done where it began (``before``): whoever is where
    the hero wakes saw none of them."""
    from app.apps.rpg.rules import routines

    carried = any(isinstance(change, (CombatEnded, Jailed))
                  or isinstance(change, CombatAdvanced) and _d(change.combat_state).get("active") is False
                  for change in changes)
    moved = routines.hero_location(before) != routines.hero_location(after)
    return presence(before if carried and moved else after)


def _fight_foes(changes: Sequence[StateChange]) -> list[dict[str, Any]]:
    """The foes a fight won this turn left down or yielded (as the fight counts its victory)."""
    fight = next((change for change in reversed(changes) if isinstance(change, CombatAdvanced)), None)
    state = _d(fight.combat_state) if fight is not None else {}
    won = (state.get("active") is False and _s(state.get("ended_reason")) == "enemy_side_defeated") or any(
        isinstance(change, CombatEnded) and change.outcome == "victory" for change in changes)
    if not won:
        return []
    return [_d(row) for row in _d(state.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy"
            and (int(_d(row).get("hp") or 0) <= 0 or _s(_d(row).get("status")) == "yielded")]


def _subject_of(row: Mapping[str, Any]) -> str:
    return _s(row.get("npc_id")) if _s(row.get("kind")) == "person" else _s(row.get("definition_id"))


def _named(simulation: Mapping[str, Any], witnesses: Sequence[str], settlement: str, day: int) -> bool:
    """A release names the hero (section 3) when a witness knew their name, the hero is known or famous at the
    release's settlement, or someone of that settlement has heard the name (the hero gave it there)."""
    from app.apps.rpg.rules.dialogue.names import knows_hero_name
    from app.apps.rpg.rules.intrigue.seen_as import fooled

    if any(knows_hero_name(simulation, npc) and not fooled(simulation, npc) for npc in witnesses):
        return True
    if settlement and R.hero_known_at(simulation, settlement, day):
        return True
    world = T.world_of(simulation)
    return bool(settlement) and any(
        T.unit(world, _s(_d(person).get("location_id"))) == settlement and knows_hero_name(simulation, npc)
        for npc, person in sorted(_d(world.get("npcs")).items()))

RESCUED_BY = frozenset({"paid", "spoken", "disguise", "secret", "force"})  # the hero's ways of freeing a captive


class _Maker:
    """The step's words, each made once, in order."""

    def __init__(self, simulation: Mapping[str, Any], seen: Mapping[str, Any]) -> None:
        self.simulation = simulation
        self.world = T.world_of(simulation)
        self.place = _s(seen.get("place"))
        self.day = int(seen.get("day") or 0)
        self.minute = int(seen.get("minute") or 0)
        from app.apps.rpg.rules import routines

        self.party = set(routines.companions(simulation)) | {HERO}
        self.present = [npc for npc in _l(seen.get("awake")) if _s(npc) not in self.party]
        self.changes: list[StateChange] = []

    def exists(self, word_id: str) -> bool:
        return R.exists(self.simulation, word_id, self.changes)

    def make(self, word_id: str, act: str, *, subjects: Sequence[str] = (), witnesses: Sequence[str] = (),
             onlookers: Sequence[str] = (), actor: str = HERO, origins: Sequence[str] | None = None,
             due_at: Mapping[str, int] | None = None, incident: str = "",
             held: Mapping[str, Any] | None = None, weight: int | None = None, named: bool | None = None,
             place: str = "", extra: Mapping[str, Any] | None = None, by: Mapping[str, Seen] | None = None) -> None:
        """One deed's word: a record where no one outside the party saw it, else released (or held, or due). Done as
        somebody else, it is that somebody's (stealth-and-intrigue.md, 9); ``by``: whom an absent giver knew."""
        if not word_id or self.exists(word_id):
            return
        place = place or self.place
        seen_by = sorted(dict.fromkeys(_s(npc) for npc in witnesses if _s(npc) and _s(npc) not in self.party))
        settlement = settlement_of(self.world, place)
        row = R.word_row(word_id=word_id, act=act, day=self.day, minute=self.minute, source="seen", actor=actor,
                         subjects=subjects, place=place, settlement=settlement,
                         base_weight=R.base_weight(self.simulation, act, subjects), witnesses=seen_by,
                         described=DESCRIBED if actor == HERO else "", incident=incident)
        row.update(extra or {})  # a kind's own fields (belief's ``belief``), only on that kind's rows
        if not seen_by:
            self.changes.append(R.made(row))  # a record: the world's proof that it happened (section 3)
            return
        guise = F.as_seen_doing(self.simulation, seen_by, by=by) if actor == HERO else {}
        if guise:
            row.update(guise=guise, described=words(self.simulation, guise["look"]) or DESCRIBED)
        crowd = [npc for npc in onlookers if npc in seen_by and npc not in set(subjects)]
        weight = weight or R.release_weight(self.simulation, act, subjects, onlookers=len(crowd), witnesses=len(seen_by))
        origin_settlement = settlement or T.nearest_settlement(self.simulation, place, self.minute)[0]
        if guise:
            named = bool(guise["name"])
            if F.known_openly(self.simulation, guise["look"], seen_by):
                self.changes += F.put_to_the_hero(self.simulation, guise["look"], origin_settlement, how="told")
        elif named is None:
            named = _named(self.simulation, seen_by, origin_settlement, self.day) if actor == HERO else True
        if held:
            self.changes.append(R.made(row, held={**held, "settlement": origin_settlement, "day": self.day,
                                                  "minute": self.minute, "weight": weight, "named": named}))
            return
        sent, due = R.releases(self.simulation, row, [place] if origins is None else list(origins), day=self.day,
                               weight=weight, named=named, minute=self.minute)
        for settlement_id, when in sorted((due_at or {}).items()):
            if settlement_id not in {item["origin"] for item in sent} | {row["settlement"] for row in due}:
                due.append({"settlement": settlement_id, "day": when, "weight": weight, "named": named,
                            "kind": "release", "start_band": "here", "teller": "world"})
        self.changes.append(R.made(row, sent, due=due))


def _giver_release(maker: _Maker, giver: str) -> tuple[list[str], dict[str, int]]:
    """Where a quest's or a promise's word starts (section 3): at once where the hero is when the person or another
    saw it there; at the person's settlement on the day word would get there when they are elsewhere."""
    from app.apps.rpg.rules.word.reputation import person_settlement

    home = person_settlement(maker.simulation, giver)
    if not maker.place:  # the away path: no one saw it but the giver, released where they are
        return ([home] if home else []), {}
    here = T.unit(maker.world, maker.place)
    origins = [maker.place] if (giver in maker.present or maker.present) else []
    if giver not in maker.present and (home == here or not home):
        return [maker.place], {}  # the giver is elsewhere in this town (or lives nowhere): word starts here
    due: dict[str, int] = {}
    if home and home != here and giver not in maker.present:
        days = T.arrival_days(maker.simulation, maker.place, maker.minute).get(home)
        if days is not None:
            due[home] = maker.day + max(1, days)
    return origins, due


def deeds(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, seen: Mapping[str, Any] | None = None,
          revision: int = 0) -> tuple[list[StateChange], list[str]]:
    """The turn's deeds as word (the consequence step before the talk), and family's events (``world.family_word``).
    ``seen``: who was present after the resolution (none on the away path, where only a lapsed promise is a deed)."""
    from app.apps.rpg.rules.crime import record as CR
    from app.apps.rpg.rules.quest.progress import given_for_a_quest

    if not changes:
        return [], []
    maker = _Maker(simulation, seen or {"place": "", "day": R.day_of(simulation), "minute": R.minute_of(simulation),
                                        "awake": []})
    acts = [change for change in changes if isinstance(change, ActCommitted) and change.outcome == "done"]
    killings = {change.victim_id: change for change in acts if change.kind == "killing"}
    foes = _fight_foes(changes)
    if foes and seen is not None:
        subjects = sorted(dict.fromkeys(_subject_of(row) for row in foes if _subject_of(row)))
        people = [_s(row.get("npc_id")) for row in foes if _s(row.get("kind")) == "person"]
        maker.make(f"fight:{revision}", "defeated", subjects=subjects, witnesses=[*maker.present, *people],
                   onlookers=maker.present)
    let_go = spared(changes)  # not one bound and taken in to the law
    for change in changes:
        if isinstance(change, YieldedSettled) and change.npc_id in let_go and seen is not None:
            maker.make(f"spared:{change.npc_id}:{maker.day}", "spared", subjects=[change.npc_id],
                       witnesses=[*maker.present, change.npc_id], onlookers=maker.present)
        elif isinstance(change, CaptiveFreed) and change.how in RESCUED_BY and seen is not None:
            # They are who tells it (stealth-and-intrigue.md, 15): of the hero only when they say they know the hero.
            hers = F.known_openly(simulation, look_now(simulation), [change.npc_id])
            maker.make(f"rescued:{change.npc_id}:{maker.day}", "rescued", subjects=[change.npc_id],
                       witnesses=[change.npc_id], by={change.npc_id: THE_HERO} if hers else None)
        elif isinstance(change, PersonFinished) and seen is not None:
            act = killings.get(change.npc_id)
            held = _held(simulation, act) if act is not None else None
            incident = CR.incident_of(act.act_id) if act is not None else ""
            if held == "struck":
                maker.make(f"death:{change.npc_id}", "finished", subjects=[change.npc_id], incident=incident)
            else:
                maker.make(f"death:{change.npc_id}", "finished", subjects=[change.npc_id], witnesses=maker.present,
                           onlookers=maker.present, held=held if isinstance(held, dict) else None, incident=incident)
        elif isinstance(change, CompanionDied) and seen is not None:
            maker.make(f"death:{change.npc_id}", "died", actor="", subjects=[change.npc_id],
                       witnesses=maker.present, onlookers=maker.present, weight=None, named=True)
        elif (isinstance(change, ItemRemoved) and change.to_npc and seen is not None
              and not given_for_a_quest(simulation, changes, change)):  # what a quest had them bring is no gift
            # one word a recipient a day: a string of trifles is one gift talked of, not fame by the handful
            maker.make(f"gave:{change.to_npc}:{maker.day}", "gave", subjects=[change.to_npc],
                       witnesses=[*maker.present, change.to_npc], onlookers=maker.present)
        elif isinstance(change, TreatmentGiven) and change.healed and seen is not None:
            # the first care of the hero's that eased an outsider's illness (disease-and-medicine.md, 5): once a course
            maker.make(f"healed:{change.patient}:{change.illness}:{change.caught}", "healed", subjects=[change.patient],
                       witnesses=[*maker.present, change.patient], onlookers=maker.present)
        elif isinstance(change, TradeChanged) and change.reached == "master" and seen is not None:
            # the piece that made the hero a master of a trade (professions.md, 9): once a trade
            maker.make(f"mastered:{change.trade}:{maker.day}", "mastered", witnesses=maker.present, onlookers=maker.present)
        elif isinstance(change, ContestResolved) and change.winner == HERO and seen is not None:
            # a fair's contest won (leisure.md, 2.6): those who lost it tell of it too
            from app.apps.rpg.rules.contests import the

            maker.make(f"won:{change.contest_id}", "won_contest", witnesses=[*maker.present, *change.entrants],
                       onlookers=maker.present, weight=R.BASE_WEIGHT["won_contest"], extra={"contest": the(change.name)})
        elif isinstance(change, QuestStatusChanged) and change.status == "completed" and not change.by_log:
            quest = _quest(simulation, change.quest_id)
            giver = _s(quest.get("giver_id") or quest.get("offered_by"))
            if giver and served(quest):
                origins, due = _giver_release(maker, giver)
                maker.make(f"quest:{change.quest_id}:{maker.day}", "helped", subjects=[giver],
                           witnesses=[*maker.present, giver], onlookers=maker.present, origins=origins, due_at=due,
                           by=None if giver in maker.present else {giver: _given_to(simulation, quest, giver)})
        elif isinstance(change, MemoryNoted) and change.kind == "promised" and change.status in {"kept", "broken"}:
            origins, due = _giver_release(maker, change.npc_id)
            maker.make(f"promise:{change.memory_id}", "kept_word" if change.status == "kept" else "broke_word",
                       subjects=[change.npc_id], witnesses=[*maker.present, change.npc_id], onlookers=maker.present,
                       origins=origins, due_at=due)
        elif isinstance(change, OfficeFilled) and change.how == "appointed" and change.holder in {HERO, "player"}:
            maker.make(f"office:took_office:{change.polity_id}:{change.office_id}:{HERO}:{change.day}", "took_office",
                       subjects=[change.polity_id], witnesses=maker.present, onlookers=maker.present)
    for act in acts:
        if act.kind == "assault" and seen is not None:
            victim = act.victim_id
            maker.make(f"attack:{revision}:{victim}", "attacked", subjects=[victim] if victim else [],
                       witnesses=[*act.present, *([victim] if victim else [])], onlookers=act.present,
                       place=act.place_id or maker.place, incident=CR.incident_of(act.act_id))
        elif act.kind not in NOT_OFFENCE_WORD:
            incident = CR.incident_of(act.act_id)
            # one of the kinds that can go unnoticed says itself who noticed it: whoever was only there saw nothing
            # (conduct-and-character.md, step 1b)
            noticers = sorted({*(() if act.kind in UNNOTICED_KINDS else act.present), *deciders(act)})
            word_id = f"crime:{incident}"
            burned = act.kind == "burn" and act.outcome == "done"  # word names what was burned, not whose it was
            subjects = [act.place_id] if burned else [act.victim_id] if act.victim_id else []
            kind = "robbed" if act.kind in ROBBING else "cheated" if act.kind == "cheat" else "burned" if burned else "offence"
            weight = max(1, min(3, CR.SEVERITY.get(act.kind, 1)))
            held = _held(simulation, act)
            if held == "struck" or not noticers:
                maker.make(word_id, kind, subjects=subjects, place=act.place_id or maker.place, incident=incident)
            else:
                maker.make(word_id, kind, subjects=subjects, witnesses=noticers, onlookers=noticers,
                           place=act.place_id or maker.place, weight=weight if kind == "offence" else None,
                           held=held if isinstance(held, dict) else None, incident=incident)
    if seen is not None:
        _belief_words(maker, changes)
    from app.apps.rpg.rules.word.world import crime_word, family_word, stall_word

    # family's events as word in the same step (section 10), whoever saw them; a person's stall, and another person's
    # crime with no doer until they are charged (undertakings.md, sections 5 and 7)
    family = family_word(simulation, changes, pending=maker.changes)
    stalls = stall_word(simulation, changes, pending=[*maker.changes, *family])
    crimes = crime_word(simulation, changes, pending=[*maker.changes, *family, *stalls])
    return [*maker.changes, *family, *stalls, *crimes], []


def _given_to(simulation: Mapping[str, Any], quest: Mapping[str, Any], giver: str) -> Seen:
    """Whom an absent giver takes whoever did their quest for: the one they gave it to."""
    look = _d(quest.get("look"))
    return seen_in(simulation, giver, _s(look.get("look")), _s(look.get("name")))


def _belief_words(maker: _Maker, changes: Sequence[StateChange]) -> None:
    """Belief's words (belief-and-culture.md, sections 5.1 and 6.1): one ``profaned`` an act, beside the act's own
    word, carrying every violation's holder, seen by those people's memory noted it for; a ``renounced`` by those
    present. A ``profaned`` record's ``minute`` is what a confession's forgiveness point is read against."""
    from app.apps.rpg.foundation.state.changes import CreedLeft, TabooBroken
    from app.apps.rpg.rules.people_memory import SAW_PROFANED

    for change in changes:
        if isinstance(change, TabooBroken):
            saw = [item.npc_id for item in changes if isinstance(item, MemoryNoted) and item.event == SAW_PROFANED
                   and item.subject == change.act]
            violations = [{"kind": _s(_d(entry).get("kind")), "id": _s(_d(entry).get("id")), "taboo": _s(taboo)}
                          for entry in change.holders for taboo in _d(entry).get("taboos") or ()]
            # by the minute: the same subject profaned again later in the day is a second word, not the first
            maker.make(f"profaned:{change.act}:{maker.minute}", "profaned", witnesses=saw, onlookers=saw,
                       place=change.place or maker.place,
                       extra={"belief": {"violations": violations, "sacred": change.sacred}})
        elif isinstance(change, CreedLeft):
            maker.make(f"renounced:{change.creed}:{change.day}", "renounced", witnesses=maker.present,
                       onlookers=maker.present, extra={"belief": {"creed": change.creed}})


def _held(simulation: Mapping[str, Any], act: ActCommitted) -> dict[str, Any] | str | None:
    """Crime's answer for an offence's word now: held while it can change, ``"struck"`` when no report is due, else
    None (released)."""
    from app.apps.rpg.rules.crime import record as CR
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.foundation.state import law_book as LB

    stored = {**(LB.act(L.state(simulation), act.act_id) or act.model_dump()), "act_id": act.act_id}
    if CR.answer_open(simulation, stored):
        return {"act_id": act.act_id}
    return None if CR.report_due(simulation, stored) else "struck"


def _quest(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        if _s(_d(row).get("quest_id") or _d(row).get("id")) == quest_id:
            return _d(row)
    return {}


__all__ = ["DESCRIBED", "deeds", "presence", "witnesses"]
