"""Care (disease-and-medicine.md, sections 5 and 6): the ``treat`` act, in the hero's own hands or a healer's. Pure.

``treat`` reads who is hurt or ill and what is carried, and says what one treatment comes to as changes. A refusal comes
before any roll, supply or fee, and never tells the player of an illness that hasn't shown: a hidden one gets the
answer health gets. What a treatment did to a course nobody can see is not said either. ``eased_by`` is an ability's
``clear_status``, which works as a potion does on a wound and as a kind's own remedy on an illness.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import health_book as B
from app.apps.rpg.foundation.state.changes import (
    ConditionsChanged,
    EffectEnded,
    HealthNoted,
    ItemRemoved,
    PersonCourseChanged,
    PurseChanged,
    StateChange,
    TreatmentGiven,
)
from app.apps.rpg.rules import checks, routines
from app.apps.rpg.rules.crime import cells
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.property import day_wage
from app.apps.rpg.rules.economy.trade import TRUSTED, coins
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import healers, injuries, words
from app.apps.rpg.rules import illness_kits as kits
from app.apps.rpg.rules.health.effects import HERO, rows_of
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.rules.health.sick import off_work
from app.apps.rpg.rules.health.supplies import BANDAGE, REMEDY, SPLINT, remedy_key, stall_remedies
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.foundation.state.reads import person_name as _name
from app.apps.rpg.rules.interactions import items
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.rules.intrigue.gate import fooled
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.wording import health_words, in_sentence
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.economy import standing

DRESS, SET, NURSE, DOSE, EXAMINE = "dress", "set", "nurse", "dose", "examine"
TREATMENTS = (DRESS, SET, NURSE, DOSE, EXAMINE)
WHICH = "Do you dress a wound, set a limb, nurse, give a remedy, or look them over?"
DIFFICULTY = {DRESS: 10, SET: 13, NURSE: 12, EXAMINE: 10}
NURSE_GRAVE = 14
INFIRMARY = 2  # easier, for the hero and a healer alike, in a settlement with one (building-and-places.md, 10.1)
MINUTES = {DRESS: 15, SET: 30, NURSE: 60, DOSE: 5, EXAMINE: 10}
SUPPLY = {DRESS: BANDAGE, SET: SPLINT}
HEALER_BONUS = 6 + 2  # their craft, and the kit every healer carries
WAGES = {DRESS: 1, EXAMINE: 1, SET: 3, NURSE: 3}  # days of the settlement's wage
ALLOWED = {BANDAGE: 4, SPLINT: 2, REMEDY: 2}  # what a healer has for the hero in a day; a remedy's is each kind's
OWN_DAYS, PLAIN_DAYS, NURSED_DAYS = 2, 1, 1
PRESENT_MOST = 8
_WORST = {C.GRAVE: 0, C.SICK: 1, C.RECOVERING: 2}
# Other words for a kind than the world's own name for it and its plain one. A symptom ("a cough") names none.
_ALSO = {"fever": ("fever",), "cough": ("consumption",), "enteric": ("flux", "dysentery", "bloody flux"),
         "rot": ("rot",), "bite": ("rabies",), "infection": ("infection", "infected wound", "blood poisoning")}
_FEVER = "fever"
_Row = Mapping[str, Any]
_Changed = tuple[_Row, "_Row | None"]  # a row as it was and as it is; None: gone


class Treated(RuleOutcome):
    """What tending the sick or the hurt came to."""


def _no(line: str, *changes: StateChange) -> Treated:
    return Treated(changes=list(changes), lines=[line], refused=True)


@dataclass(frozen=True)
class _Patient:
    """Who is treated, and how a line speaks of them."""

    actor: str
    name: str
    rows: tuple[dict[str, Any], ...]

    @property
    def hero(self) -> bool:
        return self.actor == HERO

    def says(self, hero: str, other: str) -> str:
        """``hero`` when it is the hero; else ``other``, with the name where ``{}`` stands."""
        return hero if self.hero else other.replace("{}", self.name)


def here(simulation: _Row) -> list[str]:
    """Who is with the hero to be treated, or to be asked: the party's own first."""
    place = routines.hero_location(simulation)
    waiting = [npc for npc, at in routines.waiting(simulation).items() if at == place]
    return list(dict.fromkeys([*routines.with_hero(simulation), *waiting, *routines.present_now(simulation)[1]]))


def _in_party(simulation: _Row, actor: str) -> bool:
    return actor == HERO or actor in routines.with_hero(simulation) or actor in routines.waiting(simulation)


# -- which illness, which limb, which wound --------------------------------------------------------------------------
def _phrase(text: str) -> str:
    said = " ".join(re.findall(r"\w+", text.casefold()))
    return re.sub(r"^(an?|the|my|his|her|their|your)\s+", "", said)


