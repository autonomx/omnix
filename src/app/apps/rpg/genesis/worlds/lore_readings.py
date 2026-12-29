"""What a World Forge world's prose says of three things its play needs (docs/rpg/design/world-forge.md, 4h).

- The season it is set in. A world written in "the present winter" gave no calendar, and its campaign opened in early
  spring (the Hollowmere playtest). A season most of its lore speaks of is the one it opens in, on its first day.
- What word goes round of what somebody is working for. The drafted rumour repeated the whole of their goal, the part
  they hide with it ("... without anyone learning that fresh marrow once closed his own childhood wounds"). It tells
  the goal as far as the first thing in it that is kept quiet, and nothing where that is where it begins.
- What the people where its story opens saw of it. An opening thread writes its first evidence and names who can show
  it ("Vosk's toll tally lists the cart by weight"), and the toll-keeper, asked, knew nothing of any cart. What anyone
  there could see each of the thread's people says freely; a clue that names some of them is theirs, and is kept until
  they trust the hero by whoever the thread is up against.

Pure and deterministic: the same lore reads the same.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER, calendar_figures
from app.apps.rpg.foundation.safe_values import clean_text, mapping_copy as _mapping, safe_list as _l
from app.apps.rpg.rules.environment.calendar import world_calendar
from app.apps.rpg.rules.secrets import names_a_secret, secrets_held

from .lore_sections import listed_texts, lore_entities
from .quest_objectives import WorldNames

DRAFTED = "drafted_play_sections"  # the sections a publication drafted, in the revision's provenance
SEEN = "seen"  # in the id of a fact a person saw where the story opens
WORD_OF_IT = "word-of-it"  # the beat a drafted goal has: word that they are working for it
_SEASON = re.compile(r"\b(winter|spring|summer|autumn)", re.IGNORECASE)
_SEASON_IDS = {"winter": "winter", "spring": "spring", "summer": "summer", "autumn": "early_autumn"}
_SPOKEN_BY = 3  # a season is the world's when at least one in three of its lore's entries speak of it
_OVER_OTHERS = 4  # and it is named this many times as often as all the others together
_KEPT_QUIET = re.compile(r"\b(?:without (?:anyone|anybody|being)|before (?:anyone|anybody)|secret(?:ly)?|hid(?:e|es|ing|den)|"
                         r"conceal\w*|private(?:ly)?|unnoticed|unseen|whether to (?:reveal|tell|confess)|counterfeit\w*|forg(?:e|ed|ery|ing)|"
                         r"smuggl\w*|steal\w*|betray\w*)\b", re.IGNORECASE)
_CLAUSE = re.compile(r",\s+|\s+(?=(?:while|but)\s)")
_LEAST_WORDS = 4
TRUSTED = 50  # the trust what a person keeps waits for
_A_SCENE = "first_"  # evidence written for the storyteller ("first_scene": "Ysolde's crew climbs out ..."), nobody's to tell
_FACT_CHARS = 600
_MOST_SEEN = 6  # what one person tells of all the openings


def _words_of(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _words_of(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _words_of(item)


def season_spoken_of(canon: Mapping[str, Any]) -> str:
    """The season a world's lore is set in, by how much of it speaks of it ("" where none stands out)."""
    named: Counter[str] = Counter()
    spoken_by: Counter[str] = Counter()
    entities = list(lore_entities(canon))
    for entity in entities:
        found = Counter(word.lower() for text in _words_of(entity) for word in _SEASON.findall(text))
        named.update(found)
        spoken_by.update(found.keys())
    if not named:
        return ""
    season, times = max(sorted(named.items()), key=lambda row: row[1])
    alone = times >= _OVER_OTHERS * (sum(named.values()) - times)
    return _SEASON_IDS[season] if alone and spoken_by[season] * _SPOKEN_BY >= len(entities) else ""


