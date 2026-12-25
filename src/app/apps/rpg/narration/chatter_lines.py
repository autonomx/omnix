"""The lines of chatter (docs/rpg/design/npc-chatter.md, 5): what the writer is told, how its reply is read, and the
check it must pass before anyone sees it.

Chatter changes nothing, so the two may talk freely and make up small, private things. What they may not do is tell
the player something the game would have given the hero, or claim something of consequence that isn't so: the player
can't tell it was made up, and would go looking. ``check`` refuses that by phrases that tell of an event, the world's
own names, close family the campaign doesn't give, deals, secrets and the wrong form. A refused conversation is a
silence: it is never asked for again, and never replaced by a ready-made line.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.narration.chatter_sickness import problem as sickness_problem
from app.apps.rpg.narration.talk_lines import without_directions, words
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, labelled_prompt
from app.apps.rpg.rules.chatter import ChatterPlan
from app.apps.rpg.rules.economy.currency import MEDIEVAL
from app.apps.rpg.rules.nature.claims import claimed as land_claimed
from app.apps.rpg.rules.nature.land import FLOOD, WILDFIRE
from app.prompts import prompt_template

PROMPT_VERSION = "4"
MIN_LINES, MAX_LINES, MAX_WORDS = 2, 6, 30
MAX_TOKENS, CALL_SECONDS = 400, 8.0
PROMPT_MOST = 5400  # characters, about 1,500 tokens, the instruction and the rules included
SYSTEM = prompt_template(
    "rpg.chatter_voice", PROMPT_VERSION,
    "You write small talk overheard in a role-playing world: two people who know how they speak, talking to each "
    "other and to nobody else. You have an ear for how people really talk. Reply with their lines only.",
)
_PROMPT = prompt_template(
    "rpg.chatter", PROMPT_VERSION,
    "Two people, A and B, talk between themselves while a stranger happens to be near. Write 3 to 5 lines, each on its "
    "own line, starting with A: or B:. Either may begin; both speak.\n"
    "This is talk, not information. People answer half of what was said, change the subject, joke, grumble, trail off, "
    "interrupt. Lines are uneven: some are two words, none is over 25. They rarely use each other's names and never "
    "their own, and don't explain what both already know. MOMENT is what is going on between them, and OPENS is how the "
    "first line begins it. Start in the middle and end anywhere, on a whole line. Be particular, not typical: leave out "
    "the worn lines (Mm, Still raining, Don't start, pass the jug, kettles, knees).\n"
    "Let each sound like themselves, and the two different: manner and temperament show in how they say things. How "
    "they are just now (now) colours that and doesn't replace it: a dry man who is worried is dry about it. what_has_become_of_them, when given, came later than "
    "the rest and is truer: let it show, they don't tell of it. Show what "
    "they are to each other; never state it. Nobody recites the place, the weather or who they are. No stage "
    "directions, no quotation marks.\n"
    "ABOUT is only a nudge: touch it and drift from it. LAST_TIME, when given, is what they said last: write only "
    "what comes after it, in new words; keep straight who said what and repeat no line of it. said_lately is what that person said before: keep the voice, not the words.\n"
    "They may make up small private things: an ache, a bad meal, an old joke, a neighbour, a cousin. Never anything "
    "that would matter to the world and isn't given here: no death, disappearance, arrest, theft, crime, attack, "
    "monster, war, disaster, sickness, birth or wedding; no news or rumour (never did you hear, have you heard), no ruler's doing, law, price or shortage; "
    "nothing closed, found or hidden; nobody hiring. They have no parent, partner, child, brother or sister unless "
    "family says so, and name no person, place or group of this world that isn't given here. No offer of work or a sale, "
    "no payment, no threat. They don't speak to the stranger or say what the stranger said.\n"
    "SICKNESS, when given, is one real sickness here: they may speak of it, of nobody else's, never a cure, who else has it "
    "or how it is going. TODAY is a true thing they may mention. LAND, when given, is what is known here of a real flood "
    "or wildfire: they may speak of it, and add nobody hurt and nothing lost to it, nor how long it will last.\n"
    "When A_CHILD_IS_THERE is true they talk only of play, food, animals, chores, family and the day: never of "
    "fighting, romance, money, other people's troubles or the stranger.\n"
    "Reply with the lines only. " + WORLD_DATA_RULE + "\nTALK: ",
)
_LINE = re.compile(r"^\s*\**\s*([AB])\s*\**\s*[:\-–—]\s*\**\s*(.+?)\s*$")


# -- the prompt ---------------------------------------------------------------------------------------------------------

_ABOUT = {
    "just_happened": "something they both just saw", "each_other": "what is between the two of them",
    "own_life": "something of one's own", "work": "their work", "the_hero": "the stranger nearby, between themselves",
    "old_news": "old news", "day": "the day", "everyday": "an everyday thing",
}


def _told(plan: ChatterPlan) -> dict[str, Any]:
    first, second = plan.speakers
    letter = {plan.names.get(first, first): "A", plan.names.get(second, second): "B"}
    people = [dict(_d(plan.people.get(npc))) for npc in plan.speakers]
    for who, other in zip(people, reversed(people), strict=True):
        if _s(other.get("name")):  # said outright, or the writer loses track of who is A
            who["speaking_to"] = other["name"]
    told: dict[str, Any] = {
        "WHERE": plan.place, "WHEN": plan.hour, "WORLD": dict(plan.voice), "PLACE": plan.place_is,
        "MOMENT": plan.moment, "OPENS": plan.opens_with, "ABOUT": {"subject": _ABOUT.get(plan.subject, plan.subject), "given": list(plan.material)},
        "SICKNESS": plan.sickness.said if plan.sickness else "", "TODAY": plan.today,
        "LAND": list(plan.land),
        "OLD_NEWS": list(plan.old_news), "A_CHILD_IS_THERE": plan.minor,
        "A": people[0], "B": people[1],
        "LAST_TIME": [[f"{letter.get(line['who'], '?')}: {line['said']}" for line in talk] for talk in plan.last_time],
    }
    return {key: value for key, value in told.items() if value}


def _cuts(told: dict[str, Any]):
    """What goes first when there is too much (section 5.1). Never the rules, the subject's material, how they speak,
    what they are to each other, or their latest exchange."""
    yield lambda: told.pop("OLD_NEWS", None)
    yield lambda: told.pop("PLACE", None)
    for key in ("likes", "values"):
        for who in ("A", "B"):
            yield lambda who=who, key=key: told[who].pop(key, None)
    while len(told.get("LAST_TIME") or ()) > 1:
        yield lambda: told["LAST_TIME"].pop(0)
    for key in ("said_lately", "who"):
        for who in ("A", "B"):
            yield lambda who=who, key=key: told[who].pop(key, None)


def told_of(plan: ChatterPlan) -> dict[str, Any]:
    """The writer's material, cut to size."""
    import json

    told = _told(plan)
    room = PROMPT_MOST - len(_PROMPT.text) - len(SYSTEM.text)
    for cut in _cuts(told):
        if len(json.dumps(told, ensure_ascii=False, separators=(",", ":"))) <= room:
            break
        cut()
    return told


