"""What a person will do for the hero (docs/rpg/design/real-people.md, 2; Q-131, Q-132, Q-142, Q-143).

A pure rule. It applies only to what is marked as costing the person something: a fact with a ``weight`` (2 to 5;
none is 1, told as today), a fact sold ``for_price`` at its author's price, and a quest way with ``needs`` through
them (``rules/quest/marks.py``). Each such subject is settled by the first of these that applies (the order of a
decision): a met ask is granted; a conversation ended for the day brushes the hero off; the author's limits (a
``never`` fact, a ``when_trusted`` fact below its trust); a companion gives; a fact already told is told again; a
``for_price`` fact asks its price; whether they can (present, not gone, the item one the world has); an arrangement
gives; an open ask keeps its terms (or closes, not needed, when they now give); willingness decides; and what they ask.

Willingness is worked from the campaign alone: warmth less caution, the hero's trust and standing, a topic shared with
one of their goals (+2) or interests (+1), a subject that concerns someone they shield (-2, once), an escalated pressure
on their place (-1), a referral (+3), the hero's manner today (version 2), and what they've heard of the hero
(news-and-reputation.md, Q-416: -2 to +2 by their leanings). No number from the model enters it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import grief_of, shields_of
from app.apps.rpg.rules.dialogue.profiles import Profile, open_to_romance, profile_of

LADDER = (10, 13, 16, 19, 22)  # easy, moderate, hard, very hard, heroic (checks.md)
WEIGHT_DIFFICULTY = {2: 13, 3: 16, 4: 19, 5: 22}
TALK_CHECKS = ("persuade", "intimidate", "deceive")
REFERRAL = 3  # sent_by: willingness, and each check one step easier (Q-143)
GOAL_POINTS, INTEREST_POINTS, SHIELD_POINTS, PRESSURE_POINTS = 2, 1, -2, -1
MANNER_MOST = 3
HOT_MANNERS = frozenset({"rude", "pushy", "threatening"})


@dataclass(frozen=True)
class Subject:
    """Something the hero asks of a person that may cost them: a fact of theirs, or a way through them."""

    kind: str  # "fact", "way" or "recruit" (joining the party: party.md, 1)
    subject: str  # the fact id, or the way's address
    weight: int = 1
    about: str = ""  # in words, never a withheld fact's text
    topics: tuple[str, ...] = ()
    concerns: tuple[str, ...] = ()
    shares: str = "freely"  # a fact's author's terms
    trust_needed: int = 0
    price_copper: int = 0  # a for_price fact's, or an item way's
    arranged: bool = False
    referred: bool = False
    item: str = ""  # an item way's item
    own_business: bool = False
    text: str = ""  # a fact's text: for the grant only, never in the plan before it
    pressed: bool = False  # a check aimed at them opens it, whatever else they would ask (deep-quests.md, 5)


@dataclass(frozen=True)
class Decision:
    """How a person answers a subject: ``give`` (tell it, do it), ``grant`` (a met ask), ``ask`` (with ``terms``, or
    the ``ask`` already open), ``refuse``, ``brush`` (a conversation ended), ``cannot`` (gone, no such item), with the
    willingness worked (None when the order settled it before)."""

    answer: str
    reason: str = ""
    willingness: int | None = None
    terms: dict[str, Any] = field(default_factory=dict)
    ask: Mapping[str, Any] = field(default_factory=dict)
    close_not_needed: str = ""  # an open ask that now closes, not needed


def fact_subject(simulation: Mapping[str, Any], npc_id: str, fact: Mapping[str, Any]) -> Subject:
    """A fact of the person's, as the disposition reads it."""
    from app.apps.rpg.rules.economy.trade import copper

    weight = fact.get("weight")
    weight = weight if isinstance(weight, int) and not isinstance(weight, bool) and 2 <= weight <= 5 else 1
    topics = tuple(_s(topic) for topic in _l(fact.get("topics")) if _s(topic))
    own = {quest_id for quest_id in _own_quests(simulation, npc_id)}
    return Subject(kind="fact", subject=_s(fact.get("fact_id")), weight=1 if fact.get("hook") is True else weight,
                   about=", ".join(topics) or "what they know", topics=topics,
                   concerns=tuple(_s(row) for row in _l(fact.get("concerns")) if _s(row))[:3],
                   shares=_s(fact.get("shares")) or "freely", trust_needed=int(fact.get("trust_needed") or 0),
                   price_copper=copper(_d(fact.get("price"))) if _s(fact.get("shares")) == "for_price" else 0,
                   own_business=bool(own & set(topics)), text=_s(fact.get("text")), pressed=fact.get("pressed") is True)


