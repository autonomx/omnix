"""A quest's next layer, written in play: what of a writer's draft is played (docs/rpg/design/deep-quests.md, section 5).

The model writes a draft from a few people, places and groups given whole (``record.offered``). ``check`` reads it
against them, all or nothing, and answers the layer it makes and the changes that bring it into the world: its new
people and places, somewhere to search, what follows from its endings. A draft is refused, with a reason its writer
can act on, when it names somebody it wasn't given, says something about them their record says otherwise, leaves part
of its answer in one person's hands, rests on nothing known, or tells what nobody may be told. The checks an authored
layer passes (``layer_checks``) are run on it too, so the hero can always answer it, or lose it, but never be stuck.

``session`` calls this twice: when the draft is made, and again when its question is about to open
(``writing.written_turn``), since the world may have moved on in between. Every id is made here, from the quest, the
layer and the writer's own keys, so both runs make the same layer. Pure.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import FactEffectsAdded, InventionAdded, LayerAdded, SpotAdded, StateChange
from app.apps.rpg.foundation.state.quest_layers import MOST_LAYERS

from app.apps.rpg.rules import story_moves as moves
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest import record as _record
from app.apps.rpg.rules import spots as _spots
from app.apps.rpg.rules.quest.layer_checks import Known, layer_problems
from app.apps.rpg.rules.quest.story_package import (
    _CHECK_NAMED,
    STANDING_MOST,
    Limits,
    _entries,
    _Package,
    _Refused,
    _text,
    _texts,
    story_fact,
)

NEW_PEOPLE, NEW_PLACES = 2, 1  # what a layer may bring
QUEST_PEOPLE, QUEST_PLACES = 5, 2  # what a whole quest may
CLUES = (3, 5)
ENDINGS = (2, 4)
MOST_KNOWN = 2  # the clues a layer may make of what the hero knows already
SCOPES = ("personal", "local", "regional")
REGARD_MOST = 20
TRUST = (5, 60)
SAME_WORDS = 0.8  # the share of a known fact's words that makes a new line the same fact, told again
NEW_KINDS = ("tie", "was_at", "did", "is")
MOVES = ("warn", "offer", "threaten")  # what somebody a written layer brings in may do about being asked after
_FAMILY = re.compile(r"\b(?:mother|father|parent|son|daughter|child|brother|sister|sibling|twin|wife|husband|spouse|"
                     r"partner|widow|widower|cousin|aunt|uncle|niece|nephew|grand\w+|guardian|ward)\b", re.IGNORECASE)
_PARTNER = re.compile(r"\b(?:wife|husband|spouse|partner)\b", re.IGNORECASE)
_KEY = re.compile(r"[^a-z0-9]+")
_ARTICLE = re.compile(r"^(?:an?|the)\s+", re.IGNORECASE)


def _hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:10]


def _slug(value: Any, what: str) -> str:
    key = _KEY.sub("-", _s(value).casefold()).strip("-")[:32].strip("-")
    if not key:
        raise _Refused(f"{what} needs a key")
    return key


def allowed_secrets(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """The world's secrets an author let this quest's deeper layers use: those of whoever ``may_use`` names (Q-836)."""
    from app.apps.rpg.rules.secrets import secrets_held

    world = _record.world_of(simulation)
    return [secret for entry_id in map(_s, _l(quest.get("may_use"))) for family in ("npcs", "locations", "groups")
            for secret in secrets_held([_d(_d(world.get(family)).get(entry_id))])]


class _LayerPackage(_Package):
    """A story's package, held to those its writer was given: any other of the world's is nobody."""

    def __init__(self, document: Mapping[str, Any], quest: Mapping[str, Any], records: Mapping[str, _record.Record]) -> None:
        super().__init__(document, L.quest_id_of(quest),
                         Limits(people=NEW_PEOPLE, places=NEW_PLACES, items=0, creatures=0, strict=True))
        self.records = records

    def ref(self, value: Any, family: str, *, anyone: bool = False) -> str:
        entry_id = super().ref(value, family, anyone=anyone)
        if entry_id not in self.records and entry_id not in {made for made, _ in self.keys.values()}:
            raise _Refused(f"{_s(value)!r} is somebody or somewhere you weren't given")
        return entry_id

    def new(self, entry_id: str) -> bool:
        return entry_id not in self.records


@dataclass
class _Work:
    """A draft being read: the campaign, the quest, those on offer, and what the draft has made so far."""

    simulation: Mapping[str, Any]
    quest: Mapping[str, Any]
    package: _LayerPackage
    records: Mapping[str, _record.Record]
    known: Mapping[str, dict[str, Any]]
    layer_id: str
    spots: dict[str, dict[str, Any]] = field(default_factory=dict)  # the draft's key: {"location_id", "spot"}
    clues: dict[str, dict[str, Any]] = field(default_factory=dict)  # the draft's key: the clue made

    def clue(self, key: Any) -> dict[str, Any]:
        found = self.clues.get(_slug(key, "a clue"))
        if found is None:
            raise _Refused(f"{_s(key)!r} is no clue of this layer")
        return found


def layer_id_at(quest: Mapping[str, Any]) -> str:
    """The id of the next layer written for a quest: by where it stands, and none its author used."""
    layer_id = f"w{len(L.layers_of(quest)) + 1}"
    while L.layer_named(quest, layer_id):
        layer_id += "x"
    return layer_id


# -- who and what it names ---------------------------------------------------------------------------------------------


def _offered(simulation: Mapping[str, Any], quest: Mapping[str, Any], ids: Any,
             chronicle: Sequence[Mapping[str, Any]]) -> dict[str, _record.Record]:
    """The records the draft was written from: those given then (its ``offered``), as they read now."""
    allowed = allowed_secrets(simulation, quest)
    if ids is None:
        return _record.offered(simulation, quest, chronicle, allowed=allowed)
    world, out = _record.world_of(simulation), {}
    for entry_id in map(_s, _l(ids)):
        family = next((name for name, key in (("person", "npcs"), ("place", "locations"), ("group", "groups"))
                       if entry_id in _d(world.get(key))), "")
        if not family:
            raise _Refused(f"{entry_id} is gone")
        out[entry_id] = (_record.of_person(simulation, entry_id, chronicle, allowed=allowed, but=L.quest_id_of(quest))
                         if family == "person" else _record.of_other(simulation, entry_id, family))
    return out


def _strangers(work: _Work, texts: Iterable[str]) -> None:
    """Refuse a text that names one of the world's the writer wasn't given."""
    package = work.package
    given = {_s(package.entries.get(one, {}).get("name")) for one in [*work.records, *(made for made, _ in package.keys.values())]}
    others = {_s(row.get("name")) for one, row in package.entries.items()
              if row.get("family") in {"person", "place", "group"}} - given - {""}
    if not others:
        return
    mask = [re.escape(name) for name in sorted(given - {""}, key=len, reverse=True)]
    for text in texts:
        rest = re.sub("|".join(mask), " ", text) if mask else text
        for name in others:
            if name in rest and re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", rest):
                raise _Refused(f"it names {name}, whom it wasn't given")


def _kept(work: _Work, texts: Sequence[str], keeper: str) -> None:
    """Refuse an answer that names, or is kept by, somebody who has a secret its writer wasn't shown."""
    for record in work.records.values():
        if record.keeps_something and (record.id == keeper or _record.named_in(record.name, texts)
                                       if record.family == "person" else record.name in " ".join(texts)):
            raise _Refused(f"its answer names {record.name}, about whom there is something you weren't told: leave them out of it")


