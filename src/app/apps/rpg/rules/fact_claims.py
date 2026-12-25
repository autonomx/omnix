"""The narrator's claims that something a world fact can change has changed (delayed-consequences.md, section 8, Q-898):
prices at a seller or in a region gone up or come down, a seller closed or trading again, a person gone from the place
or come back. Pure.

Only the sellers, regions and people the world's ``fact_effects`` name are looked at, each claim about its own subject
(Q-14), in the narrator's own words and never in what somebody says. It is made to let a doubtful sentence pass: a
question, a denial, a fear, a rumour or a place it can't tie to one of those names claims nothing.

What bears a claim out (``facts``): the facts **as the hero knows them** and their effects, what the hero can see where
they stand, a word they have heard about the person, and the turn's own evidence (``claimed``). Never what the hero
can't reach: a claim that happens to match a landing they haven't heard of is refused like any other, and in the same
words, so the refusal tells the model nothing."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.rules import consequences, routines
from app.apps.rpg.rules.family.claims import NAME_LEAST, name_words

DEARER, CHEAPER, SHUT, OPEN, GONE, BACK = "dearer", "cheaper", "shut", "open", "gone", "back"
KINDS = {"price": (DEARER, CHEAPER), "closes": (SHUT, OPEN), "whereabouts": (GONE, BACK)}
_OTHER = {DEARER: CHEAPER, CHEAPER: DEARER, SHUT: OPEN, OPEN: SHUT, GONE: BACK, BACK: GONE}
SAYS = {DEARER: "prices up", CHEAPER: "prices down", SHUT: "closed", OPEN: "open again", GONE: "gone away",
        BACK: "come back"}
_DAY = (7 * 60, 20 * 60)  # outside these hours a shut stall is only a stall at night
_USUAL_K = 1000  # a good's supply factor when it costs what it usually does


# -- what bears a claim out --------------------------------------------------------------------------------------

def facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Each name the world's fact effects speak of: ``what`` may be claimed of it and what of that ``may`` stand;
    ``goods``, where the hero stands in its market, the same for each good by name; ``word`` when the name is one word
    of a longer one. Two subjects of one name: either may be meant, so either bears a claim out."""
    known = facts_book.facts_as_known(_sections.world_facts_of(simulation))
    subjects: dict[tuple[str, str], dict[str, Any]] = {}
    for row in consequences.fact_effects(simulation):
        for effect, directions in KINDS.items():
            if not isinstance(row.get(effect), Mapping):
                continue
            body = _d(row.get(effect))
            for key in _subject(effect, body):
                held = subjects.setdefault(key, {"what": set(), "may": set()})
                held["what"].update(directions)
                held["may"].update(_borne(effect, body, _d(row.get("when")), known))
    if not subjects:
        return {}
    goods, towns = _goods_here(simulation), _towns(simulation)
    found: dict[str, dict[str, Any]] = {}
    for (kind, identity), held in sorted(subjects.items()):
        held["may"].update(_seen(simulation, kind, identity, held["what"]))
        here = goods if DEARER in held["what"] and _market_of(simulation, kind, identity) else {}
        for name, word in _names(simulation, kind, identity):
            entry = found.setdefault(name, {"what": [], "may": [], "word": True})
            entry["what"] = sorted({*entry["what"], *held["what"]})
            entry["may"] = sorted({*entry["may"], *held["may"]})
            entry["word"] = entry["word"] and word
            if here:
                entry["goods"] = here
            if GONE in entry["what"]:
                entry["towns"] = towns
                entry["near"] = entry.get("near") is True or _near(simulation, identity)
    return _without_strangers(simulation, found, {identity for kind, identity in subjects if kind == "person"})


def _subject(effect: str, body: Mapping[str, Any]) -> list[tuple[str, str]]:
    if effect == "whereabouts":
        return [("person", _s(body.get("npc")))] if _s(body.get("npc")) else []
    found = [("person", _s(body.get("provider")))] if _s(body.get("provider")) else []
    return found + ([("region", _s(body.get("region")))] if effect == "price" and _s(body.get("region")) else [])


