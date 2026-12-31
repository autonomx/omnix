"""Politics' and war's news as word (news-and-reputation.md, section 10; Q-423, Q-430). Pure.

Politics' close (``politics/day.close``) calls ``politics_word`` with the day's changes and war's events: each
announcement, sitting's outcome, challenge, office, declaration and war event becomes word released where it happens
and travelling by weight, and the hero's part in a battle (a scene on their record, or a tactic they ordered a host
they command) is a deed, ``fought``. Politics keeps its own lines: they mark nothing heard. A ruler's own messengers
do: for a polity the hero rules, its announcements and challenges, a war declared on it and the war's events in its
ground are heard the same day (``how: messenger``), wherever the hero is, without changing where the word has reached.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    AnathemaDeclared, AnathemaLifted, ChallengeResolved, ChildBorn, MatchMade, OfficeFilled, OtherActCommitted,
    OtherActMoved, OtherDoerMoved, PersonBorn, PersonDied, PlaceConditionChanged, PlaceRaised, PolicyDecided,
    PolicyVetoed, SittingAnnounced, StateChange, VentureClosed, VentureOpened, WarMoved, Wed, WordHeard,
    WordMade,
)
from app.apps.rpg.rules import illness_kits as kits, settings
from app.apps.rpg.rules.belief import world as B
from app.apps.rpg.rules.belief.cultures import family_custom
from app.apps.rpg.rules.crime import chest
from app.apps.rpg.rules.economy import works
from app.apps.rpg.rules.economy.ventures import stalls
from app.apps.rpg.rules.meeting_places import anchor_of
from app.apps.rpg.rules.economy.standing import BRIDGE, WALL, name_of
from app.apps.rpg.rules.politics import government
from app.apps.rpg.rules.politics.day import CHALLENGE_WORDS, matter_words, proposal_words, put_off, war_line
from app.apps.rpg.rules.politics.war import hero_at, tactic_of
from app.apps.rpg.rules.politics.works_matter import ISSUE as WORKS, NOT_NOW
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import coin_book, kinship as K, politics_book as P, word_book as S
from app.apps.rpg.rules.word import telling as Tl
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.rules.wording import does, sentence
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.place_condition import place_name
from app.apps.rpg.foundation.state.authorities import sovereign_of

WAR_ACTS = {"battle": "battle", "besieged": "siege", "occupied": "occupied", "liberated": "liberated",
            "left": "liberated", "rising_failed": "battle"}


def _polity(simulation: Mapping[str, Any], polity_id: str) -> dict[str, Any]:
    return _d(P.polity(simulation, polity_id))


def _name(simulation: Mapping[str, Any], polity_id: str) -> str:
    return _s(_polity(simulation, polity_id).get("name")) or polity_id


def _does(simulation: Mapping[str, Any], polity_id: str, words: str, *, but: str = "") -> str:
    """What a polity does, as a sentence (``wording.does``); ``but``: what came of it."""
    name = _name(simulation, polity_id)
    return f"{name} {does(name, words)}{f', and {does(name, but)}' if but else ''}."


def _sovereign(row: Mapping[str, Any]) -> bool:
    return not _s(row.get("liege"))


class _Words:
    """``hero_at``: where the hero is when it is told, ``""`` while they are on the road; where the campaign has them
    when not given."""

    def __init__(self, simulation: Mapping[str, Any], day: int, hero_at: str | None = None) -> None:
        self.simulation = simulation
        self.day = day
        self.minute = (day + 1) * T.MINUTES_PER_DAY - 1
        self.ruled = {pid for pid, _ in government.rules(simulation)}
        self.here = hero_location(simulation) if hero_at is None else hero_at
        self.changes: list[StateChange] = []

    def tell(self, word_id: str, text: str, place: str | Sequence[str], *, weight: int, act: str = "told",
             actor: str = "", subjects: Sequence[str] = (), messenger: bool = False, messenger_at: str = "") -> None:
        places = [place] if isinstance(place, str) else [item for item in place if item]
        if not places or not places[0]:
            return
        place = places[0]
        text = sentence(text)  # a government named "the Civic Continuity Authority" opens it
        made, _ = R.told(self.simulation, word_id, text, places, source="politics", weight=weight, act=act,
                         actor=actor, subjects=subjects, day=self.day, minute=self.minute, pending=self.changes,
                         hero_at=self.here, hero_hears=actor not in {S.HERO, "player"})
        self.changes += made
        if messenger and made and not any(isinstance(change, WordHeard) for change in made):
            settlement = T.unit(T.world_of(self.simulation), messenger_at or place)  # the ruled polity's seat
            self.changes.append(WordHeard(word_id=word_id, band="near", named=True, day=self.day,
                                          settlement=settlement, how="messenger", line=text[:600]))


def _anathema_word(words: Any, simulation: Mapping[str, Any], change: Any) -> None:
    """An anathema declared, or lifted by a sitting (a pardon), told from the polity's seat at weight 4; a removal for
    a death or a lost office makes no word."""
    row = _polity(simulation, change.polity_id)
    who = "the hero" if change.subject == S.HERO else _person(simulation, change.subject)
    if isinstance(change, AnathemaDeclared):
        creed = _s(B.creed(simulation, change.creed).get("name")) or change.creed
        words.tell(change.word_id, _does(simulation, change.polity_id, f"declares {who} anathema to {creed}"),
                   _s(row.get("seat")), weight=4, actor=change.polity_id, subjects=[change.subject])
    elif change.why == "sitting":
        words.tell(f"anathema_lifted:{change.polity_id}:{change.subject}:{change.day}",
                   _does(simulation, change.polity_id, f"lifts its anathema on {who}"), _s(row.get("seat")),
                   weight=4, actor=change.polity_id, subjects=[change.subject])


def sitting_line(simulation: Mapping[str, Any], polity_id: str, decision: Mapping[str, Any]) -> str:
    """What a sitting came to, in one line; "" when nothing pressed. Its word's text and the chronicle's."""
    outcome, issue, proposal, target = (_s(decision.get(key)) for key in ("outcome", "issue", "proposal", "target"))
    if outcome == "nothing pressed":
        return ""
    words = proposal_words(simulation, polity_id, proposal, target)
    if outcome == "passed":
        return sentence(_does(simulation, polity_id, f"decides on {words}"))
    if outcome == NOT_NOW:
        return sentence(_does(simulation, polity_id, put_off(words, _s(decision.get("why")))))
    if outcome == "rejected":
        return sentence(_does(simulation, polity_id, f"decides against {words}" if issue == WORKS else
                              f"settles on no answer to {matter_words(simulation, decision)}"))
    return sentence(_does(simulation, polity_id, f"has no means to answer {matter_words(simulation, decision)}"))


def to_decide(simulation: Mapping[str, Any], matter: Mapping[str, Any]) -> str:
    """What a sitting is called to decide: "what to do about its treasury", "whether to build a granary in Aldermoor".
    ("Sits on day 22, on its treasury" was told in Hollowmere as "has sat on day twenty-two of its treasury".)"""
    words = matter_words(simulation, matter)
    return words if words.startswith("whether ") else f"what to do about {words}"


def politics_word(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange],
                  events: Sequence[Mapping[str, Any]], *, day: int, hero_at: str | None = None) -> list[StateChange]:
    """The day's politics and war as word. ``before``: the campaign as the close began (who held a vacated office);
    ``simulation``: as the close leaves it; ``events``: war's day's (``war.day``)."""
    words = _Words(simulation, day, hero_at)
    world = T.world_of(simulation)
    places = {key: _s(_d(row).get("name")) or key for key, row in _d(world.get("locations")).items()}
    for change in changes:
        if isinstance(change, (AnathemaDeclared, AnathemaLifted)):  # belief-and-culture.md, 10.2
            _anathema_word(words, simulation, change)
        elif isinstance(change, SittingAnnounced):
            row = _polity(simulation, change.polity_id)
            sitting = int(_d(change.matter).get("sitting") or day)
            words.tell(f"politics:announce:{change.polity_id}:{sitting}",
                       # the day itself: "in 3 days" was still being told when the sitting was over
                       _does(simulation, change.polity_id,
                             f"meets on day {sitting + 1} to decide {to_decide(simulation, change.matter)}"),
                       _s(row.get("seat")), weight=2,
                       messenger=change.polity_id in words.ruled)
        elif isinstance(change, PolicyDecided) and _s(change.decision.get("outcome")) != "nothing pressed":
            row = _polity(simulation, change.polity_id)
            words.tell(f"politics:sitting:{change.polity_id}:{change.day}",
                       sitting_line(simulation, change.polity_id, change.decision), _s(row.get("seat")),
                       weight=3 if _sovereign(row) else 2)
        elif isinstance(change, PolicyVetoed):
            row = _polity(simulation, change.polity_id)
            words.tell(f"politics:sitting:{change.polity_id}:{change.day}",
                       f"The ruler of {_name(simulation, change.polity_id)} vetoes "
                       f"{proposal_words(simulation, change.polity_id, change.proposal)}.", _s(row.get("seat")),
                       weight=3 if _sovereign(row) else 2)
        elif isinstance(change, ChallengeResolved):
            row = _polity(simulation, change.polity_id)
            words.tell(f"politics:challenge:{change.polity_id}:{change.day}",
                       _does(simulation, change.polity_id, CHALLENGE_WORDS.get(change.challenge, change.challenge),
                             but="" if change.success else "fails"), _s(row.get("seat")),
                       weight=4 if change.success else 3, messenger=change.polity_id in words.ruled)
            if change.success:
                old = _d(_polity(before, change.polity_id).get("offices"))
                for office in change.vacated:
                    holder = _s(_d(old.get(office)).get("holder"))
                    if holder:
                        words.tell(f"office:lost_office:{change.polity_id}:{office}:{holder}:{change.day}",
                                   _office_line(simulation, holder, "loses", change.polity_id, old.get(office)),
                                   _s(row.get("seat")), weight=_office_weight(row, old.get(office)), act="lost_office",
                                   actor=holder, subjects=[change.polity_id])
                for office, holder in sorted(change.installed.items()):
                    words.tell(f"office:took_office:{change.polity_id}:{office}:{holder}:{change.day}",
                               _office_line(simulation, holder, "takes", change.polity_id, old.get(office)),
                               _s(row.get("seat")), weight=_office_weight(row, old.get(office)), act="took_office",
                               actor=holder, subjects=[change.polity_id])
        elif (isinstance(change, OfficeFilled) and change.holder
              and change.how not in ("appointed", "regent", "came_of_age", "titled")):  # a regency's turn: no new holder
            row = _polity(simulation, change.polity_id)
            post = _d(_d(row.get("offices")).get(change.office_id))
            words.tell(f"office:took_office:{change.polity_id}:{change.office_id}:{change.holder}:{change.day}",
                       _office_line(simulation, change.holder, "takes", change.polity_id, post),
                       _s(row.get("seat")), weight=_office_weight(row, post), act="took_office",
                       actor=change.holder, subjects=[change.polity_id])
        elif isinstance(change, WarMoved):
            for war_id, war in sorted(change.wars.items()):
                war = _d(war)
                began = war.get("since")
                if not war or int(began if isinstance(began, int) else -1) != day:
                    continue
                a, b = _s(war.get("a")), _s(war.get("b"))
                text = _does(simulation, a, f"declares war on {_name(simulation, b)}")
                seats = [_s(_polity(simulation, side).get("seat")) for side in (a, b)]
                words.tell(f"war:declared:{war_id}", text, seats, weight=4, messenger=b in words.ruled,
                           messenger_at=seats[1])

    for event in events:
        kind = _s(event.get("kind"))
        place = _s(event.get("place"))
        if kind == "sallied" and place:  # the hero's own part in it: only their sally is an event
            words.changes += _fought(simulation, place, day, sides={_s(event.get("by")), sovereign_of(simulation, place)},
                                     pending=words.changes)
        if kind not in WAR_ACTS or not place:
            continue
        names = {key: _name(simulation, value) if key in {"winner", "loser", "by"} else value
                 for key, value in event.items()}
        text = war_line(kind, {**names, "place": places.get(place, place)})
        words.tell(f"war:{kind}:{place}:{day}", text, place, weight=4 if kind == "occupied" else 3, act=WAR_ACTS[kind],
                   messenger=sovereign_of(simulation, place) in words.ruled)
        if kind == "battle":
            sides = {_s(event.get("winner")), _s(event.get("loser"))} - {""}
            words.changes += _fought(simulation, place, day, sides=sides, pending=words.changes)
    return words.changes


def _person(simulation: Mapping[str, Any], npc: str) -> str:
    if npc in {S.HERO, "player"}:
        return "The stranger"
    return _s(_d(_d(T.world_of(simulation).get("npcs")).get(npc)).get("name")) or "Someone"


def _office_line(simulation: Mapping[str, Any], holder: str, does: str, polity_id: str, office: Any) -> str:
    """"Odalys Rennick-Vane takes office in The Marrow Guild, as Master of the Charter Hall.": which office it is,
    where it has a title; a bench of several is named by itself."""
    row = _d(office)
    title, kind = _s(row.get("title")), _s(row.get("kind"))
    named = "" if not title else f": {title}" if kind == "seat" else f", as {title}"
    return f"{_person(simulation, holder)} {does} office in {_name(simulation, polity_id)}{named}."


def _office_weight(row: Mapping[str, Any], office: Any) -> int:
    return 4 if _s(_d(office).get("kind")) == "ruler" and _sovereign(row) else 3


def _fought(simulation: Mapping[str, Any], place: str, day: int, *, sides: set[str],
            pending: Sequence[StateChange]) -> list[StateChange]:
    """The hero's part in the day's battle at ``place`` (section 3): a scene on their record, or a tactic they ordered
    for a host they command; commanding alone, with no order given, is no part. Keyed by the record's or the tactic's
    day, one word however many closes read it; named when they ordered a tactic or rule a side."""
    scene = hero_at(simulation, "battle", place, day)
    ordered = [force for force in _d(P.part(simulation, P.FORCES)).values()
               if _s(_d(force).get("commander")) in {S.HERO, "player"} and _s(_d(force).get("at")) == place
               and tactic_of(_d(force), day)]
    if not scene and not ordered:
        return []
    when = int(scene.get("day") or day) if scene else int(_d(ordered[0]).get("tactic_day") or day)
    word_id = f"fought:{place}:{when}"
    if R.exists(simulation, word_id, pending):
        return []
    ruled = {pid for pid, _ in government.rules(simulation)}
    world = T.world_of(simulation)
    settlement = T.unit(world, place)
    named = bool(ordered) or bool(ruled & sides) or R.hero_known_at(simulation, settlement, day)
    weight = R.release_weight(simulation, "fought", [], onlookers=R.CROWD, witnesses=R.CROWD)
    row = R.word_row(word_id=word_id, act="fought", day=day, minute=(day + 1) * T.MINUTES_PER_DAY - 1, source="politics",
                     actor=S.HERO, subjects=[place], place=place, settlement=settlement_of(world, place),
                     base_weight=R.BASE_WEIGHT["fought"], witnesses=["the forces"], described="a stranger")
    sent, due = R.releases(simulation, row, [place], day=day, weight=weight, named=named)
    return [WordMade(word={**row, "transmissions": sent}, due=due)]


def stall_word(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
               pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """A person's stall opened or closed (undertakings.md, section 16, step 1), weight 1, told where it stands: until
    the hero can overhear what people plan (step 3), this and finding it there is how they learn of it. It names the
    keeper and the market, never what came before it."""
    made: list[StateChange] = []
    for change in changes:
        if isinstance(change, VentureOpened):
            place, keeper = _s(change.provider.get("location_id")), change.holder_id
            word_id, text = f"stall:opened:{keeper}:{R.day_of(simulation)}", f"{_person(simulation, keeper)} has " \
                "opened a stall at the market."
        elif isinstance(change, VentureClosed) and not change.final:
            keeper = change.holder_id
            place = _s(_d(_d(_d(T.world_of(simulation).get("providers")).get(keeper))).get("location_id"))
            if not place or keeper not in stalls(simulation):
                continue
            word_id, text = f"stall:closed:{keeper}:{R.day_of(simulation)}", f"{_person(simulation, keeper)}'s " \
                "stall at the market has closed."
        else:
            continue
        if not place:
            continue
        word, _ = R.told(simulation, word_id, text, [place], source="economy", weight=1, act="told",
                         subjects=[keeper], pending=[*pending, *made], hero_hears=False)
        made += word
    return made


def outbreak_word(simulation: Mapping[str, Any], outbreak: Mapping[str, Any], *, day: int
                  ) -> tuple[list[StateChange], list[str]]:
    """An outbreak on the day it begins (disease-and-medicine.md, section 7), told from its settlement: what it is, in
    the world's words. At Harsh, one a visibly ill hero brought is told of them too: the deed ``brought_sickness``, which
    says nothing of what they are like (no trait). ([], []) for one told already or in no place on the map."""
    world, settlement = T.world_of(simulation), _s(outbreak.get("settlement"))
    places = T.places_of(world, settlement)
    if not places:
        return [], []
    name = Tl.name_of(simulation, settlement)
    here = hero_location(simulation)
    word_id = f"outbreak:{_s(outbreak.get('id'))}"
    illness = sentence(kits.label(simulation, _s(outbreak.get("kind"))))
    made, heard = R.told(
        simulation, word_id, f"{illness} is going round in {name}.", places[:1],
        source="health", weight=R.BASE_WEIGHT["outbreak"], act="outbreak", subjects=[settlement], day=day,
        hero_at=places[0] if here in places else here)
    if not made or _s(outbreak.get("by")) != "hero" or outbreak.get("seen") is not True \
            or settings.amount(simulation, "sickness") <= 100:
        return made, heard
    weight = R.release_weight(simulation, "brought_sickness", [], onlookers=R.CROWD, witnesses=R.CROWD)
    row = R.word_row(word_id=f"brought:{word_id}", act="brought_sickness", day=day, minute=R.minute_of(simulation),
                     source="health", actor=S.HERO, subjects=[settlement], place=places[0], settlement=settlement,
                     base_weight=R.BASE_WEIGHT["brought_sickness"], witnesses=["the townspeople"], described="a stranger")
    sent, due = R.releases(simulation, row, places[:1], day=day, weight=weight,
                           named=R.hero_known_at(simulation, settlement, day))
    return [*made, WordMade(word={**row, "transmissions": sent}, due=due)], heard


_BECAME = {  # what became of a building, by how it is now and what did it (building-and-places.md, section 13)
    ("damaged", "fire"): "There was a fire at {name}. It still stands.",
    ("shut", "fire"): "There was a fire at {name}. It is boarded up.",
    ("ruined", "fire"): "{name} has burned to the ground.",
    ("damaged", "flood"): "The water got into {name}. It still stands.",
    ("shut", "flood"): "The water got into {name}. It is boarded up.",
    ("damaged", "war"): "{name} was damaged in the fighting.",
    ("shut", "war"): "{name} was left unusable by the fighting.",
    ("ruined", "war"): "{name} was destroyed in the fighting."}
_WEIGHT_OF = {"damaged": 1, "shut": 2, "ruined": 3}
DEED_K = 100  # the hero's part of a work's cost, in thousandths, from which its word names them


def _mended(name: str, work: Mapping[str, Any]) -> str:
    payer = _s(work.get("payer"))
    how = " has been rebuilt" if work.get("kind") == works.REBUILD else " is whole again"
    if payer.startswith(coin_book.HOUSEHOLDS_PREFIX):
        by = "The neighbours did the work with their own hands." if work.get("bee") is True else "The people there paid for it."
    elif payer.startswith(coin_book.TREASURY_PREFIX):
        by = "The town paid for it."
    elif payer == coin_book.HERO:  # their own part in it has a word of its own (``_heros_part``)
        return f"{name}{how}."
    else:
        by = "Its owner paid for it."
    return f"{name}{how}. {by}"


def places_word(simulation: Mapping[str, Any], changes: Sequence[StateChange], ended: Mapping[str, Mapping[str, Any]], *,
                day: int, hero_at: str | None = None) -> tuple[list[StateChange], list[str]]:
    """What became of the world's buildings at the midnight ``day`` begins with (building-and-places.md, section 13),
    asked on the campaign the changes are in: each that burned or fell, each whole again and who paid for it, and the
    hero's part in a work that ended (``ended``) when they gave a tenth of it or more. Heard at once by a hero in the
    settlement."""
    world = T.world_of(simulation)
    here = hero_location(simulation) if hero_at is None else hero_at
    near = settlement_of(world, here) if here else ""
    done = {_s(row.get("place_id")): row for row in ended.values() if row.get("state") == works.DONE}
    made: list[StateChange] = []
    lines: list[str] = []
    for change in changes:
        if not isinstance(change, PlaceConditionChanged):
            continue
        place, name = change.place_id, Tl.name_of(simulation, change.place_id)
        name = name[:1].upper() + name[1:]
        if change.cause == "repair" and place in done:
            word_id, weight, text = f"place:whole:{place}:{day}", 1, _mended(name, done[place])
        elif (change.condition, change.cause) in _BECAME:
            word_id, weight = f"place:{change.condition}:{place}:{day}", _WEIGHT_OF[change.condition]
            text = _BECAME[change.condition, change.cause].format(name=name)
        else:
            continue
        word, heard = R.told(simulation, word_id, text, [place], source="places", weight=weight, subjects=[place],
                             day=day, minute=day * T.MINUTES_PER_DAY, pending=made,
                             hero_at=place if near and settlement_of(world, place) == near else here,
                             place_told={"place_id": place, "condition": change.condition})
        made += word
        lines += heard
    raised = {change.work_id: change.place_id for change in changes if isinstance(change, PlaceRaised)}
    for work_id, row in sorted(ended.items()):
        if row.get("state") == works.DONE and row.get("kind") == works.RAISE:
            word, heard = _public_work(simulation, work_id, row, raised.get(work_id, ""), day, here, made)
            made += word
            lines += heard
            continue
        made += _heros_part(simulation, work_id, row, day)
    for change in changes:
        if isinstance(change, PlaceRaised) and _s(change.row.get("owner_id")) == "player":
            made += _heros_deed(simulation, "built", f"built:{change.place_id}", change.place_id, day)
    return made, lines


def _public_work(simulation: Mapping[str, Any], work_id: str, row: Mapping[str, Any], place: str, day: int, here: str,
                 pending: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """Word of a public work that is done, and of the hero's part in it when they gave a tenth of it or more."""
    settlement, kind = _s(row.get("settlement")), _s(_d(row.get("plan")).get("building"))
    town, what = _town(simulation, settlement), name_of(simulation, kind)
    at = place or anchor_of(simulation, settlement)
    text = f"The {what} out of {town} is finished" if kind == BRIDGE else f"{town} has a new {what}"
    if _s(row.get("payer")).startswith(coin_book.TREASURY_PREFIX):
        text += f". The council had it {'raised' if kind == WALL else 'built'}"
    world = T.world_of(simulation)
    near = bool(here) and settlement_of(world, here) == settlement_of(world, at)
    word, heard = R.told(simulation, f"raised:{work_id}", f"{text}.", [at], source="places", weight=2, subjects=[at],
                         day=day, minute=day * T.MINUTES_PER_DAY, pending=pending, hero_at=at if near else here)
    gave, cost = _d(row.get("given")).get(S.HERO), row.get("cost")
    if isinstance(gave, int) and isinstance(cost, int) and gave * 1000 >= cost * DEED_K:
        word = [*word, *_heros_deed(simulation, "gave_to_town", f"gave:{work_id}", at, day, subject=settlement)]
    return word, heard


