"""Everything on record about somebody that isn't secret, for whoever writes a quest's next layer
(docs/rpg/design/deep-quests.md, section 5).

A layer may say something new about a person who already exists only when the new thing can be held against the whole
of what is known of them. So their record is given whole, one line to a fact and each with an id of its own, or they
aren't offered at all. The same record is what the code checks a layer against, when it comes back and again when its
question opens. Pure.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.quest import layers as L

MOST_PEOPLE, MOST_PLACES, MOST_GROUPS = 6, 8, 4
LONGEST = 6000  # characters: a longer record isn't given whole, so its person isn't offered


@dataclass(frozen=True)
class Record:
    """One person, place or group, as a layer's writer is told of them."""

    id: str
    family: str
    name: str
    rows: tuple[tuple[str, str], ...] = ()  # (the fact's own id, its text)
    keeps_something: bool = False  # they hold something the writer isn't shown: no new truth may name them
    traits: Mapping[str, Any] = field(default_factory=dict)  # what the code reads: ``ties``, ``at``, ``out``


def slug(entry_id: str) -> str:
    return entry_id.rsplit(":", 1)[-1]


def world_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def unshown(simulation: Mapping[str, Any]) -> list[str]:
    """Whatever nobody may be told: the world's secrets, what waits in the hero's quests, and what they haven't read or
    found out of old stories."""
    from app.apps.rpg.rules.finds import withheld as finds_kept
    from app.apps.rpg.rules.secrets import secrets_held

    world = world_of(simulation)
    never = [_s(_d(fact).get("text")) for entry in map(_d, _l(world.get("knowledge"))) for fact in _l(entry.get("facts"))
             if _s(_d(fact).get("shares")) == "never"]
    held = [secret for key in ("npcs", "locations", "groups") for secret in secrets_held(world.get(key))]
    return [text for text in dict.fromkeys([*held, *never, *L.withheld_lines(simulation),
                                          *finds_kept(simulation)]) if text]


def _name(simulation: Mapping[str, Any], entry_id: str) -> str:
    world = world_of(simulation)
    return next((_s(_d(_d(world.get(key)).get(entry_id)).get("name")) for key in ("npcs", "locations", "groups")
                 if entry_id in _d(world.get(key))), "") or slug(entry_id)


def _secret_of(row: Mapping[str, Any]) -> bool:
    return any(_l(row.get(key)) or _s(row.get(key)) for key in ("secret", "secrets", "hidden_truth", "private_notes"))


def named_in(name: str, texts: Iterable[str]) -> bool:
    """Whether any of ``texts`` names somebody, by the whole name or by a part of it people go by ("Lomax")."""
    parts = [name, *(part for part in name.split() if len(part) > 2 and part[0].isupper() and not part.endswith("."))]
    return any(re.search(rf"(?<![\w-]){re.escape(part)}(?![\w-])", text) for text in texts for part in parts if part)


def _in_an_answer(simulation: Mapping[str, Any], npc_id: str, but: str) -> bool:
    """Whether another quest's answer that isn't out yet is kept by somebody, or names them."""
    name = _name(simulation, npc_id)
    return any(_s(layer.get("keeper")) == npc_id
               or named_in(name, [_s(layer.get("answer")), *map(_s, _d(layer.get("parts")).values())])
               for quest in L.quests(simulation) if L.quest_id_of(quest) != but for layer in L.layers_of(quest)
               if layer.get("answered_at") is None)


def keeps_something(simulation: Mapping[str, Any], npc_id: str, allowed: Iterable[str] = (), *, but: str = "") -> bool:
    """Whether somebody holds a secret, a fact they would never share, a hidden goal or a want nobody was told, or is
    in a quest's answer that isn't out yet. ``allowed``: the secrets the author let this quest's writer read. ``but``:
    the quest written for, whose own answers its writer is told."""
    from app.apps.rpg.rules.aspirations.view import goals_of, goals_told, wants_hidden

    world, allowed = world_of(simulation), set(allowed)
    row = _d(_d(world.get("npcs")).get(npc_id))
    secrets = [_s(text) for key in ("secrets", "secret") for text in (_l(row.get(key)) or [row.get(key)]) if _s(text)]
    if set(secrets) - allowed or _s(row.get("hidden_truth")) or _s(row.get("private_notes")):
        return True
    if any(_s(_d(fact).get("shares")) == "never" and _s(_d(fact).get("text")) not in allowed
           for entry in map(_d, _l(world.get("knowledge"))) if _s(entry.get("npc_id")) == npc_id
           for fact in _l(entry.get("facts"))):
        return True
    return (len(goals_of(simulation, npc_id)) != len(goals_told(simulation, npc_id)) or wants_hidden(simulation, npc_id)
            or _in_an_answer(simulation, npc_id, but))