def _borne(effect: str, body: Mapping[str, Any], when: Mapping[str, Any], known: Mapping[str, Mapping[str, Any]]
           ) -> set[str]:
    """What the hero's own knowledge of the facts bears out: the effect's direction while they hold as the hero knows
    them, the other once the hero knows every one of them and they don't."""
    if any(fact not in known for fact in when):
        return set()
    if effect == "whereabouts":
        return {GONE, BACK}  # kept to one place, sent away or free again: who knows of it may call it either
    way = SHUT if effect == "closes" else DEARER if int(body.get("percent") or 0) > 0 else CHEAPER
    holds = all(facts_book.same_value(known[fact].get("value"), value) for fact, value in when.items())
    return {way if holds else _OTHER[way]}


def _seen(simulation: Mapping[str, Any], kind: str, identity: str, what: Iterable[str]) -> set[str]:
    """What the hero sees for themselves where they stand, or was told of the person."""
    here = routines.hero_location(simulation)
    market = _market_of(simulation, kind, identity)
    may: set[str] = set()
    present = kind == "person" and identity in routines.present_now(simulation)[1]
    if DEARER in what and (market or present):
        factor, _ = consequences.price_factor(simulation, identity if kind == "person" else "", here)
        may |= {DEARER} if factor > 1 else {CHEAPER} if factor < 1 else set()
    if kind != "person":
        return may
    usual = here in _usual_places(simulation, identity)
    minute = routines.clock(simulation) % (24 * 60)
    if present:
        may |= {BACK, SHUT if identity in consequences.closed_providers(simulation) else OPEN}
    elif usual:  # their place without them: what the hero finds there is so
        may.add(SHUT)
        if consequences.moved_people(simulation).get(identity, (here,))[0] != here:
            may.add(GONE)
    if not _DAY[0] <= minute < _DAY[1]:
        may |= {SHUT, OPEN}
    if identity in routines.with_hero(simulation) or _dead(simulation, identity) or _heard_of(simulation, identity):
        may |= {GONE, BACK, SHUT, OPEN}
    return may


def _near(simulation: Mapping[str, Any], person: str) -> bool:
    """Whether the hero stands with this person or where their days are spent: "she is gone" may only mean the room."""
    return person in routines.present_now(simulation)[1] \
        or routines.hero_location(simulation) in _usual_places(simulation, person)


def _market_of(simulation: Mapping[str, Any], kind: str, identity: str) -> bool:
    """Whether the hero stands in a market of this region, or in this seller's own."""
    from app.apps.rpg.rules.economy import market_trade

    here = routines.hero_location(simulation)
    if kind == "region":
        place = _d(_places(simulation).get(here))
        market = market_trade.market_here(simulation)
        settlement = _d(_d(market_trade.model_of(simulation).get("settlements")).get(market))
        return bool(market) and identity in {_s(place.get("region_id")), _s(settlement.get("region"))}
    return here in _usual_places(simulation, identity)


def _usual_places(simulation: Mapping[str, Any], person: str) -> set[str]:
    """Where a person's own days are spent, whatever the facts have made of them."""
    world = _d(_sections.world_model_of(simulation))
    steps = _l(routines.written_days(world).get(person))
    own = _d(_d(world.get("npcs")).get(person))
    return {place for place in (*(_s(_d(step).get("location_id")) for step in steps), _s(own.get("location_id")))
            if place}


def _dead(simulation: Mapping[str, Any], person: str) -> bool:
    from app.apps.rpg.foundation.state import kinship

    return _d(kinship.people(simulation).get(person)).get("dead") is True


def _heard_of(simulation: Mapping[str, Any], person: str) -> bool:
    """Whether the hero has heard any word about this person: it may be what the narrator speaks of."""
    from app.apps.rpg.rules.word import state

    return any(state.heard(simulation, word_id) for word_id, row in state.words(simulation).items()
               if person == _s(row.get("actor")) or person in [_s(item) for item in _l(row.get("subjects"))])