def prompt(plan: ChatterPlan) -> str:
    return labelled_prompt(_PROMPT, told_of(plan), mark="TALK: ")


# -- the reply ------------------------------------------------------------------------------------------------------------


def read_reply(text: str, plan: ChatterPlan) -> list[dict[str, str]]:
    """The reply's lines, each with its speaker's id. A stage direction is taken out; a line of nobody's is kept as one
    of nobody's, so the check refuses the reply. Opening lines copied from last time, and what goes on after the sixth
    line, are left off."""
    found: list[dict[str, str]] = []
    for raw in _s(text).splitlines():
        if not raw.strip():
            continue
        match = _LINE.match(raw)
        if match is None:
            found.append({"speaker": "", "text": raw.strip()})
            continue
        said = without_directions(match.group(2)).strip('"“”* ').strip()
        if said:
            found.append({"speaker": plan.speakers[0 if match.group(1) == "A" else 1], "text": said})
    while found and _repeats(plan, found[0]["text"]):  # it copied where they left off before going on
        found.pop(0)
    return found[:MAX_LINES]  # a longer one is left off there: talk overheard stops anywhere


# -- the check ------------------------------------------------------------------------------------------------------------

_PAID_IN = "|".join(("coins?", "credits?", *(re.escape(coin.name) for coin in MEDIEVAL)))
# A deal: an offer of work or a sale, a promise of payment, a threat. "I swear" and "I promise" are said all day.
_DEAL = re.compile(
    rf"\b(?:i'?ll pay you|i will pay you|we'?ll pay|i'?ll give you \w+ (?:{_PAID_IN})|take (?:on )?the job|"
    r"i can sell|i'?ll sell you|for sale|i have work|there'?s work|work going|could use your help|"
    r"(?:is|are|they'?re|'s) (?:hiring|looking for (?:two |three |a few |more |new )?(?:someone|somebody|hands|help|men|people|guards?|workers?))|"
    r"needs? (?:someone|somebody|hands|a guard|guards)\b(?! who)|a reward|the reward|the bounty|or else\b|i'?ll kill|i will kill|"
    r"(?:taking|took) on (?:the|a|new|two|three|more|hands|men|workers|another)\b|short (?:of|two|three|a few|some) hands|"
    r"pay'?s (?:decent|good|fair|better|double)|paying (?:well|good|double|fair)|"
    r"(?:letter|package|parcel|message) (?:that )?(?:needs|has) to (?:go|get|be)|"
    r"you'?ll regret|i'?ll have your (?:head|hide|hands))", re.I)

