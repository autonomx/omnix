"""A written story checked before it folds in: its people, places, stages, knowledge, opposition and endings."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from itertools import product

from app.apps.rpg.foundation.state.reads import campaign_key
from app.apps.rpg.foundation.safe_values import given_int as _given_int, safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.foundation.state.changes import (
    FactEffectsAdded, GoalAdded, InventionAdded, KnowledgeAdded, LeadUsed, QuestAdded, SecretAdded, StateChange,
)
from app.apps.rpg.rules import inventions, later
from app.apps.rpg.rules import story_moves as moves
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.consequences import names_a_secret_here
from app.apps.rpg.rules.dialogue.profiles import checked_profile
from app.apps.rpg.rules.direction import allows, counted, needed_by
from app.apps.rpg.rules.hero_knowledge import world_entries
from app.apps.rpg.rules.inventions import known_names, texts_in
from app.apps.rpg.rules.quest.marks import NEEDS, TALKED_ROUND, marks_problem, one_act, people_named
from app.apps.rpg.rules.secrets import names_a_secret
from app.apps.rpg.rules.whose_place import closed_providers
from app.apps.rpg.rules.wording import to_the_player

MINUTES_PER_DAY = 24 * 60
MAX_PEOPLE, MAX_PLACES, MAX_ITEMS, MAX_CREATURES = 3, 2, 2, 1  # a package's new entries (Q-13: stored in parts)
MIN_STAGES, MAX_STAGES, MAX_WAYS, MAX_CONDITIONS = 3, 5, 4, 4
MAX_CHAPTERS = 4
MAX_ENDINGS = 4
MAX_OPPOSITION_GOALS, MAX_BEATS = 2, 4
MAX_KNOWLEDGE = 8
STANDING_MOST = 20  # the most an ending moves a group's standing
HELD_DAYS, OFFER_DAYS, CHAPTER_DAYS, LEAD_DAYS = 2, 1, 1, 1  # what lapses after how many campaign days (sections 1-6)
ACT_BY_WORD_DAYS = 3  # a story thread's act held this long is offered by word (main-story.md, 3)
STORY_BEATS_PER_STORY, STORY_BEATS_PER_DAY = 2, 4  # the opposition's own allowance (section 5)
STORIES_PER_DAY = 1  # new stories a campaign day (section 6)
SHARES = ("freely", "for_price", "when_trusted", "never")
LOCAL_FACT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
# A story's own facts the rules write (``revealed_fact``, ``ending_fact``): a package may read them, never set them
_ENGINE_FACTS = frozenset({"revealed", "ending"})
_CONDITION_KINDS = ("reach", "talk", "hold", "defeat", "check", "companion", "give", "fact", "regard")
# What leaves the server of a story quest's row (section 4): the rest is the rules' alone.


@dataclass(frozen=True)
class Limits:
    """How much a package may hold. A game master's story takes today's (``STORY_LIMITS``); a director's quest its
    size's (``rules/quest/director.py``), ``strict``: refused, never cut, where a story's is cut short (beats, a way's
    facts, an ending's effects), with floors for ways and endings."""

    people: int = MAX_PEOPLE
    places: int = MAX_PLACES
    items: int = MAX_ITEMS
    creatures: int = MAX_CREATURES
    knowledge: int = MAX_KNOWLEDGE
    goals: int = MAX_OPPOSITION_GOALS
    beats: int = MAX_BEATS
    ways: tuple[int, int] = (1, MAX_WAYS)
    endings: tuple[int, int] = (1, MAX_ENDINGS)
    strict: bool = False


STORY_LIMITS = Limits()
SETS_MOST, EFFECTS_MOST = 6, 3


def story_fact(quest_id: str, name: str) -> str:
    return f"quest:{quest_id}:{name}"


def revealed_fact(quest_id: str) -> str:
    return story_fact(quest_id, "revealed")


def ending_fact(quest_id: str) -> str:
    return story_fact(quest_id, "ending")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:60]


# -- the package's checks --------------------------------------------------------------------------------------

class Refused(Exception):
    """Why a package (or a chapter) is not played."""


class Package:
    """A package being checked: the campaign as it stands, the ids its new entries take, and the facts it names."""

    def __init__(self, document: Mapping[str, Any], quest_id: str, limits: Limits = STORY_LIMITS,
                 exempt_secret: str = "") -> None:
        self.limits = limits
        self.exempt_secret = exempt_secret  # an author's own world secret, the story's truth (Q-39)
        self.document = document
        self.simulation = _d(_sections.simulation_state_of(document))
        self.entries = world_entries(self.simulation)
        self.quest_id = quest_id
        self.campaign = campaign_key(document)
        self.keys: dict[str, tuple[str, str]] = {}  # a new entry's key in the package: (its id, its family)
        self.held = {str(fact): _d(row) for fact, row in _d(_sections.world_facts_of(self.simulation)).items()}

    def new_id(self, key: str, name: str, family: str) -> str:
        if not key or not name or len(name) > 120:
            raise Refused(f"a new {family} needs a key and a name")
        entry_id = f"gm:{self.campaign}:{slug(name)}"
        taken = {entry_id for entry_id, _ in self.keys.values()}
        if key in self.keys or entry_id in taken or entry_id in self.entries \
                or entry_id in _d(_d(_sections.lore_layer_of(self.simulation)).get("entries")):
            raise Refused(f"{name!r} is not new, or not unique in the package")
        if name.casefold() in known_names(self.simulation):
            raise Refused(f"{name!r} clashes with an entry the world has")
        self.keys[key] = (entry_id, family)
        return entry_id

    def ref(self, value: Any, family: str, *, anyone: bool = False) -> str:
        """An id the package names: one of its own new entries (by key), or one of the world's the hero may be
        shown, of ``family``."""
        name = _s(value)
        if anyone and name == "anyone":
            return name
        if name not in self.keys and name not in self.entries and name.rsplit(":", 1)[-1] in self.keys:
            name = name.rsplit(":", 1)[-1]  # the package's own key, written as an id ("npc:oren" for "oren")
        if name not in self.keys and name not in self.entries:  # a world's id without its prefix, when only one ends so
            whole = [entry_id for entry_id in self.entries if entry_id.rsplit(":", 1)[-1] == name]
            name = whole[0] if len(whole) == 1 else name
        if name in self.keys:
            entry_id, kind = self.keys[name]
            if kind != family:
                raise Refused(f"{name!r} is no {family}")
            return entry_id
        row = self.entries.get(name)
        if row is None or row.get("hidden") is True or row.get("secret") is True or row.get("family") != family:
            raise Refused(f"{name!r} is no {family} of the world's or the package's")
        return name

    def names(self, value: Any, family: str) -> bool:
        """Whether ``value`` is an id or key :meth:`ref` takes for ``family``."""
        try:
            self.ref(value, family)
        except Refused:
            return False
        return True

    def fact(self, name: Any, *, reading: bool = False) -> str:
        """A story fact's id; reading (a ``fact`` condition, a ``when``), a fact the world holds may be named too."""
        raw = _s(name)
        if reading and raw in self.held:
            return raw
        if not LOCAL_FACT.match(raw):
            raise Refused(f"{raw!r} is no fact name of the story's")
        if not reading and raw in _ENGINE_FACTS:
            raise Refused(f"{raw!r} is the rules' own fact of a story: the truth told, the ending reached")
        return story_fact(self.quest_id, raw)

    def when(self, value: Any) -> dict[str, Any]:
        return {self.fact(fact, reading=True): fact_value(raw) for fact, raw in _d(value).items()}

    def sets(self, value: Any) -> list[dict[str, Any]]:
        rows = []
        _most(self, _l(value), SETS_MOST, "facts a way or a beat sets")
        for row in map(_d, _l(value)[:SETS_MOST]):
            if later.is_later(row):  # an author's alone (delayed-consequences.md, 4): cut to the rest, it would come at once
                raise Refused("a story's fact comes at once: leave after_days out")
            fact = self.fact(row.get("fact"))
            held = self.held.get(fact)
            written = fact_value(row.get("value", True))
            if held is not None and held.get("value") != written:
                raise Refused(f"it contradicts {fact}, which holds")
            rows.append({"fact": fact, "value": written, **({"told": _read(row.get("told"))} if _s(row.get("told")) else {})})
        return rows