def _goods_here(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """Each good the hero can price in the market they stand in, by name: dearer or cheaper than it usually is there.
    Nothing of any other market."""
    from app.apps.rpg.rules.economy import market_trade, quotes
    from app.apps.rpg.rules.economy.markets import good_name

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return {}
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    world = _d(_sections.world_model_of(simulation))
    found: dict[str, set[str]] = {}
    for rows in _d(_d(_d(model.get("settlements")).get(market)).get("accept")).values():
        for good in (_s(row) for row in _l(rows)):
            level = quotes.factor(model, market, good, quotes.held(model, book, market, good))
            found.setdefault(good_name(world, model, good).casefold(), set()).update(
                {DEARER} if level > _USUAL_K else {CHEAPER} if level < _USUAL_K else ())
    return {name: sorted(ways) for name, ways in sorted(found.items())}


# -- the names ---------------------------------------------------------------------------------------------------

def _places(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("locations"))


def _names(simulation: Mapping[str, Any], kind: str, identity: str) -> list[tuple[str, bool]]:
    """What a subject is called: a person's name and the words of it, a region's name and those of its settlements."""
    if kind == "person":
        world = _d(_sections.world_model_of(simulation))
        row = _d(_d(_sections.npc_index_of(simulation)).get(identity)) or _d(_d(world.get("npcs")).get(identity))
        name = _s(row.get("name")).strip() or _s(_d(_d(world.get("npcs")).get(identity)).get("name")).strip()
        return name_words(name) if len(name) >= NAME_LEAST else []
    from app.apps.rpg.rules.economy import events
    from app.apps.rpg.rules.economy.story import markets_of

    named = [events.place_name(simulation, events.REGION, identity),
             *(events.place_name(simulation, "", market) for market in markets_of(simulation, identity))]
    plain = (re.sub(r"^(?:the)\s+", "", name.strip(), flags=re.I) for name in named)
    return [(name, False) for name in dict.fromkeys(plain) if len(name) >= NAME_LEAST and name[:1].isupper()]


def _towns(simulation: Mapping[str, Any]) -> list[str]:
    """The world's settlements and regions by name: where a person leaves from and comes back to."""
    regions = {_s(_d(row).get("region_id")) for row in _places(simulation).values()} - {""}
    return sorted({name for region in regions for name, _ in _names(simulation, "region", region)})


def _without_strangers(simulation: Mapping[str, Any], found: dict[str, dict[str, Any]], subjects: set[str]
                       ) -> dict[str, dict[str, Any]]:
    """Without the single words of a person's name that also name somebody no effect speaks of: they may be the one
    meant. A town that shares its name with a family is still the town: its claims are tied by "in" and "at"."""
    others = {**_d(_d(_sections.world_model_of(simulation)).get("npcs")), **_d(_sections.npc_index_of(simulation))}
    theirs = {word for person, row in others.items() if person not in subjects
              for word, _ in name_words(_s(_d(row).get("name")).strip())}
    return {name: row for name, row in found.items() if not (row["word"] and name in theirs)}


# -- the claims --------------------------------------------------------------------------------------------------

_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_CLAUSE = re.compile(r";|\u2014|\s+-\s+|,?\s+\b(?:but|while|whereas|though|although|yet|because|since|as)\b", re.I)
_SPOKEN = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d|(?<![\w])\u2018[^\u2019]*\u2019(?!\w)|(?<![\w])'[^']+'(?!\w)")
_HEDGED = re.compile(
    r"\b(?:if|unless|lest|until|would|could|might|may|will|shall|should|must|nearly|almost|never|not|no|nothing|"
    r"nobody|perhaps|maybe|rumou?rs?|rumou?red|say|says|saying|said|talk|talks|told|tells?|whispers?|claims?|claimed|"
    r"swears?|swore|insists?|complains?|mutters?|grumbles?|fears?|feared|hopes?|hoped|wish(?:es)?|dreams?|whether|"
    r"asks?|asked|wonders?|wondered|hears?|heard|word\s+is|according|supposed(?:ly)?|seems?|always|usually|often|"
    r"sometimes|every|used\s+to|once|when|whenever|like|as\s+though)\b|n't\b", re.I)