def way_subject(simulation: Mapping[str, Any], way: Any) -> Subject:
    """A gated way of a quest (``rules/quest/marks.Way``), as the disposition reads it."""
    from app.apps.rpg.rules.quest.marks import price_copper, referred

    from app.apps.rpg.rules.intrigue.gate import fooled

    giver = _s(way.quest.get("giver_id") or way.quest.get("offered_by"))
    return Subject(kind="way", subject=way.address, weight=way.weight,
                   about=_s(way.step.get("summary")) or "what the hero asks of them",
                   topics=(way.quest_id,), concerns=way.concerns, arranged=way.arranged,
                   # nobody was told to expect whoever they take the hero for (stealth-and-intrigue.md, 7)
                   referred=referred(way) and not fooled(simulation, way.person),
                   price_copper=price_copper(way) if way.needs == "item" else 0,
                   item=way.gives[0] if way.needs == "item" and way.gives else "",
                   own_business=bool(giver) and giver == way.person)


def _own_quests(simulation: Mapping[str, Any], npc_id: str) -> list[str]:
    return [_s(_d(row).get("quest_id") or _d(row).get("id"))
            for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
            if _s(_d(row).get("giver_id") or _d(row).get("offered_by")) == npc_id]


def weighed(subject: Subject) -> bool:
    """Whether the disposition settles the subject at all: a weighed or priced fact, or a gated way. Weight 1, a hook
    and a person's own business are told as today."""
    if subject.kind == "fact" and (subject.shares == "for_price" or subject.pressed):
        return True  # a price stands, their own business or not, and so does what only pressing them brings out
    if subject.own_business:
        return False
    if subject.kind == "fact":
        return subject.shares == "freely" and subject.weight >= 2
    return True


# -- willingness ----------------------------------------------------------------------------------------------------


def trust_points(trust: int) -> int:
    return -2 if trust < 0 else 0 if trust < 25 else 1 if trust < 50 else 2 if trust < 75 else 3


def trust_met(simulation: Mapping[str, Any], npc_id: str) -> int:
    """How far a person trusts whoever they take the hero for (stealth-and-intrigue.md, 7): what is done for the hero to
    their face goes by it; what is done for the hero alone (a lender's terms, romance) by ``trust_of``."""
    from app.apps.rpg.rules.intrigue.esteem import trust_met as met

    return met(simulation, npc_id)