def _most(package: Package, rows: Sequence[Any], most: int, what: str) -> None:
    """A strict package (a director's) is refused where a story's is cut to ``most``."""
    if package.limits.strict and len(rows) > most:
        raise Refused(f"at most {most} {what}")


def fact_value(raw: Any) -> Any:
    if isinstance(raw, (bool, int)) or isinstance(raw, str) and len(raw) <= 60:
        return raw
    raise Refused("a fact's value is true, false, a number or a short word")


def text_of(value: Any, limit: int = 600) -> str:
    return _s(value).strip()[:limit]


def _read(value: Any, limit: int = 600) -> str:
    """A text of the package the player reads as it stands (the quest log, what a way or an ending tells)."""
    return to_the_player(text_of(value, limit))


# A check a model names by its skill ("perception") is the kind of check that skill makes.
_CHECK_NAMED = {"perception": "notice", "insight": "notice", "persuasion": "persuade", "intimidation": "intimidate",
                "deception": "deceive", "stealth": "sneak", "athletics": "climb", "investigation": "search",
                "investigate": "search", "lockpicking": "pick_lock", "lore": "recall_lore", "history": "recall_lore"}


# A way the hero takes by looking on or looking through, which no talking round of somebody is.
_LOOKED_ON = re.compile(r"(?:keep(?: a)? watch|watch|observe|spy|eavesdrop|search|listen in)\b", re.IGNORECASE)