def opening_calendar(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The world's calendar as its campaign opens on it: its author's opening day, else the first day of the season
    its lore is set in."""
    calendar = world_calendar(canon.get("calendar"))
    season = "" if "opening_day" in calendar else season_spoken_of(canon)
    lengths = calendar_figures(calendar)["season_days"]
    if not season or not lengths[SEASON_ORDER.index(season)]:
        return calendar
    return {**calendar, "opening_day": 1 + sum(lengths[:SEASON_ORDER.index(season)])}


def goal_rumour(name: str, goal: str, secrets: Iterable[str]) -> str:
    """Word that somebody is working for something, as far as it could be known ("" where none of it could)."""
    told = clean_text(goal).rstrip(".")
    kept = _KEPT_QUIET.search(told)
    if kept:
        starts = [0, *(found.start() for found in _CLAUSE.finditer(told) if found.start() < kept.start())]
        told = told[:starts[-1]].rstrip(" ,;")
    if len(told.split()) < (_LEAST_WORDS if kept else 1) or names_a_secret(told, list(secrets)):
        return ""
    return f"{name} is said to be working to {told[:1].lower()}{told[1:]}."


def _as_drafted(beat: Mapping[str, Any], name: str, goal: Mapping[str, Any]) -> bool:
    """Whether a goal's word is still the one an older draft made of the goal: the whole of it, as written."""
    whole = clean_text(goal.get("summary")).rstrip(".")
    return (beat.get("id") == WORD_OF_IT and clean_text(beat.get("rumour")).rstrip(".").lower()
            == f"{name} is said to be working to {whole}".lower())


def told_routines(routines: Iterable[Mapping[str, Any]], names: Mapping[str, str], canon: Mapping[str, Any],
                  provenance: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's routines as launch begins them. One published with goals drafted before ``goal_rumour`` has the word
    of each told as it is now, also where an author has published the draft along with sections of their own; a word
    the author changed stands, and so do their own beats."""
    rows = [dict(row) for row in routines]
    drafted, secrets = "routines" in _l(_mapping(provenance).get(DRAFTED)), list(secrets_held(canon))
    for row in rows:
        name = names.get(clean_text(row.get("npc_id"))) or clean_text(row.get("npc_id"))
        goals = []
        for goal in _l(row.get("goals")):
            if not drafted and not any(_as_drafted(beat, name, goal) for beat in _l(goal.get("beats"))):
                goals.append(goal)
                continue
            word = goal_rumour(name, goal.get("summary"), secrets)
            beats = [{**beat, "rumour": word} if beat.get("id") == WORD_OF_IT else beat for beat in _l(goal.get("beats"))]
            goals.append({**goal, "beats": [beat for beat in beats if word or beat.get("id") != WORD_OF_IT]})
        if goals or "goals" in row:
            row["goals"] = goals
    return rows


def opening_evidence(canon: Mapping[str, Any]) -> dict[str, list[tuple[str, bool]]]:
    """What each person saw of the threads the world opens on, by their id: the text, and whether they keep it until
    they trust who asks; their own first. A clue that tells one of the world's secrets is only ever told in trust, by those it names."""
    names, secrets = WorldNames(canon, {}), list(secrets_held(canon))
    seen: dict[str, list[tuple[int, str, bool]]] = {}
    for thread in lore_entities(canon):
        evidence = thread.get("initial_evidence")
        if thread.get("kind") != "opening_thread" or not isinstance(evidence, Mapping):
            continue
        local = [clean_text(npc) for npc in _l(thread.get("local_actor_ids")) if clean_text(npc) in names.people]
        against = names.people_in(clean_text(_mapping(thread.get("mission_signature")).get("antagonist")))
        for key, value in evidence.items():
            if str(key).startswith(_A_SCENE):
                continue
            for text in listed_texts(value):
                # One text of its own is what the thread is known by; a list's are its clues, one by one.
                owners = [] if isinstance(value, str) else [npc for npc in names.people_in(text) if npc in local]
                secret, hidden = names_a_secret(text, secrets), _KEPT_QUIET.search(text) is not None
                first = 0 if owners else 1 if isinstance(value, str) else 2  # their own, the event itself, what else
                for npc in owners or ([] if secret else local):
                    kept = bool(owners) and (secret or hidden or npc in against)
                    seen.setdefault(npc, []).append((first, text[:_FACT_CHARS], kept))
    return {npc: [(text, kept) for _, text, kept in sorted(rows, key=lambda row: row[0])[:_MOST_SEEN]]
            for npc, rows in seen.items()}


def evidence_facts(canon: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """``opening_evidence`` as rows of the people's knowledge (``KnowledgeFact``)."""
    return {npc: [{"fact_id": f"{npc.rsplit(':', 1)[-1]}-{SEEN}-{index}", "text": text,
                   **({"shares": "when_trusted", "trust_needed": TRUSTED} if kept else {"shares": "freely"})}
                  for index, (text, kept) in enumerate(rows, start=1)]
            for npc, rows in sorted(opening_evidence(canon).items())}


def told_knowledge(knowledge: Iterable[Mapping[str, Any]], canon: Mapping[str, Any],
                   provenance: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the world's people know, as launch begins them. One published with its knowledge drafted before
    ``opening_evidence`` has what they saw of the opening added; an author's own stands."""
    rows = [dict(row) for row in knowledge]
    if "knowledge" not in _l(_mapping(provenance).get(DRAFTED)):
        return rows
    seen = evidence_facts(canon)
    for row in rows:
        facts = _l(row.get("facts"))
        has = {fact.get("fact_id") for fact in facts}
        row["facts"] = [*facts, *(fact for fact in seen.pop(clean_text(row.get("npc_id")), ()) if fact["fact_id"] not in has)]
    return [*rows, *({"npc_id": npc, "facts": facts} for npc, facts in seen.items())]


__all__ = ["DRAFTED", "TRUSTED", "WORD_OF_IT", "evidence_facts", "goal_rumour", "opening_calendar", "opening_evidence",
           "season_spoken_of", "told_knowledge", "told_routines"]