def kind_named(simulation: _Row, ailment: str) -> str:
    """The kind of illness some words name, by the world's name for it, its plain one or another common one, the
    longest first; "" for words that name none, as a symptom does."""
    said = f" {_phrase(ailment)} "
    if not said.strip():
        return ""
    names = [(_phrase(name), kind) for kind, base in kits.KITS.items()
             for name in (kits.label(simulation, kind), base.name, *_ALSO.get(kind, ()))]
    return next((kind for name, kind in sorted(names, key=lambda row: (-len(row[0]), row[1]))
                 if name and f" {name} " in said), "")


def _living(rows: Iterable[_Row], now: int) -> list[dict[str, Any]]:
    return [course for course in C.courses(rows) if C.stage(course, now) != C.OVER]


def _shows(course: _Row, now: int) -> bool:
    return C.stage(course, now) in _WORST


def _done(course: _Row, treatment: str, now: int) -> bool:
    """Whether this day of the illness's stage has had its nursing, or its dose."""
    at = _d(course.get("nursed")).get("at") if treatment == NURSE else course.get("dosed_at")
    start = C.stage_start(course, now)
    return isinstance(at, int) and at >= start and C.day_of(start, at) == C.day_of(start, now)


def _takes(course: _Row, treatment: str, now: int) -> bool:
    return C.stage(course, now) in {C.SICK, C.GRAVE} and not _done(course, treatment, now)


def _gravest(courses: Iterable[dict[str, Any]], now: int) -> dict[str, Any] | None:
    return min(courses, key=lambda row: (_WORST[C.stage(row, now)], int(row.get("caught") or 0), _s(row.get("illness"))),
               default=None)


def _cannot(who: _Patient, course: _Row, treatment: str, now: int) -> str:
    """Why an illness that is known of takes no care now."""
    if C.stage(course, now) == C.WAITING:
        return "It hasn't come out yet: there is nothing to nurse." if treatment == NURSE else "It hasn't come out yet."
    if C.stage(course, now) == C.RECOVERING:
        return who.says("Your illness is passing by itself; it needs nothing more.",
                        "{}'s illness is passing by itself; it needs nothing more.")
    if treatment == NURSE:
        return who.says("You have been nursed today; more would do nothing.",
                        "{} has been nursed today; more would do nothing.")
    return who.says("You have had a remedy today; another would do nothing.",
                    "{} has had a remedy today; another would do nothing.")


def _nothing(who: _Patient, courses: Iterable[_Row], now: int) -> str:
    """The answer health gets, a hidden illness with it."""
    if any(_shows(course, now) for course in courses):
        return who.says("That isn't what you are ill with, as far as you know.",
                        "That isn't what {} is ill with, as far as you know.")
    return who.says("You aren't ill, as far as you can tell.", "{} isn't ill, as far as you can tell.")


def _ill_with(who: _Patient, treatment: str, named: str, now: int) -> tuple[dict[str, Any] | None, str]:
    """The illness the hero's own care goes to, or why it goes to none (section 5): the one named, if it is known; a
    guess goes to the gravest that shows and isn't known; with none named, the gravest that shows and can take it, else
    a known one that hasn't come out. What it returns can take the care now, but for one still waiting."""
    living = _living(who.rows, now)
    showing = [course for course in living if _shows(course, now)]
    known = [course for course in living if course.get("known") is True]
    if named:
        sure = next((course for course in known if course.get("illness") == named), None)
        if sure is not None:
            waits = C.stage(sure, now) == C.WAITING
            return (sure, "") if waits or _takes(sure, treatment, now) else (None, _cannot(who, sure, treatment, now))
        showing = [course for course in showing if course.get("known") is not True]
    takes = _gravest((course for course in showing if _takes(course, treatment, now)), now)
    if takes is not None:
        return takes, ""
    if (worst := _gravest(showing, now)) is not None:
        return None, _cannot(who, worst, treatment, now)
    waiting = None if named else next((course for course in known if C.stage(course, now) == C.WAITING), None)
    return (waiting, "") if waiting is not None else (None, _nothing(who, living, now))


def _meant(simulation: _Row, who: _Patient, ailment: str, now: int) -> str:
    """The kind of illness some words name for this patient. A "fever" is also what most of them feel like: one whose
    illness is known to be another is nursed for that one ("treat Rhee's fever", of a wound found to have festered)."""
    named = kind_named(simulation, ailment)
    showing = [course for course in _living(who.rows, now) if _shows(course, now)]
    if (named != _FEVER or _phrase(ailment) != _FEVER or not showing
            or any(course.get("known") is not True or course.get("illness") == _FEVER for course in showing)):
        return named
    return ""


def _limb(who: _Patient, ailment: str) -> tuple[dict[str, Any] | None, str]:
    """The limb one setting sets, or why none: the one named, else the earliest taken that can be set."""
    broken = [row for row in injuries.held(who.rows) if injuries.INJURIES[row["kind"]].limb]
    said = _phrase(ailment)
    named = next((limb for limb, word in (("arm", "arms?"), ("leg", "legs?"), ("ribs", "ribs?"))
                  if re.search(rf"\b{word}\b", said)), "")
    if named:
        broken = [row for row in broken if injuries.INJURIES[row["kind"]].limb == named]
    if not broken and named:
        are = "are" if named == "ribs" else "is"
        return None, who.says(f"Your {named} {are} not broken.", "{}'s " + f"{named} {are} not broken.")
    if not broken:
        return None, who.says("You have no broken bone to set.", "{} has no broken bone to set.")
    settable = sorted((row for row in broken if injuries.can_be_set(row)),
                      key=lambda row: (int(row.get("taken") or 0), row["kind"]))
    return (settable[0], "") if settable else (None, "It is set; it needs only time.")