def _condition(package: Package, row: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.checks import CHECK_KINDS

    kind = _CHECK_NAMED.get(_s(row.get("kind")), _s(row.get("kind")))
    if kind in CHECK_KINDS:  # {"kind": "haggle", "subject": "clerk"} is a haggle check made on the clerk
        row = {**row, "kind": "check", "subject": kind, "target": row.get("target") or row.get("subject")}
        kind = "check"
    elif kind == "check":
        row = {**row, "subject": _CHECK_NAMED.get(_s(row.get("subject")), row.get("subject"))}
    if kind not in _CONDITION_KINDS:
        raise Refused(f"no condition of the kind {kind!r}")
    subject = row.get("subject")
    if kind == "reach":
        made: dict[str, Any] = {"reach": package.ref(subject, "place")}
    elif kind in {"talk", "regard"}:
        made = {kind: package.ref(subject, "person")}
    elif kind in {"hold", "give"}:
        made = {kind: package.ref(subject, "item")}
    elif kind == "defeat":
        made = {"defeat": package.ref(subject, "creature"), **({"count": max(1, min(5, int(row.get("count") or 1)))}
                                                             if int(row.get("count") or 1) > 1 else {})}
    elif kind == "companion":
        made = {"companion": package.ref(subject, "person", anyone=True)}
    elif kind == "check":
        if _s(subject) not in CHECK_KINDS:
            raise Refused(f"no check {_s(subject)!r}")
        made = {"check": _s(subject)}
    else:  # fact
        made = {"fact": package.fact(subject, reading=True), "value": fact_value(row.get("value", True))}
    if kind == "talk" and _l(row.get("about")):
        made["about"] = [text_of(word, 60) for word in _l(row.get("about"))[:4] if _s(word)]
    if kind == "give" and _s(row.get("target")):
        made["target"] = package.ref(row.get("target"), "person")
    if kind == "check" and _s(row.get("target")):
        if package.names(row.get("target"), "person"):
            made["target"] = package.ref(row.get("target"), "person")
        elif package.names(row.get("target"), "place"):
            # A check made on a place is made there: the way gains that place's reach (``_reached``).
            made["_at"] = package.ref(row.get("target"), "place")
        elif not any(package.names(row.get("target"), family) for family in ("item", "creature")):
            raise Refused(f"{_s(row.get('target'))!r} is nothing a check is made on")
        # A check made on a thing is matched on its kind alone.
    if kind == "regard":
        made["at_least"] = max(-100, min(100, int(row.get("at_least") or 0)))
    return made


def _reached(conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A way's conditions with a check made on a place held to that place: a way with no ``reach`` gains the check's,
    so "search the cellar" is not met by a search made anywhere. A way that has a reach already keeps it alone (two
    places at once could never hold). The reach added is not counted against ``MAX_CONDITIONS``: it is the check's."""
    places = [condition.pop("_at") for condition in conditions if "_at" in condition]
    if any(condition.get("reach") for condition in conditions):
        return conditions
    conditions.extend({"reach": place} for place in list(dict.fromkeys(places))[:1])
    return conditions


_REVEAL_PARTS = ("link", "title", "premise", "question", "force")  # a thread's throughline parts (main-story.md, 2)
GIVES_MOST = 2
# A way's conditions that are something the hero does on a turn (each its own mechanic), not a state that holds
_EVENT_KINDS = ("talk", "check", "give", "defeat")


def _way_extras(package: Package, way: Mapping[str, Any], conditions: list[dict[str, Any]], *,
                act: bool, earlier: set[str] | None = None) -> dict[str, Any]:
    """A way's two new fields, a story's and an act's alike (main-story.md, 3): ``on_failure`` (``{told, sets}``,
    fired by a failed check of the way's) and ``gives`` (the package's own items, handed over when it is taken); and
    an act's ``reveals`` (the throughline's parts its told line says). A way plans one mechanic: at most one of a
    talk, a check, a gift or a fight: each is its own turn's mechanic, and a way's conditions must all hold on one
    turn (a talk beside a check or a gift for the same person is that one thing already: ``one_act``)."""
    made: dict[str, Any] = {}
    checks = [condition for condition in conditions if condition.get("check")]
    if sum(1 for condition in conditions if any(condition.get(kind) for kind in _EVENT_KINDS)) > 1:
        raise Refused("a way plans one mechanic: at most one talk, check, give or defeat; its other conditions are "
                      "where the hero is, what they hold and what holds")
    failing = _d(way.get("on_failure"))
    if failing:
        if not checks:
            raise Refused("only a way with a check fails forward (on_failure)")
        made["on_failure"] = {**({"told": _read(failing.get("told"))} if _s(failing.get("told")) else {}),
                              **({"sets": package.sets(failing.get("sets"))} if _l(failing.get("sets")) else {})}
    if _l(way.get("gives")):
        own = {entry_id for entry_id, family in package.keys.values() if family == "item"}
        gives = [package.ref(item, "item") for item in _l(way.get("gives"))[:GIVES_MOST]]
        if any(item not in own for item in gives):
            raise Refused("a way gives only the package's own items")
        made["gives"] = list(dict.fromkeys(gives))
    made.update(_way_marks(package, way, conditions, made, earlier=earlier or set()))
    if act and _l(way.get("reveals")):
        parts = [_s(part) for part in _l(way.get("reveals"))]
        if any(part not in _REVEAL_PARTS for part in parts):
            raise Refused(f"a way reveals only {', '.join(_REVEAL_PARTS)}")
        made["reveals"] = list(dict.fromkeys(parts))
    return made


def _way_marks(package: Package, way: Mapping[str, Any], conditions: list[dict[str, Any]], made: Mapping[str, Any],
               *, earlier: set[str]) -> dict[str, Any]:
    """A way's marks (real-people.md, 3), checked by the rule publication uses (``marks_problem``): what it needs of
    the one person it talks to, how much, whether it is arranged or someone of an earlier step sent the hero, its
    item's price, and whom it bears on."""
    marks: dict[str, Any] = {}
    needs = _s(way.get("needs"))
    if needs:
        if needs not in NEEDS:
            raise Refused(f"a way needs one of {', '.join(NEEDS)}")
        marks["needs"] = needs
    weight = way.get("weight")
    if weight is not None:
        if not isinstance(weight, int) or isinstance(weight, bool) or not 2 <= weight <= 5:
            raise Refused("a way's weight is 2 to 5")
        marks["weight"] = weight
    if way.get("arranged") is True:
        marks["arranged"] = True
    if _s(way.get("sent_by")):
        marks["sent_by"] = package.ref(way.get("sent_by"), "person")
    # Only a person asks a price: one on a way that talks to nobody was never asked for (the Hollowmere playtest)
    if way.get("price_copper") is not None and any(_s(condition.get("talk")) for condition in conditions):
        copper = int(way.get("price_copper") or 0)
        if not 1 <= copper <= 100_000:
            raise Refused("a way's price is 1 to 100000 copper")
        marks["price"] = {"gold": copper // 100, "silver": copper // 10 % 10, "copper": copper % 10}
    concerns = _concerns(package, way.get("concerns"), "a way")
    if concerns:
        marks["concerns"] = concerns
    people = {entry_id for entry_id, family in package.keys.values() if family == "person"} | {
        entry_id for entry_id, row in package.entries.items() if _d(row).get("family") == "person"}
    items = {entry_id for entry_id, family in package.keys.values() if family == "item"} | {
        entry_id for entry_id, row in package.entries.items() if _d(row).get("family") == "item"}
    problem = marks_problem({**marks, **({"gives": made["gives"]} if made.get("gives") else {})}, 0, conditions,
                            people=people, items=items, earlier=earlier)
    if problem:
        raise Refused(f"a way's marks: {problem}")
    return marks


def rules_reveal_dropped(rows: Sequence[Any], reveal: Any) -> list[Any]:
    """A reveal stage's way that sets "revealed" true says what the rules do when it is taken: that row is dropped,
    not refused. Set anywhere else, it still is refused (the truth passed off as told early)."""
    try:
        at = int(reveal)
    except (TypeError, ValueError):
        return list(rows)
    def told(row: Any) -> bool:
        return _s(_d(row).get("fact")) == "revealed" and _d(row).get("value", True) is True

    return [{**_d(stage), "ways": [{**_d(way), "sets": [row for row in _l(_d(way).get("sets")) if not told(row)]}
                                   if "sets" in _d(way) else way for way in _l(_d(stage).get("ways"))]}
            if index == at and "ways" in _d(stage) else stage for index, stage in enumerate(rows)]


# What a way asks of the hero; a bond to be won and a companion to have are earned too. A fact alone is not asked.
_DEEDS = ("reach", "talk", "hold", "give", "defeat", "check", "regard", "companion")


def _asks_nothing(conditions: Sequence[Mapping[str, Any]], given: set[str],
                  before: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a way asks nothing done of the hero, so it is taken by itself the moment its stage opens: its
    conditions are facts alone, or beside them only a thing an earlier way handed over (``given``) and the place a
    way of the stage ``before`` left the hero at. Any one way of it, not only a place they all share: whoever took
    that one would have the next step done for them (the Hollowmere playtest: walking into the camp read its board and
    laid the tag beside it, all at once). A way open only to who took another of them isn't theirs."""
    if any(condition.get(kind) and not (kind == "hold" and condition["hold"] in given)
           for condition in conditions for kind in _DEEDS if kind != "reach"):
        return False
    places = {_s(condition["reach"]) for condition in conditions if condition.get("reach")}
    if not places:
        return True
    chosen = {_s(_d(row).get("fact")) for way in before for row in _l(way.get("sets"))}
    asked = {_s(condition["fact"]): condition.get("value", True) for condition in conditions
             if _s(condition.get("fact")) in chosen}
    for way in before:
        left = {_s(_d(row).get("fact")): _d(row).get("value", True) for row in _l(way.get("sets"))}
        if (places <= {_s(row["reach"]) for row in way["all_of"] if row.get("reach")}
                and all(left.get(fact) == value for fact, value in asked.items())):
            return True
    return False


def checked_stages(package: Package, rows: Sequence[Any], *, chapter: int, act: bool = False) -> list[dict[str, Any]]:
    """A chapter's stages as the quest rule reads them: one way, its conditions ``all_of`` beside its ``label``,
    ``told`` and ``sets``; more, ``any_of`` them, each so. ``act``: a story thread's act (main-story.md, 3)."""
    if not MIN_STAGES <= len(rows) <= MAX_STAGES:
        raise Refused(f"a chapter has {MIN_STAGES} to {MAX_STAGES} stages")

    stages = []
    earlier: set[str] = set()  # who the ways of the stages before name: whom a way may say sent the hero
    given: set[str] = set()  # what the ways of the stages before hand over
    before: list[dict[str, Any]] = []  # the ways of the stage before
    for index, stage in enumerate(map(_d, rows)):
        summary = _read(stage.get("summary"), 300)
        ways = [_d(way) for way in _l(stage.get("ways"))]
        fewest, most = package.limits.ways
        if not summary or not fewest <= len(ways) <= most:
            raise Refused(f"each stage has a summary and {fewest} to {most} ways, not c{chapter}s{index + 1}")
        played = []
        named: set[str] = set()
        for way in ways:
            conditions = [_d(row) for row in _l(way.get("conditions"))]
            label = _read(way.get("label"), 80)
            if not label or not 1 <= len(conditions) <= MAX_CONDITIONS:
                raise Refused(f"each way has a label and 1 to {MAX_CONDITIONS} conditions, not one in c{chapter}s{index + 1}")
            made = one_act(way, _reached([_condition(package, row) for row in conditions]))
            if _asks_nothing(made, given, before):
                raise Refused(f"the way {label!r} of c{chapter}s{index + 1} asks nothing done of the hero, so it would "
                              "be taken by itself: give it a talk, a check, a gift, a fight, or a place to go")
            if _LOOKED_ON.match(label) and any(_s(row.get("check")) in TALKED_ROUND for row in made):
                raise Refused(f"the way {label!r} of c{chapter}s{index + 1} is done by looking, not by talking somebody "
                              "round: its check is notice or search, with the place as its target")
            played.append({"all_of": made, "label": label,
                           **({"told": _read(way.get("told"))} if _s(way.get("told")) else {}),
                           **({"sets": package.sets(way.get("sets"))} if _l(way.get("sets")) else {}),
                           **_way_extras(package, way, made, act=act, earlier=set(earlier))})
            named |= people_named(made)
        earlier |= named
        given |= {_s(item) for way in played for item in _l(way.get("gives"))}
        before = played
        step: dict[str, Any] = {"id": f"c{chapter}s{index + 1}", "summary": summary}
        if len(played) == 1:
            step.update(played[0])
        else:
            step["any_of"] = played
        hours = stage.get("deadline_hours")
        if hours is not None:
            if not isinstance(hours, (int, float)) or not 1 <= float(hours) <= 24 * 14:
                raise Refused("a stage's deadline is 1 hour to 14 days")
            step["deadline_hours"] = float(hours)
        stages.append(step)
    return stages


def texts_of(value: Any) -> list[str]:
    return [text for text in texts_in(value) if text]


def refuse_secrets(package: Package, texts: Sequence[str], *, truth: str = "") -> None:
    for text in texts:
        if names_a_secret_here(package.simulation, text, except_secret=package.exempt_secret):
            raise Refused("it names a secret of the world's")
        if truth and names_a_secret(text, [truth]):
            raise Refused("its hidden truth comes out before its reveal")


def _road_order(package: Package, rows: list[dict[str, Any]], ids: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """The new places in an order where each joins a place already there. A road runs both ways, so a road to a
    new place made later is laid from that one; a place none of whose roads reaches the world is left to be refused."""
    roads = {entry_id: [{**_d(road), "to": package.ref(_d(road).get("to"), "place")} for road in _l(row.get("roads"))]
             for row, entry_id in zip(rows, ids)}
    pending, ordered, there = list(zip(rows, ids)), [], set()
    while pending:
        row, entry_id = next(((row, entry_id) for row, entry_id in pending
                              if any(road["to"] not in roads or road["to"] in there for road in roads[entry_id])),
                             pending[0])
        pending.remove((row, entry_id))
        later = [road for road in roads[entry_id] if road["to"] in roads and road["to"] not in there]
        for road in later:  # laid from the later place, back to this one, unless it has that road already
            if not any(back["to"] == entry_id for back in roads[road["to"]]):
                roads[road["to"]].append({**road, "to": entry_id})
        ordered.append(({**row, "roads": [road for road in roads[entry_id] if road not in later]}, entry_id))
        there.add(entry_id)
    return [row for row, _ in ordered], [entry_id for _, entry_id in ordered]


def _found_where_asked(package: Package, raw: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A new person's row with their home at the place the package's ways ask for them, when all of those ways name one
    place and nothing in their day takes them there: the writer gave the camp's foreman a home on the stair below it,
    and no way that has the hero speak with him at the camp could be done (the Hollowmere playtest)."""
    def place(value: Any) -> str:
        return package.ref(value, "place") if package.names(value, "place") else ""

    asked: set[str] = set()
    for way in (_d(way) for stage in _l(raw.get("stages")) for way in _l(_d(stage).get("ways"))):
        conditions = [_d(condition) for condition in _l(way.get("conditions"))]
        if row.get("key") and any(_s(condition.get(part)).rsplit(":", 1)[-1] == row["key"]
                                  for condition in conditions for part in ("subject", "target")):
            asked |= {place(condition.get("subject")) for condition in conditions if condition.get("kind") == "reach"}
    known = {place(row.get("location_id")), *(place(_d(step).get("location_id")) for step in _l(row.get("schedule")))}
    asked.discard("")
    return {**row, "location_id": next(iter(asked))} if len(asked) == 1 and not asked & known else dict(row)


def _not_lying_about(raw: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A new thing's row without the ground it lies on, when a way has somebody ask a price for it: it is theirs. A chit
    one man sold for a gold piece lay at his feet for anyone to pick up (the Hollowmere playtest). It stays where it
    lies when a stage can't be passed without it and the stages before may leave the hero with none."""
    key, sold, sure = _s(row.get("key")), False, False

    def is_it(value: Any) -> bool:
        return bool(key) and _s(value).rsplit(":", 1)[-1] == key

    for stage in map(_d, _l(raw.get("stages"))):
        ways = [_d(way) for way in _l(stage.get("ways"))]
        if ways and not sure and all(any(is_it(condition.get("subject")) for condition in map(_d, _l(way.get("conditions"))))
                                     for way in ways):
            return dict(row)
        giving = [way for way in ways if any(is_it(item) for item in _l(way.get("gives")))]
        sold = sold or any(way.get("price_copper") for way in giving)
        sure = sure or bool(ways) and len(giving) == len(ways)
    return {name: value for name, value in row.items() if name != "location_id"} if sold else dict(row)


def checked_entries(package: Package, raw: Mapping[str, Any]) -> list[InventionAdded]:
    """The package's new places, people, items and creatures, in that order, each checked as an invention is
    (``rules/inventions.py``) against the campaign with the package's earlier entries in it."""
    allowed = package.limits
    limits = {"places": allowed.places, "people": allowed.people, "items": allowed.items, "creatures": allowed.creatures}
    rows = {family: [_d(row) for row in _l(raw.get(family))] for family in limits}
    for family, most in limits.items():
        if len(rows[family]) > most:
            raise Refused(f"at most {most} new {family}")
    ids = {family: [package.new_id(_s(row.get("key")), _s(row.get("name")).strip(),
                                   {"places": "place", "people": "person", "items": "item", "creatures": "creature"}[family])
                    for row in rows[family]] for family in limits}
    rows["places"], ids["places"] = _road_order(package, rows["places"], ids["places"])
    rows["people"] = [_found_where_asked(package, raw, row) for row in rows["people"]]
    laid = {entry_id: _s(row.get("location_id")) for row, entry_id in zip(rows["items"], ids["items"])}
    rows["items"] = [_not_lying_about(raw, row) for row in rows["items"]]
    trial = dict(package.document)
    made: list[InventionAdded] = []
    provenance = {"campaign_id": package.campaign, "source": "game_master", "package": package.quest_id,
                  "turn": _sections.turn_count_of(package.document)}
    stamped = raw.get("profiles") == 1  # written by a writer that gives each new person a profile (real-people.md, 1)
    for family, kind in (("places", "place"), ("people", "person"), ("items", "item"), ("creatures", "creature")):
        for row, entry_id in zip(rows[family], ids[family]):
            simulation = _d(_sections.simulation_state_of(trial))
            name, text = _s(row.get("name")).strip(), text_of(row.get("description"))
            play = {key: value for key, value in row.items() if key not in {"key", "name", "description", "profile"}}
            if kind == "place":
                play["roads"] = [_d(road) for road in _l(play.get("roads"))]  # resolved, in order (_road_order)
                shaped = inventions.place_entry(simulation, name, text, play)
            elif kind == "person":
                play["location_id"] = package.ref(play.get("location_id"), "place")
                play["schedule"] = [{**_d(step), "location_id": package.ref(_d(step).get("location_id"), "place")}
                                    for step in _l(play.get("schedule"))]
                play["knowledge"] = []  # what they know is the package's knowledge, in its four modes
                shaped = inventions.person_entry(simulation, name, text, play)
            elif kind == "item":
                if _s(play.get("location_id")):
                    play["location_id"] = package.ref(play.get("location_id"), "place")
                play.pop("seller_id", None)  # a story's thing lies somewhere; no one sells it
                shaped = inventions.item_entry(simulation, entry_id, name, text, play,
                                              theirs=bool(laid.get(entry_id)) and not play.get("location_id"))
            else:
                shaped = inventions.creature_entry(simulation, entry_id, name, text, play)
            entry, played, why = shaped
            if why:
                raise Refused(why)
            if kind == "person" and (stamped or isinstance(row.get("profile"), Mapping)):
                entry = {**entry, **_new_profile(package, simulation, name, row.get("profile"), required=stamped)}
            change = InventionAdded(entry_id=entry_id, family=kind, name=name, row=entry, play=played,  # type: ignore[arg-type]
                                    provenance=provenance)
            try:
                trial, _ = reduce(trial, [change])
            except ChangeRejected as exc:
                raise Refused(str(exc)) from exc
            made.append(change)
    package.entries = {**package.entries, **{change.entry_id: {**change.row, "family": change.family}
                                             for change in made}}
    return made


def _new_profile(package: Package, simulation: Mapping[str, Any], name: str, raw: Any, *,
                 required: bool) -> dict[str, Any]:
    """A new person's profile (real-people.md, 1), checked as an author's is; a stamped package's person without one
    that stands is refused, an older package's is played at 3."""
    from app.apps.rpg.rules.contracts import secrets_held

    world = _d(_sections.world_model_of(simulation))
    raw = _d(raw)
    # Whom they shield and the favour they want are named as the package names anything: its own keys (a place or a
    # person it adds later, too) or the world's ids, resolved here; the rest of the profile is checked as an author's.
    # A shield naming no one is dropped, not refused (Q-147): the writer names a relative neither the world nor the
    # package has ("her brother"), and the act is worth more than that line of the profile.
    shields, favour, reason = [], "", ""
    try:
        for row in _l(raw.get("shields"))[:12]:  # dropped ones first, then the three a profile keeps
            if (found := _shielded(package, row)) and found not in shields:
                shields.append(found)
        shields = shields[:3]
        if _s(raw.get("favour_item")):
            favour = package.ref(raw.get("favour_item"), "item")
    except Refused as exc:
        reason = str(exc)
    profile: dict[str, Any] = {}
    if not reason:
        profile, reason = checked_profile({**raw, "shields": [], "favour_item": ""}, world,
                                          list(secrets_held(world.get("npcs"))))
    if reason and required:
        raise Refused(f"{name}'s profile: {reason}")
    if reason:
        return {}
    return {"profile": {**profile, **({"shields": list(dict.fromkeys(shields))} if shields else {}),
                        **({"favour_item": favour} if favour else {})}}


def _concerns(package: Package, rows: Any, what: str) -> list[str]:
    """Up to three people, groups or places a way or a fact bears on (real-people.md, 3), by key or the world's id."""
    concerns = []
    for row in _l(rows)[:3]:
        found = next((package.ref(row, family) for family in ("person", "group", "place") if package.names(row, family)), "")
        if not found:
            raise Refused(f"{_s(row)!r} is no person, group or place {what} may concern")
        concerns.append(found)
    return list(dict.fromkeys(concerns))


def _shielded(package: Package, value: Any) -> str:
    """A person, group or place a new person shields, by the package's key or the world's id, or "" for one that
    names nothing of either (dropped, Q-147)."""
    for family in ("person", "group", "place"):
        try:
            return package.ref(value, family)
        except Refused:
            continue
    return ""


def checked_knowledge(package: Package, rows: Sequence[Any], truth: str) -> dict[str, list[dict[str, Any]]]:
    if len(rows) > package.limits.knowledge:
        raise Refused(f"at most {package.limits.knowledge} things people know")
    level = max(1, int(_d(_sections.player_state_of(package.simulation)).get("level") or 1))
    band = budget(package.simulation, level).items["tool"].price_copper
    found: dict[str, list[dict[str, Any]]] = {}
    for index, row in enumerate(map(_d, rows)):
        npc_id = package.ref(row.get("npc"), "person")
        text, shares = text_of(row.get("text")), _s(row.get("shares")) or "freely"
        if not text or shares not in SHARES:
            raise Refused(f"what a person knows has a line and one of {', '.join(SHARES)}")
        fact: dict[str, Any] = {"fact_id": f"story:{package.quest_id}:{index + 1}", "text": text, "shares": shares,
                                "topics": [text_of(topic, 60) for topic in _l(row.get("topics"))[:6] if _s(topic)]
                                or [package.quest_id]}
        if shares == "for_price":
            # A price outside the level's band is brought to its nearest end: a number is no reason to lose a story.
            copper = min(max(int(row.get("price_copper") or 0), band.low), band.high)
            fact["price"] = {"gold": copper // 100, "silver": copper // 10 % 10, "copper": copper % 10}
        if shares == "when_trusted":
            fact["trust_needed"] = max(0, min(100, int(row.get("trust_needed") or 20)))
        if row.get("hook") is True:
            fact["hook"] = True
        weight = row.get("weight")  # how much it is worth to the hero (real-people.md, 2)
        if weight is not None:
            if not isinstance(weight, int) or isinstance(weight, bool) or not 2 <= weight <= 5:
                raise Refused("what a person knows weighs 2 to 5")
            fact["weight"] = weight
        concerns = _concerns(package, row.get("concerns"), "a fact")
        if concerns:
            fact["concerns"] = concerns
        found.setdefault(npc_id, []).append(fact)
    return found


def checked_opposition(package: Package, rows: Sequence[Any]) -> list[GoalAdded]:
    from app.apps.rpg.rules.direction import protected

    if len(rows) > package.limits.goals:
        raise Refused(f"at most {package.limits.goals} goals for the opposition")
    guarded = protected(package.simulation)
    made = []
    for index, row in enumerate(map(_d, rows)):
        npc_id = package.ref(row.get("npc"), "person")
        beats = []
        _most(package, _l(row.get("beats")), package.limits.beats, "beats a goal")
        for number, beat in enumerate(map(_d, _l(row.get("beats"))[:package.limits.beats])):
            played: dict[str, Any] = {"id": f"b{number + 1}", "quest_open": package.quest_id,
                                      "chance": max(0.1, min(1.0, float(beat.get("chance") or 0.5)))}
            if _d(beat.get("when")):
                played["when"] = package.when(beat.get("when"))
            if _l(beat.get("sets")):
                played["sets"] = package.sets(beat.get("sets"))
            if isinstance(beat.get("move"), Mapping):
                if npc_id in guarded:
                    raise Refused("an opposition beat moves a protected person")
                move = _d(beat["move"])
                played["move"] = {"location": package.ref(move.get("location"), "place"),
                                  "activity": text_of(move.get("activity"), 120)}
            if _s(beat.get("rumour")):
                played["rumour"] = text_of(beat.get("rumour"), 300)
            beats.append(played)
        if not beats:
            raise Refused("an opposition goal has beats")
        made.append(GoalAdded(npc_id=npc_id, goal={
            "goal_id": f"story-{slug(package.quest_id)}-{index + 1}", "summary": text_of(row.get("summary"), 300),
            "beats": beats, "hidden": True, "quest_id": package.quest_id}))
    return made


PERCENT_MOST, PRESSURE_MOST = 100, 25  # an act ending's price move, and its pressure move (main-story.md, 2b)


def act_effect(package: Package, effect: Mapping[str, Any]) -> dict[str, Any] | None:
    """An act ending's fact effect of the kinds a story's has not (main-story.md, 2b): a seller's or region's prices,
    a seller who stops trading or gives an offer free, a place's line, a quest closed, a pressure moved. None: not one
    of these."""
    world = _d(_sections.world_model_of(package.simulation))
    providers = _d(world.get("providers"))
    regions = {_s(_d(row).get("region_id")) for row in _d(world.get("locations")).values()} | set(_d(world.get("regions")))
    if isinstance(effect.get("price"), Mapping):
        price = _d(effect["price"])
        percent = int(price.get("percent") or 0)
        where = ({"provider": _s(price.get("provider"))} if _s(price.get("provider")) in providers
                 else {"region": _s(price.get("region"))} if _s(price.get("region")) in regions - {""} else {})
        if not where or not 0 < abs(percent) <= PERCENT_MOST:
            raise Refused(f"a price effect names a seller or region of the world's, and moves at most {PERCENT_MOST}%")
        return {"price": {**where, "percent": percent, **({"why": text_of(price.get("why"), 200)} if _s(price.get("why")) else {})}}
    if isinstance(effect.get("closes"), Mapping) or isinstance(effect.get("waive"), Mapping):
        kind = "closes" if isinstance(effect.get("closes"), Mapping) else "waive"
        row = _d(effect[kind])
        if _s(row.get("provider")) not in providers:
            raise Refused(f"a {kind} effect names a seller of the world's")
        if kind == "closes":
            return {"closes": {"provider": _s(row.get("provider"))}}
        days = row.get("days")
        if days is not None and not (isinstance(days, int) and 1 <= days <= 90):
            raise Refused("a free offer lasts 1 to 90 days")

        if _s(row.get("provider")) in closed_providers(package.simulation):
            raise Refused(f"{_s(row.get('provider'))!r} gives nothing: their place is shut or a ruin")
        return {"waive": {"provider": _s(row.get("provider")), "offer": text_of(row.get("offer"), 60),
                          **({"days": days} if days else {}), **({"why": text_of(row.get("why"), 200)} if _s(row.get("why")) else {})}}
    if isinstance(effect.get("place"), Mapping):
        row = _d(effect["place"])
        line = text_of(row.get("line"), 300)
        if not line:
            raise Refused("a place effect has a line")
        return {"place": {"location": package.ref(row.get("location"), "place"), "line": line}}
    if _s(effect.get("closes_quest")) or isinstance(effect.get("quest"), Mapping):
        closes = _s(effect.get("closes_quest")) or _s(_d(effect.get("quest")).get("closes"))
        opens = _s(_d(effect.get("quest")).get("opens"))
        if opens:
            return {"quest": {"opens": package.ref(opens, "quest")}}
        logged = {_s(_d(row).get("quest_id") or _d(row).get("id")): _s(_d(row).get("status"))
                  for row in _l(_d(_sections.quest_state_of(package.simulation)).get("quests"))}
        if logged.get(closes) in {"active", "inactive", "awaiting_chapter"}:
            raise Refused(f"{closes!r} is one the hero has taken up: it runs to its own end")
        if closes not in logged and closes not in _d(world.get("quests")):
            raise Refused(f"{closes!r} is no quest to close")
        return {"quest": {"closes": closes}}
    if isinstance(effect.get("pressure"), Mapping):
        row = _d(effect["pressure"])
        known = {_s(_d(item).get("pressure_id")) for item in _l(_d(_d(package.simulation.get("causal_world_runtime"))
                                                                     .get("pressure_plan")).get("pressures"))}
        delta = int(row.get("delta") or 0)
        if _s(row.get("id")) not in known or not 0 < abs(delta) <= PRESSURE_MOST:
            raise Refused(f"a pressure effect names a pressure of the world's and moves it by at most {PRESSURE_MOST}")
        return {"pressure": {"id": _s(row.get("id")), "delta": delta}}
    return None


def checked_endings(package: Package, rows: Sequence[Any], *, act: bool = False, personal: bool = False
                    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The endings, tried in order (the last has no ``when``: there is always one), and their fact effects, each
    of which holds when its ending is the one taken. ``act``: a story thread's act, whose endings may also move prices,
    close a seller, give an offer free, add a place's line, close a quest, move a pressure, and set the thread's
    ground (main-story.md, 2b and 4). ``personal``: a member's own story, whose ending may say they stay behind
    (``member``, party.md, 7)."""
    fewest, most = package.limits.endings
    if not fewest <= len(rows) <= most:
        raise Refused(f"a story has {fewest} to {most} endings")
    groups = set(_d(_d(_sections.world_model_of(package.simulation)).get("groups")))
    endings: list[dict[str, Any]] = []
    effects: list[dict[str, Any]] = []
    for index, row in enumerate(map(_d, rows)):
        last = index == len(rows) - 1
        if bool(_d(row.get("when"))) == last:
            raise Refused("every ending but the last has a when; the last has none")
        key = f"e{index + 1}"
        ground = row.get("ground")
        if act and ground is not None and not (isinstance(ground, int) and not isinstance(ground, bool) and 0 <= ground <= 10):
            raise Refused("an ending sets the force's ground from 0 to 10")
        endings.append({"key": key, "title": text_of(row.get("title"), 120) or key,
                        **({"when": package.when(row.get("when"))} if not last else {}),
                        **({"told": _read(row.get("told"))} if _s(row.get("told")) else {}),
                        **({"sets": package.sets(row.get("sets"))} if _l(row.get("sets")) else {}),
                        **({"ground": ground} if act and ground is not None else {}),
                        **({"member": "stays_behind"} if personal and _s(row.get("member")) == "stays_behind" else {})})
        when = {ending_fact(package.quest_id): key}
        _most(package, _l(row.get("effects")), EFFECTS_MOST, "effects an ending")
        for effect in map(_d, _l(row.get("effects"))[:EFFECTS_MOST]):
            if set(effect) >= {"npc", "location"} and set(effect) <= {"npc", "location", "activity"}:
                effect = {"whereabouts": effect}  # a move written without its name
            if isinstance(effect.get("whereabouts"), Mapping):
                moved = _d(effect["whereabouts"])
                effects.append({"when": when, "whereabouts": {
                    "npc": package.ref(moved.get("npc"), "person"), "location": package.ref(moved.get("location"), "place"),
                    "activity": text_of(moved.get("activity"), 120)}})
            elif isinstance(effect.get("standing"), Mapping):
                standing = _d(effect["standing"])
                delta = int(standing.get("delta") or 0)
                if _s(standing.get("group")) not in groups or not 0 < abs(delta) <= STANDING_MOST:
                    raise Refused(f"an ending moves a world's group by at most {STANDING_MOST}")
                effects.append({"when": when, "standing": {"group": _s(standing.get("group")), "delta": delta}})
            elif _s(effect.get("opens")):
                effects.append({"when": when, "quest": {"opens": package.ref(effect.get("opens"), "quest")}})
            elif act and (more := act_effect(package, effect)) is not None:
                effects.append({"when": when, **more})
            else:
                raise Refused("an ending's effect moves a person, a group's standing, or opens a quest")
    return endings, effects


def endings_reachable(quest_id: str, stages: Sequence[Mapping[str, Any]], opposition: Sequence[GoalAdded],
                      endings: Sequence[Mapping[str, Any]]) -> None:
    """Every ending but the last can be taken, in a story of one chapter (a later chapter's stages may set more):
    each story fact its ``when`` reads is set to that value by a way or an opposition beat, and no two of them only by
    different ways of one stage, of which the hero takes one. The engine's own facts (revealed, ending) are set in
    play; a world's fact is the world's to change."""
    origins: dict[tuple[str, Any], set[tuple[int, int] | None]] = {}
    for index, stage in enumerate(stages):
        for number, way in enumerate([stage] if "all_of" in stage else map(_d, _l(stage.get("any_of")))):
            for row in map(_d, _l(way.get("sets"))):
                origins.setdefault((_s(row.get("fact")), row.get("value")), set()).add((index, number))
    for goal in opposition:
        for beat in map(_d, _l(_d(goal.goal).get("beats"))):
            for row in map(_d, _l(beat.get("sets"))):
                origins.setdefault((_s(row.get("fact")), row.get("value")), set()).add(None)
    own, engines = story_fact(quest_id, ""), {revealed_fact(quest_id), ending_fact(quest_id)}
    # A hero's path: one way of each stage (at most MAX_WAYS ** MAX_STAGES of them).
    paths = list(product(*(range(1 if "all_of" in stage else len(_l(stage.get("any_of")))) for stage in stages)))
    for ending in endings[:-1]:
        title, needs = _s(ending.get("title")), []
        for fact, value in _d(ending.get("when")).items():
            if not fact.startswith(own) or fact in engines:
                continue
            setters = origins.get((fact, value))
            if not setters:
                raise Refused(f"ending {title!r} reads {fact.removeprefix(own)}, which nothing in the story sets so")
            needs.append(setters)
        if not any(all(any(origin is None or path[origin[0]] == origin[1] for origin in setters) for setters in needs)
                   for path in paths):
            raise Refused(f"ending {title!r} needs two ways of one stage, and the hero takes one")


def _reward(simulation: Mapping[str, Any], raw: Any) -> dict[str, Any]:
    """What a story pays, within the hero's level's budget."""
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    reward, rewards = _d(raw), budget(simulation, level).quest_reward
    xp, copper = int(reward.get("xp") or 0), int(reward.get("copper") or reward.get("coin") or 0)
    if not rewards.xp.holds(xp) or not rewards.copper.holds(copper):
        raise Refused(f"its reward is outside the level's budget ({rewards.xp.low}-{rewards.xp.high} xp, "
                      f"{rewards.copper.low}-{rewards.copper.high} copper)")
    return {"xp": xp, "currency": Purse.of_copper(copper).model_dump()}


def _lead_quest_id(document: Mapping[str, Any], lead_id: str) -> str:
    """An id that names no part of the story (its changes are seen before it is offered): the lead's revision."""
    revision = _s(lead_id).split(":")[1] if _s(lead_id).count(":") >= 2 else slug(lead_id)
    return f"gm:{campaign_key(document)}:story-{revision}"


def _check_package(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any],
                   raw: Mapping[str, Any]) -> list[StateChange]:
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    title = text_of(raw.get("title"), 120)
    if not title:
        raise Refused("a story has a title")
    quest_id = _lead_quest_id(document, lead_id)
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    if quest_id in logged:
        raise Refused(f"{title!r} is already in the log")
    package = Package(document, quest_id)
    if title.casefold() in {_s(row.get("title")).casefold() for row in package.entries.values() if _s(row.get("title"))}:
        raise Refused(f"{title!r} clashes with an entry the world has")
    truth = text_of(raw.get("truth"))
    if not truth:
        raise Refused("a story has a hidden truth")
    entries = checked_entries(package, raw)
    keeper = package.ref(raw.get("keeper"), "person")
    giver = _s(lead.get("npc_id"))
    personal = _s(lead.get("kind")) == "personal"  # a member's own story (party.md, 7): one chapter, theirs
    chapters = 1 if personal else max(1, min(MAX_CHAPTERS, int(raw.get("chapters") or 1)))
    stages = checked_stages(package, rules_reveal_dropped(_l(raw.get("stages")), raw.get("reveal_stage")), chapter=1)
    reveal = _given_int(raw.get("reveal_stage"), -1)
    if not 0 <= reveal < len(stages):
        raise Refused("a story names the stage that reveals its truth")
    opposition = checked_opposition(package, _l(raw.get("opposition")))
    if not opposition:
        raise Refused("someone works against the hero")
    knowledge = checked_knowledge(package, _l(raw.get("knowledge")), truth)
    endings, effects = checked_endings(package, _l(raw.get("endings")), personal=personal)
    if chapters == 1:
        endings_reachable(quest_id, stages, opposition, endings)
    fail_when = package.when(raw.get("fail_when")) if _d(raw.get("fail_when")) else {}
    reward = _reward(simulation, raw.get("reward"))
    # The truth is told only where it comes out: the reveal stage's ways and the keeper's secret (section 3).
    reveal_tells = {_s(way.get("told")) for way in ([stages[reveal]] if "all_of" in stages[reveal]
                                                    else _l(stages[reveal].get("any_of")))}
    elsewhere = [title, text_of(raw.get("premise")), text_of(raw.get("stakes")),
                 *(text for change in entries for text in texts_of([change.row, change.play])),
                 *(text for index, stage in enumerate(stages)
                   for text in texts_of(stage) if index != reveal or text not in reveal_tells),
                 *texts_of([goal.goal for goal in opposition]), *texts_of(knowledge), *texts_of(endings)]
    refuse_secrets(package, elsewhere, truth=truth)
    refuse_secrets(package, [*reveal_tells, truth])  # no secret of the world's, even where the truth is told
    now = clock(simulation)
    places = list(dict.fromkeys([*(_s(condition.get("reach")) for stage in stages
                                   for way in ([stage] if "all_of" in stage else _l(stage.get("any_of")))
                                   for condition in _l(_d(way).get("all_of")) if _s(_d(condition).get("reach"))),
                                 *(change.entry_id for change in entries if change.family == "place")]))
    names = {entry_id: _s(package.entries.get(entry_id, {}).get("name")) for entry_id in places}
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    row = {"title": title, "objective": stages[0]["summary"], "description": _read(raw.get("premise")),
           "premise": _read(raw.get("premise")), "stakes": _read(raw.get("stakes")), "giver_id": giver,
           "giver_name": _s(_d(people.get(giver)).get("name")), "tier": "side", "story": True, "lead_id": lead_id,
           **({"personal_of": giver} if personal else {}),
           "lead_topic": _s(lead.get("topic")), "added_at_minute": now, "chapter": 1, "chapters": chapters,
           "steps": stages, "reveal_stage": reveal, "keeper_id": keeper, "truth": truth, "endings": endings,
           **({"fail_when": fail_when} if fail_when else {}), "locations": places,
           # By id: what is shown of them is the places of the stages the hero has come to (public_row).
           "place_names": {entry_id: name for entry_id, name in names.items() if name},
           "reward": reward}
    if why := moves.of_package(simulation, "written", moves.moved_by(opposition, effects), needed=needed_by(row)):
        raise Refused(why)
    changes: list[StateChange] = []
    for change in entries:
        if change.family == "person" and change.entry_id == keeper:  # a new keeper's row carries the secret
            change = change.model_copy(update={"row": {**change.row, "secrets": [truth]}})
        changes.append(change)
    if not any(change.entry_id == keeper for change in entries):
        changes.append(SecretAdded(npc_id=keeper, secret=truth, quest_id=quest_id))
    changes += opposition
    changes += [KnowledgeAdded(npc_id=npc_id, facts=facts) for npc_id, facts in knowledge.items()]
    if effects:
        changes.append(FactEffectsAdded(quest_id=quest_id, effects=effects))
    changes.append(QuestAdded(quest_id=quest_id, quest=row))
    changes.append(LeadUsed(lead_id=lead_id, outcome="story", quest_id=quest_id, day=now // MINUTES_PER_DAY))
    limit = allows(simulation, "story")
    if limit:
        raise Refused(limit)
    changes.append(counted(simulation, "story"))  # the package is one of the day's events, not one per entry
    return changes