def relation_known(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a person has a relationship row with the hero (they have met): the outsiders term ends at the first
    (belief-and-culture.md, 5.2)."""
    return bool(_d(_d(simulation.get("relationship_state")).get(npc_id)))


def trust_of(simulation: Mapping[str, Any], npc_id: str) -> int:
    """How far a person trusts the hero (-100 to 100): a lender's terms read it (world-economy.md, 18)."""
    from app.apps.rpg.rules.intrigue.esteem import own_trust

    return own_trust(simulation, npc_id)


def _standing_points(simulation: Mapping[str, Any], npc_id: str) -> int:
    from app.apps.rpg.rules.consequences import standing_band
    from app.apps.rpg.rules.intrigue.esteem import standing_met

    group = standing_met(simulation, npc_id)
    if group is None:
        return 0
    band = standing_band(group[1])
    return -1 if band in {"wary", "hostile"} else 1 if band in {"respected", "trusted"} else 0


def _words_of(texts: Any) -> set[str]:
    from app.apps.rpg.rules.dialogue.plan import _stemmed
    from app.apps.rpg.rules.secrets import meaning_words

    found: set[str] = set()
    for text in texts:
        found |= meaning_words(_s(text).casefold())
    return _stemmed(found)


def _goal_match(simulation: Mapping[str, Any], npc_id: str, subject: Subject) -> bool:
    from app.apps.rpg.rules.dialogue.plan import _goal_topics, _goals

    mine = _words_of(subject.topics) | _words_of([subject.about])
    return any(_goal_topics(goal) & mine for goal in _goals(simulation, npc_id, frozenset()))


def _interest_match(profile: Profile, subject: Subject) -> bool:
    if not profile.interests:
        return False
    mine = _words_of(subject.topics) | _words_of([subject.about])
    return any(_words_of([interest]) & mine for interest in profile.interests)


def _pressed(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a pressure on the person's place has escalated."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.pressures import escalated_in_region

    world = _d(_sections.world_model_of(simulation))
    where = routines.whereabouts(simulation, routines.clock(simulation)).get(npc_id)
    place = where.location_id if where else _s(_d(_d(world.get("npcs")).get(npc_id)).get("location_id"))
    region = _s(_d(_d(world.get("locations")).get(place)).get("region_id"))
    return bool(region) and escalated_in_region(simulation, region)


def _manner_held(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """Today's row of how the hero's manner landed with them; {} when it is from another day."""
    from app.apps.rpg.rules import routines

    held = _d(_d(_sections.npc_manner_of(simulation)).get(npc_id))
    held_day = held.get("day")
    today = routines.clock(simulation) // routines.MINUTES_PER_DAY
    return held if isinstance(held_day, int) and held_day == today else {}


def _at_them(simulation: Mapping[str, Any], npc_id: str, grief: Mapping[str, Any]) -> bool:
    """Whether their anger is at whoever they take the hero for now (stealth-and-intrigue.md, 7): the look they were
    told of, or the hero."""
    from app.apps.rpg.rules.intrigue.seen_as import disguised, seen_as

    at = _s(_d(grief.get("at")).get("look"))
    return at == (seen_as(simulation, npc_id).look if disguised(simulation) else "")


def state_of_mind(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How they are right now, as someone who talks with the hero: ill first, as it shows (disease-and-medicine.md,
    section 9), then how they are hurt, with their grief beside it; else their ``mood``."""
    from app.apps.rpg.rules.health.talk import hurts, shows

    ill, hurt, held = shows(simulation, npc_id), hurts(simulation, npc_id), mood(simulation, npc_id)
    if not ill and not hurt:
        return held
    said = ill if not ill or ill.startswith(("ill ", "gravely ill", "recovering")) else f"ill: {ill}"
    said = "; ".join(part for part in (said, hurt and f"hurt: {hurt}") if part)
    if held.startswith(WOKEN):  # hurt or not, the hero's words woke them, and that shows first
        return f"{WOKEN}; {said}" + (f"; {held.removeprefix(WOKEN).strip(', ')}" if "grieving" in held else "")
    return said + (f"; {held}" if held.startswith("grieving") else "")


def mood(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How they are right now, their health aside (section 4, version 2), by the first that holds: ``grieving`` (or ``grieving, angry``)
    while a death they heard of is fresh (family.md, section 5); ``worried`` when a pressure on their place has
    escalated; ``busy`` when their day has them at work (where they sell); else ``at ease``. At an hour their day has
    them asleep, the hero's words woke them, and that is told first. It shapes how they answer, never what they
    grant."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep

    mind = _mind(simulation, npc_id)
    if not asleep(_d(_sections.world_model_of(simulation)), npc_id, routines.clock(simulation)):
        return mind
    return WOKEN if mind in {"busy", "at ease"} else f"{WOKEN}, {mind}"


WOKEN = "asleep until the hero's words woke them"


def _mind(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules import routines

    grief = grief_of(simulation, npc_id)
    if grief:
        return "grieving, angry" if grief.get("angry") and _at_them(simulation, npc_id, grief) else "grieving"
    if _pressed(simulation, npc_id):
        return "worried"
    where = routines.whereabouts(simulation, routines.clock(simulation)).get(npc_id)
    provider = _d(_d(_d(_sections.world_model_of(simulation)).get("providers")).get(npc_id))
    if where and sells(simulation, npc_id) and _s(provider.get("location_id")) == where.location_id:
        return "busy"
    return "at ease"


def manner_today(simulation: Mapping[str, Any], npc_id: str, landing: int = 0) -> int:
    """How the hero's manner landed with them today (version 2), with ``landing`` (this line's points), capped."""
    held = int(_manner_held(simulation, npc_id).get("points") or 0)
    return max(-MANNER_MOST, min(MANNER_MOST, held + landing))


def manner_points(profile: Profile, manner: str) -> int:
    """What one approach is worth with the person (section 4, version 2): rude, pushy or threatening to a hot temper
    -2; flirting with someone closed to a romance or taken, a sore spot whatever their temper (party.md, 10); a soft
    spot +1; a sore spot -1; anything else nothing."""
    if manner in HOT_MANNERS and profile.trait("temper") >= 4:
        return -2
    if manner == "flirting" and not open_to_romance(profile):
        return -1
    return 1 if manner in profile.soft_spots else -1 if manner in profile.sore_spots else 0


def manner_landed(simulation: Mapping[str, Any], npc_id: str, manner: str) -> Any:
    """The ``MannerLanded`` of a talk line said in ``manner`` (from the reading's one list), or None: plain, an
    approach already counted with them today, one worth nothing, or a conversation ended. Model output is only the
    label; code decides what it is worth."""
    from app.apps.rpg.foundation.state.changes import MANNERS, MannerLanded
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.family.kin import of_their_blood

    if manner not in MANNERS or manner == "plain" or conversation_ended(simulation, npc_id):
        return None
    if manner in [_s(row) for row in _l(_manner_held(simulation, npc_id).get("counted"))]:
        return None
    points = manner_points(profile_of(simulation, npc_id), manner)
    if manner == "flirting" and grief_of(simulation, npc_id):
        points = -1  # no flirting lands with someone grieving (family.md, section 5)
    if manner == "flirting" and of_their_blood(simulation, npc_id):
        points = -1  # nor with the hero's own family
    if not points:
        return None
    return MannerLanded(npc_id=npc_id, manner=manner, points=points,
                        day=routines.clock(simulation) // routines.MINUTES_PER_DAY)


def willingness(simulation: Mapping[str, Any], npc_id: str, subject: Subject, profile: Profile | None = None, *,
                landing: int = 0) -> int:
    """How willing the person is, from the campaign only (the table in section 2), with ``landing``: how this line's
    manner lands, already counted."""
    profile = profile or profile_of(simulation, npc_id)
    score = profile.trait("warmth") - profile.trait("caution")
    score += trust_points(trust_met(simulation, npc_id)) + _standing_points(simulation, npc_id)
    score += GOAL_POINTS if _goal_match(simulation, npc_id, subject) else 0
    score += INTEREST_POINTS if _interest_match(profile, subject) else 0
    score += SHIELD_POINTS if set(shields_of(simulation, npc_id, profile.shields)) & set(subject.concerns) else 0
    score += PRESSURE_POINTS if _pressed(simulation, npc_id) else 0
    score += REFERRAL if subject.referred else 0
    from app.apps.rpg.rules.word.reputation import willingness_term

    score += willingness_term(simulation, npc_id)  # what they've heard of the hero, by their leanings (news, Q-416)
    from app.apps.rpg.rules.belief.standing import willingness_terms

    score += willingness_terms(simulation, npc_id)  # their creed's and culture's standing, and outsiders (belief, 7.4-7.5)
    if subject.kind == "recruit":  # the party's own points: ties and help (party.md, 1)
        from app.apps.rpg.rules.party.join import recruit_points

        score += recruit_points(simulation, npc_id)
    return score + manner_today(simulation, npc_id, landing)


def answer(score: int, weight: int, *, refusable: bool) -> str:
    """``give`` at weight + 2 or more; ``refuse`` (a fact or a recruit only) at weight - 6 or less; else ``ask``."""
    if score >= weight + 2:
        return "give"
    if refusable and score <= weight - 6:
        return "refuse"
    return "ask"


# -- what they ask --------------------------------------------------------------------------------------------------


def _step(value: int, steps: int) -> int:
    """``value`` moved ``steps`` along the ladder, never above heroic or below easy."""
    index = min(range(len(LADDER)), key=lambda at: abs(LADDER[at] - value))
    return LADDER[max(0, min(len(LADDER) - 1, index + steps))]


def check_difficulty(simulation: Mapping[str, Any], npc_id: str, subject: Subject, kind: str,
                     profile: Profile | None = None) -> int:
    """A check's difficulty for the ask: by weight on the ladder, moved one step by temperament, one easier for a
    referral; an author's ``check_difficulty`` for the person wins outright. It is stored with the ask: a retry's +2
    and the campaign's setting are the attempt's, not the ask's."""
    from app.apps.rpg.rules.checks import DIFFICULTIES

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    authored = person.get("check_difficulty")
    value = _d(authored).get(kind) if isinstance(authored, Mapping) else authored
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    if _s(value) and _s(value).casefold().replace(" ", "_") in DIFFICULTIES:
        return DIFFICULTIES[_s(value).casefold().replace(" ", "_")]
    profile = profile or profile_of(simulation, npc_id)
    base = WEIGHT_DIFFICULTY.get(max(2, min(5, subject.weight)), 13)
    steps = 0
    if kind == "persuade":
        steps = (-1 if profile.trait("warmth") >= 4 else 0) + (1 if profile.trait("caution") >= 4 else 0)
    elif kind == "intimidate":
        steps = (-1 if profile.trait("caution") >= 4 else 0) + (1 if profile.trait("temper") >= 4 else 0)
    elif kind == "deceive":
        steps = (-1 if profile.trait("candour") >= 4 else 0) + (1 if profile.trait("caution") >= 4 else 0)
    steps = max(-1, min(1, steps)) - (1 if subject.referred else 0)
    return _step(base, steps)


def coin_amount(simulation: Mapping[str, Any], subject: Subject, profile: Profile, npc_id: str = "") -> int:
    """The coin they ask, in copper: the world's meal, times the weight, times greed / 3, rounded up, at least 1;
    at their wealth class's level where the world keeps an economy (world-economy.md, 16: a rich person's favour
    costs more, a poor one's less)."""
    from app.apps.rpg.rules.economy import figures as economy_figures, market_trade
    from app.apps.rpg.rules.economy.pricing import median_meal

    meal = median_meal(_d(_sections.world_model_of(simulation)))
    asked = max(1, math.ceil(meal * subject.weight * profile.trait("greed") / 3))
    if not market_trade.active(simulation):
        return asked
    level = economy_figures.SERVICE_LEVEL_K.get(market_trade.class_of_person(simulation, npc_id),
                                                economy_figures.K)
    return asked if level == economy_figures.K else max(1, economy_figures.half_up(asked * level, economy_figures.K))


def terms(simulation: Mapping[str, Any], npc_id: str, subject: Subject, profile: Profile | None = None) -> dict[str, Any]:
    """What they ask (Q-132): coin (for a fact only when money matters to them; always for a way, at an item's own
    price for an item way) and a check of the player's choosing; from a trader, a purchase of at least the coin
    instead (``buy``; never for an item way's own price, which buys that item); and the item their profile wants brought (``favour``). A ``for_price`` fact asks its author's
    price, and nothing else."""
    profile = profile or profile_of(simulation, npc_id)
    if subject.kind == "recruit":  # the wage, their favour or a persuade check; never buying first (party.md, 1)
        from app.apps.rpg.rules.party.join import recruit_terms

        return recruit_terms(simulation, npc_id)
    if subject.kind == "fact" and subject.shares == "for_price":
        return {"coin": max(1, subject.price_copper), **({"checks": pressing(simulation, npc_id, subject, profile)}
                                                         if subject.pressed else {})}
    if subject.pressed:  # they wouldn't tell it for anything they could be given
        return {"checks": pressing(simulation, npc_id, subject, profile)}
    found: dict[str, Any] = {}
    if subject.kind == "way":
        found["coin"] = subject.price_copper if subject.item and subject.price_copper else coin_amount(
            simulation, subject, profile, npc_id)
    elif profile.trait("greed") >= 2:
        found["coin"] = coin_amount(simulation, subject, profile, npc_id)
    found["checks"] = {kind: check_difficulty(simulation, npc_id, subject, kind, profile) for kind in TALK_CHECKS}
    sold = subject.kind == "way" and bool(subject.item and subject.price_copper)  # the coin is the item's own price
    if found.get("coin") and not sold and sells(simulation, npc_id):  # buying first (version 2): at least the coin
        found["buy"] = found["coin"]
    favour = _favour(simulation, profile)
    if favour:  # a favour (version 2): bring them the item they want
        found["favour"] = favour
    return found


def pressing(simulation: Mapping[str, Any], npc_id: str, subject: Subject, profile: Profile | None = None
             ) -> dict[str, int]:
    """The checks aimed at a person that open a subject: how hard each is."""
    return {kind: check_difficulty(simulation, npc_id, subject, kind, profile) for kind in TALK_CHECKS}


def sells(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the person sells anything (a trader, for buying first)."""
    return bool(_l(_d(_d(_sections.world_model_of(simulation)).get("offers")).get(npc_id)))


def _favour(simulation: Mapping[str, Any], profile: Profile) -> dict[str, str]:
    """The item the person wants brought, when the world has it: its id and name, fixed with the ask."""
    item_id = profile.favour_item
    if not item_id or not _item_known(simulation, item_id):
        return {}
    world = _d(_sections.world_model_of(simulation))
    row = next((_d(row) for row in _l(world.get("items")) if _s(_d(row).get("id")) == item_id), {})
    entry = _d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(item_id))
    return {"item": item_id, "name": _s(row.get("name")) or _s(entry.get("name")) or item_id.replace("_", " ")}


# -- the order of a decision ----------------------------------------------------------------------------------------


def _companion(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules import routines

    return npc_id in routines.companions(simulation)


def conversation_ended(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the person won't hear another word from the hero today (section 4, version 2)."""
    from app.apps.rpg.rules import routines

    until = _d(_d(_sections.npc_threats_of(simulation)).get(npc_id)).get("ended_until")
    return isinstance(until, int) and routines.clock(simulation) < until


def decide(simulation: Mapping[str, Any], npc_id: str, subject: Subject, *, present: bool = True,
           landing: int = 0) -> Decision:
    """How ``npc_id`` answers ``subject``, by the order of a decision (section 2); ``landing``: the points of the
    manner of the line being answered, not yet recorded."""
    from app.apps.rpg.rules.dialogue.asks import gone, unresolved_ask

    held = unresolved_ask(simulation, npc_id, subject.subject)
    if held and held.get("status") == "met":
        from app.apps.rpg.rules.intrigue.rows import same_one

        if same_one(simulation, npc_id, held):
            return Decision("grant", "met", ask=held)
        return Decision("cannot", "met_by_another", ask=held)  # owed to whoever met it (stealth-and-intrigue.md, 18)
    if conversation_ended(simulation, npc_id):
        return Decision("brush", "conversation_ended")
    if subject.kind == "fact":
        kept = ("never" if subject.shares == "never" else "not_trusted_yet" if subject.shares == "when_trusted"
                and trust_met(simulation, npc_id) < subject.trust_needed else "")
        if kept and subject.pressed:  # they wouldn't tell it, but a check aimed at them can get it out of them
            return (Decision("ask", "open", ask=held) if held else
                    Decision("ask", "pressed", terms=terms(simulation, npc_id, subject)))
        if kept:
            return Decision("refuse", kept)
        if subject.pressed and subject.shares != "for_price":
            return Decision("give", "trusted")
    if _companion(simulation, npc_id):
        return Decision("give", "companion")
    if subject.kind == "fact" and subject.subject in _told(simulation, npc_id):
        return Decision("give", "told_before")
    if not weighed(subject):
        return Decision("give", "not_weighed")
    if subject.kind == "fact" and subject.shares == "for_price":
        if held:
            return Decision("ask", "open", ask=held)
        return Decision("ask", "for_price", terms=terms(simulation, npc_id, subject))
    if not present or gone(simulation, npc_id) or (subject.item and not _item_known(simulation, subject.item)):
        return Decision("cannot", "gone" if gone(simulation, npc_id) else "absent" if not present else "no_item")
    if subject.arranged:
        return Decision("give", "arranged")
    profile = profile_of(simulation, npc_id)
    score = willingness(simulation, npc_id, subject, profile, landing=landing)
    said = answer(score, subject.weight, refusable=subject.kind in {"fact", "recruit"})
    if subject.kind == "way" and subject.item:  # an item way is always an ask, whatever the willingness (section 3)
        said = "ask"
    if said == "ask" and not held and grief_of(simulation, npc_id):
        said = "refuse"  # a grieving person makes no asks (family.md, section 5)
    if held:
        if said == "give":
            return Decision("give", "now_willing", willingness=score, close_not_needed=_s(held.get("ask_id")))
        return Decision("ask", "open", willingness=score, ask=held)
    if said == "give":
        return Decision("give", "willing", willingness=score)
    if said == "refuse":
        return Decision("refuse", "unwilling", willingness=score)
    return Decision("ask", "asks", willingness=score, terms=terms(simulation, npc_id, subject, profile))


@dataclass(frozen=True)
class Aim:
    """What a talk check on a person is aimed at (real-people.md, 2): the open ask it meets (``ask_id``), or the
    subject whose ask it makes (``subject`` alone), at that ask's ``difficulty``; nothing set is a plain check.
    ``question``: the check names two subjects, and the hero is asked which. ``about``: the one thing of theirs the line
    names, an ask now or not, to tell this try from another (``foundation/state/tries_book.py``)."""

    ask_id: str = ""
    subject: str = ""
    difficulty: int | None = None
    question: str = ""
    about: str = ""


def aim(simulation: Mapping[str, Any], kind: str, npc_id: str, *, step: str = "",
        topics: tuple[str, ...] = ()) -> Aim:
    """The check's one subject: the gated way the reading's step names; else the weighed fact its topics match that a
    check would meet or make an ask on (two: the question); else, naming no such subject, the person's one open ask. Its open ask is met at that ask's difficulty; with
    no ask on it, the order of a decision is worked out once, on the campaign as the turn starts, and only an answer
    of "ask" aims the check (the ask step makes the ask from the subject alone). Anything else is a plain check. What it
    is ``about`` is told either way."""
    from app.apps.rpg.foundation.state.tries_book import JOIN, about
    from app.apps.rpg.rules.dialogue.asks import payable_asks, unresolved_ask
    from app.apps.rpg.rules.dialogue.plan import facts_of
    from app.apps.rpg.rules.quest.marks import open_way

    if kind not in TALK_CHECKS or not npc_id:
        return Aim()

    def askable(row: Subject) -> bool:  # what a check on it would meet or make: an open ask, or a decision to ask
        held = unresolved_ask(simulation, npc_id, row.subject)
        if held:
            return held.get("status") == "open" and isinstance(_d(_d(held.get("ways")).get("checks")).get(kind), int)
        decision = decide(simulation, npc_id, row)
        return decision.answer == "ask" and isinstance(_d(decision.terms.get("checks")).get(kind), int)

    subject: Subject | None = None
    named = False  # whether the reading names one of their facts or steps at all
    from app.apps.rpg.rules.party.join import RECRUIT_SUBJECT

    if RECRUIT_SUBJECT in topics:  # the recruit card's check (party.md, 1): only an open ask to join is aimed at
        held = unresolved_ask(simulation, npc_id, RECRUIT_SUBJECT)
        level = _d(_d(held.get("ways")).get("checks")).get(kind)
        if held.get("status") == "open" and isinstance(level, int):
            return Aim(ask_id=_s(held.get("ask_id")), subject=RECRUIT_SUBJECT, difficulty=level, about=JOIN)
        return Aim(about=JOIN)
    known = facts_of(simulation, npc_id, topics) if topics else []
    whose = about(_s(known[0].get("fact_id"))) if len(known) == 1 else ""
    if step:
        way = open_way(simulation, step)
        named = way is not None and way.person == npc_id
        whose = about(way.address) if way is not None and named else whose
        if way is not None and way.gated and way.person == npc_id:
            subject = way_subject(simulation, way)
    elif topics:
        matched = [fact_subject(simulation, npc_id, fact) for fact in known]
        named = bool(matched)
        matched = [row for row in matched if weighed(row) and askable(row)]
        if len(matched) > 1:
            return Aim(question=f"Which do you mean: {' or '.join(row.about for row in matched[:3])}?")
        subject = matched[0] if matched else None
    if subject is None and named:  # one of theirs that is given, priced, refused or held back: a plain check
        return Aim(about=whose)
    if subject is None:  # naming no subject of theirs: the person's one open ask, when they have exactly one
        open_asks = payable_asks(simulation, npc_id)
        if len(open_asks) != 1:
            return Aim(about=whose)
        row = open_asks[0]
        level = _d(_d(row.get("ways")).get("checks")).get(kind)
        if not isinstance(level, int):
            return Aim(about=whose)
        return Aim(ask_id=_s(row.get("ask_id")), subject=_s(row.get("subject")), difficulty=level,
                   about=whose or about(_s(row.get("subject"))))
    held = unresolved_ask(simulation, npc_id, subject.subject)
    if held:
        level = _d(_d(held.get("ways")).get("checks")).get(kind)
        if held.get("status") == "open" and isinstance(level, int):
            return Aim(ask_id=_s(held.get("ask_id")), subject=subject.subject, difficulty=level, about=whose)
        return Aim(about=whose)  # met, or no check among its ways (a price stands): a plain check
    decision = decide(simulation, npc_id, subject)
    level = _d(decision.terms.get("checks")).get(kind) if decision.answer == "ask" and not decision.ask else None
    return Aim(subject=subject.subject, difficulty=level, about=whose) if isinstance(level, int) else Aim(about=whose)


def _told(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """What they have told the hero: never what the hero overheard of theirs."""
    from app.apps.rpg.rules.intrigue.overhearing import never_told

    return {_s(fact) for fact in _l(_d(_d(_sections.dialogue_of(simulation)).get("known_facts")).get(npc_id))
            } - never_told(simulation, npc_id)


def _item_known(simulation: Mapping[str, Any], item_id: str) -> bool:
    world = _d(_sections.world_model_of(simulation))
    return item_id in {_s(_d(row).get("id")) for row in _l(world.get("items"))} or item_id in _d(
        _d(_sections.lore_layer_of(simulation)).get("entries"))


__all__ = ["LADDER", "TALK_CHECKS", "Aim", "Decision", "Subject", "aim", "answer", "check_difficulty", "coin_amount",
           "conversation_ended", "decide", "fact_subject", "manner_landed", "manner_points", "manner_today", "mood", "sells", "state_of_mind", "terms", "trust_met", "trust_of", "trust_points", "way_subject",
           "weighed", "willingness"]