_HEDGED_AFTER = re.compile(r"\b(?:would|could|might|may|will|shall|should|or\s+so|soon|they\s+say|every\s+(?:day|"
                           r"night|evening|morning|winter|year))\b", re.I)
_FOR_NOW = re.compile(r"\b(?:for\s+the\s+(?:night|evening|day|hour|moment)|at\s+this\s+hour|until|till|this\s+(?:late|"
                      r"early))\b", re.I)
_TO_BE = r"(?:is|are|was|were|'s|\u2019s|stands?|stood|lies|lay|sits?|sat|remains?)"
_HAS = r"(?:has|have|had|'s|\u2019s|'ve|\u2019ve)"
_ADVERB = r"(?:\s+(?:just|now|already|finally|at\s+last|all|since|only|steadily|sharply|badly|lately|well|far|much|" \
          r"noticeably|suddenly|recently|quietly|also|twice|again))*"
_NOW = r"(?=\s*(?:[.,;:!?)\u2014]|$)|\s+(?:now|again|today|these\s+days|this|since|in|at|across|for\s+good|and|than|" \
       r"after|by|from|with|on|here|there|what\s+(?:it|they)\s+(?:did|was|were|used))\b)"
_GOODS = (r"bread|loaf|loaves|grain|flour|wheat|corn|barley|food|meat|fish|salt|ale|beer|wine|cloth|wool|leather|timber|"
          r"wood|iron|steel|tools?|weapons?|medicines?|herbs|oil|fuel|power|water|parts|repairs|goods|wares|supplies|"
          r"provisions|rooms?|lodgings?")
_OF_LATE = r"(?:now|again|today|lately|these\s+days|of\s+late|suddenly)"


def _is_now(degree: str, words: str) -> str:
    """Something that "is dear" is only described; that it "is dear now", or "is suddenly dear", says it changed."""
    return (rf"{_TO_BE}(?:{_ADVERB}\s+(?:{degree}\s+)?(?:{words})\b(?=[^.,;:]*\b{_OF_LATE}\b)|"
            rf"{_ADVERB}\s+{_OF_LATE}{_ADVERB}\s+(?:{degree}\s+)?(?:{words}))")


_COSTS = r"prices?|costs?|rents?|fares?|tolls?"  # what itself rises and falls: the water rises too, and is no dearer
_WENT_UP = rf"{_HAS}{_ADVERB}\s+(?:gone\s+up|doubled|tripled)"
_WENT_DOWN = rf"{_HAS}{_ADVERB}\s+(?:gone\s+down|(?:come|gone)\s+back\s+down|come\s+down|halved)"
_ROSE = (rf"(?:{_HAS}{_ADVERB}\s+(?:risen|climbed|soared|jumped|shot\s+up|crept\s+up)|went\s+up|rose|climbed|doubled|"
         rf"tripled|soared|jumped|(?:are|is){_ADVERB}\s+(?:rising|climbing|up|higher)|{_is_now('(?:so|very|too)', 'high')})")
_FELL = (rf"(?:{_HAS}{_ADVERB}\s+(?:fallen|dropped|sunk|eased)|went\s+down|came(?:\s+back)?\s+down|fell|dropped|halved|"
         rf"(?:are|is){_ADVERB}\s+(?:falling|down|lower)|{_is_now('(?:so|very)', 'low')})")
_THAN = r"(?!\s+than\s+(?!it|they|last|before|usual|ever|yesterday))"  # not "costs more than she has"
_IS_DEAR = (rf"(?:{_TO_BE}{_ADVERB}\s+(?:dearer|costlier|more\s+(?:dear|costly|expensive)){_THAN}|"
            rf"{_is_now('(?:so|very|too|terribly)', 'dear|costly|expensive')}|"
            rf"costs?{_ADVERB}\s+(?:more|double|twice){_THAN})")