def _town(simulation: Mapping[str, Any], settlement: str) -> str:
    return place_name(simulation, settlement) or "The town"


def _heros_part(simulation: Mapping[str, Any], work_id: str, row: Mapping[str, Any], day: int) -> list[StateChange]:
    """The hero's deed when a work on another's building is done and they gave a tenth of it or more, told once, here."""
    place = _s(row.get("place_id"))
    gave, cost = _d(row.get("given")).get(S.HERO), row.get("cost")
    if (row.get("state") != works.DONE or row.get("kind") not in works.MENDS or not place
            or _s(row.get("for")) == S.HERO or not isinstance(gave, int)
            or not isinstance(cost, int) or gave * 1000 < cost * DEED_K):
        return []
    return _heros_deed(simulation, "repaired", f"repaired:{work_id}", place, day)


def _heros_deed(simulation: Mapping[str, Any], act: str, word_id: str, place: str, day: int, *,
                subject: str = "") -> list[StateChange]:
    """What the hero had done to a place, once it stands there for all to see. ``subject``: whom it was done for,
    when that isn't the place."""
    if R.exists(simulation, word_id):
        return []
    settlement = settlement_of(T.world_of(simulation), place)
    weight = R.release_weight(simulation, act, [subject or place], onlookers=R.CROWD, witnesses=R.CROWD)
    word = R.word_row(word_id=word_id, act=act, day=day, minute=day * T.MINUTES_PER_DAY, source="places",
                      actor=S.HERO, subjects=[subject or place], place=place, settlement=settlement,
                      base_weight=R.BASE_WEIGHT[act], witnesses=["the townspeople"], described="a stranger",
                      place_told=None if subject else {"place_id": place, "condition": "sound"})
    sent, due = R.releases(simulation, word, [place], day=day, weight=weight,
                           named=R.hero_known_at(simulation, settlement, day))
    return [WordMade(word={**word, "transmissions": sent}, due=due)]