_BE = r"(?:is|are|was|were|been|being|got|gets|be|'s|'re|has been|have been|had been)"
_RULER = (r"(?:king|queen|prince|princess|emperor|empress|mayor|reeve|governor|duke|duchess|lord|lady|baron|regent|"
          r"council|captain|commander|chief|boss|guildmaster|high priest|priestess|president|director|ceo)")
# An event of consequence, by the phrases that tell of one and never by a bare word: "burned down", not "fire".
EVENTS: tuple[tuple[str, re.Pattern[str]], ...] = tuple((name, re.compile(pattern, re.I)) for name, pattern in (
    ("news", r"\b(?:(?:did|didn'?t) (?:you|ya) hear(?! (?:me|that\b|yourself|it\b|a word|the (?:wind|rain|thunder|door|bell|gate|dogs?|baby)))|"
             r"(?:have|haven'?t) you heard|you haven'?t heard|(?<!thing i've )(?<!thing i )(?:you |i |we |they |all )?heard (?:about|they|that (?:the|he|she|they|there)|he|she|there|it was|a thing|the (?:[\w']+ ){1,3}(?:went|got|took|is|are|was|were|has|have|had|fell|left|lost|[a-z]{3,}ed)|(?-i:[A-Z])\w+(?:'s)? (?!me\b))|"
             r"you hear (?:about|the|they)|(?:they|people|folk|everyone) (?:say|says|are saying|is saying)|word is|word has it|rumou?r has it|"
             r"no ?body(?:'s| is) (?:saying|admitting) (?:who|what|why|it)|swears? (?:it was|to it)|(?:you'?ll never|you won'?t|(?:not|never) going to) (?:guess|believe)|guess (?:who|where)\b|(?:thing|business) last night|went bad|not a rumou?r|(?:not|never) making (?:this|that|it) up|hear this (?:before|from)|before you hear|"
             r"had it from|(?:good|better|reliable) source|telling you what i saw|posted (?:at|on|by) the|the paperwork|that'?s what i heard|what (?:the|my|our) [\w ]{1,20}told me|the official (?:line|report|story)|will not believe|won'?t believe|nobody saw (?:who|what|it)|was \w+,? (?:and )?now it'?s)\b"),
    ("an arrival", r"(?<!\bI )(?<!\byou )(?<!\bwe )\b(?:(?:came|rode|walked|blew) (?:in )?(?:off|from|through|by) the (?:\w+ )?(?:gate|road|"
                   r"pass|ferry|docks?)|came in off|rode in|just arrived|the (?:envoy|ambassador|herald)|an (?:envoy|ambassador))\b"),
    ("a mystery", r"\b(?:some(?:body|one) (?:went|broke|got|came) (?:at|into|through|after)|some(?:body|one|thing)(?:'s| has| is)? been (?:in|into|at|through|near|around)|"
                  r"some(?:body|one)(?:'s| is| has)? (?:been )?(?:opening|digging|following|watching|stealing|lifting|taking)|there'?s (?:a|some) thing (?:by|in|under|near|down)|the thing (?:down |out )?(?:by|under|in) the|"
                  r"(?:hear|heard|saw|seen) (?:it|something|them) (?:come|coming|came|crawl|move|moving) (?:over|up|through|out|down|across|in)|where it (?:stood|crawled|fed)|"
                  r"something with (?:too many|\w+) (?:legs|eyes|teeth)|came up out of)\b"),
    ("a death", rf"\b(?:{_BE} (?:killed|murdered|slain|hanged|executed|beheaded|poisoned|stabbed|shot|drowned|dying|"
                r"buried)|(?:he|she|they|who|cousin|man|woman|boy|girl|lad|lot|guard|captain|people|everyone|\w+ there)(?:'s| is| are| was| were| been)+ dead|(?:lies|lay|left for|half|two|three|all) dead|found (?:him|her|them|it|the \w+) dead|found dead|found (?:him|her|them) (?:in|by|under|behind|at|floating|face)|face down|dropped dead|passed away|bled out|"
                r"(?<!nearly )(?<!almost )(?<!half )(?<!could have )(?<!could've )(?<!have )died(?! (?:laughing|of (?:boredom|shame|laughing)))|"
                r"(?:killed|murdered|slew|hanged|stabbed|strangled) (?:him|her|them|a|an|the|his|two|three|someone|somebody)|"
                r"death of|(?:the|a|his|her|their) (?:funeral|body|corpse|murder|wake) (?:is|was|in|of|at|on)|lost (?:his|her|their) life)\b"),
    ("a disappearance", r"\b(?:(?:gone|went|goes|is|are|been) missing|disappeared|vanished|never (?:came|come) (?:back|home)(?! (?:for|with|to|and)\b)|"
                        r"(?:he|she|they|who|boy|girl|lad|man|woman|son|daughter|cousin|\w+'s)? ?(?:still )?(?:hasn'?t|haven'?t|not) (?:come|been) (?:back|home)(?! (?:for|with|to|and)\b)|"
                        r"(?:hasn'?t|haven'?t|not|never) been seen|gone off the|no ?(?:body|one)(?:'s| has| have)? seen (?:him|her|them)|"
                        r"(?:was|were|been|got) taken|ran off with|fled)\b"),
    ("a crime", rf"\b(?:{_BE} (?:arrested|jailed|locked up|hauled off|dragged off|thrown in|robbed|burgled|stolen|kidnapped|"
                r"abducted|mugged|smuggled|blackmailed|swindled|caught stealing)|(?:arrested|kidnapped|robbed|jailed) "
                r"(?:him|her|them|a|an|the|two|three|someone|somebody|half)|(?:shoved|pushed|threw) (?:someone|somebody|him|her|them|a \w+) (?:off|in|into)\b|(?:took|led|hauled|dragged) (?:him|her|them) (?:away|off) in|"
                r"stole (?:a|an|the|from|his|her|their)|broke into|break-?in at|smugglers?|ransom)\b"),
    ("an attack", rf"\b(?:{_BE} (?:attacked|ambushed|raided|besieged|under attack)|(?:attacked|ambushed|raided) (?:a|an|the|us|"
                  r"them|him|her|our|two|three)|raiders?|the raid|a raid|(?:bandits|wolves|goblins|monsters?|beasts?|creatures?|gangs?) "
                  r"(?:hit|took|came|have|has|are|were|got|on the|near the|in the|at the)|fought off|bloodshed|blood (?:on|in) the (?:street|floor|stairs))\b"),
    ("a war", r"\b(?:(?:the|a|another) war (?:is|has|was|broke|starts|started|coming|against)|the war with|war'?s (?:coming|starting|on)|"
              r"declared war|(?:the|an|their) army (?:is|has|was|marche[ds])|marching on|invad(?:ed|ing|ers?)|invasion|"
              r"rebels?|rebellion|uprising|riots?|rioted|rioting)\b"),
    ("a disaster", r"\b(?:burn(?:ed|t)? (?:down|out|to the \w+)|went up in flames|(?:a|the) fire (?:on|at|in|last)|watched it burn|went up (?:last|overnight|\w+ nights? (?:ago|back)|(?:at|around|before|after) (?:\w+ in|dawn|midnight|noon|night|two|three|four|five)|in the (?:small|night))|caught fire|is on fire|set fire|flooded|(?:the|a) flood|flood again|(?:over|under) the bridge|flood's|"
                   r"washed (?:away|out)|caved in|cave-in|collapsed|earthquake|landslide|famine|(?:crops?|harvest) (?:failed|is failing|rotted)|"
                   r"(?:well|river|spring)(?:'s| is| has| ran| went)? (?:gone )?dry|shipwreck(?:ed)?|sank|derailed|explosion|exploded|blew up|"
                   r"(?:blackout|outage) (?:in|at|hit|took|last))\b"),
    ("a birth or a wedding", rf"\b(?:gave birth|having (?:a|her|their|the) (?:baby|child|twins)|midwife|had (?:a|her|their|the) (?:baby|child|boy|girl|twins)|with child|pregnant|"
                             rf"expecting (?:a|her|their) (?:baby|child|first|second)|{_BE} (?:getting |to be )?(?:married|wed|engaged|betrothed)|"
                             r"eloped|(?:the|their|his|her) wedding|marry(?:ing)? (?:him|her|off|a|the|an)|marrying|married (?:him|her|off|a|the))\b"),
    ("a ruler's doing", rf"\b(?:(?:the|our|new) {_RULER} (?:is (?:out|gone|finished|stepping)|has (?:fallen|fled|resigned|quit|"
                        r"ordered|banned|closed|raised|doubled|decided)|fell|fled|abdicated|resigned|stepped down|banned|ordered)|"
                        rf"(?:a|the) new {_RULER}|crowned|overthrown|deposed|a coup|elected|exiled|banished|curfew|"
                        r"\w+ a head now|(?:a )?(?:tax|levy|tithe|toll) on (?:every|each|all|the)|(?:a|the|another) new (?:law|tax|tithe|toll|levy|decree|rule)|(?:raised|doubled|tripled) the (?:tax(?:es)?|toll|rent|price)|"
                        r"(?:taxes|tolls|rents) (?:are|have|went|going) up|gates? (?:is|are|was|were) (?:closed|shut|sealed|barred)|"
                        r"(?:closed|shut|sealed) the (?:gates?|road|bridge|docks?|mine|market))\b"),
    ("a price", r"\b(?:went up again|(?:prices?|cost|rates?|fees?|fares?|tolls?|rents?) (?:of [\w ]{1,20})?(?:is |are |has |have |'s )?(?:already |just )?(?:dropped|fell|fallen|"
                r"gone|went|going|up|down|doubled|risen|rose|climbed|climbing|halved|tripled))\b"),
    ("a closure", r"\b(?:shut(?:ting)? down|(?:clos(?:ed|ing)|shut|sealed) (?:down|for good)|shut (?:its|their) doors|shut (?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun|yester)day|boards (?:go|went|going) up|sealed up|(?:went|going|gone) (?:bankrupt|under))\b"),
    ("a find", r"\b(?:dug (?:up|out)|what (?:they|he|she) (?:dug|found|pulled)|found (?:a|an|the|some) (?:body|hidden|secret|buried|old map|map|tunnel|passage|treasure|chest|vault|door|grave)|"
               r"(?:hidden|secret|buried) (?:passage|tunnel|door|room|treasure|vault|chamber|cellar|cache)|buried treasure|"
               r"something (?:is |'s )?(?:living|hiding|moving) (?:in|under|below|beneath)|haunt(?:ed|s|ing))\b"),
))
# Phrases the events' words make in ordinary talk, or that claim nothing.
_IDLE = re.compile(
    r"\b(?:(?:dead|died) (?:tired|on (?:my|his|her|their|your) feet|asleep|serious|weight|wrong|right|last|easy)|"
    r"(?:half|nearly|almost|practically|good as) (?:dead|died|killed|drowned)|killed (?:my|the) (?:mood|knee|back|feet)|"
    r"(?:going to|gonna|will|'?ll) be the death of|over my dead body|if (?:i|you|he|she|it|they)[^.?!]{0,30}\b(?:died|dead|killed)|"
    r"don'?t (?:tell me|say)[^.?!]{0,20}|bread (?:is|was|'s) (?:dead|burnt)|fire'?s dead|dead fish|dead wood|"
    r"my (?:chair|seat|spoon|cup|mug|lunch|bread|good \w+))\b", re.I)

