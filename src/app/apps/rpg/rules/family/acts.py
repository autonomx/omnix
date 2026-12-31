"""The ``kin`` mechanic: what the hero does with a person about marriage, a home and children (docs/rpg/design/
family.md, sections 6 to 8). Pure; code decides every answer.

- **wed** (Q-379): a ``couple`` partner says yes by their ``marriage`` wish (``wants`` or ``willing``), at a place of
  the world's ``family_customs.wedding_places`` (anywhere where it names none), with their elder kin's blessing where
  the custom is ``kin_blessing`` (each parent with a regard row at 0 or more). ``Wed``, the partner's own children
  made stepchildren (``by: step``), and the guests' memories.
- **end_marriage** (Q-404): the hero ends it (both, where the spouse's request stands); ``separated`` where the
  customs say marriages can't end; the leaver's cost when the hero ends it alone: the spouse −10, their kin −5.
- **home** (Q-397): the hero's house here, or the spouse's own home when the hero stands in it.
- **keep_home**: a spouse at home, or grown close kin, keeps it while the hero travels (they leave the party, as
  waiting).
- **child** (Q-384): a partner (``couple`` or ``wed``) agrees by their ``children`` wish, with a home; expecting for
  the family pace's term (Q-386).
- **adopt** / **foster** (Q-385): a child of the world with no living parent (adopt) or whose parents live (foster),
  with a home; their care begins at the home.
- **meal** / **bed** (Q-1079): food or a bed for a hero in need, from family or a close friend (``family/help.py``).
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    Apprenticed, CareChanged, CarerRemoved, CarerSet, ChildExpected, ChildNamed, ClosenessChanged,
    CompanionLeft, ExpectingHomeChosen, FeudEnded, HomeSet, KinTied, MarriageAsked, MarriageEnded, MemoryNoted,
    PurseChanged, RegardChanged, StateChange, Wed,
)
from app.apps.rpg.foundation.state.kin import conflicts
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.belief.cultures import family_custom
from app.apps.rpg.rules.crime.bounties import private_withdrawn
from app.apps.rpg.rules.dialogue.profiles import children_wish, marriage_wish
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.property import day_wage
from app.apps.rpg.rules.family import help as family_help
from app.apps.rpg.rules.family.funerals import attend
from app.apps.rpg.rules.family.home import GRACE_DAYS, able_carers, parted
from app.apps.rpg.rules.politics.matches import feud_rival
from app.apps.rpg.rules.family.scenes import wedding_scene
from app.apps.rpg.rules.health.effects import abed
from app.apps.rpg.rules.party.romance import PAST, ending
from app.apps.rpg.rules.people_memory import memory_per_person
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.rules.routines import present_now
from app.apps.rpg.rules.settings import family_on
from app.apps.rpg.rules.wording import listed, sentence
from app.apps.rpg.foundation.state.reads import hero_location as _here
from app.apps.rpg.foundation.state.settlements import settlement_of

TERM_DAYS = {"brisk": 60, "lifelike": 270}  # a season at Brisk, nine months at Lifelike (Q-386)
LEAVER_COST, KIN_LEAVER_COST = -10, -5
GUEST_REGARD = 30
GUESTS_NAMED = 5
TAKEN_IN_START, TAKEN_IN_MOST = 20, 50
_CHILD_WORDS = frozenset({"child", "children", "baby", "son", "daughter", "infant", "kid", "kids", "bairn"})


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "They"


def _trust(simulation: Mapping[str, Any], person: str) -> int | None:
    row = _d(simulation.get("relationship_state")).get(person)
    if not isinstance(row, Mapping):
        return None
    value = row.get("trust", row.get("score"))
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _present(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.routines import companions

    return npc_id in present_now(simulation)[1] or npc_id in companions(simulation)


def _no(line: str) -> RequestOutcome:
    return RequestOutcome(lines=[line], refused=True, minutes=0)


def _custom(simulation: Mapping[str, Any], field: str, person: str = K.HERO) -> Any:
    """One family custom for ``person``'s household (the hero's by default): their home culture's field, else the
    world's (belief-and-culture.md, 5.2)."""
    return family_custom(simulation, person, field)


def home_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(K.family_of(simulation).get("home"))