def _robbed(simulation: Mapping[str, Any], act: Mapping[str, Any]) -> str:
    if chest.is_chest(simulation, _s(act.get("place_id"))):
        return chest.NAME
    victim = _s(act.get("victim"))
    return f"{_person(simulation, victim)}'s strongbox" if victim else "a strongbox"


def _deed_key(act: Mapping[str, Any]) -> str:
    """A word's key for another person's deed: where and when it was done, never the act's id, which names the
    undertaking behind it (a hidden plan, undertakings.md, section 7)."""
    return f"{_s(act.get('place_id'))}:{int(act.get('minute') or 0)}"


def crime_word(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
               pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """Word of another person's crime (undertakings.md, section 7): told where it was done once it is known, and with
    **no doer in it until they are charged**; then who was taken, or who is wanted, by name."""
    from app.apps.rpg.rules.crime.others import acts

    kept = acts(simulation)
    made: list[StateChange] = []
    for change in changes:
        if isinstance(change, (OtherActMoved, OtherActCommitted)):
            act_id = change.act_id if isinstance(change, OtherActMoved) else _s(change.act.get("id"))
            known = (change.state == "reported" if isinstance(change, OtherActMoved)
                     else _s(change.act.get("state")) == "reported")
            act = _d(kept.get(act_id))
            if not known or not act:
                continue
            word_id, text, subjects = f"crime:known:{_deed_key(act)}", f"Someone has robbed {_robbed(simulation, act)}.", []
        elif isinstance(change, OtherDoerMoved) and (change.found or (
                change.state in ("held", "sought") and not change.spoke)):
            act = _d(kept.get(change.act_id))
            if not act:
                continue
            name = _person(simulation, change.npc_id)
            word_id = f"crime:{change.found or change.state}:{_deed_key(act)}:{change.npc_id}:{change.day}"
            text = (f"{name} was heard for robbing {_robbed(simulation, act)}: "
                    + ("it wasn't proved." if change.found == "acquitted" else "guilty.") if change.found else
                    f"{name} has been taken to the cells for robbing {_robbed(simulation, act)}"
                    + (", and will be heard in three days." if change.hearing else ".")
                    if change.state == "held" else
                    f"{name} is wanted by the watch for robbing {_robbed(simulation, act)}.")
            subjects = [change.npc_id]
        else:
            continue
        word, _ = R.told(simulation, word_id, text, [_s(act.get("place_id"))], source="law", weight=1, act="told",
                         subjects=subjects, pending=[*pending, *made], hero_hears=False)
        made += word
    return made


# --- family's events (section 10: "family's events, when built"; family.md, sections 6 and 8) ---------------------------


def _family_name(simulation: Mapping[str, Any], npc: str) -> str:
    return "the stranger" if npc in {S.HERO, "player"} else _person(simulation, npc)


def family_word(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """Family's events as word, weight 1 (2 where a notable person is one of them): a wedding (``Wed``) told at its
    place, a match (``MatchMade``, a house's marriage) where the hero is, a birth (``ChildBorn``) at the
    family's home (the child's care's home, else the home, else where the hero is), a world child's birth
    (``PersonBorn``, living-world.md section 4) at their home, a death of age (``PersonDied``) where they died. One
    word an event; an event the hero is party to is about the hero (``actor``), never news told back to them."""
    made: list[StateChange] = []
    for change in changes:
        if isinstance(change, Wed):
            tie = _d(K.ties(simulation, include_ended=True).get(change.tie_id))
            pair = [_s(tie.get("a")), _s(tie.get("b"))]
            if not all(pair):
                continue
            text = f"{_family_name(simulation, pair[0])} and {_family_name(simulation, pair[1])} were wed."
            word_id, place, day, people = f"family:wed:{change.tie_id}", change.place, change.day, pair
        elif isinstance(change, MatchMade):
            pair, tie_id = [_s(change.tie.get("a")), _s(change.tie.get("b"))], _s(change.tie.get("id"))
            if not all(pair) or not tie_id:
                continue
            text = f"{_family_name(simulation, pair[0])} and {_family_name(simulation, pair[1])} were wed by match."
            word_id, place, day, people = f"family:wed:{tie_id}", hero_location(simulation), change.day, pair
        elif isinstance(change, ChildBorn):
            child = _s(change.person.get("id"))
            parents = sorted({_s(tie.get(end)) for tie in change.ties for end in ("a", "b")} - {child, ""})
            if not child or not parents:
                continue
            home = _d(K.family_of(simulation).get("home"))
            place = _s(change.care.get("home")) or _s(home.get("place")) or hero_location(simulation)
            names = " and ".join(_family_name(simulation, parent) for parent in parents)
            text = f"A child was born to {names}."
            born = _d(change.person.get("born")).get("day")
            day = born if isinstance(born, int) and not isinstance(born, bool) else R.day_of(simulation)
            word_id, people = f"family:born:{child}", [*parents, child]
        elif isinstance(change, PersonBorn):
            child = _s(change.person.get("id"))
            parents = sorted({_s(tie.get("a")) for tie in change.ties} - {child, ""})
            if not child or not parents:
                continue
            place = _s(change.person.get("location_id")) or _s(change.person.get("settlement"))
            text = f"A child was born to {' and '.join(_family_name(simulation, parent) for parent in parents)}."
            born = _d(change.person.get("born")).get("day")
            day = born if isinstance(born, int) and not isinstance(born, bool) else R.day_of(simulation)
            word_id, people = f"family:born:{child}", [*parents, child]
        elif isinstance(change, PersonDied):
            words = _s(family_custom(simulation, change.npc_id, "died_of_age")) or "died of old age"
            text = f"{_family_name(simulation, change.npc_id)} {words}."
            word_id, place, day, people = f"family:died:{change.npc_id}", change.place, change.day, [change.npc_id]
        else:
            continue
        if not place:
            continue
        text = text[:1].upper() + text[1:]  # a sentence, whoever leads it ("the stranger" included)
        hero = S.HERO in people or "player" in people
        # a world's wedding, birth or death on a day of the tick is never heard where the hero ends the turn: they
        # learn it as its word reaches them (living-world.md, section 5)
        offscreen = isinstance(change, (Wed, PersonBorn, PersonDied))
        weight = 2 if any(R.notable(simulation, person) for person in people if person not in {S.HERO, "player"}) else 1
        act = "died" if word_id.startswith("family:died:") else "told"
        word, _ = R.told(simulation, word_id, text, [place], source="family", weight=weight, act=act,
                         actor=S.HERO if hero else "", subjects=[p for p in people if p not in {S.HERO, "player"}],
                         day=day, pending=[*pending, *made], hero_hears=not hero and not offscreen)
        made += word
    return made


__all__ = ["DEED_K", "WAR_ACTS", "crime_word", "family_word", "outbreak_word", "places_word", "politics_word",
           "stall_word"]