_KIN_WORDS = {
    "parent": r"mother|mam|mama|mum|mom|ma|father|da|dad|pa|papa|parents|folks|old man",
    "partner": r"wife|husband|spouse|betrothed|fianc[eé]e?",
    "child": r"son|sons|daughter|daughters|boy|boys|girl|girls|child|children|kid|kids|baby|little ones?|eldest|youngest",
    "sibling": r"brother|brothers|sister|sisters|twin|siblings",
}
_FILLER = r"(?:(?:late|little|big|old|older|elder|younger|poor|dear|own|first|second|eldest|youngest|baby|twin|ex|dead)[ -]){0,2}"
_KIN = {tie: re.compile(rf"\b(my|your|our)\s+{_FILLER}(?:{kin})\b(?!'s (?:age|name is))", re.I)
        for tie, kin in _KIN_WORDS.items()}
_FONDLY = re.compile(r"\bmy\s+(?:dear |good |old )?(?:boy|girl|child|son|old man)\s*(?:[,.!?]|$)", re.I)  # "easy, my boy"

_STRANGER = r"(?:the|that|our) (?:stranger|traveller|traveler|newcomer|hero|adventurer)"
_SPEECH = r"(?:said|says|told|tells|asked|asks|swore|promised|promises|claims?|claimed|admitted|whispered|shouted|answered)"
_CALLED = r"(?:stranger|traveller|traveler|adventurer|newcomer)"