def _place_kind_ok(simulation: Mapping[str, Any], place: str) -> bool:
    wanted = [_s(kind).casefold() for kind in _l(_custom(simulation, "wedding_places")) if _s(kind)]
    if not wanted:
        return True
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))
    words = " ".join(_s(row.get(key)) for key in ("kind", "type", "name", "category")).casefold()
    return any(kind in words for kind in wanted)


def wed(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    name, day = _name(simulation, npc_id), K.today(simulation)
    tie = K.partner_tie(simulation, K.HERO, npc_id)
    if tie.get("state") == "wed":
        return _no(f"You and {name} are already wed.")
    if tie.get("state") != "couple":
        return _no(f"{name} and you are not a couple; a wedding comes after a vow.")
    if conflicts(simulation):
        return _no("You are bound to two people. One of these must end first.")
    if marriage_wish(profile_of(simulation, npc_id)) not in ("wants", "willing"):
        return RequestOutcome(lines=[f"{name} will not marry: it is not in them, not this way."])
    for person, other in ((K.HERO, npc_id), (npc_id, K.HERO)):
        why = K.partner_free(simulation, person, "wed", other=other)
        if why:
            return _no(f"There can be no wedding: {why.replace(K.HERO, 'you')}.")
    place = _here(simulation)
    if not _place_kind_ok(simulation, place):
        kinds = ", ".join(_s(kind) for kind in _l(_custom(simulation, "wedding_places")))
        return _no(f"A wedding here is not done where you stand: it wants a {kinds}.")
    if _s(_custom(simulation, "blessing")) == "kin_blessing":
        elders = [other for other, word in K.close_kin(simulation, npc_id).items() if word == "parent"
                  and other != K.HERO]
        cold = [other for other in elders if (_trust(simulation, other) or 0) < 0]
        if cold:
            return RequestOutcome(lines=[f"{name}'s {('kin' if len(cold) > 1 else _name(simulation, cold[0]))} "
                                         "must bless it first, and they do not think well of you yet."])
    made: list[StateChange] = [Wed(tie_id=_s(tie.get("id")), day=day, place=place)]
    from app.apps.rpg.rules.economy.trade import purse

    settlement = settlement_of(_d(_sections.world_model_of(simulation)), place)
    feast = _wage(simulation, settlement) * FEAST_DAYS.get(_s(_custom(simulation, "feast")) or "small", 0)
    if feast:  # the feast, paid to the settlement's households by the custom's size (section 6)
        if purse(simulation) < feast:
            return RequestOutcome(lines=["A wedding here wants a feast for the town, and you can't pay for it yet."])

        made.append(PurseChanged(delta_copper=-feast, reason="a wedding feast", counterparty=market_trade.payee(
            simulation, coin_book.households_of(settlement), "sink:feast")))
    for child, word in K.close_kin(simulation, npc_id).items():
        if word == "child" and child != K.HERO and K.HERO not in K.close_kin(simulation, child):
            a = K.HERO
            made.append(KinTied(tie={"id": f"kin:step:{child}:{a}", "kind": "parent", "a": a, "b": child,
                                     "by": "step", "since": day}))
            start = max(0, min(TAKEN_IN_MOST, TAKEN_IN_START + int((_trust(simulation, child) or 0) / 4)))
            made.append(ClosenessChanged(npc_id=child, with_id=K.HERO, delta=start, reason="stepchild", day=day))

    guests = _guests(simulation, npc_id, settlement)
    for guest in [npc_id, *guests]:
        if guest in K.people(simulation):
            made.append(MemoryNoted(npc_id=guest, memory_id=f"memory:wedding:{guest}:{day}", day=day + 1,
                                    kind="saw", subject=K.HERO, event="wedding",
                                    text=f"I saw the hero wed {name}." if guest != npc_id else "The hero and I were wed.",
                                    importance=4, keep=memory_per_person(simulation)))

    before = _before(simulation, npc_id, guests)
    made.append(wedding_scene(simulation, npc_id, place, guests, day, before))
    return RequestOutcome(made, [f"You and {name} are wed, {before}."], minutes=60)


def _guests(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[str]:
    """Who sees the wedding (section 6): the close kin of both who are in the town, whatever they think of the hero, and
    anyone there whose regard is 30 or more. Kin first, the hero's own before the partner's."""
    here, world = present_now(simulation)[1], _d(_sections.world_model_of(simulation))
    index = _d(simulation.get("npc_index"))

    def in_town(person: str) -> bool:
        at = _s(_d(index.get(person)).get("location_id"))
        return _present(simulation, person) or bool(at and settlement) and settlement_of(world, at) == settlement

    kin = [person for whose in (K.HERO, npc_id) for person in K.close_kin(simulation, whose) if in_town(person)]
    liked = sorted(person for person in here if (_trust(simulation, person) or 0) >= GUEST_REGARD)
    return [person for person in dict.fromkeys([*kin, *liked]) if person not in (K.HERO, npc_id)]


def _before(simulation: Mapping[str, Any], npc_id: str, guests: Sequence[str]) -> str:
    """Who it was before, as the turn tells it: the guests by name while they are few, and the rest who stood by."""
    names = [_name(simulation, guest) for guest in guests[:GUESTS_NAMED]]
    others = {*guests, *present_now(simulation)[1]} - {*guests[:GUESTS_NAMED], npc_id, K.HERO}
    if not names:
        return "before those who came to see it" if others else "with only the two of you there"
    return "before " + listed([*names, *(["others who came to see it"] if others else [])])


def end_marriage(simulation: Mapping[str, Any], npc_id: str, *, with_romance: bool = True) -> RequestOutcome:
    """The hero ends a marriage (Q-404); the romance ends with it, as romance's ``part`` at a spouse does
    (``with_romance`` false where the romance's ending is what brought this)."""
    name, day = _name(simulation, npc_id), K.today(simulation)
    tie = K.partner_tie(simulation, K.HERO, npc_id)
    if tie.get("state") != "wed":
        return _no(f"You and {name} are not married.")
    asked = npc_id in _d(K.family_of(simulation).get("requests"))
    separated = _custom(simulation, "marriages_end") is False
    made: list[StateChange] = [MarriageEnded(tie_id=_s(tie.get("id")), day=day, by="both" if asked else "hero",
                                             separated=separated)]
    if not asked:  # the leaver's cost: the hero left alone
        made.append(RegardChanged(npc_id=npc_id, name=name, delta=LEAVER_COST, reason="marriage_left"))
        for kin in K.close_kin(simulation, npc_id):
            if kin not in (K.HERO, npc_id) and _trust(simulation, kin) is not None:
                made.append(RegardChanged(npc_id=kin, name=_name(simulation, kin), delta=KIN_LEAVER_COST,
                                          reason="marriage_left"))
    if not separated:  # a match's cause leaves its relation (Q-431)
        from app.apps.rpg.rules.politics.matches import ended

        made += ended(simulation, tie, by_hero=not asked)
    told = [f"You and {name} are separated: still married by their custom, and neither may marry again."
            if separated else f"Your marriage to {name} is ended."]
    from app.apps.rpg.rules.party.romance import stage_of

    if with_romance and stage_of(simulation, npc_id) in PAST:
        parting, said = ending(simulation, npc_id, by="hero", reason="marriage_ended")
        made += parting
        told += said

    lost, said = parted(simulation, npc_id, day)  # the home stays with whoever owns it
    return RequestOutcome([*made, *lost], [*told, *said])


def set_home(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.economy.property import keeps_here

    here, day = _here(simulation), K.today(simulation)
    world = _d(_sections.world_model_of(simulation))
    holding = keeps_here(simulation)
    spouse_home = _s(_d(K.people(simulation).get(npc_id)).get("location_id"))
    if holding:
        home = {"place": here, "kind": "holding", "holding_id": holding}
    elif npc_id and K.current_partner(simulation, K.HERO) == npc_id and spouse_home == here:
        home = {"place": here, "kind": "partner", "holding_id": ""}
    else:
        return _no("You have no home to make here: a house or room of your own, or your partner's own home.")
    settlement = settlement_of(world, here)

    gone = [CarerRemoved(carer_id=carer, why="moved", day=day)  # a carer living elsewhere leaves the set (section 7)
            for carer, row in sorted(_d(K.family_of(simulation).get("carers")).items())
            if _s(_d(row).get("settlement")) != settlement]

    old = _s(home_of(simulation).get("place"))
    # residents move with the home (section 7); the home they had before their first move is kept as their
    # ``first_home``, once, which the creed resolver reads (belief-and-culture.md, section 4, step 1.4)
    moved = [CareChanged(npc_id=child, care={**_d(care), "home": here,
                                             "first_home": _s(_d(care).get("first_home")) or old})
             for child, care in sorted(_d(K.family_of(simulation).get("care")).items())
             if old and old != here and _s(_d(care).get("home")) == old]
    return RequestOutcome([HomeSet(home={**home, "settlement": settlement, "since": day,
                                         "keeper": _s(home_of(simulation).get("keeper"))}), *gone, *moved],
                          ["This is your home now."] + (["Your children's carer lives too far away to keep coming."]
                                                        if gone else []))


def keep_home(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.routines import companions

    name, home = _name(simulation, npc_id), home_of(simulation)
    if not home:
        return _no("You have no home for anyone to keep.")
    # Partner or grown close kin, as a new hero's family may have it (the Hollowmere playthrough: a mother asked to stay
    # and keep the house only left the party).
    tie = K.close_kin(simulation, K.HERO).get(npc_id, "")
    if not tie:
        return _no(f"{name} is neither your partner nor close family, to keep your home.")
    if npc_id not in companions(simulation) and not _present(simulation, npc_id):
        return _no(f"{name} is not here.")
    if tie != "partner" and (_trust(simulation, npc_id) or 0) < 0:
        return _no(f"{name} won't keep your home, as things stand between you.")
    if npc_id in companions(simulation) and abed(simulation, npc_id):  # disease-and-medicine.md, section 8
        return _no(f"{name} is gravely ill, and can't leave your party like this.")
    made: list[StateChange] = [HomeSet(home={**home, "keeper": npc_id})]
    if npc_id in companions(simulation):
        made.insert(0, CompanionLeft(npc_id=npc_id, reason="dismissed", home_id=_s(home.get("place"))))
    return RequestOutcome(made, [f"{name} will keep the home while you are away."])


def ask_child(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    name, day = _name(simulation, npc_id), K.today(simulation)
    if K.partner_tie(simulation, K.HERO, npc_id).get("state") not in K.CURRENT:
        return _no(f"You and {name} are not a couple.")
    if conflicts(simulation):
        return _no("You are bound to two people. One of these must end first.")
    if not home_of(simulation):
        return RequestOutcome(lines=[f"{name} wants a home for a child first."])
    if children_wish(profile_of(simulation, npc_id)) == "never":
        return RequestOutcome(lines=[f"{name} does not want children."])
    expecting = _d(K.family_of(simulation).get("expecting"))
    if any(npc_id in _l(_d(row).get("parents")) for row in expecting.values()):
        return _no(f"You and {name} are already expecting.")
    term = TERM_DAYS[K.pace(simulation)]
    parents = sorted((K.HERO, npc_id))
    return RequestOutcome([ChildExpected(expecting={"id": f"expecting:{npc_id}:{day}", "parents": parents,
                                                    "day": day, "due": day + term})],
                          [f"{name} says yes. A child is coming, in {term} days."])


def clock_start(simulation: Mapping[str, Any], npc_id: str, day: int) -> dict[str, Any]:
    """An approximate child's clock start when taken in (section 4, Q-403): from the middle of their stage, on the
    world's calendar, never an exact age; nothing for a child who has a birth date already (they keep it)."""
    if K.born_of(simulation, npc_id):
        return {}
    ages = {**K.AGES, **{key: value for key, value in _d(K.customs(simulation).get("ages")).items()
                         if isinstance(value, int) and not isinstance(value, bool) and value > 0}}
    middle = {"infant": K.INFANT_YEARS / 2, "young_child": (K.INFANT_YEARS + ages["youth"]) / 2,
              "adolescent": (ages["youth"] + ages["adult"]) / 2}.get(K.stage_of(simulation, npc_id, day), 0)
    return {"day": day - int(middle * K.year_days(simulation)), "exact": False} if middle else {}


def take_in(simulation: Mapping[str, Any], npc_id: str, *, way: str) -> RequestOutcome:
    name, day = _name(simulation, npc_id), K.today(simulation)
    if not K.is_minor(simulation, npc_id):
        return _no(f"{name} is grown, and no child to take in.")
    if not home_of(simulation):
        return _no("You need a home to take a child into.")
    parents = [other for other, word in K.close_kin(simulation, npc_id).items() if word == "parent"]
    guardians = [K.other_end(tie, npc_id) for tie in K.ties_of(simulation, npc_id) if tie.get("kind") == "guardian"
                 and _s(tie.get("b")) == npc_id]
    if K.HERO in parents or K.HERO in guardians:
        return _no(f"{name} is already in your care.")
    if way == "adopt" and (parents or guardians):
        return _no(f"{name} has family living; fostering, not adoption, is what could be asked.")
    if way == "foster" and not parents and not _d(K.people(simulation).get(npc_id)).get("needs_fostering"):
        return _no(f"{name} has no parent living; adoption is what could be asked.")
    tie = ({"id": f"kin:adopted:{npc_id}:hero:{day}", "kind": "parent", "a": K.HERO, "b": npc_id, "by": "adoption",
            "since": day} if way == "adopt" else
           {"id": f"kin:foster:{npc_id}:hero:{day}", "kind": "guardian", "a": K.HERO, "b": npc_id, "as": "foster",
            "since": day})
    start = max(0, min(TAKEN_IN_MOST, TAKEN_IN_START + int((_trust(simulation, npc_id) or 0) / 4)))

    return RequestOutcome([KinTied(tie=tie), ClosenessChanged(npc_id=npc_id, with_id=K.HERO, delta=start,
                                                              reason="taken_in", day=day),
                           CareChanged(npc_id=npc_id, care={"state": "cared", "since": day,
                                                            "home": _s(home_of(simulation).get("place"))},
                                       born=clock_start(simulation, npc_id, day))],
                          [f"{name} is yours to raise now." if way == "adopt" else f"{name} is in your care now."])


def child_asked_about(simulation: Mapping[str, Any], text: str) -> str:
    """The child in the hero's care a line speaks of: by name, else as "our child" or "the baby"; "" for none."""
    care = sorted(who for who in _d(K.family_of(simulation).get("care")) if K.alive(simulation, who))
    said = set(re.findall(r"[^\W_]+", text.casefold()))
    named = next((who for who in care if set(_name(simulation, who).casefold().split()[:1]) & said), "")
    return named or (care[0] if care and said & _CHILD_WORDS else "")


def minding_told(simulation: Mapping[str, Any], child: str) -> list[str]:
    """Who looks after a child of the hero's while the hero is away (section 8), and what to do when nobody would."""
    care, name = _d(_d(K.family_of(simulation).get("care")).get(child)), sentence(_name(simulation, child))
    if _s(care.get("state")) == "taken_in":
        by = _s(care.get("by"))
        return [f"{name} was taken in by {_name(simulation, by) if by in K.people(simulation) else 'the town'}, and lives there now."]
    minders = [who for who in able_carers(simulation, child) if who != K.HERO]
    if minders:
        return [f"{name} is looked after by "
                + listed([_name(simulation, who) if who in K.people(simulation) else "a hand of the town" for who in minders])
                + " while you are away."]
    return [f"Nobody would look after {name} while you are away. Have somebody of your family keep your home, or hire a carer: "
            f"after {GRACE_DAYS} days with no one, others take a child in."]


def raised_told(simulation: Mapping[str, Any]) -> list[str]:
    """Each child the hero raises, and who looks after them while the hero is away."""
    return [line for child in _d(K.family_of(simulation).get("care")) for line in minding_told(simulation, child)]


def children_told(simulation: Mapping[str, Any], asked: Sequence[str] = ()) -> list[str]:
    """Which children where the hero stands have nobody to raise them, and what may be asked (section 6): "Is there an
    orphan here who needs a family?" was answered with a list of everyone there. Of the hero's own ``asked`` about, who
    looks after them."""
    mine = [who for who in asked if who in _d(K.family_of(simulation).get("care"))]
    if mine:
        return [line for who in mine for line in minding_told(simulation, who)]
    if not family_on(simulation):
        return ["Family is off in this campaign's settings."]
    here = [who for who in K.minors(simulation) if _present(simulation, who) and K.alive(simulation, who)
            and K.HERO not in K.close_kin(simulation, who)]
    raised = {_s(tie.get("b")) for who in here for tie in K.ties_of(simulation, who) if tie.get("kind") == "guardian"}
    alone = [who for who in here if who not in raised and "parent" not in K.close_kin(simulation, who).values()]
    if alone:
        names = listed([_name(simulation, who) for who in alone])
        return [f"{names} {'has' if len(alone) == 1 else 'have'} no parent living. You may ask to adopt "
                + ("them." if home_of(simulation) else "them, once you have a home to take a child into.")]
    if here:
        return [f"No child here is without a family: {listed([_name(simulation, who) for who in here])} "
                f"{'has' if len(here) == 1 else 'have'} someone to raise them."]
    return ["No child is here who needs a family."]


FEAST_DAYS = {"none": 0, "small": 2, "large": 7}  # a wedding feast, in days of the settlement's wage
CARER_WAGE_DAYS = 3  # a paid carer's week, in days of the settlement's wage
CARER_TRUST = 0  # a person of the town who would look after the hero's children
MASTER_TRUST = 10  # one who would take an apprentice
APPRENTICE_CLOSENESS = 30
BLOOD_PRICE_DAYS = 20  # a blood price, in days of the settlement's wage
TALK_ROUND_TRUST, TALK_ROUND_AFFECTION = -20, 40


def _coin(simulation: Mapping[str, Any], amount: int) -> str:
    return currency.say(_d(_sections.world_model_of(simulation)), amount)


def _wage(simulation: Mapping[str, Any], settlement: str) -> int:
    return day_wage(simulation, settlement) if settlement and market_trade.active(simulation) else 0


def name_child(simulation: Mapping[str, Any], npc_id: str, words: str) -> RequestOutcome:
    name = " ".join(words.split())[:60].strip(" .,!?\"'")
    if not K.born_in_play(simulation, npc_id) or K.HERO not in {
            K.other_end(tie, npc_id) for tie in K.ties_of(simulation, npc_id) if tie.get("kind") == "parent"}:
        return _no("You name only your own children.")  # a world child's name is the world's (living-world.md, 4)
    if _d(K.people(simulation).get(npc_id)).get("unnamed") is not True:
        return _no("That child has a name already.")
    if not name:
        return _no("Say the name you give them.")
    return RequestOutcome([ChildNamed(npc_id=npc_id, name=name)], [f"You name your child {name}."], minutes=0)


_CARER_SOUGHT = re.compile(
    r"\b(?:hire|pay|engage|take on)\b (?:for |us |me )?(?:(?:some(?:one|body)|a (?:hand|person|woman|man|neighbou?r)|help)\b.*\b(?:look after"
    r"|mind|watch|care for|take care of|sit with)\b|an? (?:\w+ )?(?:carer|nurse(?:maid)?|nanny|minder|child[- ]?minder|sitter)\b)", re.I)


def carer_sought(simulation: Mapping[str, Any], text: str) -> str:
    """The child of the hero's care a line would hire somebody, unnamed, to look after ("I want to hire someone to look
    after Marrow"): the one it names, else any; "" when it is no such line or there is no child or home."""
    care = sorted(_d(K.family_of(simulation).get("care")))
    if not care or not home_of(simulation) or not _CARER_SOUGHT.search(text):
        return ""
    called = {child: _s(_d(K.people(simulation).get(child)).get("name")).casefold().split() for child in care}
    said = set(re.findall(r"[^\W_]+", text.casefold()))
    return next((child for child in care if called[child] and called[child][0] in said), care[0])


def hire_carer(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    home = home_of(simulation)
    settlement = _s(home.get("settlement"))
    if not home:
        return _no("You have no home for a carer to come to.")
    if not _d(K.family_of(simulation).get("care")):
        return _no("There is no child in your care to look after.")
    wage = _wage(simulation, settlement) * CARER_WAGE_DAYS
    if K.is_minor(simulation, npc_id):  # aimed at a child: an unnamed hand of the town
        carer_id, name = f"carer:hand:{settlement or 'home'}", "a hand of the town"
    else:
        carer_id, name = npc_id, _name(simulation, npc_id)
        if (_trust(simulation, npc_id) or 0) < CARER_TRUST:
            return RequestOutcome(lines=[f"{name} will not look after your children: they don't trust you."])
    if carer_id in _d(K.family_of(simulation).get("carers")):
        return _no(f"{sentence(name)} looks after your children already.")
    return RequestOutcome([CarerSet(carer_id=carer_id, carer={"since": K.today(simulation), "wage": wage,
                                                              "settlement": settlement, "named": carer_id == npc_id})],
                          [f"{sentence(name)} will look after your children while you are away, for "
                           f"{_coin(simulation, wage) if wage else 'a weekly wage'}{' a week' if wage else ''}."])


def end_carer(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    carers = _d(K.family_of(simulation).get("carers"))
    carer_id = npc_id if npc_id in carers else next((key for key in sorted(carers) if key.startswith("carer:hand:")),
                                                    "")
    if carer_id not in carers:
        return _no("They are not your children's carer.")
    return RequestOutcome([CarerRemoved(carer_id=carer_id, why="let_go", day=K.today(simulation))],
                          ["Your children's carer is let go."], minutes=0)


def apprentice(simulation: Mapping[str, Any], npc_id: str, master: str) -> RequestOutcome:
    name = _name(simulation, npc_id)
    if K.band_of(simulation, npc_id) != "youth":
        return _no(f"{name} is no youth to apprentice.")
    if npc_id not in _d(K.family_of(simulation).get("care")) and K.HERO not in K.close_kin(simulation, npc_id):
        return _no(f"{name} is not yours to apprentice.")
    closeness = int(_d(_d(_d(K.family_of(simulation).get("closeness")).get(npc_id)).get(K.HERO)).get("value") or 0)
    if closeness < APPRENTICE_CLOSENESS:
        return RequestOutcome(lines=[f"{name} doesn't trust you enough with their future yet."])
    from app.apps.rpg.rules.economy.property import keeps_here

    if master not in K.people(simulation) or K.is_minor(simulation, master):
        own = keeps_here(simulation)
        if not own:
            return _no("Name a master, or a workshop of your own here.")
        master = own
    elif (_trust(simulation, master) or 0) < MASTER_TRUST:
        return RequestOutcome(lines=[f"{_name(simulation, master)} will not take {name} on: they don't know you well "
                                     "enough."])
    return RequestOutcome([Apprenticed(npc_id=npc_id, master=master, day=K.today(simulation))],
                          [f"{name} is apprenticed now."], minutes=30)


def blood_price(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A blood price paid to the one who seeks redress for a killing (section 5): they accept it by temper."""
    from app.apps.rpg.rules.economy.trade import purse

    feud = next((key for key, row in sorted(_d(K.family_of(simulation).get("feuds")).items())
                 if _s(_d(row).get("avenger")) == npc_id and _s(_d(row).get("status")) == "open"), "")
    name = _name(simulation, npc_id)
    if not feud:
        return _no(f"{name} seeks no redress from you.")
    settlement = settlement_of(_d(_sections.world_model_of(simulation)), _here(simulation))
    price = max(1, _wage(simulation, settlement) * BLOOD_PRICE_DAYS)
    if purse(simulation) < price:
        return RequestOutcome(lines=[f"{name} wants more than you carry."])
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    if profile_of(simulation, npc_id).trait("temper") >= 5:
        return RequestOutcome(lines=[f"{name} spits at your coin. No price is enough."])

    to = market_trade.payee(simulation, npc_id, coin_book.households_of(settlement) if settlement else "sink:kin")
    return RequestOutcome([PurseChanged(delta_copper=-price, reason="blood price", counterparty=to),
                           FeudEnded(feud_id=feud, why="paid", day=K.today(simulation)),
                           *(private_withdrawn(simulation, npc_id)
                             if _d(K.family_of(simulation)["feuds"][feud]).get("means") == "bounty" else []),
                           *feud_rival(simulation, {**_d(K.family_of(simulation)["feuds"][feud]), "id": feud},
                                       open_=False)],
                          [f"{name} takes the price. It is not forgiveness, but it is an end."])


def talk_round(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A spouse's request to end the marriage, talked down where they still trust the hero enough (Q-404)."""
    name = _name(simulation, npc_id)
    if npc_id not in _d(K.family_of(simulation).get("requests")):
        return _no(f"{name} hasn't asked to end your marriage.")
    affection = int(_d(_d(_d(simulation.get("relationship_state")).get(npc_id)).get("romance")).get("affection") or
                    _d(_d(simulation.get("relationship_state")).get(npc_id)).get("affection") or 0)
    if (_trust(simulation, npc_id) or 0) <= TALK_ROUND_TRUST or affection < TALK_ROUND_AFFECTION:
        return RequestOutcome(lines=[f"{name} hears you out, and their mind is unchanged."], minutes=30)
    return RequestOutcome([MarriageAsked(npc_id=npc_id, day=K.today(simulation), withdrawn=True)],
                          [f"{name} agrees to try again."], minutes=30)


def bring_home(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A child taken in by others brought home, with an able carer there (section 8)."""
    care = _d(_d(K.family_of(simulation).get("care")).get(npc_id))
    name = _name(simulation, npc_id)
    if _s(care.get("state")) != "taken_in":
        return _no(f"{name} has not been taken from your care.")
    home = home_of(simulation)
    if not home:
        return _no("You need a home to bring them back to.")
    back = {**care, "state": "cared", "since": K.today(simulation), "home": _s(home.get("place")), "by": "", "with": ""}
    if not [carer for carer in able_carers(simulation, npc_id, care=back) if carer != K.HERO] and not _d(
            K.family_of(simulation).get("carers")):
        return RequestOutcome(lines=[f"Whoever took {name} in wants to know someone will be there for them when you "
                                     "are not: a spouse at home, kin, or a paid carer."])
    return RequestOutcome([CareChanged(npc_id=npc_id, care=back)], [f"{name} comes home."], minutes=30)


def child_home(simulation: Mapping[str, Any], npc_id: str, *, with_partner: bool) -> RequestOutcome:
    expecting = next((key for key, row in sorted(_d(K.family_of(simulation).get("expecting")).items())
                      if npc_id in _l(_d(row).get("parents"))), "")
    if not expecting:
        return _no(f"You and {_name(simulation, npc_id)} are not expecting.")
    return RequestOutcome([ExpectingHomeChosen(expecting_id=expecting, home_with="partner" if with_partner else "hero")],
                          ["The child will live with " + (_name(simulation, npc_id) if with_partner else "you") + "."],
                          minutes=0)


def act(simulation: Mapping[str, Any], npc_id: str, what: str, *, second: str = "") -> RequestOutcome:
    """The ``kin`` reading's act on a person."""
    if not family_on(simulation) and what in ("wed", "child", "adopt", "foster"):  # what exists keeps running (11)
        return _no("Family is off in this campaign's settings.")
    if what == "funeral":  # a death's funeral, there on its day (belief-and-culture.md, 11, Q-524)

        return attend(simulation, npc_id)
    if what == "home" and not npc_id:  # a home of the hero's own, with no one (section 7): a single hero's too
        return set_home(simulation, "")
    if npc_id not in K.people(simulation):
        return _no("There is no one by that name to ask.")
    if what in ("wed", "child", "end_marriage", "keep_home") and K.is_minor(simulation, npc_id):
        return _no(f"{_name(simulation, npc_id)} is a child.")
    if what in ("wed", "adopt", "foster") and not _present(simulation, npc_id):
        return _no(f"{_name(simulation, npc_id)} is not here.")
    from app.apps.rpg.rules.intrigue.gate import only_knows

    stranger = only_knows(simulation, npc_id) if _present(simulation, npc_id) else ""
    if stranger and not what.startswith("name"):  # a name is given to a child, and asks nobody
        return _no(stranger)
    if what in ("meal", "bed"):  # what those close to the hero give them in need (family/help.py)

        return family_help.ask(simulation, npc_id, what)
    if what == "wed":
        return wed(simulation, npc_id)
    if what == "end_marriage":
        return end_marriage(simulation, npc_id)
    if what == "home":
        return set_home(simulation, npc_id)
    if what == "keep_home":
        return keep_home(simulation, npc_id)
    if what == "child":
        return ask_child(simulation, npc_id)
    if what in ("adopt", "foster"):
        return take_in(simulation, npc_id, way=what)
    if what.startswith("name:") or what == "name":
        return name_child(simulation, npc_id, what.partition(":")[2])
    if what == "hire_carer":
        return hire_carer(simulation, npc_id)
    if what == "end_carer":
        return end_carer(simulation, npc_id)
    if what == "apprentice":
        return apprentice(simulation, npc_id, second)
    if what == "blood_price":
        return blood_price(simulation, npc_id)
    if what == "talk_round":
        return talk_round(simulation, npc_id)
    if what == "bring_home":
        return bring_home(simulation, npc_id)
    if what in ("child_home", "child_away"):
        return child_home(simulation, npc_id, with_partner=what == "child_away")
    return _no("That is nothing the family rules know.")
