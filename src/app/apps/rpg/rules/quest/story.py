"""The game master's stories: quests made from a conversation (docs/rpg/design/dynamic-quests.md). Pure.

A lead (``rules/quest/leads.py``) asks the story job for a package: a short story told as a quest, with its cast, its
places and things, a hidden truth one of its people keeps, its first chapter's stages (each with its ways through),
what its people know, an opposition with goals of its own, and its endings. The model writes it; this module decides
what of it is played. ``fold_story`` checks the package against the world and itself, all or nothing (section 3), and
folds it in as ordinary changes: the new entries (``InventionAdded``, marked as the package's so the world's review
never files them, Q-18), the keeper's secret, the opposition's hidden goals, what people know, the endings' fact
effects, and the quest's full row, ``held``. ``story_turn`` offers a held quest when its giver is with the hero, lets
an untaken offer, an unoffered story and a stale lead lapse, and ends a story whose next chapter never came.
``fold_chapter`` appends a chapter. ``public_row`` is a story quest's row as it may leave the server (section 4).

A story's facts are its own: the package names them shortly (``noticed``) and they are kept as
``quest:<quest id>:<name>``, so a story never decides an outcome the world's author left to the hero.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.foundation.state.changes import (
    FactEffectsAdded,
    FactSet,
    GoalAdded,
    InventionAdded,
    KnowledgeAdded,
    KnowledgeShared,
    LeadUsed,
    QuestAdded,
    QuestChapterAdded,
    QuestOffered,
    QuestStatusChanged,
    SecretAdded,
    SecretRevealed,
    StateChange,
)
from app.apps.rpg.rules import later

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
_LOCAL_FACT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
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
_PUBLIC_KEYS = ("quest_id", "id", "title", "objective", "description", "premise", "status", "giver_id", "offered_by",
                "tier", "story", "archived", "reward", "rewards", "chapter", "accepted_at_minute", "offered_at_minute",
                "ended_at_minute", "awaiting_since_minute", "places", "giver_name", "director", "sealed", "personal_of")


def generation_on(simulation: Mapping[str, Any]) -> bool:
    """Whether the game master may make stories here: on unless the world's author switched it off (Q-21). A
    campaign that does not say reads as on."""
    return _d(_sections.campaign_rules_of(simulation)).get("story_quests") is not False


def story_fact(quest_id: str, name: str) -> str:
    return f"quest:{quest_id}:{name}"


def revealed_fact(quest_id: str) -> str:
    return story_fact(quest_id, "revealed")


def ending_fact(quest_id: str) -> str:
    return story_fact(quest_id, "ending")


def leads(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(key): _d(row) for key, row in _d(_d(_sections.direction_of(simulation)).get("leads")).items()}


def pending_lead(simulation: Mapping[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """The lead a story is to be written from. One of a companion's own waits while they are held
    (stealth-and-intrigue.md, 15)."""
    from app.apps.rpg.rules.party.members import held_members

    held = held_members(simulation)
    return next(((lead_id, row) for lead_id, row in leads(simulation).items() if row.get("status") == "pending"
                 and not (row.get("kind") == "personal" and row.get("npc_id") in held)), None)


def stories_today(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    day = clock(simulation) // MINUTES_PER_DAY
    return int(_d(_d(_sections.direction_of(simulation)).get("stories")).get(str(day)) or 0)


def story_quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests")) if _d(row).get("story") is True]


def _campaign(document: Mapping[str, Any]) -> str:
    manifest = _d(document.get("manifest"))
    return _s(manifest.get("id") or manifest.get("session_id")) or "campaign"


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")[:60]


def _facts_hold(when: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    return bool(when) and all(fact in facts and facts[fact].get("value") == value for fact, value in when.items())


# -- the package's checks --------------------------------------------------------------------------------------

class _Refused(Exception):
    """Why a package (or a chapter) is not played."""


class _Package:
    """A package being checked: the campaign as it stands, the ids its new entries take, and the facts it names."""

    def __init__(self, document: Mapping[str, Any], quest_id: str, limits: Limits = STORY_LIMITS,
                 exempt_secret: str = "") -> None:
        from app.apps.rpg.rules.hero_knowledge import world_entries

        self.limits = limits
        self.exempt_secret = exempt_secret  # an author's own world secret, the story's truth (Q-39)
        self.document = document
        self.simulation = _d(_sections.simulation_state_of(document))
        self.entries = world_entries(self.simulation)
        self.quest_id = quest_id
        self.campaign = _campaign(document)
        self.keys: dict[str, tuple[str, str]] = {}  # a new entry's key in the package: (its id, its family)
        self.held = {str(fact): _d(row) for fact, row in _d(_sections.world_facts_of(self.simulation)).items()}

    def new_id(self, key: str, name: str, family: str) -> str:
        from app.apps.rpg.rules.inventions import _known_names

        if not key or not name or len(name) > 120:
            raise _Refused(f"a new {family} needs a key and a name")
        entry_id = f"gm:{self.campaign}:{_slug(name)}"
        taken = {entry_id for entry_id, _ in self.keys.values()}
        if key in self.keys or entry_id in taken or entry_id in self.entries \
                or entry_id in _d(_d(_sections.lore_layer_of(self.simulation)).get("entries")):
            raise _Refused(f"{name!r} is not new, or not unique in the package")
        if name.casefold() in _known_names(self.simulation):
            raise _Refused(f"{name!r} clashes with an entry the world has")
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
                raise _Refused(f"{name!r} is no {family}")
            return entry_id
        row = self.entries.get(name)
        if row is None or row.get("hidden") is True or row.get("secret") is True or row.get("family") != family:
            raise _Refused(f"{name!r} is no {family} of the world's or the package's")
        return name

    def names(self, value: Any, family: str) -> bool:
        """Whether ``value`` is an id or key :meth:`ref` takes for ``family``."""
        try:
            self.ref(value, family)
        except _Refused:
            return False
        return True

    def fact(self, name: Any, *, reading: bool = False) -> str:
        """A story fact's id; reading (a ``fact`` condition, a ``when``), a fact the world holds may be named too."""
        raw = _s(name)
        if reading and raw in self.held:
            return raw
        if not _LOCAL_FACT.match(raw):
            raise _Refused(f"{raw!r} is no fact name of the story's")
        if not reading and raw in _ENGINE_FACTS:
            raise _Refused(f"{raw!r} is the rules' own fact of a story: the truth told, the ending reached")
        return story_fact(self.quest_id, raw)

    def when(self, value: Any) -> dict[str, Any]:
        return {self.fact(fact, reading=True): _value(raw) for fact, raw in _d(value).items()}

    def sets(self, value: Any) -> list[dict[str, Any]]:
        rows = []
        _most(self, _l(value), SETS_MOST, "facts a way or a beat sets")
        for row in map(_d, _l(value)[:SETS_MOST]):
            if later.is_later(row):  # an author's alone (delayed-consequences.md, 4): cut to the rest, it would come at once
                raise _Refused("a story's fact comes at once: leave after_days out")
            fact = self.fact(row.get("fact"))
            held = self.held.get(fact)
            written = _value(row.get("value", True))
            if held is not None and held.get("value") != written:
                raise _Refused(f"it contradicts {fact}, which holds")
            rows.append({"fact": fact, "value": written, **({"told": _text(row.get("told"))} if _s(row.get("told")) else {})})
        return rows