_IS_CHEAP = (rf"(?:{_TO_BE}{_ADVERB}\s+(?:cheaper|less\s+(?:dear|costly|expensive)){_THAN}|"
             rf"{_is_now('(?:so|very)', 'cheap')}|costs?{_ADVERB}\s+(?:less|half){_THAN})")
_GAP = r"(?:\s+(?!and\b|or\b)[\w'\u2019-]+){0,6}?"  # "the price of bread in Oxmere has gone up"
_TIE = r"(?:in|at|across|throughout|around|all\s+over)"
_PLACE = re.compile(rf"\b(?i:{_TIE})\s+(?:(?i:the)\s+)?([A-Z][\w'\u2019-]*)")
_PRICE = {
    DEARER: (rf"\b(?:{_GOODS}|{_COSTS})\b{_GAP}\s*(?:{_WENT_UP}|{_IS_DEAR}){_NOW}", rf"\b(?:{_COSTS})\b{_GAP}\s*{_ROSE}{_NOW}"),
    CHEAPER: (rf"\b(?:{_GOODS}|{_COSTS})\b{_GAP}\s*(?:{_WENT_DOWN}|{_IS_CHEAP}){_NOW}",
              rf"\b(?:{_COSTS})\b{_GAP}\s*{_FELL}{_NOW}"),
}
_SHOP = (r"(?:stall|shop|store|forge|smithy|bakery|counter|booth|business|workshop|tavern|inn|clinic|office|foundry|"
         r"trade|kitchen|bar)")
_REOPENED = rf"(?:\s+(?:his|her|their|its|the)\s+(?:{_SHOP}|doors)\b|{_NOW})"  # not "reopened the old mill road"
_TOWN = r"(?:town|the\s+(?:town|city|village|district|region|valley|country))"
# The place itself, not the first word of something in it ("the village green", "the town hall").
_PLACE_ENDS = (r"(?=\s*(?:[.,;:!?)\u2014]|$)|\s+(?:now|again|already|today|yesterday|tonight|at|in|on|by|for|from|with|"
               r"without|and|or|after|before|this|last|some|an?|two|three|days?|weeks?|long|early|alone|together|"
               r"quietly|behind|under|during|through|altogether|entirely|to|here|there)\b)")
_PATTERNS = {
    SHUT: (rf"(?:{_HAS}{_ADVERB}\s+(?:closed\s+(?:up\s+shop|its\s+doors|(?:his|her|their|the)\s+(?:shop|stall|doors))|"
           rf"shut\s+up\s+shop|shut\s+down|stopped\s+(?:trading|selling){_NOW}|gone\s+out\s+of\s+business)|"
           rf"no\s+longer\s+(?:trades|sells){_NOW}|{_TO_BE}{_ADVERB}\s+(?:out\s+of\s+business|boarded\s+up|shuttered))"),
    OPEN: (rf"(?:{_HAS}{_ADVERB}\s+(?:reopened{_REOPENED}|opened\s+(?:up\s+)?again)|{_TO_BE}{_ADVERB}\s+(?:open\s+again|"
           rf"back\s+in\s+business|trading\s+again|selling\s+again)|reopened{_REOPENED}|(?:trades|sells)\s+again)"),
    GONE: (rf"(?:(?:{_HAS}{_ADVERB}\s+)?(?:left|fled|quit|skipped)\s+(?:PLACE)|{_HAS}{_ADVERB}\s+(?:gone\s+away|"
           rf"moved\s+away|left\s+for\s+good|gone\s+for\s+good|gone\s+from\s+(?:PLACE))|"
           rf"(?:{_TO_BE}{_ADVERB}\s+no\s+longer|no\s+longer\s+(?:lives|stays|works))\s+(?:in|at)\s+(?:PLACE)|"
           rf"{_TO_BE}{_ADVERB}\s+gone\s+(?:for\s+good|from\s+"
           rf"(?:PLACE))|{_HAS}{_ADVERB}\s+(?:vanished|disappeared)\s+from\s+(?:PLACE))\b"),
    BACK: (rf"(?:{_TO_BE}{_ADVERB}\s+back\s+in\s+(?:PLACE)|(?:{_HAS}{_ADVERB}\s+)?(?:returned|come\s+back|"
           rf"came\s+back)\s+to\s+(?:PLACE))\b"),
}
_SHOP_SHUT = rf"{_TO_BE}{_ADVERB}\s+(?:closed|shut)(?:\s+(?:up|down))?(?=\s*(?:[.,;:!?)]|$)|\s+(?:now|for\s+good|since)\b)"
# "Rhea is gone.": the whole of what is said, and her name what it is said of
_BARELY_GONE = rf"(?:{_TO_BE}|{_HAS}){_ADVERB}\s+(?:long\s+)?gone(?:\s+(?:now|these\s+days))?\s*[.!]*\s*$"
_OPENS = re.compile(r"(?:^|[,;:\u2014]|\b(?:and|but|so|now|that|today|already))\s*$", re.I)
# What the turn's evidence says of a name in one sentence bears out a claim of its kind, whichever way it puts it.
_EVIDENCE = {
    "price": re.compile(r"\b(?:prices?|costs?|dear(?:er)?|cheap(?:er)?|gone\s+up|gone\s+down|come\s+(?:back\s+)?down|"
                        r"risen|fallen|expensive)\b", re.I),
    "closes": re.compile(r"\b(?:clos\w+|shut\w*|open\w*|reopen\w*|trad\w+|sell\w*|business|boarded)\b", re.I),
    "whereabouts": re.compile(r"\b(?:gone|left|leaves|fled|away|back|return\w*|moved|vanished|disappeared|arriv\w+|"
                              r"come|came|departed|no\s+longer)\b", re.I),
}
_KIND_OF = {direction: kind for kind, directions in KINDS.items() for direction in directions}