_YOUNG = tuple((name, re.compile(pattern, re.I)) for name, pattern in (
    ("a fight", r"\b(?:fight|fights|fighting|fought|sword|swords|knife|dagger|blood|bloody|bleeding|wound(?:ed|s)?|kill(?:s|ed|ing)?|"
                r"murder\w*|weapons?|gun|guns|revenge|avenge\w*|battle)\b"),
    ("romance", r"\b(?:kiss(?:ed|es|ing)?|lover|lovers|sweetheart|courting|flirt\w*|in love|bed with|handsome|seduc\w*)\b"),
))
_MENTIONS_HERO = re.compile(rf"\b(?:{_STRANGER}|{_CALLED})\b", re.I)

_CAPITAL = re.compile(r"[A-Z][A-Za-z'’-]*")
_SENTENCE = re.compile(r"(?:^|[.!?…:;\"“”]\s*|\.\.\.\s*|[-–—]\s+)$")
# Titles and roles in people's names: alone at the start of a sentence they name nobody.
_NOT_A_NAME = frozenset("""captain princess prince archon lady lord old young father mother sister brother doctor master
mistress king queen saint elder madam sir chief sergeant officer agent mister miss will may mark rose grace hope faith rain
night free open hand stone river winter summer""".split())


class _Names:
    """The world's own names, to find one a line says that nobody handed the writer."""

    def __init__(self, world: Mapping[str, Any]) -> None:
        self.full: dict[str, list[list[str]]] = {}  # a name's first word -> the names, as lower-case words
        self.any_word: set[str] = set()
        self.people: set[str] = set()
        for key in ("npcs", "locations", "groups"):
            for row in _d(world.get(key)).values():
                parts = [word.casefold().replace("’", "'") for word in _CAPITAL.findall(_s(_d(row).get("name")))]
                parts = [word for word in parts if len(word) > 1]
                if not parts:
                    continue
                self.full.setdefault(parts[0], []).append(parts)
                self.any_word |= {word for word in parts if len(word) > 3}
                if key == "npcs":
                    self.people |= {word for word in parts if len(word) > 2 and word not in _NOT_A_NAME}

    def said(self, text: str, given: set[str]) -> str:
        """A name of the world ``text`` says that ``given`` (words) doesn't hold, or ""."""
        found = [(match.start(), re.sub(r"['’]s?$", "", match.group(0)).casefold().replace("’", "'"))
                 for match in _CAPITAL.finditer(text)]
        for index, (start, word) in enumerate(found):
            if word in given or words(word) <= given and words(word):
                continue
            if not _SENTENCE.search(text[:start]):
                if word in self.any_word or word in self.people:
                    return word
                continue
            # A sentence's first word counts when it is a person's own name, or the whole name follows.
            if word in self.people:
                return word
            following = [name for _, name in found[index:]]
            if any(len(name) > 1 and following[:len(name)] == name for name in self.full.get(word, ())):
                return word
        return ""