def _wound(who: _Patient) -> tuple[dict[str, Any] | None, str]:
    wound = next((row for row in who.rows if injuries.open_wound(row)), None)
    if wound is None:
        return None, who.says("You have no wound to dress.", "{} has no wound to dress.")
    if wound.get("dressed") is True:
        return None, who.says("Your wound is dressed already.", "{}'s wound is dressed already.")
    return wound, ""


_ONLY_WORN = "What the fighting took comes back with a night's rest, or a healing draught."


def _worn(simulation: _Row, who: _Patient) -> bool:
    """Whether someone has lost health and carries no wound for it: "no wound to dress" alone, told to a hero at half
    their health, didn't say what would help."""
    if any(injuries.open_wound(row) for row in who.rows):
        return False
    held = _d(_sections.player_state_of(simulation)) if who.hero else _d(member(simulation, who.actor))
    return 0 < int(held.get("hp") or 0) < int(held.get("max_hp") or 0)


def _aim(simulation: _Row, who: _Patient, treatment: str, ailment: str, now: int
         ) -> tuple[dict[str, Any] | None, str, int]:
    """What a rolled treatment goes to, why it goes to nothing, and how hard it is: less in a settlement with an
    infirmary."""
    target, why, difficulty = _aimed(simulation, who, treatment, ailment, now)
    return target, why, max(0, difficulty - _infirmary(simulation))


def _infirmary(simulation: _Row) -> int:
    return INFIRMARY if standing.stands_at(simulation, routines.hero_location(simulation), standing.INFIRMARY) else 0


def _aimed(simulation: _Row, who: _Patient, treatment: str, ailment: str, now: int
           ) -> tuple[dict[str, Any] | None, str, int]:
    if treatment == DRESS:
        wound, why = _wound(who)
        return wound, why if wound is not None or not _worn(simulation, who) else f"{why} {_ONLY_WORN}", DIFFICULTY[DRESS]
    if treatment == SET:
        return *_limb(who, ailment), DIFFICULTY[SET]
    if treatment == EXAMINE:
        return None, "", DIFFICULTY[EXAMINE]
    target, why = _ill_with(who, NURSE, _meant(simulation, who, ailment, now), now)
    if target is None and who.hero and C.flux(simulation, now) and not any(_shows(row, now) for row in C.courses(who.rows)):
        return None, "It is bad food or water, and will be gone within the day.", 0
    if target is not None and C.stage(target, now) == C.WAITING:
        return None, _cannot(who, target, NURSE, now), 0
    return target, why, NURSE_GRAVE if target is not None and C.stage(target, now) == C.GRAVE else DIFFICULTY[NURSE]


# -- what care does ----------------------------------------------------------------------------------------------------
def _nursed(course: _Row, now: int, well: bool) -> dict[str, Any]:
    if not well:
        return {**course, "nursed": {"at": now, "well": False}}
    eased = course if C.stage(course, now) == C.GRAVE else C.spared(course)
    return {**C.shortened(eased, NURSED_DAYS, now), "nursed": {"at": now, "well": True}, "eased": True}


def _dosed(course: _Row, now: int, *, own: bool) -> dict[str, Any]:
    eased = C.spared(course) if own and C.stage(course, now) == C.SICK else course
    return {**C.shortened(eased, OWN_DAYS if own else PLAIN_DAYS, now), "dosed_at": now, "eased": True}


def _known(who: _Patient, now: int) -> list[_Changed]:
    """Every illness a look finds, now known by its name."""
    return [(course, {**course, "known": True}) for course in _living(who.rows, now)]


def _after(who: _Patient, changed: Iterable[_Changed]) -> list[dict[str, Any]]:
    """The patient's rows with some of them changed, in their order."""
    pairs = list(changed)
    rows: list[dict[str, Any]] = []
    for row in who.rows:
        hit = next((pair for pair in pairs if dict(pair[0]) == row), None)
        if hit is None:
            rows.append(row)
        elif hit[1] is not None:
            rows.append(dict(hit[1]))
    return rows


def _written(simulation: _Row, who: _Patient, changed: Iterable[_Changed]) -> list[StateChange]:
    """The changes that put the rows where the patient's are kept."""
    pairs = [(old, new) for old, new in changed if new is None or dict(old) != dict(new)]
    if not pairs:
        return []
    if _in_party(simulation, who.actor):
        return [ConditionsChanged(actor_id=who.actor, conditions=tuple(_after(who, pairs)))]
    return [PersonCourseChanged(npc_id=who.actor, row=dict(old if new is None else new), gone=new is None)
            for old, new in pairs]