def _named(name: str) -> str:
    """The name itself, not the start or the end of a longer one ("Oxmere" in "Oxmere Abbey", "Lower Oxmere")."""
    return rf"(?<![\w'\u2019-]){re.escape(name)}(?![\w-])(?!\s+[A-Z])"


def _price_claims(clause: str, name: str) -> list[tuple[re.Match[str], str]]:
    """The price claims about ``name`` in one clause, each with its direction: the good and what became of it, tied
    to the place by "in", "at" or "across", or to the name as its owner's. A clause that names another place too is
    left alone."""
    tied = re.search(rf"\b(?i:{_TIE})\s+(?:(?i:the)\s+)?{_named(name)}", clause)
    owned = re.search(rf"(?<![\w'\u2019-]){re.escape(name)}(?:'s|\u2019s)\s+", clause)
    if not tied and not owned:
        return []
    others = [match.group(1) for match in _PLACE.finditer(clause) if not name.startswith(match.group(1).split("'")[0])]
    if others:
        return []
    return [(match, direction) for direction, patterns in _PRICE.items() for pattern in patterns
            for match in re.finditer(rf"(?i:{pattern})", clause)]


def _others(clause: str, name: str, held: Mapping[str, Any]) -> list[tuple[re.Match[str], str]]:
    """The claims of a seller closed or trading again, and of a person gone or back, in one clause."""
    what = _l(held.get("what"))
    owner = rf"(?<![\w'\u2019-]){re.escape(name)}(?:'s|\u2019s)\s+(?i:{_SHOP})"
    towns = "|".join([_TOWN, *(rf"(?:the\s+)?{re.escape(_s(town))}" for town in _l(held.get("towns")))])
    found: list[tuple[re.Match[str], str]] = []
    for direction, pattern in _PATTERNS.items():
        if direction not in what:
            continue
        subject = rf"(?:{owner}|{_named(name)})" if direction in (SHUT, OPEN) else _named(name)
        verb = pattern.replace("PLACE", rf"(?:{towns}){_PLACE_ENDS}")
        found += [(match, direction) for match in re.finditer(rf"{subject}\s*(?i:{verb})", clause)]
        if direction == SHUT:
            found += [(match, direction) for match in re.finditer(rf"{owner}\s*(?i:{_SHOP_SHUT})", clause)]
    return found