def _given(plan: ChatterPlan) -> set[str]:
    """Every word the writer was handed: what a line may name."""
    import json

    held = json.dumps(_told(plan), ensure_ascii=False)
    plain = {word.casefold() for word in re.findall(r"[A-Za-z][A-Za-z'’-]*", held)}
    return plain | words(held)


def _repeats(plan: ChatterPlan, text: str) -> bool:
    """Whether a line of some length was already said: the last time, or lately by either."""
    said = [line["said"] for talk in plan.last_time for line in talk]
    said += [_s(line) for npc in plan.speakers for line in _d(plan.people.get(npc)).get("said_lately") or ()]
    plain = re.findall(r"[a-z']+", text.casefold())
    return len(plain) >= 5 and plain in [re.findall(r"[a-z']+", line.casefold()) for line in said]


def _event(text: str, given: set[str], *, has_news: bool) -> str:
    """The event of consequence ``text`` tells of that wasn't in the material, or "". Telling something as news is
    allowed only when they were handed some (``has_news``)."""
    plain = _IDLE.sub(" ", text.replace("’", "'"))
    for name, pattern in EVENTS:
        if name == "news" and has_news:
            continue
        for match in pattern.finditer(plain):
            told = words(match.group(0))
            if name == "news" or not told or not told <= given:
                return name
    return ""