_KIN = {"parent": ("parent", "child"), "partner": ("partner", "partner"), "sibling": ("sibling", "sibling"),
        "guardian": ("guardian", "ward")}


def kin_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """Whom somebody is or was family to: the other's id, and what the other is to them."""
    from app.apps.rpg.foundation.state.kinship import other_end, ties_of

    out: dict[str, str] = {}
    for tie in ties_of(simulation, npc_id, include_ended=True):
        ours, theirs = _KIN.get(_s(tie.get("kind")), (_s(tie.get("kind")),) * 2)
        out[other_end(tie, npc_id)] = theirs if _s(tie.get("a")) == npc_id else ours
    return out


def _where(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, list[str]]:
    """Where somebody is now, and every place their day takes them to. Of somebody held where the hero doesn't know,
    nothing is said of now: a layer written from this is read by the player (stealth-and-intrigue.md, 15)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue import captives

    unknown = npc_id in captives.unknown_place(simulation)
    now = None if unknown else routines.whereabouts(simulation, routines.clock(simulation)).get(npc_id)
    days = [_s(_d(step).get("location_id")) for step in _l(routines.days_of(simulation).get(npc_id))]
    listed = _s(_d(_d(world_of(simulation).get("npcs")).get(npc_id)).get("location_id"))
    return _s(getattr(now, "location_id", "")), [place for place in dict.fromkeys([*days, listed]) if place]


class _Rows:
    def __init__(self, simulation: Mapping[str, Any], entry_id: str, unsaid: Sequence[str]):
        self.simulation, self.key, self._unsaid = simulation, slug(entry_id), list(unsaid)
        self.rows: list[tuple[str, str]] = []

    def add(self, name: str, text: Any) -> None:
        from app.apps.rpg.rules.secrets import sayable

        said = sayable(_s(text).strip(), self._unsaid) if _s(text).strip() else ""
        if said and (key := f"{self.key}/{name}") not in {row[0] for row in self.rows}:
            self.rows.append((key, said))


def of_person(simulation: Mapping[str, Any], npc_id: str, chronicle: Sequence[Mapping[str, Any]] = (), *,
              unsaid: Sequence[str] | None = None, allowed: Iterable[str] = (), but: str = "") -> Record:
    """Somebody's whole record. ``chronicle``: the campaign's own rows, which only a caller with the database has.
    ``but``: the quest it is written for (``keeps_something``)."""
    from app.apps.rpg.rules.aspirations.view import goals_told
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.dialogue.profiles import told
    from app.apps.rpg.rules.occupation import role_of
    from app.apps.rpg.rules.people_memory import memories_shown
    from app.apps.rpg.rules.social import ties as social

    allowed = tuple(allowed)
    unsaid = [text for text in (unshown(simulation) if unsaid is None else unsaid) if text not in set(allowed)]
    world, name = world_of(simulation), _name(simulation, npc_id)
    person, rows = _d(_d(world.get("npcs")).get(npc_id)), _Rows(simulation, npc_id, unsaid)
    rows.add("role", f"{name} is {role}." if (role := role_of(simulation, npc_id)) else "")
    rows.add("is", person.get("description"))
    now, days = _where(simulation, npc_id)
    out = L.out_of_world(simulation, npc_id)
    if out:
        rows.add("now", f"{name} is dead." if person.get("dead") is True else f"{name} has gone and can't be found.")
    elif now:
        rows.add("now", f"{name} is at {_name(simulation, now)} now.")
    if days and not out:
        rows.add("days", f"{name}'s days are spent at {', '.join(_name(simulation, place) for place in days)}.")
    for key, value in told(simulation, npc_id, list(unsaid)).items():
        text = "; ".join(map(_s, value)) if isinstance(value, (list, tuple)) else _s(value)
        rows.add(key, text if key == "bio" else f"{name}'s {key.replace('_', ' ')}: {text}" if text else "")
    for goal in goals_told(simulation, npc_id):
        rows.add(f"goal-{_s(goal.get('goal_id'))}", f"{name} means to: {_s(goal.get('summary'))}" if goal.get("summary") else "")
    kin = kin_of(simulation, npc_id)
    for other, what in kin.items():
        rows.add(f"kin-{slug(other)}", f"{_name(simulation, other)} is {name}'s {what}.")
    tied: set[str] = set(kin)
    for other in _d(world.get("npcs")):
        how = [] if other == npc_id else social.how(simulation, npc_id, other)
        if how:
            tied.add(other)
            rows.add(f"tie-{slug(other)}", f"{name} knows {_name(simulation, other)}: {', '.join(how)}.")
    if group := group_members(simulation).get(npc_id):
        rows.add("group", f"{name} is one of {_name(simulation, group)}.")
    for entry in map(_d, _l(world.get("knowledge"))):
        for fact in map(_d, _l(entry.get("facts")) if _s(entry.get("npc_id")) == npc_id else ()):
            if _s(fact.get("shares")) != "never":
                rows.add(f"knows-{slug(_s(fact.get('fact_id')))}", f"{name} knows: {_s(fact.get('text'))}")
    for number, memory in enumerate(memories_shown(simulation, npc_id)):
        rows.add(f"remembers-{number + 1}", f"{name} remembers of the hero, day {int(memory.get('day') or 1)}: "
                                            f"{_s(memory.get('text'))}")
    for quest in L.quests(simulation):
        if L.giver_of(quest) == npc_id and _s(quest.get("status")) not in {"offered", "held", ""}:
            rows.add(f"gave-{slug(L.quest_id_of(quest))}", f"{name} gave the hero the quest {_s(quest.get('title'))}.")
        for layer in L.layers_of(quest):  # what a written layer said of them, once its answer is out
            for number, row in enumerate(map(_d, _l(layer.get("new_lines")))):
                if _s(row.get("about")) == npc_id and layer.get("answered_at") is not None:
                    rows.add(f"new-{slug(L.quest_id_of(quest))}-{_s(layer.get('id'))}-{number + 1}", row.get("line"))
    for number, row in enumerate(row for row in chronicle if npc_id in map(_s, _l(_d(row).get("subjects")))):
        rows.add(f"happened-{number + 1}", f"Day {int(row.get('day') or 0)}: {_s(row.get('text'))}")
    return Record(npc_id, "person", name, tuple(rows.rows), keeps_something(simulation, npc_id, allowed, but=but),
                  {"kin": kin, "tied": tied, "at": now, "days": days, "out": out})


def of_other(simulation: Mapping[str, Any], entry_id: str, family: str, *, unsaid: Sequence[str] | None = None) -> Record:
    """A place's or a group's record."""
    unsaid = unshown(simulation) if unsaid is None else unsaid
    row = _d(_d(world_of(simulation).get("locations" if family == "place" else "groups")).get(entry_id))
    rows = _Rows(simulation, entry_id, unsaid)
    rows.add("is", row.get("description") or row.get("summary"))
    if family == "place":
        for spot in map(_d, _l(row.get("spots"))):
            rows.add(f"spot-{slug(_s(spot.get('id')))}", f"There is {_s(spot.get('name'))} here"
                     f"{', which the hero has searched' if spot.get('searched') is True else ''}.")
        if exits := [_name(simulation, _s(to)) for to in _d(row.get("exits")).values() if _s(to)]:
            rows.add("roads", f"From here you can go to {', '.join(exits)}.")
    else:
        from app.apps.rpg.rules.consequences import group_members

        members = [_name(simulation, npc) for npc, group in group_members(simulation).items() if group == entry_id]
        rows.add("members", f"Its people: {', '.join(members)}." if members else "")
    return Record(entry_id, family, _name(simulation, entry_id), tuple(rows.rows), _secret_of(row))


def cast(quest: Mapping[str, Any]) -> list[str]:
    """Whoever a layered quest names, those its loose ends are about first: ids of people and of places."""
    layers = L.layers_of(quest)
    ends = [_d(layer.get("loose_end")) for layer in reversed(layers)]
    out = [_s(who) for end in ends for who in _l(end.get("about"))] + [L.giver_of(quest)]
    out += [_s(row.get("npc")) for layer in layers for row in map(_d, _l(layer.get("minds")))]
    out += [_s(_d(source).get("id")) for layer in reversed(layers) for clue in L.clues_of(layer)
            for source in _l(clue.get("sources")) if _s(_d(source).get("kind")) in {"person", "place"}]
    out += [_s(where) for end in ends for where in _l(end.get("at"))]
    return [one for one in dict.fromkeys(out) if one]


def offered(simulation: Mapping[str, Any], quest: Mapping[str, Any], chronicle: Sequence[Mapping[str, Any]] = (),
            *, allowed: Iterable[str] = ()) -> dict[str, Record]:
    """Those of the world a quest's next layer may name, by id, each with everything on record: up to six people (whom
    the quest is about, then those the hero has met), and the places and groups near them. Whoever's record is too long
    to give whole isn't offered."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.hero_knowledge import known_entries

    world, unsaid, allowed = world_of(simulation), unshown(simulation), tuple(allowed)
    people, places, groups = (_d(world.get(key)) for key in ("npcs", "locations", "groups"))
    known, named = known_entries(simulation), cast(quest)
    companions = set(routines.companions(simulation))
    wanted = [*named, *(one for one, how in known.items() if how == "met" and one not in companions)]
    out: dict[str, Record] = {}
    for npc_id in dict.fromkeys(wanted):
        if sum(row.family == "person" for row in out.values()) >= MOST_PEOPLE:
            break
        if npc_id in people:
            record = of_person(simulation, npc_id, chronicle, unsaid=unsaid, allowed=allowed, but=L.quest_id_of(quest))
            if sum(len(text) for _, text in record.rows) <= LONGEST:
                out[npc_id] = record
    near = [place for record in list(out.values()) for place in [_s(record.traits.get("at")), *_l(record.traits.get("days"))]]
    seen = [place for place in (*named, routines.hero_location(simulation), *near,
                                *(one for one, how in known.items() if how == "visited")) if place in places]
    for place in list(dict.fromkeys(seen)):
        row = _d(places[place])
        if sum(one.family == "place" for one in out.values()) < MOST_PLACES and not (row.get("hidden") or row.get("secret")):
            out[place] = of_other(simulation, place, "place", unsaid=unsaid)
    members = group_members(simulation)
    for group in list(dict.fromkeys(members[one] for one in list(out) if one in members))[:MOST_GROUPS]:
        if group in groups and not _d(groups[group]).get("hidden"):
            out[group] = of_other(simulation, group, "group", unsaid=unsaid)
    return out