def _barely_gone(sentence: str, name: str, held: Mapping[str, Any]) -> list[tuple[re.Match[str], str]]:
    """The claim "Rhea is gone", with no word of from where. It is one only where she couldn't have just left the room
    (``near``), and only as the end of its sentence: "Rhea is gone before you can answer" is the scene's."""
    if GONE not in _l(held.get("what")) or held.get("near") is True:
        return []
    return [(match, GONE) for match in re.finditer(rf"{_named(name)}\s*(?i:{_BARELY_GONE})", sentence)
            if _OPENS.search(sentence[:match.start()])]


def claimed(text: str, known: Mapping[str, Mapping[str, Any]], evidence: Iterable[str] = ()) -> list[str]:
    """What ``text`` claims that the hero couldn't know, as ``"<name>: <what>"``. ``evidence`` is what the turn tells,
    line by line: a sentence of it about the same name bears the claim out."""
    told = [sentence for line in evidence for sentence in _SENTENCE.split(line)]
    found: list[str] = []
    for sentence in _SENTENCE.split(_SPOKEN.sub(" ", text)):
        if sentence.rstrip().endswith("?"):
            continue
        for name, held in sorted(known.items(), key=lambda item: (-len(item[0]), item[0])):
            if name not in sentence:
                continue
            parts = [(clause, _others(clause, name, held) + (
                _price_claims(clause, name) if DEARER in _l(held.get("what")) else [])) for clause in _CLAUSE.split(sentence)]
            for clause, claims in [*parts, (sentence, _barely_gone(sentence, name, held))]:
                for match, direction in claims:
                    if _hedged(clause, match, sentence) or _stands(match, direction, held) \
                            or held.get("word") is True and _another(name, clause, match, text, known) \
                            or _told_of(name, _KIND_OF[direction], told):
                        continue
                    said = f": {SAYS[direction]}"
                    if not any(claim.endswith(said) and name in claim[:-len(said)] for claim in found):
                        found.append(name + said)  # the longest name first: "Rhea" is Captain Rhea, named already
    return found


def _hedged(clause: str, match: re.Match[str], sentence: str) -> bool:
    before = sentence[:sentence.find(match.group(0))] if match.group(0) in sentence else clause[:match.start()]
    return bool(_HEDGED.search(before) or _HEDGED_AFTER.search(clause[match.end():]) or _FOR_NOW.search(clause))


def _stands(match: re.Match[str], direction: str, held: Mapping[str, Any]) -> bool:
    """Whether the claim is borne out: by what is known or seen of the name, or, in a market the hero stands in, by
    what that good costs there now (any good, when the claim is of prices or of one the market has no name for)."""
    if direction in _l(held.get("may")):
        return True
    goods = _d(held.get("goods"))
    if _KIND_OF[direction] != "price" or not goods:
        return False
    said = set(re.findall(r"[\w'\u2019-]+", match.group(0).casefold()))
    named = [ways for good, ways in goods.items() if said & set(good.split())]
    return any(direction in ways for ways in (named or list(goods.values())))


def _another(name: str, clause: str, match: re.Match[str], text: str, known: Iterable[str]) -> bool:
    """Whether a single word of a person's name may be something else here: it opens the clause and the whole name is
    nowhere in the text, so it may be an ordinary word; or it ends a name that isn't theirs ("Tobb Sunward")."""
    before = re.search(r"([A-Z][\w'\u2019-]*)\s+$", clause[:match.start()])
    if before:
        return not any(f"{before.group(1)} {name}" in other for other in known)
    whole = any(name in other for other in re.findall(r"[A-Z][\w'\u2019-]+(?:\s+[A-Z][\w'\u2019-]+)+", text))
    return match.start() == 0 and not whole


def _told_of(name: str, kind: str, told: Iterable[str]) -> bool:
    lowered = name.casefold()
    return any(lowered in sentence.casefold() and _EVIDENCE[kind].search(sentence) for sentence in told)


__all__ = ["KINDS", "SAYS", "claimed", "facts"]