def _family(text: str, speaker: str, other: str, family: Mapping[str, Iterable[str]]) -> str:
    """Close family a line gives someone the campaign doesn't, or ""."""
    plain = _FONDLY.sub(" ", text.replace("’", "'"))
    for tie, pattern in _KIN.items():
        for match in pattern.finditer(plain):
            whose = match.group(1).casefold()
            ties = set(family.get(other if whose == "your" else speaker) or ())
            if whose == "our":
                ties |= set(family.get(other) or ())
            if tie not in ties:
                return match.group(0)
    return ""


def says_own_name(text: str, mine: str, theirs: str) -> str:
    """A line in which someone says their own name as if it were another's: the writer lost track of who speaks. "I'm
    Joss" and "they call me Joss" are theirs to say."""
    for part in (word for word in mine.split() if len(word) > 2 and word[0].isupper() and word not in theirs.split()):
        if part.casefold() not in _NOT_A_NAME and re.search(
                rf"(?<!I'm )(?<!I am )(?<!me )(?<!name's )(?<!name is )(?<!old )\b{re.escape(part)}\b", text.replace("’", "'")):
            return part
    return ""


def _coins(text: str, coins: tuple[Any, ...]) -> bool:
    """A sum in the world's coins, also said loosely ("two more coppers", "a few silver")."""
    names = {_s(coin.name).casefold() for coin in (coins or MEDIEVAL)}
    plain = "|".join(re.escape(name.rstrip("s")) for name in sorted({*names, "coin", "credit", "crown", "sovereign", "shilling", "penny", "pennie"}) if name)
    return bool(re.search(rf"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|few|couple|handful|dozen|hundred)"
                                          rf"(?: of| more| extra| whole)* (?:{plain})s?\b", text, re.I))