def known_facts(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the hero has already learned, word for word as they learned it, by the fact's own id: the clues of this
    quest found so far, and what the people of its cast told them. One of these can become a clue. A false clue isn't
    one of them, whichever quest it is in: it was heard, and it isn't so."""
    from app.apps.rpg.rules.quest.layer_steps import clue_fact

    out: dict[str, dict[str, Any]] = {}
    untrue = {clue_fact(L.quest_id_of(row), _s(layer.get("id")), _s(clue.get("id"))) for row in L.quests(simulation)
              for layer in L.layers_of(row) for clue in L.clues_of(layer) if clue.get("false") is True}
    for layer in L.layers_of(quest):
        for clue in L.clues_of(layer):
            if L.found(clue) and clue.get("false") is not True:
                out[_s(clue.get("id"))] = {"text": _s(clue.get("line")), "from": _s(clue.get("from")),
                                           "said_by": _s(clue.get("said_by"))}
    told = _d(_d(_sections.dialogue_of(simulation)).get("known_facts"))
    people = {*cast(quest), *told}
    for entry in map(_d, _l(world_of(simulation).get("knowledge"))):
        npc = _s(entry.get("npc_id"))
        for fact in map(_d, _l(entry.get("facts")) if npc in people else ()):
            if _s(fact.get("fact_id")) in set(map(_s, _l(told.get(npc)))) - untrue and _s(fact.get("text")):
                out.setdefault(_s(fact["fact_id"]), {"text": _s(fact["text"]), "from": npc, "said_by": npc})
    return out


__all__ = ["LONGEST", "MOST_PEOPLE", "Record", "cast", "keeps_something", "kin_of", "known_facts", "named_in", "of_other",
           "of_person", "offered", "slug", "unshown", "world_of"]