def _given(who: _Patient, by: str, treatment: str, now: int, course: _Row | None = None, *,
           healed: bool = False) -> TreatmentGiven:
    row = _d(course)
    return TreatmentGiven(patient=who.actor, by=by, treatment=treatment, minute=now,  # type: ignore[arg-type]
                          illness=_s(row.get("illness")), caught=int(row.get("caught") or 0), healed=healed)


def _seen(simulation: _Row, who: _Patient, rows: Iterable[_Row], now: int) -> str:
    """What a look finds, in one line."""
    found = words.told(simulation, [row for row in rows if row.get("kind") not in B.MARKS], now)
    if who.hero and C.flux(simulation, now):
        found.append("sick from bad food or water, which passes within the day")
    worn = _d(_d(_d(_sections.player_state_of(simulation)).get("resources")).get("hp")) if who.hero else {}
    if not found and health_words(int(worn.get("current") or 0), int(worn.get("max") or 0)) not in {"", "unhurt"}:  # "nothing wrong with you", said to a hero at 119 of 190 health
        return "You have no wound to dress and no illness: only knocks and weariness, which a night's sleep mends."
    if not found:
        return who.says("There is nothing wrong with you.", "There is nothing wrong with {}.")
    said = found[0] if len(found) == 1 else f"{'; '.join(found[:-1])}; and {found[-1]}"
    return who.says(f"You are {said}.", "{} is " + f"{said}.")


def _took(treatment: str, band: str) -> int:
    return MINUTES[treatment] * 3 // 2 if band == "cost" else MINUTES[treatment]


def _worked(who: _Patient, treatment: str, target: _Row, well: bool, now: int) -> list[_Changed]:
    """What a rolled treatment leaves of what it went to."""
    if treatment == DRESS:
        return [(target, {**target, "dressed": True})] if well else []
    if treatment == SET:
        return [(target, injuries.after_setting(target, now=now, well=well))]
    return [(target, _nursed(target, now, well))]


# -- the hero's own hands ----------------------------------------------------------------------------------------------
def carried(simulation: _Row, kind: str) -> list[dict[str, Any]]:
    """The supplies of a kind in the hero's pack."""
    return [item for item in items.inventory_items(simulation) if items.kind_of(simulation, item) == kind]


def spent_item(item: _Row) -> ItemRemoved:
    return ItemRemoved(item_id=_s(item.get("item_id") or item.get("id") or item.get("name")), quantity=1,
                       definition_id=definition_id_of(item))


def made_for(simulation: _Row, item: _Row) -> str:
    """The kind a remedy is made for, "" for a plain one."""
    return _s(items.use_of(simulation, item).get("effect")).partition(":")[2]


def _own_words(simulation: _Row, who: _Patient, treatment: str, target: _Row, well: bool, now: int) -> str:
    if treatment == DRESS:
        return who.says("Your wound is clean and dressed.", "{}'s wound is clean and dressed.") if well else \
            "The dressing won't hold; the bandage is wasted."
    if treatment == SET:
        bone = injuries.INJURIES[target["kind"]].limb
        are = "are" if bone == "ribs" else "is"
        return who.says(f"Your {bone} {are} set, and will mend.", "{}'s " + f"{bone} {are} set, and will mend.") if well else \
            "It is set badly; it could be tried again."
    if treatment == NURSE:
        return who.says("You rest easier for the care.", "{} rests easier for your care.") if well else \
            who.says("Your care does you little good.", "Your care does {} little good.")
    return _seen(simulation, who, _after(who, _known(who, now)), now) if well else \
        who.says("You can't tell what ails you, if anything does.", "You can't tell what ails {}, if anything does.")


def _by_hand(simulation: _Row, treatment: str, who: _Patient, ailment: str, turn_key: str, now: int) -> Treated:
    """A treatment the hero rolls for: ``dress``, ``set``, ``nurse`` or ``examine``."""
    target, why, difficulty = _aim(simulation, who, treatment, ailment, now)
    if why:
        return _no(why)
    supply = SUPPLY.get(treatment, "")
    held = carried(simulation, supply) if supply else []
    if supply and not held:
        return _no(f"You have no {supply} for it.")
    tried = checks.check(simulation, "medicine", who.actor, turn_key=turn_key, difficulty=difficulty, treatment=treatment)
    well = tried.band != "failure"
    changed = _worked(who, treatment, target, well, now) if target is not None else _known(who, now) if well else []
    healed = treatment == NURSE and well and _d(target).get("eased") is not True and not _in_party(simulation, who.actor)
    return Treated(
        [*([spent_item(held[0])] if held else []), *tried.changes, *_written(simulation, who, changed),
         _given(who, HERO, treatment, now, target if treatment == NURSE else None, healed=healed)],
        [*tried.lines, _own_words(simulation, who, treatment, target or {}, well, now)],
        minutes=_took(treatment, tried.band), rolls=tried.rolls, record=tried.record)