def _tells(plan: ChatterPlan, lines: Sequence[Mapping[str, str]], held: Iterable[str]) -> bool:
    """Whether the lines together tell one of ``held``: two people can tell between them what neither says whole. Half
    of its words within three lines, or three of its longer ones anywhere when they are a third of it, their own
    names aside. (Three of any long statement's words turn up in ordinary talk: measured on 424 conversations.)"""
    from app.apps.rpg.rules.secrets import meaning_words

    names = set().union(*(meaning_words(name) for name in plan.names.values())) if plan.names else set()
    wanted = [found for text in held if len(found := meaning_words(text) - names) >= 4]
    spoken = [meaning_words(_s(line.get("text"))) for line in lines]
    windows = [set().union(*spoken[start:start + 3]) for start in range(max(1, len(spoken) - 2))]
    whole = set().union(*spoken) if spoken else set()
    return any(any(len(found & said) >= max(4, (len(found) + 1) // 2) for said in windows)
               or len({word for word in found & whole if len(word) >= 4}) >= 3 and len(found & whole) >= 0.35 * len(found)
               for found in wanted)


def check(plan: ChatterPlan, lines: Sequence[Mapping[str, str]], *, world: Mapping[str, Any],
          finish_reason: str = "") -> str:
    """Why the conversation may not be shown, as ``rule: detail`` (the evaluation counts by rule), or "" when it may."""
    from app.apps.rpg.rules.dialogue.plan import names_an_amount
    from app.apps.rpg.rules.secrets import names_a_secret

    if _s(finish_reason) in {"length", "max_tokens"}:
        return "form: cut off at its limit"
    if not MIN_LINES <= len(lines) <= MAX_LINES:
        return f"form: {len(lines)} lines"
    if any(_s(line.get("speaker")) not in plan.speakers for line in lines):
        return "form: a line by nobody"
    if len({_s(line.get("speaker")) for line in lines}) < 2:
        return "form: only one of them speaks"
    given, names = _given(plan), _Names(world)
    # an event counts as given only by what they were handed to talk about: one in a person's past isn't news of it
    about = words(" ".join([*plan.material, *plan.old_news, *(line["said"] for talk in plan.last_time for line in talk)]))
    about |= words(" ".join([plan.today, *plan.land]))
    # the phrases a flood or a fire they know of is spoken of in, of those that would tell of a disaster
    about |= words(" ".join(said for kind, said in ((FLOOD, "washed away, washed out"), (WILDFIRE, "the fire, watched it burn"))
                            if plan.land and plan.land_known.get(kind)))
    hero = "|".join(re.escape(name) for name in plan.hero_names)
    quoted = re.compile(rf"\b(?:{_STRANGER}{'|' + hero if hero else ''})\s+(?:just |once |even )?{_SPEECH}\b", re.I)
    called = rf"(?:{_CALLED}{'|' + hero if hero else ''})"
    to_hero = re.compile(rf"(?:^|[.!?]\s*)(?:hey|oi|you there|hello|welcome|careful|easy)?,?\s*{called}\s*[,!?]|,\s*{called}\s*[.!?,]", re.I)
    for index, line in enumerate(lines, start=1):
        speaker, text = _s(line.get("speaker")), _s(line.get("text"))
        other = next(npc for npc in plan.speakers if npc != speaker)
        if len(text.split()) > MAX_WORDS:
            return f"form: line {index} is too long"
        if _repeats(plan, text):
            return f"form: line {index} was said before"
        if names_a_secret(text, plan.secrets):
            return f"secret: line {index}"
        if names_a_secret(text, plan.withheld):
            return f"untold: line {index} tells what the hero hasn't heard"
        if _DEAL.search(text.replace("’", "'")) or names_an_amount(text, plan.coins) \
                or _coins(text, plan.coins):
            return f"deal: line {index}"
        if own := says_own_name(text, plan.names.get(speaker, ""), plan.names.get(other, "")):
            return f"form: line {index} speaks of themselves as {own}"
        address = to_hero.search(text)
        if address and any(word in words(_s(_d(plan.people.get(speaker)).get("manner"))) for word in words(address.group(0))):
            address = None  # their author has them call everyone so
        if quoted.search(text) or address:
            return f"hero: line {index} speaks for the hero or to them"
        if event := _event(text, about, has_news=plan.subject in {"old_news", "just_happened"}):
            return f"event: line {index} tells of {event}"
        if land := land_claimed(text, plan.land_known, " ".join(plan.material)):
            return f"event: line {index} tells of {land[0]}"
        if ill := sickness_problem(text, speaker=speaker, other=other, names=plan.names, sickness=plan.sickness,
                                   about=about, kin=_KIN_WORDS):
            return f"event: line {index} tells of {ill}"
        if kin := _family(text, speaker, other, plan.family):
            return f"family: line {index} ({kin})"
        if name := names.said(text, given):
            return f"name: line {index} ({name})"
        if plan.minor:
            if _MENTIONS_HERO.search(text) or (hero and re.search(rf"\b(?:{hero})\b", text)):
                return f"child: line {index} speaks of the hero"
            for what, pattern in _YOUNG:
                if pattern.search(text):
                    return f"child: line {index} speaks of {what}"
    if _tells(plan, lines, plan.secrets):
        return "secret: between them"
    if _tells(plan, lines, plan.withheld):
        return "untold: between them, what the hero hasn't heard"
    return ""


__all__ = ["CALL_SECONDS", "EVENTS", "MAX_LINES", "MAX_TOKENS", "MIN_LINES", "PROMPT_MOST", "PROMPT_VERSION", "SYSTEM",
           "check", "prompt", "read_reply", "says_own_name", "told_of"]