def _untold(work: _Work, texts: Sequence[str]) -> None:
    """Refuse a text that tells what nobody may be told: a secret, a thread's hidden force, its hidden aims."""
    from app.apps.rpg.foundation.state import arc_book as threads
    from app.apps.rpg.rules.secrets import names_a_secret

    others = {**_d(_sections.quest_state_of(work.simulation)),
              "quests": [row for row in L.quests(work.simulation) if L.quest_id_of(row) != L.quest_id_of(work.quest)]}
    allowed = set(allowed_secrets(work.simulation, work.quest))
    never = [secret for secret in _record.unshown({**work.simulation, "quest_state": others}) if secret not in allowed]
    for row in threads.unresolved(work.simulation):
        force = _d(_d(row.get("throughline")).get("force"))
        never += [text for text in (_s(force.get("aims")), _s(force.get("hidden_aims"))) if text]
        for text in texts:
            if threads.names_in(text, threads.unrevealed_names(work.simulation, row)):
                raise _Refused("it gives away something the hero hasn't learned of a longer story")
    if any(names_a_secret(text, never) for text in texts if text):
        raise _Refused("it tells a secret of the world's")


# -- what it says about those there already ----------------------------------------------------------------------------


def _new_lines(work: _Work, rows: Any) -> list[dict[str, Any]]:
    """What the draft adds about the people there already, one line each, held to their records."""
    from app.apps.rpg.foundation.state.kinship import born_of, today

    package, out = work.package, []
    for row in map(_d, _l(rows)):
        about, line, kind = package.ref(row.get("about"), "person"), _text(row.get("line"), 300), _s(row.get("kind"))
        if package.new(about):
            continue  # somebody new: their own entry says it
        record = work.records[about]
        if not line or kind not in NEW_KINDS or any(one["about"] == about for one in out):
            raise _Refused(f"new_lines about {record.name}: one row for each person, with its line and its kind "
                           f"({', '.join(NEW_KINDS)})")
        made: dict[str, Any] = {"about": about, "line": line, "kind": kind}
        if kind == "tie":
            other, tie = package.ref(row.get("other"), "person"), _text(row.get("tie"), 80)
            if not tie or other == about:
                raise _Refused("a tie is to somebody else, and says what it is")
            if other in record.traits["tied"]:
                raise _Refused(f"{record.name}'s tie to {_s(package.entries[other].get('name'))} is on record: don't make another")
            if _FAMILY.search(f"{tie} {line}") and not package.new(other):
                raise _Refused("who is family to whom is on record: don't add to it between people there are")
            if _PARTNER.search(tie) and "partner" in record.traits["kin"].values():
                raise _Refused(f"{record.name} has a partner on record")
            made |= {"other": other, "tie": tie}
        if kind in {"was_at", "did"}:
            days = row.get("days_ago")
            if not isinstance(days, int) or isinstance(days, bool) or days < 0:
                raise _Refused(f"say how many days ago {record.name} was there or did it (days_ago)")
            born = born_of(work.simulation, about).get("day")
            if isinstance(born, int) and today(work.simulation) - days < born:
                raise _Refused(f"{record.name} wasn't born {days} days ago")
            if days == 0 and record.traits["out"]:
                raise _Refused(f"{record.name} is dead or gone, and did nothing today")
            made["days_ago"] = days
        if kind == "was_at":
            place = package.ref(row.get("place"), "place")
            if made["days_ago"] == 0 and place not in {record.traits["at"], *record.traits["days"]}:
                raise _Refused(f"{record.name} wasn't at {_s(package.entries[place].get('name'))} today: the record has them elsewhere")
            made["place"] = place
        out.append(made)
    return out