def _which_remedy(simulation: _Row, course: _Row | None, named: str) -> tuple[dict[str, Any] | None, str]:
    """The remedy the hero reaches for: the known illness's own, or the one named's, else a plain one."""
    held: dict[str, dict[str, Any]] = {}
    for item in carried(simulation, REMEDY):
        held.setdefault(made_for(simulation, item), item)
    if not held:
        return None, "You have no remedy to give."
    row = _d(course)
    wanted = _s(row.get("illness")) if row.get("known") is True else named
    found = held.get(wanted) or held.get("")
    if found is None and not wanted and len(held) == 1:  # nobody knows what it is, and there is one thing to try
        found = next(iter(held.values()))
    if found is not None:
        return found, ""
    names = " or the ".join(_s(item.get("name")) for item in held.values())
    return None, f"You have nothing for that: only the {names}." if row.get("known") is True else f"Which remedy: the {names}?"


def _dose(simulation: _Row, who: _Patient, ailment: str, now: int, item: _Row | None) -> Treated:
    """A remedy by the hero's own hand (section 5): no roll, and what it did is said only if it can be seen."""
    named = made_for(simulation, item) if item is not None else _meant(simulation, who, ailment, now)
    course, why = _ill_with(who, DOSE, named, now)
    flux = who.hero and C.flux(simulation, now)
    if course is None and not flux:
        return _no(why)
    if item is None:
        item, missing = _which_remedy(simulation, course, named)
        if item is None:
            return _no(missing)
    name, kind = _s(item.get("name")) or "remedy", made_for(simulation, item)
    given = who.says(f"You take the {name}.", f"You give {{}} the {name}.")
    ends = [EffectEnded(kind="sick")] if flux and not kind else []
    if course is None:  # only the upset of a day, which any plain remedy ends
        return _no(f"The {name} does nothing for bad food or water; you keep it.") if kind else Treated(
            [spent_item(item), *ends, _given(who, HERO, DOSE, now)], [f"{given} The sickness leaves you."], minutes=MINUTES[DOSE])
    own, known, waits = kind == course.get("illness"), course.get("known") is True, C.stage(course, now) == C.WAITING
    if kind and not own and known:
        return _no(f"The {name} isn't for {kits.label(simulation, _s(course.get('illness')))}; you keep it.")
    if waits and not own:
        return _no(f"It hasn't come out yet; you keep the {name}.")
    changed: dict[str, Any] | None = None
    if waits:
        said = "The illness ends before it ever came out."
    elif kind and not own:
        changed, said = {**course, "dosed_at": now}, "There is no noticeable difference."
    else:
        changed, said = _dosed(course, now, own=own), who.says("It eases you.", "It eases them.")
    healed = (changed is None or changed.get("eased") is True) and course.get("eased") is not True \
        and not _in_party(simulation, who.actor)
    return Treated([spent_item(item), *ends, *_written(simulation, who, [(course, changed)]),
                    _given(who, HERO, DOSE, now, course, healed=healed)], [f"{given} {said}"], minutes=MINUTES[DOSE])


# -- a healer's ----------------------------------------------------------------------------------------------------------
def _settlement(simulation: _Row) -> str:
    return settlement_of(_d(_sections.world_model_of(simulation)), routines.hero_location(simulation))


def _served(simulation: _Row, healer: str, now: int) -> dict[str, Any]:
    row = _d(_d(_d(_sections.health_of(simulation)).get(B.SERVED)).get(healer))
    return row if row.get("day") == now // DAY else {}


def _remedies(simulation: _Row) -> dict[str, int]:
    settlement = _settlement(simulation)
    return stall_remedies(_d(_sections.world_model_of(simulation)), settlement) if settlement else {}


def _sells(simulation: _Row, settlement: str, illness: str) -> bool:
    return bool(settlement) and remedy_key(illness) in stall_remedies(_d(_sections.world_model_of(simulation)), settlement)


def _sold_in(simulation: _Row, illness: str) -> list[str]:
    """The nearest two other settlements, by open road, whose stalls sell an illness's remedy, by name."""
    from app.apps.rpg.rules.word.telling import name_of
    from app.apps.rpg.rules.word.travel import on_foot

    world, minutes = _d(_sections.world_model_of(simulation)), on_foot(simulation, {routines.hero_location(simulation)}, None)
    towns = dict.fromkeys(settlement_of(world, place) for place in sorted(minutes, key=lambda place: (minutes[place], place)))
    here_too = _settlement(simulation)
    return [in_sentence(name_of(simulation, town)) for town in towns
            if town != here_too and _sells(simulation, town, illness)][:2]


def lacks(simulation: _Row, healer: str, actor: str = HERO) -> bool:
    """Whether a healer would refuse someone a dose for want of its remedy, the illness being known: no card asks it."""
    now = routines.clock(simulation)
    course = _ill_with(_Patient(actor, "", tuple(rows_of(simulation, actor))), DOSE, "", now)[0]
    if course is None or course.get("known") is not True:
        return False
    key = remedy_key(_s(course.get("illness")))
    return key not in _remedies(simulation) or int(
        _d(_served(simulation, healer, now).get("remedies")).get(key) or 0) >= ALLOWED[REMEDY]