def _most(package: _Package, rows: Sequence[Any], most: int, what: str) -> None:
    """A strict package (a director's) is refused where a story's is cut to ``most``."""
    if package.limits.strict and len(rows) > most:
        raise _Refused(f"at most {most} {what}")


def _value(raw: Any) -> Any:
    if isinstance(raw, (bool, int)) or isinstance(raw, str) and len(raw) <= 60:
        return raw
    raise _Refused("a fact's value is true, false, a number or a short word")


def _text(value: Any, limit: int = 600) -> str:
    return _s(value).strip()[:limit]


# A check a model names by its skill ("perception") is the kind of check that skill makes.
_CHECK_NAMED = {"perception": "notice", "insight": "notice", "persuasion": "persuade", "intimidation": "intimidate",
                "deception": "deceive", "stealth": "sneak", "athletics": "climb", "investigation": "search",
                "investigate": "search", "lockpicking": "pick_lock", "lore": "recall_lore", "history": "recall_lore"}


def _condition(package: _Package, row: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.checks import CHECK_KINDS

    kind = _CHECK_NAMED.get(_s(row.get("kind")), _s(row.get("kind")))
    if kind in CHECK_KINDS:  # {"kind": "haggle", "subject": "clerk"} is a haggle check made on the clerk
        row = {**row, "kind": "check", "subject": kind, "target": row.get("target") or row.get("subject")}
        kind = "check"
    elif kind == "check":
        row = {**row, "subject": _CHECK_NAMED.get(_s(row.get("subject")), row.get("subject"))}
    if kind not in _CONDITION_KINDS:
        raise _Refused(f"no condition of the kind {kind!r}")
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
            raise _Refused(f"no check {_s(subject)!r}")
        made = {"check": _s(subject)}
    else:  # fact
        made = {"fact": package.fact(subject, reading=True), "value": _value(row.get("value", True))}
    if kind == "talk" and _l(row.get("about")):
        made["about"] = [_text(word, 60) for word in _l(row.get("about"))[:4] if _s(word)]
    if kind == "give" and _s(row.get("target")):
        made["target"] = package.ref(row.get("target"), "person")
    if kind == "check" and _s(row.get("target")):
        if package.names(row.get("target"), "person"):
            made["target"] = package.ref(row.get("target"), "person")
        elif package.names(row.get("target"), "place"):
            # A check made on a place is made there: the way gains that place's reach (``_reached``).
            made["_at"] = package.ref(row.get("target"), "place")
        elif not any(package.names(row.get("target"), family) for family in ("item", "creature")):
            raise _Refused(f"{_s(row.get('target'))!r} is nothing a check is made on")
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


def _way_extras(package: _Package, way: Mapping[str, Any], conditions: list[dict[str, Any]], *,
                act: bool, earlier: set[str] | None = None) -> dict[str, Any]:
    """A way's two new fields, a story's and an act's alike (main-story.md, 3): ``on_failure`` (``{told, sets}``,
    fired by a failed check of the way's) and ``gives`` (the package's own items, handed over when it is taken); and
    an act's ``reveals`` (the throughline's parts its told line says). An act's way plans one mechanic: never a
    ``talk`` beside a check (a persuade reading plans a check, not a talk), and at most one of a talk, a check, a gift
    or a fight at all: each is its own turn's mechanic, and a way's conditions must all hold on one turn."""
    made: dict[str, Any] = {}
    checks = [condition for condition in conditions if condition.get("check")]
    if act and checks and any(condition.get("talk") for condition in conditions):
        raise _Refused("a way plans one mechanic: a check aimed at a person names them as its target, beside no talk")
    if act and sum(1 for condition in conditions if any(condition.get(kind) for kind in _EVENT_KINDS)) > 1:
        raise _Refused("a way plans one mechanic: at most one talk, check, give or defeat; its other conditions are "
                       "where the hero is, what they hold and what holds")
    failing = _d(way.get("on_failure"))
    if failing:
        if not checks:
            raise _Refused("only a way with a check fails forward (on_failure)")
        made["on_failure"] = {**({"told": _text(failing.get("told"))} if _s(failing.get("told")) else {}),
                              **({"sets": package.sets(failing.get("sets"))} if _l(failing.get("sets")) else {})}
    if _l(way.get("gives")):
        own = {entry_id for entry_id, family in package.keys.values() if family == "item"}
        gives = [package.ref(item, "item") for item in _l(way.get("gives"))[:GIVES_MOST]]
        if any(item not in own for item in gives):
            raise _Refused("a way gives only the package's own items")
        made["gives"] = list(dict.fromkeys(gives))
    made.update(_way_marks(package, way, conditions, made, earlier=earlier or set()))
    if act and _l(way.get("reveals")):
        parts = [_s(part) for part in _l(way.get("reveals"))]
        if any(part not in _REVEAL_PARTS for part in parts):
            raise _Refused(f"a way reveals only {', '.join(_REVEAL_PARTS)}")
        made["reveals"] = list(dict.fromkeys(parts))
    return made


def _way_marks(package: _Package, way: Mapping[str, Any], conditions: list[dict[str, Any]], made: Mapping[str, Any],
               *, earlier: set[str]) -> dict[str, Any]:
    """A way's marks (real-people.md, 3), checked by the rule publication uses (``marks_problem``): what it needs of
    the one person it talks to, how much, whether it is arranged or someone of an earlier step sent the hero, its
    item's price, and whom it bears on."""
    from app.apps.rpg.rules.quest.marks import NEEDS, marks_problem

    marks: dict[str, Any] = {}
    needs = _s(way.get("needs"))
    if needs:
        if needs not in NEEDS:
            raise _Refused(f"a way needs one of {', '.join(NEEDS)}")
        marks["needs"] = needs
    weight = way.get("weight")
    if weight is not None:
        if not isinstance(weight, int) or isinstance(weight, bool) or not 2 <= weight <= 5:
            raise _Refused("a way's weight is 2 to 5")
        marks["weight"] = weight
    if way.get("arranged") is True:
        marks["arranged"] = True
    if _s(way.get("sent_by")):
        marks["sent_by"] = package.ref(way.get("sent_by"), "person")
    if way.get("price_copper") is not None:
        copper = int(way.get("price_copper") or 0)
        if not 1 <= copper <= 100_000:
            raise _Refused("a way's price is 1 to 100000 copper")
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
        raise _Refused(f"a way's marks: {problem}")
    return marks


def _rules_reveal_dropped(rows: Sequence[Any], reveal: Any) -> list[Any]:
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


def _stages(package: _Package, rows: Sequence[Any], *, chapter: int, act: bool = False) -> list[dict[str, Any]]:
    """A chapter's stages as the quest rule reads them: one way, its conditions ``all_of`` beside its ``label``,
    ``told`` and ``sets``; more, ``any_of`` them, each so. ``act``: a story thread's act (main-story.md, 3)."""
    if not MIN_STAGES <= len(rows) <= MAX_STAGES:
        raise _Refused(f"a chapter has {MIN_STAGES} to {MAX_STAGES} stages")
    from app.apps.rpg.rules.quest.marks import people_named

    stages = []
    earlier: set[str] = set()  # who the ways of the stages before name: whom a way may say sent the hero
    for index, stage in enumerate(map(_d, rows)):
        summary = _text(stage.get("summary"), 300)
        ways = [_d(way) for way in _l(stage.get("ways"))]
        fewest, most = package.limits.ways
        if not summary or not fewest <= len(ways) <= most:
            raise _Refused(f"each stage has a summary and {fewest} to {most} ways, not c{chapter}s{index + 1}")
        played = []
        named: set[str] = set()
        for way in ways:
            conditions = [_d(row) for row in _l(way.get("conditions"))]
            label = _text(way.get("label"), 80)
            if not label or not 1 <= len(conditions) <= MAX_CONDITIONS:
                raise _Refused(f"each way has a label and 1 to {MAX_CONDITIONS} conditions, not one in c{chapter}s{index + 1}")
            made = _reached([_condition(package, row) for row in conditions])
            played.append({"all_of": made, "label": label,
                           **({"told": _text(way.get("told"))} if _s(way.get("told")) else {}),
                           **({"sets": package.sets(way.get("sets"))} if _l(way.get("sets")) else {}),
                           **_way_extras(package, way, made, act=act, earlier=set(earlier))})
            named |= people_named(made)
        earlier |= named
        step: dict[str, Any] = {"id": f"c{chapter}s{index + 1}", "summary": summary}
        if len(played) == 1:
            step.update(played[0])
        else:
            step["any_of"] = played
        hours = stage.get("deadline_hours")
        if hours is not None:
            if not isinstance(hours, (int, float)) or not 1 <= float(hours) <= 24 * 14:
                raise _Refused("a stage's deadline is 1 hour to 14 days")
            step["deadline_hours"] = float(hours)
        stages.append(step)
    return stages


def _texts(value: Any) -> list[str]:
    from app.apps.rpg.rules.inventions import _flat

    return [text for text in _flat(value) if text]


def _secret_free(package: _Package, texts: Sequence[str], *, truth: str = "") -> None:
    from app.apps.rpg.rules.consequences import names_a_secret_here
    from app.apps.rpg.rules.secrets import names_a_secret

    for text in texts:
        if names_a_secret_here(package.simulation, text, except_secret=package.exempt_secret):
            raise _Refused("it names a secret of the world's")
        if truth and names_a_secret(text, [truth]):
            raise _Refused("its hidden truth comes out before its reveal")


def _road_order(package: _Package, rows: list[dict[str, Any]], ids: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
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


def _entries(package: _Package, raw: Mapping[str, Any]) -> list[InventionAdded]:
    """The package's new places, people, items and creatures, in that order, each checked as an invention is
    (``rules/inventions.py``) against the campaign with the package's earlier entries in it."""
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
    from app.apps.rpg.rules import inventions

    allowed = package.limits
    limits = {"places": allowed.places, "people": allowed.people, "items": allowed.items, "creatures": allowed.creatures}
    rows = {family: [_d(row) for row in _l(raw.get(family))] for family in limits}
    for family, most in limits.items():
        if len(rows[family]) > most:
            raise _Refused(f"at most {most} new {family}")
    ids = {family: [package.new_id(_s(row.get("key")), _s(row.get("name")).strip(),
                                   {"places": "place", "people": "person", "items": "item", "creatures": "creature"}[family])
                    for row in rows[family]] for family in limits}
    rows["places"], ids["places"] = _road_order(package, rows["places"], ids["places"])
    trial = dict(package.document)
    made: list[InventionAdded] = []
    provenance = {"campaign_id": package.campaign, "source": "game_master", "package": package.quest_id,
                  "turn": _sections.turn_count_of(package.document)}
    stamped = raw.get("profiles") == 1  # written by a writer that gives each new person a profile (real-people.md, 1)
    for family, kind in (("places", "place"), ("people", "person"), ("items", "item"), ("creatures", "creature")):
        for row, entry_id in zip(rows[family], ids[family]):
            simulation = _d(_sections.simulation_state_of(trial))
            name, text = _s(row.get("name")).strip(), _text(row.get("description"))
            play = {key: value for key, value in row.items() if key not in {"key", "name", "description", "profile"}}
            if kind == "place":
                play["roads"] = [_d(road) for road in _l(play.get("roads"))]  # resolved, in order (_road_order)
                shaped = inventions._place(simulation, name, text, play)
            elif kind == "person":
                play["location_id"] = package.ref(play.get("location_id"), "place")
                play["schedule"] = [{**_d(step), "location_id": package.ref(_d(step).get("location_id"), "place")}
                                    for step in _l(play.get("schedule"))]
                play["knowledge"] = []  # what they know is the package's knowledge, in its four modes
                shaped = inventions._person(simulation, name, text, play)
            elif kind == "item":
                if _s(play.get("location_id")):
                    play["location_id"] = package.ref(play.get("location_id"), "place")
                play.pop("seller_id", None)  # a story's thing lies somewhere; no one sells it
                shaped = inventions._item(simulation, entry_id, name, text, play)
            else:
                shaped = inventions._creature(simulation, entry_id, name, text, play)
            entry, played, why = shaped
            if why:
                raise _Refused(why)
            if kind == "person" and (stamped or isinstance(row.get("profile"), Mapping)):
                entry = {**entry, **_new_profile(package, simulation, name, row.get("profile"), required=stamped)}
            change = InventionAdded(entry_id=entry_id, family=kind, name=name, row=entry, play=played,  # type: ignore[arg-type]
                                    provenance=provenance)
            try:
                trial, _ = reduce(trial, [change])
            except ChangeRejected as exc:
                raise _Refused(str(exc)) from exc
            made.append(change)
    package.entries = {**package.entries, **{change.entry_id: {**change.row, "family": change.family}
                                             for change in made}}
    return made


def _new_profile(package: _Package, simulation: Mapping[str, Any], name: str, raw: Any, *,
                 required: bool) -> dict[str, Any]:
    """A new person's profile (real-people.md, 1), checked as an author's is; a stamped package's person without one
    that stands is refused, an older package's is played at 3."""
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.dialogue.profiles import checked_profile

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
    except _Refused as exc:
        reason = str(exc)
    profile: dict[str, Any] = {}
    if not reason:
        profile, reason = checked_profile({**raw, "shields": [], "favour_item": ""}, world,
                                          list(secrets_held(world.get("npcs"))))
    if reason and required:
        raise _Refused(f"{name}'s profile: {reason}")
    if reason:
        return {}
    return {"profile": {**profile, **({"shields": list(dict.fromkeys(shields))} if shields else {}),
                        **({"favour_item": favour} if favour else {})}}


def _concerns(package: _Package, rows: Any, what: str) -> list[str]:
    """Up to three people, groups or places a way or a fact bears on (real-people.md, 3), by key or the world's id."""
    concerns = []
    for row in _l(rows)[:3]:
        found = next((package.ref(row, family) for family in ("person", "group", "place") if package.names(row, family)), "")
        if not found:
            raise _Refused(f"{_s(row)!r} is no person, group or place {what} may concern")
        concerns.append(found)
    return list(dict.fromkeys(concerns))


def _shielded(package: _Package, value: Any) -> str:
    """A person, group or place a new person shields, by the package's key or the world's id, or "" for one that
    names nothing of either (dropped, Q-147)."""
    for family in ("person", "group", "place"):
        try:
            return package.ref(value, family)
        except _Refused:
            continue
    return ""


def _knowledge(package: _Package, rows: Sequence[Any], truth: str) -> dict[str, list[dict[str, Any]]]:
    from app.apps.rpg.rules.budgets import budget

    if len(rows) > package.limits.knowledge:
        raise _Refused(f"at most {package.limits.knowledge} things people know")
    level = max(1, int(_d(_sections.player_state_of(package.simulation)).get("level") or 1))
    band = budget(package.simulation, level).items["tool"].price_copper
    found: dict[str, list[dict[str, Any]]] = {}
    for index, row in enumerate(map(_d, rows)):
        npc_id = package.ref(row.get("npc"), "person")
        text, shares = _text(row.get("text")), _s(row.get("shares")) or "freely"
        if not text or shares not in SHARES:
            raise _Refused(f"what a person knows has a line and one of {', '.join(SHARES)}")
        fact: dict[str, Any] = {"fact_id": f"story:{package.quest_id}:{index + 1}", "text": text, "shares": shares,
                                "topics": [_text(topic, 60) for topic in _l(row.get("topics"))[:6] if _s(topic)]
                                or [package.quest_id]}
        if shares == "for_price":
            copper = int(row.get("price_copper") or 0)
            if not band.holds(copper):
                raise _Refused(f"a price for what someone knows is {band.low}-{band.high} copper")
            fact["price"] = {"gold": copper // 100, "silver": copper // 10 % 10, "copper": copper % 10}
        if shares == "when_trusted":
            fact["trust_needed"] = max(0, min(100, int(row.get("trust_needed") or 20)))
        if row.get("hook") is True:
            fact["hook"] = True
        weight = row.get("weight")  # how much it is worth to the hero (real-people.md, 2)
        if weight is not None:
            if not isinstance(weight, int) or isinstance(weight, bool) or not 2 <= weight <= 5:
                raise _Refused("what a person knows weighs 2 to 5")
            fact["weight"] = weight
        concerns = _concerns(package, row.get("concerns"), "a fact")
        if concerns:
            fact["concerns"] = concerns
        found.setdefault(npc_id, []).append(fact)
    return found


def _opposition(package: _Package, rows: Sequence[Any]) -> list[GoalAdded]:
    from app.apps.rpg.rules.direction import protected

    if len(rows) > package.limits.goals:
        raise _Refused(f"at most {package.limits.goals} goals for the opposition")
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
                    raise _Refused("an opposition beat moves a protected person")
                move = _d(beat["move"])
                played["move"] = {"location": package.ref(move.get("location"), "place"),
                                  "activity": _text(move.get("activity"), 120)}
            if _s(beat.get("rumour")):
                played["rumour"] = _text(beat.get("rumour"), 300)
            beats.append(played)
        if not beats:
            raise _Refused("an opposition goal has beats")
        made.append(GoalAdded(npc_id=npc_id, goal={
            "goal_id": f"story-{_slug(package.quest_id)}-{index + 1}", "summary": _text(row.get("summary"), 300),
            "beats": beats, "hidden": True, "quest_id": package.quest_id}))
    return made


PERCENT_MOST, PRESSURE_MOST = 100, 25  # an act ending's price move, and its pressure move (main-story.md, 2b)


def _act_effect(package: _Package, effect: Mapping[str, Any]) -> dict[str, Any] | None:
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
            raise _Refused(f"a price effect names a seller or region of the world's, and moves at most {PERCENT_MOST}%")
        return {"price": {**where, "percent": percent, **({"why": _text(price.get("why"), 200)} if _s(price.get("why")) else {})}}
    if isinstance(effect.get("closes"), Mapping) or isinstance(effect.get("waive"), Mapping):
        kind = "closes" if isinstance(effect.get("closes"), Mapping) else "waive"
        row = _d(effect[kind])
        if _s(row.get("provider")) not in providers:
            raise _Refused(f"a {kind} effect names a seller of the world's")
        if kind == "closes":
            return {"closes": {"provider": _s(row.get("provider"))}}
        days = row.get("days")
        if days is not None and not (isinstance(days, int) and 1 <= days <= 90):
            raise _Refused("a free offer lasts 1 to 90 days")
        return {"waive": {"provider": _s(row.get("provider")), "offer": _text(row.get("offer"), 60),
                          **({"days": days} if days else {}), **({"why": _text(row.get("why"), 200)} if _s(row.get("why")) else {})}}
    if isinstance(effect.get("place"), Mapping):
        row = _d(effect["place"])
        line = _text(row.get("line"), 300)
        if not line:
            raise _Refused("a place effect has a line")
        return {"place": {"location": package.ref(row.get("location"), "place"), "line": line}}
    if _s(effect.get("closes_quest")) or isinstance(effect.get("quest"), Mapping):
        closes = _s(effect.get("closes_quest")) or _s(_d(effect.get("quest")).get("closes"))
        opens = _s(_d(effect.get("quest")).get("opens"))
        if opens:
            return {"quest": {"opens": package.ref(opens, "quest")}}
        logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(package.simulation)).get("quests"))}
        if closes not in logged and closes not in _d(world.get("quests")):
            raise _Refused(f"{closes!r} is no quest to close")
        return {"quest": {"closes": closes}}
    if isinstance(effect.get("pressure"), Mapping):
        row = _d(effect["pressure"])
        known = {_s(_d(item).get("pressure_id")) for item in _l(_d(_d(package.simulation.get("causal_world_runtime"))
                                                                     .get("pressure_plan")).get("pressures"))}
        delta = int(row.get("delta") or 0)
        if _s(row.get("id")) not in known or not 0 < abs(delta) <= PRESSURE_MOST:
            raise _Refused(f"a pressure effect names a pressure of the world's and moves it by at most {PRESSURE_MOST}")
        return {"pressure": {"id": _s(row.get("id")), "delta": delta}}
    return None