def _rests_on(work: _Work, rows: Any, *, again: bool) -> list[dict[str, str]]:
    """The facts it rests on, by their ids, with how each reads. When it is read ``again``, one that reads otherwise by
    then no longer holds it up."""
    facts = {key: text for record in work.records.values() for key, text in record.rows if not key.endswith("/now")}
    facts |= {key: _s(row.get("text")) for key, row in work.known.items()}
    facts |= {f"quest/{_s(layer.get('id'))}": _s(layer.get("answer")) for layer in L.layers_of(work.quest)
              if layer.get("answered_at") is not None}
    out = []
    for row in _l(rows):
        kept = _d(row)
        key, text = _s(kept.get("id")) or _s(row), _s(kept.get("text")) if again else ""
        # What the chronicle holds is read off the turn only: what happened stays so.
        if text and text not in facts.values() and "/happened-" not in key:
            raise _Refused(f"it rests on something that isn't so any more: {text}")
        if not text and key in work.records:
            continue  # somebody or somewhere, which is no fact: the others must hold it up
        if not text and key not in facts:
            raise _Refused(f"it rests on {key!r}, which is no fact you were given")
        out.append({"id": key, "text": text or facts[key]})
    if not out:
        raise _Refused("it rests on nothing: name the facts it rests on by their ids (rests_on)")
    return out


# -- its clues ---------------------------------------------------------------------------------------------------------


def _new_spots(work: _Work, rows: Any) -> list[SpotAdded]:
    made = []
    for row in map(_d, _l(rows)):
        key, name = _slug(row.get("key"), "a spot"), _text(row.get("name"), 80)
        place = work.package.ref(row.get("at"), "place")
        there = {_s(spot.get("name")).casefold() for where, spot in _spots.every_spot(work.simulation) if where == place}
        if not name or key in work.spots or name.casefold() in there:
            raise _Refused(f"a new spot needs a key and a name of its own, and there is one called {name or key} already: "
                           "call yours something else")
        spot = {"id": f"spot:{_hash(L.quest_id_of(work.quest), work.layer_id, key)}", "name": name,
                "check_difficulty": max(5, min(18, int(row.get("difficulty") or 10)))}
        if _s(row.get("owner")):
            spot["owner"] = work.package.ref(row.get("owner"), "person")
        work.spots[key] = {"location_id": place, "spot": spot}
        made.append(SpotAdded(location_id=place, spot=spot))
    return made