def pressed(simulation: _Row, healer: str) -> bool:
    """Whether the healer has an outbreak on their hands and the hero is a stranger to them (section 6)."""
    from app.apps.rpg.rules.belief.creeds import creed_of
    from app.apps.rpg.rules.intrigue.esteem import trust_met

    settlement, today = _settlement(simulation), routines.clock(simulation) // DAY
    rows = [_d(row) for row in _d(_d(_sections.health_of(simulation)).get(B.OUTBREAKS)).values()]
    if not any(row.get("settlement") == settlement and int(row.get("begins") or 0) <= today <= int(row.get("ends") or 0)
               for row in rows):
        return False
    if trust_met(simulation, healer) >= TRUSTED:
        return False
    if fooled(simulation, healer):  # they don't know whose creed it is
        return True
    creed = creed_of(simulation, healer)
    return not (creed and creed == creed_of(simulation, HERO))


def fee(simulation: _Row, healer: str, treatment: str) -> int:
    """What a healer asks for a treatment now, in coin; a dose's is what a remedy costs where they are, the look
    included (``examine``'s when none is given, or none is sold here)."""
    wage = day_wage(simulation, _settlement(simulation))
    asked = max(_remedies(simulation).values(), default=wage) if treatment == DOSE else WAGES[treatment] * wage
    return asked * (2 if pressed(simulation, healer) else 1)