def _endings(package: _Package, rows: Sequence[Any], *, act: bool = False, personal: bool = False
             ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The endings, tried in order (the last has no ``when``: there is always one), and their fact effects, each
    of which holds when its ending is the one taken. ``act``: a story thread's act, whose endings may also move prices,
    close a seller, give an offer free, add a place's line, close a quest, move a pressure, and set the thread's
    ground (main-story.md, 2b and 4). ``personal``: a member's own story, whose ending may say they stay behind
    (``member``, party.md, 7)."""
    fewest, most = package.limits.endings
    if not fewest <= len(rows) <= most:
        raise _Refused(f"a story has {fewest} to {most} endings")
    groups = set(_d(_d(_sections.world_model_of(package.simulation)).get("groups")))
    endings, effects = [], []
    for index, row in enumerate(map(_d, rows)):
        last = index == len(rows) - 1
        if bool(_d(row.get("when"))) == last:
            raise _Refused("every ending but the last has a when; the last has none")
        key = f"e{index + 1}"
        ground = row.get("ground")
        if act and ground is not None and not (isinstance(ground, int) and not isinstance(ground, bool) and 0 <= ground <= 10):
            raise _Refused("an ending sets the force's ground from 0 to 10")
        endings.append({"key": key, "title": _text(row.get("title"), 120) or key,
                        **({"when": package.when(row.get("when"))} if not last else {}),
                        **({"told": _text(row.get("told"))} if _s(row.get("told")) else {}),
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
                    "activity": _text(moved.get("activity"), 120)}})
            elif isinstance(effect.get("standing"), Mapping):
                standing = _d(effect["standing"])
                delta = int(standing.get("delta") or 0)
                if _s(standing.get("group")) not in groups or not 0 < abs(delta) <= STANDING_MOST:
                    raise _Refused(f"an ending moves a world's group by at most {STANDING_MOST}")
                effects.append({"when": when, "standing": {"group": _s(standing.get("group")), "delta": delta}})
            elif _s(effect.get("opens")):
                effects.append({"when": when, "quest": {"opens": package.ref(effect.get("opens"), "quest")}})
            elif act and (more := _act_effect(package, effect)) is not None:
                effects.append({"when": when, **more})
            else:
                raise _Refused("an ending's effect moves a person, a group's standing, or opens a quest")
    return endings, effects


def _endings_reachable(quest_id: str, stages: Sequence[Mapping[str, Any]], opposition: Sequence[GoalAdded],
                       endings: Sequence[Mapping[str, Any]]) -> None:
    """Every ending but the last can be taken, in a story of one chapter (a later chapter's stages may set more):
    each story fact its ``when`` reads is set to that value by a way or an opposition beat, and no two of them only by
    different ways of one stage, of which the hero takes one. The engine's own facts (revealed, ending) are set in
    play; a world's fact is the world's to change."""
    from itertools import product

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
                raise _Refused(f"ending {title!r} reads {fact.removeprefix(own)}, which nothing in the story sets so")
            needs.append(setters)
        if not any(all(any(origin is None or path[origin[0]] == origin[1] for origin in setters) for setters in needs)
                   for path in paths):
            raise _Refused(f"ending {title!r} needs two ways of one stage, and the hero takes one")


def _check_package(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any],
                   raw: Mapping[str, Any]) -> list[StateChange]:
    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.direction import allows, counted
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    title = _text(raw.get("title"), 120)
    if not title:
        raise _Refused("a story has a title")
    # An id that names no part of the story (its changes are seen before it is offered): the lead's revision.
    revision = _s(lead_id).split(":")[1] if _s(lead_id).count(":") >= 2 else _slug(lead_id)
    quest_id = f"gm:{_campaign(document)}:story-{revision}"
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    if quest_id in logged:
        raise _Refused(f"{title!r} is already in the log")
    package = _Package(document, quest_id)
    if title.casefold() in {_s(row.get("title")).casefold() for row in package.entries.values() if _s(row.get("title"))}:
        raise _Refused(f"{title!r} clashes with an entry the world has")
    truth = _text(raw.get("truth"))
    if not truth:
        raise _Refused("a story has a hidden truth")
    entries = _entries(package, raw)
    keeper = package.ref(raw.get("keeper"), "person")
    giver = _s(lead.get("npc_id"))
    personal = _s(lead.get("kind")) == "personal"  # a member's own story (party.md, 7): one chapter, theirs
    chapters = 1 if personal else max(1, min(MAX_CHAPTERS, int(raw.get("chapters") or 1)))
    stages = _stages(package, _rules_reveal_dropped(_l(raw.get("stages")), raw.get("reveal_stage")), chapter=1)
    reveal = int(raw.get("reveal_stage") if raw.get("reveal_stage") is not None else -1)
    if not 0 <= reveal < len(stages):
        raise _Refused("a story names the stage that reveals its truth")
    opposition = _opposition(package, _l(raw.get("opposition")))
    if not opposition:
        raise _Refused("someone works against the hero")
    knowledge = _knowledge(package, _l(raw.get("knowledge")), truth)
    endings, effects = _endings(package, _l(raw.get("endings")), personal=personal)
    if chapters == 1:
        _endings_reachable(quest_id, stages, opposition, endings)
    fail_when = package.when(raw.get("fail_when")) if _d(raw.get("fail_when")) else {}
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    reward, rewards = _d(raw.get("reward")), budget(simulation, level).quest_reward
    xp, copper = int(reward.get("xp") or 0), int(reward.get("copper") or 0)
    if not rewards.xp.holds(xp) or not rewards.copper.holds(copper):
        raise _Refused(f"its reward is outside the level's budget ({rewards.xp.low}-{rewards.xp.high} xp, "
                       f"{rewards.copper.low}-{rewards.copper.high} copper)")
    # The truth is told only where it comes out: the reveal stage's ways and the keeper's secret (section 3).
    reveal_tells = {_s(way.get("told")) for way in ([stages[reveal]] if "all_of" in stages[reveal]
                                                    else _l(stages[reveal].get("any_of")))}
    elsewhere = [title, _text(raw.get("premise")), _text(raw.get("stakes")),
                 *(text for change in entries for text in _texts([change.row, change.play])),
                 *(text for index, stage in enumerate(stages)
                   for text in _texts(stage) if index != reveal or text not in reveal_tells),
                 *_texts([goal.goal for goal in opposition]), *_texts(knowledge), *_texts(endings)]
    _secret_free(package, elsewhere, truth=truth)
    _secret_free(package, [*reveal_tells, truth])  # no secret of the world's, even where the truth is told
    now = clock(simulation)
    places = list(dict.fromkeys([*(_s(condition.get("reach")) for stage in stages
                                   for way in ([stage] if "all_of" in stage else _l(stage.get("any_of")))
                                   for condition in _l(_d(way).get("all_of")) if _s(_d(condition).get("reach"))),
                                 *(change.entry_id for change in entries if change.family == "place")]))
    names = {entry_id: _s(package.entries.get(entry_id, {}).get("name")) for entry_id in places}
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    row = {"title": title, "objective": stages[0]["summary"], "description": _text(raw.get("premise")),
           "premise": _text(raw.get("premise")), "stakes": _text(raw.get("stakes")), "giver_id": giver,
           "giver_name": _s(_d(people.get(giver)).get("name")), "tier": "side", "story": True, "lead_id": lead_id,
           **({"personal_of": giver} if personal else {}),
           "lead_topic": _s(lead.get("topic")), "added_at_minute": now, "chapter": 1, "chapters": chapters,
           "steps": stages, "reveal_stage": reveal, "keeper_id": keeper, "truth": truth, "endings": endings,
           **({"fail_when": fail_when} if fail_when else {}), "locations": places,
           # By id: what is shown of them is the places of the stages the hero has come to (public_row).
           "place_names": {entry_id: name for entry_id, name in names.items() if name},
           "reward": {"xp": xp, "currency": Purse.of_copper(copper).model_dump()}}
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
        raise _Refused(limit)
    changes.append(counted(simulation, "story"))  # the package is one of the day's events, not one per entry
    return changes


def fold_story(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A story the job wrote for a lead (``gm_story``), checked and folded in all or nothing, or refused; a failed
    job's record only uses the lead up (section 1)."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused

    simulation = _d(_sections.simulation_state_of(document))
    lead_id = _s(payload.get("lead_id"))
    lead = leads(simulation).get(lead_id)
    if lead is None or lead.get("status") != "pending":
        return refused("its lead is not noted, or already used")  # an undone lead turn, or a second package
    if payload.get("failed") is True:
        return Folded([LeadUsed(lead_id=lead_id, outcome="failed")])
    if not generation_on(simulation):
        return refused("the world's author switched the game master's stories off")
    if stories_today(simulation) >= STORIES_PER_DAY:
        return refused("the day's new story is made already")
    try:
        changes = _check_package(document, lead_id, lead, _d(payload.get("package")))
        weave = _s(payload.get("weave"))  # asked to tie into a story thread: the thread's rule judges it (main-story.md, 5)
        if weave:
            from app.apps.rpg.rules.arc.growth import weave_free

            weave = weave if weave_free(simulation, weave, changes) else ""
        if weave:
            changes = [change.model_copy(update={"quest": {**change.quest, "weave": weave}})
                       if isinstance(change, QuestAdded) else change for change in changes]
        return Folded(changes)
    except _Refused as exc:
        return refused(str(exc))
    except (TypeError, ValueError, ArithmeticError) as exc:  # a number no story holds (1e999, Infinity)
        return refused(f"unreadable: {type(exc).__name__}")


def fold_chapter(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A story's next chapter (``gm_chapter``): the next number, for a story waiting for it, its stages checked as
    a package's (section 5)."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused

    simulation = _d(_sections.simulation_state_of(document))
    quest_id, chapter = _s(payload.get("quest_id")), int(payload.get("chapter") or 0)
    quest = next((row for row in story_quests(simulation) if _s(row.get("quest_id")) == quest_id), None)
    if quest is None or quest.get("status") != "awaiting_chapter":
        return refused("no story waits for a chapter")
    if chapter != int(quest.get("chapter") or 1) + 1 or chapter > int(quest.get("chapters") or 1):
        return refused(f"chapter {chapter} is not the next")
    try:
        package = _Package(document, quest_id)
        stages = _stages(package, _l(payload.get("stages")), chapter=chapter)
        # The truth came out in the first chapter; a world's secret may still not be told.
        _secret_free(package, _texts(stages))
    except _Refused as exc:
        return refused(str(exc))
    except (TypeError, ValueError, ArithmeticError) as exc:  # a number no story holds (1e999, Infinity)
        return refused(f"unreadable: {type(exc).__name__}")
    return Folded([QuestChapterAdded(quest_id=quest_id, chapter=chapter, steps=stages)])


# -- in play --------------------------------------------------------------------------------------------------

def ending_of(quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The ending the facts select: the first whose ``when`` holds, else the last."""
    endings = [_d(row) for row in _l(quest.get("endings"))]
    return next((row for row in endings if _d(row.get("when")) and _facts_hold(_d(row.get("when")), facts)),
                endings[-1] if endings else {})


def ending_reached(quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    """Whether the facts already select an ending other than the last (the story need not go on)."""
    return any(_d(row.get("when")) and _facts_hold(_d(row.get("when")), facts) for row in _l(quest.get("endings")))


def ending_changes(simulation: Mapping[str, Any], quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]
                   ) -> tuple[list[StateChange], list[str]]:
    """A story's ending taken: the fact naming it (its effects hold on it), the facts it sets, and its line."""
    quest_id = _s(quest.get("quest_id"))
    ending = ending_of(quest, facts)
    told = _s(ending.get("told"))
    named, _ = later.write(simulation, ending_fact(quest_id), _s(ending.get("key")) or "e1", source=quest_id, told=told)
    made, said = later.sort_rows(simulation, map(_d, _l(ending.get("sets"))), source=quest_id, known=True)
    return [*named, *made], [*([told] if told else []), *later.claims_told(made, said)]


def reveal_changes(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[StateChange]:
    """The hidden truth comes out (section 4): the keeper's secret becomes theirs to share, the hero knows it, and a
    known fact says it, which the narrator may then tell."""
    quest_id, keeper, truth = _s(quest.get("quest_id")), _s(quest.get("keeper_id")), _s(quest.get("truth"))
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(keeper))
    if not truth or truth not in [_s(secret) for secret in _l(person.get("secrets"))]:
        return []
    fact_id = f"story:{quest_id}:truth"
    return [SecretRevealed(npc_id=keeper, secret=truth, quest_id=quest_id, fact_id=fact_id),
            KnowledgeShared(npc_id=keeper, fact_id=fact_id),
            *later.write(simulation, revealed_fact(quest_id), True, source=quest_id, told=truth)[0]]


def is_reveal_way(quest: Mapping[str, Any], stage: int) -> bool:
    return quest.get("story") is True and int(quest.get("reveal_stage") if quest.get("reveal_stage") is not None
                                              else -1) == stage


def story_turn(simulation: Mapping[str, Any], applied: Sequence[StateChange],
               whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """What the clock and the hero's company do to the game master's stories this turn (sections 1, 3, 5, 6): a held
    story offered when its giver is with the hero (or expired, when its failure already holds, or when two days pass
    unoffered); an offer untaken for a day expired; a story whose next chapter has not come in a day ended as its
    facts select; a lead whose story never came lapsed. An act, or a quest that opens to the hero alone, stays held while
    its giver takes the hero for somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.consequences import world_facts
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.intrigue.quests import takes_for_another
    from app.apps.rpg.rules.quest.arrival import rewarder
    from app.apps.rpg.rules.quest.progress import QuestNotice, giver_thanks
    from app.apps.rpg.rules.routines import clock, present_now

    now = clock(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    _, present = present_now(simulation)
    facts = world_facts(simulation)
    ended = {change.quest_id for change in applied if isinstance(change, QuestStatusChanged)}
    reward = rewarder(simulation)  # quests ending together give one unique once (gear-and-items.md section 5)
    for quest in story_quests(simulation):
        quest_id, status = _s(quest.get("quest_id")), _s(quest.get("status"))
        if quest_id in ended:
            continue
        if _s(quest.get("director")):  # a director's quest never lapses; it ends only if its giver is gone
            from app.apps.rpg.rules.quest.director import held_turn

            more, said = held_turn(simulation, quest, present, facts, whom)
            changes += more
            lines += said
            continue
        act = isinstance(quest.get("arc"), Mapping)  # a story thread's act never lapses (main-story.md, 3)
        if act and status in {"held", "available", "active", "inactive"}:
            # Its thread ended without it: lost to the force (failed, no regard lost), or faded or merged (expired).
            ended_as = _thread_ended(simulation, _s(_d(quest.get("arc")).get("id")))
            if ended_as:
                changes.append(QuestStatusChanged(quest_id=quest_id, status=ended_as))
                continue
        if status == "held":
            by_word = act and now >= int(quest.get("added_at_minute") or 0) + ACT_BY_WORD_DAYS * MINUTES_PER_DAY
            if not act and now >= int(quest.get("added_at_minute") or 0) + HELD_DAYS * MINUTES_PER_DAY:
                changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
            elif by_word and _s(quest.get("giver_id")) not in present:
                # Its giver sends for the hero: offered by word, naming whom to see and where.
                changes += [QuestStatusChanged(quest_id=quest_id, status="available"),
                            QuestOffered(quest_id=quest_id, npc_id=_s(quest.get("giver_id")))]
                lines.append(QuestNotice(f"Word comes from {_s(quest.get('giver_name')) or 'someone'}"
                                         f"{_where(simulation, _s(quest.get('giver_id')))}: they would see you about "
                                         f"{_s(quest.get('title'))}."))
            elif _s(quest.get("giver_id")) in present:
                if _facts_hold(_d(quest.get("fail_when")), facts):
                    changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))
                    continue
                if act or quest.get("deep"):
                    if takes_for_another(simulation, _s(quest.get("giver_id")), whom):
                        continue
                    changes += show_first(simulation, _s(quest.get("giver_id")), whom)
                changes += [QuestStatusChanged(quest_id=quest_id, status="available"),
                            QuestOffered(quest_id=quest_id, npc_id=_s(quest.get("giver_id")))]
                lines.append(QuestNotice(f"{_s(quest.get('giver_name')) or 'Someone'} has a request: "
                                         f"{_s(quest.get('title'))}."))
        elif status == "available" and not act and quest.get("offered_at_minute") is not None \
                and now >= int(quest["offered_at_minute"]) + OFFER_DAYS * MINUTES_PER_DAY:
            changes.append(QuestStatusChanged(quest_id=quest_id, status="expired"))  # no regard lost (Q-24)
        elif status == "awaiting_chapter" and quest.get("awaiting_since_minute") is not None \
                and now >= int(quest["awaiting_since_minute"]) + CHAPTER_DAYS * MINUTES_PER_DAY:
            ending, said = ending_changes(simulation, quest, facts)
            paid, reward_line = reward(quest)
            changes += [*ending, QuestStatusChanged(quest_id=quest_id, status="completed"), *paid,
                        *giver_thanks(simulation, quest)]
            lines += [*said, QuestNotice(f"Quest complete: {_s(quest.get('title'))}." + (f" {reward_line}" if reward_line else ""))]
    for lead_id, row in leads(simulation).items():
        if row.get("status") == "pending" and now >= int(row.get("minute") or 0) + LEAD_DAYS * MINUTES_PER_DAY:
            changes.append(LeadUsed(lead_id=lead_id, outcome="lapsed"))
    return changes, lines


def _thread_ended(simulation: Mapping[str, Any], thread_id: str) -> str:
    """How an act's thread ending ends the act still open (main-story.md, 4 and 7): "failed" when its force won,
    "expired" when the thread faded or merged; "" while it runs, or when it ended by its own finale."""
    from app.apps.rpg.rules.arc.threads import thread

    status = _s(_d(thread(simulation, thread_id)).get("status"))
    return "failed" if status == "lost" else "expired" if status in {"faded", "merged"} else ""


def _where(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where a person keeps, as a notice says it (" in Starfall Village"); "" when nowhere the world names."""
    from app.apps.rpg.rules.consequences import moved_people

    world = _d(_sections.world_model_of(simulation))
    moved = moved_people(simulation).get(npc_id)
    place = moved[0] if moved else _s(_d(_d(world.get("npcs")).get(npc_id)).get("location_id"))
    name = _s(_d(_d(world.get("locations")).get(place)).get("name"))
    return f" in {name}" if name else ""


# -- what leaves the server --------------------------------------------------------------------------------------

def public_row(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """A quest row as it may leave the server (section 4): an authored quest as it is; a story quest with only its
    title, premise, giver, places, the stages done and the current one (its summary and its ways' labels), and a
    deadline once it runs; a held one not at all. An authored quest's ways marked with a conduct stay behind: the
    player hears of one by its card, and nobody else does (conduct-and-character.md, 5)."""
    if row.get("story") is not True:
        return _without_marked_ways(row)
    if row.get("status") == "held":
        if _s(row.get("director")):  # a director's quest waits for its giver in the log (director-quests.md)
            from app.apps.rpg.rules.quest.director import held_row

            return held_row(row)
        return None
    steps = [_d(step) for step in _l(row.get("steps"))]
    stage = int(_d(row.get("progress")).get("stage") or 0)
    shown = {key: row[key] for key in _PUBLIC_KEYS if key in row}
    done = [{"summary": _s(step.get("summary"))} for step in steps[:stage]]
    current = steps[stage] if stage < len(steps) and row.get("status") in {"active", "inactive", "available"} else None
    if current is not None:
        ways = [_d(way) for way in (_l(current.get("any_of")) or [current])]
        done.append({"summary": _s(current.get("summary")), "ways": [_s(way.get("label")) for way in ways if _s(way.get("label"))],
                     **({"deadline_hours": current["deadline_hours"]} if current.get("deadline_hours")
                        and row.get("status") in {"active", "inactive"} else {})})
    shown["steps"] = done
    shown["progress"] = {"stage": stage}
    # Only the places of the stages shown: a later stage's hideout stays unnamed until the hero comes to it.
    names = _d(row.get("place_names"))
    seen = steps[:stage + 1] if current is not None else steps[:stage]
    shown["places"] = list(dict.fromkeys(
        _s(names.get(_s(condition.get("reach")))) for step in seen
        for way in (_l(step.get("any_of")) or [step]) for condition in map(_d, _l(_d(way).get("all_of")))
        if _s(names.get(_s(condition.get("reach"))))))
    return shown


def _without_marked_ways(row: Mapping[str, Any]) -> dict[str, Any]:
    """An authored quest without the ways its author marked with a conduct; the branches taken are numbered as the ways
    left are, and one taken by a marked way isn't among them."""
    quest = dict(row)
    left: dict[int, list[int]] = {}  # by step: the ways that stay
    steps = []
    for stage, step in enumerate(map(_d, _l(row.get("steps")))):
        ways = _l(step.get("any_of"))
        stay = [index for index, way in enumerate(ways) if "conduct" not in _d(way)]
        if len(stay) < len(ways):
            left[stage] = stay
            step = {**step, "any_of": [ways[index] for index in stay]}
        steps.append(step)
    if not left:
        return quest
    quest["steps"] = steps
    progress = _d(row.get("progress"))
    if _l(progress.get("branches")):
        quest["progress"] = {**progress, "branches": [
            {**taken, "branch": left[stage].index(branch)} if stage in left else taken
            for taken in map(_d, _l(progress["branches"]))
            for stage, branch in [(int(taken.get("stage") or 0), int(taken.get("branch") or 0))]
            if stage not in left or branch in left[stage]]}
    return quest


# An overheard conversation's plan as a turn's report carries it: its speakers, kind and gist, not its lists.
_HEARD_PUBLIC = ("speakers", "lead_speaker", "kind", "gist", "gave", "hushed")


def public_change(change: StateChange) -> StateChange:
    """A change as a turn's report may carry it (section 4): a story's private changes by their type and ids only;
    what the hero hasn't heard of without what it says;
    every other change as it is."""
    from app.apps.rpg.foundation.state.changes import (
        BeatAdvanced, ConversationHeard, DialogueExchanged, FactClaimed, QuestOffered, QuestStepCompleted,
        RevisionRestored,
    )

    # Which way of a step it was goes unsaid: a number with a gap before it would tell of a way the author marked with
    # a conduct (conduct-and-character.md, section 5). The quest's own row carries the ways left, numbered as shown.
    if isinstance(change, QuestStepCompleted):
        return change.model_copy(update={"branch": None})
    if isinstance(change, DialogueExchanged):
        return change.model_copy(update={"step": change.step.rpartition("|")[0]}) if change.step else change
    if isinstance(change, QuestOffered):  # a quest that comes with its offer
        return change.model_copy(update={"quest": public_row(change.quest) or {}}) if change.quest else change
    if isinstance(change, QuestAdded):
        return change.model_copy(update={"quest": {}})
    if isinstance(change, QuestChapterAdded):
        return change.model_copy(update={"steps": []})
    if isinstance(change, (SecretAdded, SecretRevealed)):
        return change.model_copy(update={"secret": "(kept)"})
    if isinstance(change, GoalAdded):
        return change.model_copy(update={"goal": {key: change.goal[key] for key in ("goal_id", "quest_id")
                                                  if key in change.goal}})
    if isinstance(change, KnowledgeAdded):
        return change.model_copy(update={"facts": [{"fact_id": _s(_d(fact).get("fact_id"))} for fact in change.facts]})
    if isinstance(change, FactEffectsAdded):
        return change.model_copy(update={"effects": []})
    if isinstance(change, InventionAdded) and _s(change.provenance.get("package")):
        return change.model_copy(update={"row": {}, "play": {}, "provenance": {}})
    if isinstance(change, BeatAdvanced) and change.goal_id.startswith("story-"):
        return change.model_copy(update={"location_id": "", "activity": ""})
    if isinstance(change, (FactSet, FactClaimed)) and not change.known:  # what the hero hasn't heard of
        return change.model_copy(update={"value": "", "told": "", "because": ""})
    if isinstance(change, RevisionRestored):  # the whole earlier game, the world's private parts with it
        return change.model_copy(update={"document": {}})
    if isinstance(change, ConversationHeard):  # who talked of what, never what each may say (ambient-talk.md, 5)
        return change.model_copy(update={"plan": {key: change.plan[key] for key in _HEARD_PUBLIC if key in change.plan}})
    if change.type == "population_folded":  # a made town's people, their jobs and wants with them: ids only
        return change.model_copy(update={"people": [{"npc": {"id": _s(_d(_d(row).get("npc")).get("id"))}}
                                                    for row in change.people], "crowd": {}})
    if change.type == "person_profiled":  # a whole character (npc-lives.md, section 10): the id only
        return change.model_copy(update={"profile": {}})
    if change.type == "profile_extended":
        return change.model_copy(update={"fields": {}})
    if change.type.startswith("arc_"):
        from app.apps.rpg.rules.arc.view import public_arc_change

        return public_arc_change(change)
    return change


def public_rows(rows: Any) -> list[Any]:
    """The log's rows as they may leave the server."""
    if not isinstance(rows, list):
        return rows
    shown = []
    for row in rows:
        if isinstance(row, Mapping):
            public = public_row(row)
            if public is not None:
                shown.append(public)
        else:
            shown.append(row)
    return shown


__all__ = ["CHAPTER_DAYS", "HELD_DAYS", "LEAD_DAYS", "MAX_CHAPTERS", "OFFER_DAYS", "STORIES_PER_DAY",
           "STORY_BEATS_PER_DAY", "STORY_BEATS_PER_STORY", "ending_changes", "ending_fact", "ending_of",
           "ending_reached", "fold_chapter", "fold_story", "generation_on", "is_reveal_way", "leads", "pending_lead",
           "public_row", "public_rows", "reveal_changes", "revealed_fact", "stories_today", "story_fact",
           "story_quests", "story_turn"]