def _spot(work: _Work, value: Any) -> tuple[str, str]:
    """A spot a clue lies in: (its id, its place), one of the draft's own or one there is that nobody has searched."""
    name = _s(value)
    if new := work.spots.get(_KEY.sub("-", name.casefold()).strip("-")):
        return _s(new["spot"]["id"]), _s(new["location_id"])
    place, spot = _spots.spot_named(work.simulation, name)
    if not spot or place not in work.records:
        raise _Refused(f"{name!r} is no spot of a place you were given: list it in spots, with its key, name and at")
    if spot.get("searched") is True or spot.get("gone"):
        raise _Refused(f"{_s(spot.get('name'))} has been searched already: nothing new lies there")
    return name, place


def _price(work: _Work, silver: Any) -> dict[str, int]:
    from app.apps.rpg.rules.budgets import budget

    level = max(1, int(_d(_sections.player_state_of(work.simulation)).get("level") or 1))
    most = max(1, budget(work.simulation, level).quest_reward.copper.high // 10)
    if not isinstance(silver, int) or isinstance(silver, bool) or not 0 < silver <= most:
        raise _Refused(f"a price is a whole number under \"price\", 1 to {most}: not {silver!r}")
    return {"silver": silver}


def _source(work: _Work, row: Mapping[str, Any], line: str) -> dict[str, Any]:
    package = work.package
    if _s(row.get("who")):
        who, shares = package.ref(row.get("who"), "person"), _s(row.get("shares")) or "freely"
        source: dict[str, Any] = {"kind": "person", "id": who, "way": "talk", "shares": shares,
                                  "line": _text(row.get("line")) or line}
        if shares == "when_trusted":
            trust = row.get("trust")
            source["trust_needed"] = max(TRUST[0], min(TRUST[1], trust if isinstance(trust, int) else 20))
        if shares == "for_price":
            source["price"] = _price(work, next((row[key] for key in ("price", "silver", "for_price") if key in row), None))
        if opens := _d(row.get("opens")):
            source["opens"] = {"pressed": True} if opens.get("pressed") is True else {"clues": opens.get("clues")}
        return source
    if _s(row.get("spot")):
        return {"kind": "spot", "id": _spot(work, row.get("spot"))[0], "way": "search"}
    if _s(row.get("place")):
        way = _s(row.get("way")) or "notice"
        return {"kind": "place", "id": package.ref(row.get("place"), "place"), "way": way}
    raise _Refused("a clue comes from somebody (who), a spot, a place, or what the hero knows (known)")


def _thing(work: _Work, key: str, raw: Mapping[str, Any]) -> dict[str, Any]:
    name = _ARTICLE.sub("", _text(raw.get("name"), 60)).strip()
    if not name or not _text(raw.get("description")):
        raise _Refused("a thing a clue gives needs a name and a description")
    mark = _hash(L.quest_id_of(work.quest), work.layer_id, key)
    return {"clue": f"thing:{mark}", "item_id": f"item:{_KEY.sub('-', name.casefold()).strip('-')}-{mark}", "name": name,
            "qty": 1, "description": _text(raw.get("description"), 300)}


def _known_clue(work: _Work, clue_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """Something the hero knew already, now the clue to something else: word for word as they learned it."""
    fact_id = next(_s(_d(source).get("known")) for source in _l(row.get("sources")) if _s(_d(source).get("known")))
    held = work.known.get(fact_id)
    if held is None:
        raise _Refused(f"{fact_id!r} is nothing the hero has learned")
    return {"id": clue_id, "line": held["text"], "known": True,
            **({"said_by": held["said_by"]} if held.get("said_by") else {}),
            "sources": [{"kind": "known", "id": fact_id, "way": "known", "from": _s(held.get("from"))}]}


def _retold(work: _Work, line: str) -> None:
    from app.apps.rpg.rules.secrets import meaning_overlap, meaning_words

    for fact_id, row in work.known.items():
        if len(meaning_words(_s(row.get("text")))) >= 4 and meaning_overlap(_s(row.get("text")), line) >= SAME_WORDS:
            raise _Refused(f"the hero knows this already ({fact_id}): name it as known, or write something new")


def _each(steps: Iterable[tuple[str, Callable[[], None]]]) -> None:
    """Take every step, and refuse with all that was wrong at once: a writer is told once and mends all of it."""
    wrong = []
    for what, step in steps:
        try:
            step()
        except _Refused as refused:
            wrong.append(f"{what}{refused}")
    if wrong:
        raise _Refused("; ".join(dict.fromkeys(wrong)))


def _read_clue(work: _Work, key: str, row: Mapping[str, Any]) -> None:
    if key in work.clues:
        raise _Refused("two clues are called that")
    clue_id, sources = f"{work.layer_id}-{key}", [_d(source) for source in _l(row.get("sources"))]
    if any(_s(source.get("known")) for source in sources):
        clue = _known_clue(work, clue_id, row)
    else:
        line = _text(row.get("line"))
        if not line or not sources:
            raise _Refused("it needs its line and where it comes from")
        _retold(work, line)
        clue = {"id": clue_id, "line": line, "sources": [_source(work, source, line) for source in sources]}
        come = [tuple(_s(source.get(key)) for key in ("kind", "id", "way")) for source in clue["sources"]]
        if len(set(come)) < len(come):
            raise _Refused("it comes from the same source twice: name each once")
        if _s(row.get("log")):
            clue["log"] = _text(row.get("log"))
        topics = [_text(topic, 60) for topic in _l(row.get("topics"))[:4] if _s(topic)]
        if not topics and any(source["kind"] == "person" for source in clue["sources"]):
            raise _Refused("it is told by somebody: say what the hero would ask about (topics)")
        clue |= {"topics": topics} if topics else {}
        if _d(row.get("thing")):
            clue["gives"] = _thing(work, key, _d(row.get("thing")))
    shows = {_s(part): _text(why, 300) for part, why in _d(row.get("shows")).items() if _s(why)}
    clue |= {"shows": shows} if shows else {}
    if row.get("proof") is True:
        clue["proof"] = _s(_d(clue.get("gives")).get("clue")) or next(
            (source["id"] for kind in ("person", "spot") for source in clue["sources"] if source["kind"] == kind), "")
        if not clue["proof"]:
            raise _Refused("it can't be put in front of anybody: it is no thing, and nobody vouches for it")
    work.clues[key] = clue


def _read_clues(work: _Work, rows: Any) -> list[dict[str, Any]]:
    fewest, most = CLUES
    raw = [_d(row) for row in _l(rows)]
    if not fewest <= len(raw) <= most:
        raise _Refused(f"a layer has {fewest} to {most} clues")
    keyed = [(_slug(row.get("key"), "a clue"), row) for row in raw]
    _each((f"clue {key}: ", partial(_read_clue, work, key, row)) for key, row in keyed)
    if sum(1 for clue in work.clues.values() if clue.get("known")) > MOST_KNOWN:
        raise _Refused(f"at most {MOST_KNOWN} clues are what the hero knows already")
    return list(work.clues.values())


# -- its endings -------------------------------------------------------------------------------------------------------


def _outcome(work: _Work, row: Mapping[str, Any], fact: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """What an ending does: (to those it names, to the world while its fact holds)."""
    package, simulation = work.package, work.simulation
    groups = set(_d(_record.world_of(simulation).get("groups"))) & set(work.records)
    felt: list[dict[str, Any]] = []
    held: list[dict[str, Any]] = []
    for at, effect in enumerate(map(_d, _l(row.get("effects"))[:4])):
        kind = next((name for name in ("regard", "learns", "forgets", "remembers", "standing", "moves")
                     if isinstance(effect.get(name), Mapping)), "")
        said = _d(effect.get(kind))
        if kind in {"regard", "standing"}:
            delta, most = said.get("delta"), REGARD_MOST if kind == "regard" else STANDING_MOST
            if not isinstance(delta, int) or isinstance(delta, bool) or not 0 < abs(delta) <= most:
                raise _Refused(f"an ending moves {kind} by 1 to {most}, up or down")
            if kind == "regard":
                felt.append({"regard": {"npc": package.ref(said.get("who"), "person"), "delta": delta}})
            elif _s(said.get("group")) not in groups:
                raise _Refused(f"{_s(said.get('group'))!r} is no group you were given")
            else:
                held.append({"standing": {"group": _s(said["group"]), "delta": delta}})
        elif kind in {"learns", "remembers"}:
            who, line = package.ref(said.get("who"), "person"), _text(said.get("line"), 400)
            if not line:
                raise _Refused(f"an ending's {kind} needs its line")
            felt.append({"remembers": {"npc": who, "line": line}} if kind == "remembers" else {"learns": {
                "npc": who, "text": line, "fact": f"{fact}-{at}",
                "topics": [_text(topic, 60) for topic in _l(said.get("topics"))[:4] if _s(topic)]}})
        elif kind == "forgets":
            felt.append({"forgets": {"npc": package.ref(said.get("who"), "person"), "quest": True}})
        elif kind == "moves":
            held.append({"whereabouts": {"npc": package.ref(said.get("who"), "person"),
                                         "location": package.ref(said.get("to"), "place"),
                                         "activity": _text(said.get("activity"), 120)}})
        else:
            raise _Refused("an ending's effect is regard, learns, remembers, forgets, standing or moves")
    return felt, held


def _things(work: _Work, keys: Any) -> list[str]:
    out = []
    for clue in (work.clue(key) for key in _l(keys)):
        if not _d(clue.get("gives")):
            raise _Refused(f"{clue['id']} gives no thing")
        out.append(_s(clue["gives"]["clue"]))
    return out


def _endings(work: _Work, rows: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The endings, and what follows for the world from each."""
    package, quest_id = work.package, L.quest_id_of(work.quest)
    fewest, most = ENDINGS
    raw = [_d(row) for row in _l(rows)]
    if not fewest <= len(raw) <= most:
        raise _Refused(f"a layer has {fewest} to {most} endings")
    settled, endings, follows = story_fact(quest_id, f"settled-{work.layer_id}"), [], []
    for row in raw:
        key, needs = _slug(row.get("key"), "an ending"), _d(row.get("needs"))
        felt, held = _outcome(work, row, f"{work.layer_id}-{key}")
        if not felt and not held:
            raise _Refused(f"{key} changes nothing: every ending does something to somebody")
        if not _text(row.get("changed")):
            raise _Refused(f"{key} doesn't say what has changed (changed)")
        regard = {package.ref(who, "person"): max(1, min(60, n)) for who, n in _d(needs.get("regard")).items()
                  if isinstance(n, int)}
        wanted = {"people": [package.ref(who, "person") for who in _l(needs.get("people"))],
                  "here": [package.ref(who, "person") for who in _l(needs.get("here"))],
                  "things": _things(work, needs.get("things")),
                  "show": [_s(work.clue(one)["id"]) for one in _l(needs.get("show"))], "regard": regard}
        ending = {"id": key, "label": _text(row.get("label"), 120), "told": _text(row.get("told")),
                  "pays": _s(row.get("pays")) or "full", "served": row.get("serves_giver") is not False,
                  "sets": [{"fact": settled, "value": key, "told": _text(row.get("changed"), 300)}],
                  **({"needs": there} if (there := {name: value for name, value in wanted.items() if value}) else {}),
                  **({"effects": felt} if felt else {}),
                  **({"gives_up": given} if (given := _things(work, row.get("gives_up"))) else {})}
        if check := _d(row.get("check")):
            kind = _s(check.get("kind"))
            ending["check"] = {"kind": _CHECK_NAMED.get(kind, kind),
                               **({"target": package.ref(check["target"], "person")} if _s(check.get("target")) else {})}
            failure = _d(row.get("failure"))
            hurt, _ = _outcome(work, {"effects": [effect for effect in map(_d, _l(failure.get("effects")))
                                                  if not {"standing", "moves"} & set(effect)]}, f"{work.layer_id}-{key}-failed")
            ending["failure"] = {"as": _s(failure.get("as")) or "shut", "told": _text(failure.get("told")),
                                 **({"pays": _s(failure["pays"])} if _s(failure.get("pays")) else {}),
                                 **({"effects": hurt} if hurt else {})}
        endings.append(ending)
        follows += [{"when": {settled: key}, **effect} for effect in held]
    return endings, follows


def _minds(work: _Work, raw: Any) -> list[dict[str, Any]]:
    """Who minds the hero asking: a warning, money, or a threat. Written layers have nobody carried off and nothing
    destroyed: a clue lost that way is an author's to plan."""
    row = _d(raw)
    if not row:
        return []
    moves = []
    for at, move in enumerate(map(_d, _l(row.get("moves"))[:2])):
        if _s(move.get("do")) not in MOVES:
            raise _Refused(f"somebody who minds may {', '.join(MOVES)}")
        moves.append({"id": f"{work.layer_id}-{at + 1}", "do": _s(move["do"]), "line": _text(move.get("line"), 400),
                      **({"at": work.package.ref(move["at"], "place")} if _s(move.get("at")) else {}),
                      **({"whom": work.package.ref(move["whom"], "person")} if _s(move.get("whom")) else {}),
                      **(_price(work, move.get("price", move.get("silver"))) if move["do"] == "offer" else {})})
    return [{"npc": work.package.ref(row.get("npc"), "person"), "aside": _text(row.get("aside"), 300), "moves": moves}]


def _loose_end(work: _Work, raw: Any) -> dict[str, Any]:
    row = _d(raw)
    if not _s(row.get("line")) or len(L.layers_of(work.quest)) + 1 >= MOST_LAYERS:
        return {}  # nothing goes under a quest's fourth layer
    at = [_spot(work, where)[0] if _KEY.sub("-", _s(where).casefold()).strip("-") in work.spots
          else work.package.ref(where, "place") for where in _l(row.get("at"))]
    line, about = _text(row.get("line"), 300), [work.package.ref(who, "person") for who in _l(row.get("about"))]
    for record in work.records.values():
        # What lies under it would have to be about them, and whoever writes that isn't told what they keep.
        if record.keeps_something and record.family == "person" and (record.id in about or _record.named_in(record.name, [line])):
            raise _Refused(f"its loose end is about {record.name}, about whom there is something you weren't told: "
                           "leave another")
    return {"line": line, "about": about, "at": at, "because": _text(row.get("because"), 300)}


# -- the whole of it ---------------------------------------------------------------------------------------------------


def _within_the_quest(work: _Work, made: Sequence[InventionAdded]) -> dict[str, list[str]]:
    brought = {"people": [row.entry_id for row in made if row.family == "person"],
               "places": [row.entry_id for row in made if row.family == "place"]}
    for family, most in (("people", QUEST_PEOPLE), ("places", QUEST_PLACES)):
        before = sum(len(_l(_d(layer.get("brought")).get(family))) for layer in L.layers_of(work.quest))
        if before + len(brought[family]) > most:
            raise _Refused(f"this quest has brought its {most} new {family}: use those there are")
    return {family: ids for family, ids in brought.items() if ids}


def _in_scale(person: Mapping[str, Any]) -> dict[str, Any]:
    """A new person with each trait on the scale of 1 to 5: a writer's 8 for caution means very cautious."""
    profile = _d(person.get("profile"))
    traits = {name: max(1, min(5, value)) if isinstance(value, int) and not isinstance(value, bool) else value
              for name, value in _d(profile.get("temperament")).items()}
    return {**person, **({"profile": {**profile, "temperament": traits}} if traits else {})}


def furthest(quest: Mapping[str, Any]) -> int:
    """How far the next layer may reach, by its place in ``SCOPES``: a step beyond the one above it."""
    layers = L.layers_of(quest)
    above = _s(layers[-1].get("scope")) if layers else ""
    return min(SCOPES.index(above) + 1 if above in SCOPES else (0 if layers else 1), len(SCOPES) - 1)


def _scope(work: _Work, value: Any) -> str:
    layers, most = L.layers_of(work.quest), furthest(work.quest)
    above = _s(layers[-1].get("scope")) if layers else ""
    scope = _s(value) or SCOPES[min(most, SCOPES.index(above) if above in SCOPES else 0)]
    if scope not in SCOPES or SCOPES.index(scope) > most:
        raise _Refused(f"it reaches too far at once: {SCOPES[most]} at the most")
    return scope


def _playable(work: _Work, layer: Mapping[str, Any], made: Sequence[InventionAdded], new_spots: Sequence[SpotAdded]) -> None:
    """The checks every layer passes: each part learnable with any one person or spot gone, each ending possible."""
    world = _record.world_of(work.simulation)
    known = Known(
        people=frozenset([*(one for one in _d(world.get("npcs")) if not L.out_of_world(work.simulation, one)),
                          *(row.entry_id for row in made if row.family == "person")]),
        places=frozenset([*_d(world.get("locations")), *(row.entry_id for row in made if row.family == "place")]),
        spots={**{_s(row.get("id")): row for _, row in _spots.every_spot(work.simulation)},
               **{_s(row.spot["id"]): row.spot for row in new_spots}},
        learned=frozenset(work.known))
    problems = layer_problems({**work.quest, "layers": [*L.layers_of(work.quest), dict(layer)]}, known)
    ours = [problem for problem in problems if problem.startswith(f"{layer['id']}:")]
    if ours:
        raise _Refused("; ".join(problem.split(": ", 1)[1] for problem in ours[:6]))


def check(document: Mapping[str, Any], quest: Mapping[str, Any], draft: Mapping[str, Any],
          chronicle: Sequence[Mapping[str, Any]] = ()) -> tuple[list[StateChange], dict[str, Any]]:
    """The changes a draft makes, and the layer they add, or ``_Refused`` with the reason."""
    simulation = _d(_sections.simulation_state_of(document))
    records = _offered(simulation, quest, draft.get("offered"), chronicle)
    package = _LayerPackage(document, quest, records)
    work = _Work(simulation, quest, package, records, _record.known_facts(simulation, quest),
                 layer_id_at(quest))
    made = _entries(package, {**draft, "people": [_in_scale(row) for row in map(_d, _l(draft.get("people")))],
                              "items": [], "creatures": [], "profiles": 1})
    new_spots = _new_spots(work, draft.get("spots"))
    parts = {_s(part): _text(text, 300) for part, text in _d(draft.get("parts")).items()}
    keeper = package.ref(draft.get("keeper"), "person") if _s(draft.get("keeper")) else ""
    new_lines = _new_lines(work, draft.get("new_lines"))
    rests_on = _rests_on(work, draft.get("rests_on"), again=draft.get("offered") is not None)
    clues = _read_clues(work, draft.get("clues"))
    endings, follows = _endings(work, draft.get("endings"))
    from app.apps.rpg.rules.direction import needed_by

    if why := moves.of_package(work.simulation, "written", moves.moved_by(effects=follows), needed=needed_by(work.quest)):
        raise _Refused(why)
    minds, loose = _minds(work, draft.get("minds")), _loose_end(work, draft.get("loose_end"))
    brought = _within_the_quest(work, made)
    layer = {"id": work.layer_id, "question": _text(draft.get("question"), 200), "about": _text(draft.get("about"), 300),
             "answer": _text(draft.get("answer")), "parts": parts, "scope": _scope(work, draft.get("scope")),
             "clues": clues, "endings": endings,
             **({"let_lie": {"line": line}} if (line := _text(_d(draft.get("let_lie")).get("line"), 300)) else {}),
             **({"loose_end": loose} if loose else {}), **({"minds": minds} if minds else {}),
             "written": True, **({"keeper": keeper} if keeper else {}), "rests_on": rests_on,
             **({"new_lines": new_lines} if new_lines else {}), **({"brought": brought} if brought else {})}
    truth = [layer["answer"], *parts.values()]
    # What is seen before the answer is out: who and what it brings in, and what is asked. Its clues tell parts of it.
    early = [layer["question"], layer["about"], _s(loose.get("line")), *(_s(row.spot["name"]) for row in new_spots),
             *(text for row in made for text in _texts([row.name, row.row, row.play])),
             *(text for row in minds for text in _texts([row["aside"], [move["line"] for move in row["moves"]]]))]
    written = [text for text in [*early, *truth, *_texts([{key: value for key, value in layer.items()
                                                           if key not in {"rests_on", "brought"}}])] if text]
    knows_already = {_s(clue["line"]) for clue in clues if clue.get("known")}
    written = [text for text in dict.fromkeys(written) if text not in knows_already]
    _each(("", step) for step in (
        partial(_kept, work, truth, keeper), partial(_early, early, truth), partial(_strangers, work, written),
        partial(_untold, work, written), partial(_playable, work, layer, made, new_spots)))
    if L.layers_of(quest) and _s(L.layers_of(quest)[-1].get("question")).casefold() == layer["question"].casefold():
        raise _Refused("it asks the question above it again")
    changes: list[StateChange] = [*made, *new_spots]
    if follows:
        changes.append(FactEffectsAdded(quest_id=L.quest_id_of(quest), effects=follows))
    return [*changes, LayerAdded(quest_id=L.quest_id_of(quest), layer=layer)], layer


def _early(texts: Sequence[str], truth: Sequence[str]) -> None:
    from app.apps.rpg.rules.secrets import names_a_secret

    whole = [text for text in truth if len(text.split()) > 3]
    if told := next((text for text in texts if text and names_a_secret(text, whole)), ""):
        raise _Refused(f"this is read before the answer is known, and tells it: {told!r}")


__all__ = ["CLUES", "ENDINGS", "MOVES", "NEW_KINDS", "NEW_PEOPLE", "NEW_PLACES", "allowed_secrets", "check", "furthest",
           "layer_id_at"]