def may_ask(simulation: _Row, healer: str) -> str:
    """Why someone can't be asked to treat anyone; "" for a healer who is here and at work."""
    if healer not in here(simulation):
        return "They are not here to ask."
    if not healers.is_healer(simulation, healer):
        return f"{_name(simulation, healer)} is no healer."
    if cells.held(simulation):
        return "No healer comes to you here; you have only your own hands."
    now = routines.clock(simulation)
    if healer in off_work(simulation, now // DAY) \
            or any(C.stage(row, now) == C.GRAVE for row in C.courses(rows_of(simulation, healer))):
        return f"{_name(simulation, healer)} is too ill to treat anyone."
    return ""


@dataclass(frozen=True)
class _Asked:
    """A healer asked for someone's care."""

    simulation: _Row
    healer: str
    who: _Patient
    turn_key: str
    now: int

    @property
    def name(self) -> str:
        return _name(self.simulation, self.healer)

    def left(self, supply: str) -> bool:
        row = _served(self.simulation, self.healer, self.now)
        used = row.get(supply) if supply in {BANDAGE, SPLINT} else _d(row.get("remedies")).get(supply)
        return int(used or 0) < ALLOWED.get(supply, ALLOWED[REMEDY])

    def noted(self, note: str) -> HealthNoted:
        """That they were busy, or out of what was needed, and who was there for it."""
        first = [self.healer, HERO, self.who.actor]
        present = tuple(dict.fromkeys([*first, *sorted(here(self.simulation))]))[:PRESENT_MOST]
        return HealthNoted(healer_id=self.healer, day=self.now // DAY, note=note, minute=self.now,  # type: ignore[arg-type]
                           present=present)

    def out(self, illness: str = "") -> Treated:
        """They haven't its remedy: what it is made for, and where one is sold (the Hollowmere playthrough: "hasn't
        what it needs today" was the whole of it, on a terrace that sells no medicine)."""
        if not illness:
            return _no(f"{self.name} hasn't what it needs today.", self.noted("out"))
        if _sells(self.simulation, _settlement(self.simulation), illness):
            sold = "The medicine stall here may still have one."
        else:
            towns = _sold_in(self.simulation, illness)
            sold = f"One is sold in {' and in '.join(towns)}." if towns else "None is sold anywhere they know of."
        named = kits.label(self.simulation, illness)
        return _no(f"{self.name} has no remedy for {named} today. {sold}", self.noted("out"))

    def barred(self, cost: int) -> Treated | None:
        """Why the healer won't start: too busy with the sick, or the hero can't pay."""
        from app.apps.rpg.rules.economy.trade import purse

        served = _served(self.simulation, self.healer, self.now)
        if int(served.get("times") or 0) >= 1 and pressed(self.simulation, self.healer):
            return _no(f"{self.name} has the sick to see to, and no more time for you today.", self.noted("busy"))
        if purse(self.simulation) < cost:
            return _no(f"{self.name} asks {coins(cost, self.simulation)} for that, more than you carry.")
        return None

    def paid(self, cost: int, supply: str = "") -> list[StateChange]:
        sink = "sink:healing"
        account = (market_trade.household_of_person(self.simulation, self.healer, sink)
                   if market_trade.active(self.simulation) else sink)
        return [PurseChanged(delta_copper=-cost, reason="healing", counterparty=account),
                HealthNoted(healer_id=self.healer, day=self.now // DAY, times=1, supply=supply, minute=self.now)]

    def told_paid(self, cost: int) -> str:
        return f"You pay {self.name} {coins(cost, self.simulation)}."

    def roll(self, treatment: str, difficulty: int) -> tuple[str, str]:
        """Their own roll: how it went, and the line's figures. The campaign's check difficulty is the hero's alone."""
        natural = roll_d20(f"health:healer:{self.turn_key}:{self.healer}:{self.who.actor}:{treatment}").natural
        total = natural + HEALER_BONUS
        return checks.band_of(total - difficulty, natural), f"d20 {natural} + {HEALER_BONUS} = {total} against {difficulty}"


def _asked_dose(ask: _Asked, ailment: str) -> Treated:
    """A healer's dose: a look that finds everything, then one remedy, or none (section 6's table)."""
    simulation, who, now = ask.simulation, ask.who, ask.now
    living, remedies, named = _living(who.rows, now), _remedies(simulation), _meant(simulation, who, ailment, now)

    def takes(course: _Row) -> bool:
        return C.stage(course, now) == C.WAITING or _takes(course, DOSE, now)

    def key_of(course: _Row) -> str:
        return remedy_key(_s(course.get("illness")))

    if named:
        course = next((row for row in living if row.get("illness") == named), None)
        if course is not None and course.get("known") is True and not takes(course):
            return _no(_cannot(who, course, DOSE, now))
    else:
        course = _gravest((row for row in living if _shows(row, now) and takes(row)), now) or min(
            (row for row in living if C.stage(row, now) == C.WAITING),
            key=lambda row: (int(row.get("caught") or 0), _s(row.get("illness"))), default=None)
    treated = course if course is not None and takes(course) else None
    known = _d(treated).get("known") is True
    at_hand = treated is not None and key_of(treated) in remedies and ask.left(key_of(treated))
    if known and not at_hand:
        return ask.out(_s(_d(treated).get("illness")))
    dose_fee, look_fee = fee(simulation, ask.healer, DOSE), fee(simulation, ask.healer, EXAMINE)
    if refused := ask.barred(dose_fee if known else max(dose_fee, look_fee)):
        return refused
    band, figures = ask.roll(EXAMINE, DIFFICULTY[EXAMINE] - _infirmary(simulation))
    found = _known(who, now)
    lines = [f"{ask.name} looks {who.says('you', '{}')} over ({figures}).", _seen(simulation, who, _after(who, found), now)]
    minutes, notes, supply = _took(EXAMINE, band), [], ""
    if treated is not None and at_hand:
        waits, supply = C.stage(treated, now) == C.WAITING, key_of(treated)
        found = [(old, new) if old is not treated else (old, None if waits else _dosed(_d(new), now, own=True))
                 for old, new in found]
        what = f"It is {kits.label(simulation, _s(treated.get('illness')))}"
        lines.append(f"{what}, and hasn't come out yet. The remedy ends it." if waits else
                     f"{what}. {who.says('You take the remedy for it, and it eases you.', '{} takes the remedy for it, and is eased.')}")
        minutes += MINUTES[DOSE]
    elif treated is not None:
        lines.append(f"It is {kits.label(simulation, _s(treated.get('illness')))}, and {ask.name} has no remedy for it left.")
        notes = [ask.noted("out")]
    elif named and course is None:
        lines.append(f"It isn't {kits.label(simulation, named)}, and {ask.name} gives nothing for it.")
    elif named:
        lines.append(f"It is {kits.label(simulation, named)}, but a remedy would do nothing for it now.")
    else:
        lines.append(f"{ask.name} finds nothing to give a remedy for.")
    cost = dose_fee if supply else look_fee
    return Treated([*ask.paid(cost, supply), *notes, *_written(simulation, who, found),
                    _given(who, ask.healer, DOSE if supply else EXAMINE, now, treated if supply else None)],
                   [ask.told_paid(cost), *lines], minutes=minutes)


def _healer_words(ask: _Asked, treatment: str, target: _Row, well: bool, figures: str) -> str:
    who = ask.who
    if treatment == DRESS:
        done = f"{ask.name} dresses {who.says('your', '{}' + chr(39) + 's')} wound ({figures})"
        return done + (": it is clean and bound." if well else ", but the dressing won't hold.")
    if treatment == SET:
        done = f"{ask.name} sets {who.says('your', '{}' + chr(39) + 's')} {injuries.INJURIES[target['kind']].limb} ({figures})"
        return done + (": it will mend." if well else ", badly; it could be tried again.")
    if treatment == NURSE:
        done = f"{ask.name} nurses {who.says('you', '{}')} ({figures})"
        return done + (f", and {who.says('you rest', 'they rest')} easier." if well else ", to little good.")
    rows = _after(who, _known(who, ask.now))
    return f"{ask.name} looks {who.says('you', '{}')} over ({figures}). {_seen(ask.simulation, who, rows, ask.now)}"


def _asked(ask: _Asked, treatment: str, ailment: str) -> Treated:
    if treatment == DOSE:
        return _asked_dose(ask, ailment)
    simulation, who, now = ask.simulation, ask.who, ask.now
    target, why, difficulty = _aim(simulation, who, treatment, ailment, now)
    if why:
        return _no(why)
    supply = SUPPLY.get(treatment, "")
    if supply and not ask.left(supply):
        return ask.out()
    cost = fee(simulation, ask.healer, treatment)
    if refused := ask.barred(cost):
        return refused
    band, figures = ask.roll(treatment, difficulty)
    well = band != "failure"
    changed = _worked(who, treatment, target, well, now) if target is not None else _known(who, now)
    return Treated([*ask.paid(cost, supply), *_written(simulation, who, changed),
                    _given(who, ask.healer, treatment, now, target if treatment == NURSE else None)],
                   [ask.told_paid(cost), _healer_words(ask, treatment, target or {}, well, figures)],
                   minutes=_took(treatment, band))


# -- the act -------------------------------------------------------------------------------------------------------------
def treat(simulation: _Row, treatment: str, *, patient: str = "", healer: str = "", ailment: str = "",
          item: _Row | None = None, turn_key: str = "") -> Treated:
    """One treatment: the hero's own hands, or a healer asked. A healer of the hero's own party helps the hero's hands
    (``callings.py``) and is asked for no fee; a companion who is none says so, and offers to stand guard. ``item``: the very supply used, when one was."""
    if treatment not in TREATMENTS:
        return _no(WHICH)
    actor = patient or HERO
    if actor != HERO and actor not in here(simulation):
        return _no("They are not here to be treated.")
    who = _Patient(actor, "" if actor == HERO else _name(simulation, actor), tuple(rows_of(simulation, actor)))
    now = routines.clock(simulation)
    if healer and not _in_party(simulation, healer):
        why = may_ask(simulation, healer)
        return _no(why) if why else _asked(_Asked(simulation, healer, who, turn_key, now), treatment, ailment)
    if healer and not healers.is_healer(simulation, healer):  # a companion, whose care the hero's own hands were told as
        whom = who.says("you", "themselves" if healer == actor else "{}")
        return _no(f"{_name(simulation, healer)} is no healer, and can't treat {whom}. They offer to stand guard "
                   f"while a healer is found.")
    if treatment == DOSE:
        return _dose(simulation, who, ailment, now, item)
    return _by_hand(simulation, treatment, who, ailment, turn_key, now)


def used(simulation: _Row, item: _Row, effect: str, turn_key: str) -> Treated:
    """A supply the hero uses on themselves from the pack (``use_item`` hands it here)."""
    return treat(simulation, DOSE if effect == REMEDY else effect, item=item, turn_key=turn_key)


def eased_by(simulation: _Row, status: str) -> Treated:
    """What an ability that takes ``status`` off does for the hero (Q-504): a wound ends as by a potion; an illness has
    a dose of its own remedy, its daily limit and refusals included."""
    now = routines.clock(simulation)
    who = _Patient(HERO, "", tuple(rows_of(simulation)))
    if status == injuries.WOUNDED:
        kept = tuple(row for row in who.rows if not injuries.open_wound(row))
        if len(kept) == len(who.rows):
            return _no("You have no wound for it to close.")
        return Treated([ConditionsChanged(actor_id=HERO, conditions=kept)], ["Your wound closes."])
    if status not in kits.KITS:
        return _no("There is nothing for it to ease.")
    course, why = _ill_with(who, DOSE, status, now)
    if course is None:
        return _no(why)
    if C.stage(course, now) == C.WAITING:
        return Treated(_written(simulation, who, [(course, None)]), ["The illness ends before it ever came out."])
    if course.get("illness") != status:
        return Treated(_written(simulation, who, [(course, {**course, "dosed_at": now})]), ["There is no noticeable difference."])
    return Treated(_written(simulation, who, [(course, _dosed(course, now, own=True))]), ["It eases you."])


# -- what may be offered -------------------------------------------------------------------------------------------------
def can(simulation: _Row, treatment: str) -> bool:
    """Whether the hero carries what a treatment uses up, if anything."""
    kind = SUPPLY.get(treatment, REMEDY if treatment == DOSE else "")
    return not kind or bool(carried(simulation, kind))


def wanted(simulation: _Row, actor: str = HERO) -> list[str]:
    """The treatments that would do something for someone as far as the player knows, for a card to offer."""
    now = routines.clock(simulation)
    who = _Patient(actor, "", tuple(rows_of(simulation, actor)))
    found = [DRESS] if _wound(who)[0] is not None else []
    found += [SET] if _limb(who, "")[0] is not None else []
    for treatment in (NURSE, DOSE):
        course, _ = _ill_with(who, treatment, "", now)
        if course is not None and (treatment == DOSE or C.stage(course, now) != C.WAITING):
            found.append(treatment)
    if DOSE not in found and actor == HERO and C.flux(simulation, now):
        found.append(DOSE)
    unknown = any(_shows(row, now) and row.get("known") is not True for row in C.courses(who.rows))
    return [*found, EXAMINE] if unknown else found


__all__ = ["ALLOWED", "DOSE", "DRESS", "EXAMINE", "MINUTES", "NURSE", "SET", "SUPPLY", "TREATMENTS", "Treated", "WHICH",
           "HERO", "can", "carried", "eased_by", "fee", "here", "kind_named", "lacks", "made_for", "may_ask", "pressed", "treat", "used", "wanted"]
