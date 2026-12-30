"""What the narrative writer is told of the scene so far and of the moment (docs/rpg/design/scene-prose.md, 1).

Presentation context only: the writer reads it to continue the scene (``scene_so_far``) and to keep its ambient
detail true to the hour and the place (``moment``). Neither is a claim, neither is stored, and ``scene_so_far`` is
kept out of the narrative request's identity (``narrative_engine/idempotent_service``): a turn narrated after its
commit may finish writing after the next turn began, so a re-narration may read it differently.
"""
from __future__ import annotations

from collections import Counter
from itertools import takewhile
import logging
import re
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship, pronouns
from app.apps.rpg.foundation.state.kin import kin_of
from app.apps.rpg.foundation.state.left_behind import turns_told
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED
from app.apps.rpg.foundation.persistence.rpg_session_save_policy import sharing_reads
from app.apps.rpg.narration.chosen_response import chosen_responses
from app.apps.rpg.narration.narrative_engine.projections import visible_projection
from app.apps.rpg.rules import ability_use, routines, weather
from app.apps.rpg.rules.combat.alike import told_apart, which_one
from app.apps.rpg.rules.contests import told
from app.apps.rpg.rules.dialogue.reach import here_told
from app.apps.rpg.rules.dialogue.scene import SMALL_TALK, part_of_day
from app.apps.rpg.rules.here_order import named_in_scene, SCENE_NAMED
from app.apps.rpg.rules.interactions.equipment_runtime import worn_pieces
from app.apps.rpg.rules.noticing import may_have
from app.apps.rpg.rules.places.condition import described
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.wording import health_words

logger = logging.getLogger(__name__)

CREATURES_TOLD = 4  # the kinds of creature one turn's telling is described at most
PEOPLE_TOLD = 12  # the people one turn's telling is told the pronouns of, at most


def _plain(text: str) -> str:
    return " ".join("".join(letter if letter.isalnum() else " " for letter in text.casefold()).split())


SO_FAR = 2  # the interactions before this one the writer is shown
SO_FAR_CHARS = 1_200  # each one's text, at most
BEFORE_THAT = 4  # the tellings before those the writer is shown, for their details alone
BEFORE_THAT_CHARS = 300  # the start of each: where a telling sets its scene
BEFORE_THAT_READ = 12  # as many of the turns kept are looked at for them


def tellings_for(session: Mapping[str, Any], interaction_id: str = "", people: Iterable[str] = (), *,
                 to_a_person: bool = False) -> dict[str, Any]:
    """The three things a writer is told of the earlier tellings, each only where there is any: ``scene_so_far``,
    ``told_before`` and ``worn_out`` (``worn_details``). What they need of them is read at once."""
    people = list(people)
    with sharing_reads():
        _tellings(session, [*_so_far_rows(session, interaction_id, people, to_a_person),
                            *_before_that_rows(session, interaction_id, people)[1],
                            *_worn_rows(session, interaction_id, people, to_a_person)], ask_again=True)
        told = {"scene_so_far": scene_so_far(session, interaction_id, people, to_a_person=to_a_person),
                "told_before": told_before(session, interaction_id, people),
                "worn_out": worn_details(session, interaction_id, people, to_a_person=to_a_person)}
    return {key: value for key, value in told.items() if value}


def scene_so_far(session: Mapping[str, Any], interaction_id: str = "", people: Iterable[str] = (), *,
                 to_a_person: bool = False) -> list[str]:
    """What the last ``SO_FAR`` interactions before ``interaction_id`` showed, oldest first: each one's narration and
    what was said in it. A turn narrated after its commit keeps no narration in the document (roadmap §4.1), so its
    words are the telling it shows (``narration/chosen_response.py``), as on the play screen
    (``turn/narration_timing.with_narrations``); one that cannot be read is told by the game's own plain line. Each only if
    all of ``people`` were there for it and missed nothing in it (conduct-and-character.md, step 1b): whoever's line is
    written, or everyone in the scene the narrator tells. One left out is not made up for by an older one.
    ``to_a_person``: for the writer of a person's line, so without a turn that told the hero why something came about:
    the cause is the hero's alone, in the narrator's words as well (delayed-consequences.md, 8); and without one told of a
    hero whom somebody there took for another (stealth-and-intrigue.md, 18)."""
    told: list[str] = []
    rows = _so_far_rows(session, interaction_id, people, to_a_person)
    tellings = _tellings(session, rows)
    for row in rows:
        text = shown_text(tellings.get(_s(row.get("interaction_id")), _d(row.get("visible_response"))))
        if text:  # small talk the hero joined stands under its own heading (npc-chatter.md, 6)
            told.append((f"[{SMALL_TALK}]\n" if row.get("small_talk") else "") + _whose_words(row, text)
                        + text[:SO_FAR_CHARS])
    return told


def _so_far_rows(session: Mapping[str, Any], interaction_id: str, people: Iterable[str],
                 to_a_person: bool) -> list[Mapping[str, Any]]:
    return _heard(_before(session, interaction_id)[-SO_FAR:], people, to_a_person)


def _whose_words(row: Mapping[str, Any], text: str) -> str:
    """Who the "she" of a talk's telling is, where the telling names no one: with two women beside the hero, the next
    turn's writer would else give the one's words and tools to the other."""
    speaker = _label(_s(row.get("speaker")).strip()) if row.get("kind") == "npc_dialogue" else ""
    beside = set(_plain(_SAID.sub(" ", text)).split())
    return f"[{speaker} speaks to the hero]\n" if speaker and not beside & set(_plain(speaker).split()) else ""


def told_before(session: Mapping[str, Any], interaction_id: str = "", people: Iterable[str] = ()) -> list[str]:
    """The start of up to ``BEFORE_THAT`` tellings from before ``scene_so_far``'s, oldest first, so their details are not
    chosen again: those told where the hero stands now go first, then the newest. By the same rule as ``scene_so_far``
    of who may have them, and of told turns alone: the game's own plain lines hold no details. One that told the hero why
    something came about, or of a hero taken for another, is left out for the narrator too: they are warned of such a
    telling only while it is among the last ``SO_FAR`` (``told_why``)."""
    rows, nearest = _before_that_rows(session, interaction_id, people)
    tellings = _tellings(session, nearest)
    shown = [(row, shown_text(tellings.get(_s(row.get("interaction_id")), _d(row.get("visible_response"))))) for row in nearest
             if row.get("narrative_response_id") or _s(row.get("interaction_id")) in tellings]
    kept = [(row, text) for row, text in shown if text][:BEFORE_THAT]
    return [text[:BEFORE_THAT_CHARS] for row, text in sorted(kept, key=lambda pair: rows.index(pair[0]))]


def _before_that_rows(session: Mapping[str, Any], interaction_id: str,
                      people: Iterable[str]) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    """The turns ``told_before`` may take from, oldest first, and those it reads, the likeliest first."""
    here = hero_location(_d(_sections.simulation_state_of(session)))
    rows = _heard(_before(session, interaction_id)[:-SO_FAR], people, True)
    return rows, sorted(reversed(rows), key=lambda row: not here or row.get("place_id") != here)[:BEFORE_THAT_READ]


WORN_READ = 30  # the newest tellings of this place whose small things are counted
WORN_LATELY = 10  # of them, those in which being told twice is enough; over them all it takes ``WORN_TIMES``
WORN_TIMES = 3
WORN_TOLD = 24  # as many of them the writer is told to leave, at most
_SAID = re.compile(r"[\"\u201c][^\"\u201d]*[\"\u201d]")
_BEFORE_A_THING = frozenset("a an the his her their its your this that these those one two no some another".split())
_NO_DETAIL = frozenset(  # what no telling can do without, and words that stand where a thing's name would
    "hand eye face back moment time way side thing place word answer question other same last first long small little few "
    "near far end bit edge man woman people person young old next own minute hour day night morning evening".split())
_NO_THING = frozenset(  # what ends a thing's name: "the crane and", "his back against"
    "and but nor for from with without into onto over under toward towards down back out off before after through while "
    "against about across along behind below beneath beside between beyond near past where when who whose which than "
    "then she they you him them has have had was were are been still only just not all".split())


def worn_details(session: Mapping[str, Any], interaction_id: str = "", people: Iterable[str] = (), *,
                 to_a_person: bool = False) -> list[str]:
    """The small things, sounds and gestures told more than once in the last ``WORN_LATELY`` tellings of where the hero
    stands, or ``WORN_TIMES`` in the last ``WORN_READ``, the most told first, for the writer to leave out
    (improvements-after-vesper-9.md, 5): shown the older tellings alone, it went on choosing the same ones, and with
    the last ten alone counted, each came back as soon as it was off the list. By the same rule as ``scene_so_far`` of
    who may have them. A thing is one of the two words after "the", "his" and the like ("a wet cloth"), outside what is
    said; a name is none."""
    simulation = _d(_sections.simulation_state_of(session))
    here = hero_location(simulation)
    rows = _worn_rows(session, interaction_id, people, to_a_person)
    tellings = _tellings(session, rows)
    world = _d(_sections.world_model_of(simulation))
    names = {word for row in (_d(_d(world.get("locations")).get(here)), *_d(world.get("npcs")).values())
             for word in _words(_s(_d(row).get("name")))}
    told: Counter[str] = Counter()
    lately: Counter[str] = Counter()
    for at, row in enumerate(rows):
        turn_id = _s(row.get("interaction_id"))
        if row.get("narrative_response_id") or turn_id in tellings:
            things = _small_things(_s(tellings.get(turn_id, _d(row.get("visible_response"))).get("narration"))) - names
            told.update(things)
            if at >= len(rows) - WORN_LATELY:
                lately.update(things)
    return [thing for thing, times in sorted(told.items(), key=lambda pair: (-pair[1], pair[0]))
            if times >= WORN_TIMES or lately[thing] > 1][:WORN_TOLD]


def _worn_rows(session: Mapping[str, Any], interaction_id: str, people: Iterable[str],
               to_a_person: bool) -> list[Mapping[str, Any]]:
    here = hero_location(_d(_sections.simulation_state_of(session)))
    return [row for row in _heard(_before(session, interaction_id), people, to_a_person)
            if not here or row.get("place_id") == here][-WORN_READ:]


def _small_things(narration: str) -> set[str]:
    found: set[str] = set()
    for part in re.split(r"[^a-z\s'\u2019-]+", _SAID.sub(". ", narration).lower()):  # no further than the next comma
        words = re.findall(r"[a-z]+", part)
        for at, before in enumerate(words):
            if before in _BEFORE_A_THING:
                found.update(_one_of(word) for word in takewhile(_may_be_a_thing, words[at + 1:at + 3]))
    return found - _NO_DETAIL


def _may_be_a_thing(word: str) -> bool:
    return len(word) > 2 and word not in _BEFORE_A_THING and word not in _NO_THING


def _words(text: str) -> list[str]:
    return [_one_of(word) for word in re.findall(r"[a-z]+", text.lower())]


def _one_of(word: str) -> str:
    """A thing's name for one of it: "cranes" and "crane" are told as the same."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith(("ches", "shes", "sses", "xes")):
        return word[:-2]
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _heard(rows: list[Mapping[str, Any]], people: Iterable[str], to_a_person: bool) -> list[Mapping[str, Any]]:
    people = [person for person in people if person]
    return [row for row in rows
            if not (to_a_person and (row.get("told_cause") is True or row.get(TOLD_GUISE) is True))
            and may_have(row, people)]


def told_why(session: Mapping[str, Any], interaction_id: str = "") -> bool:
    """Whether one of the interactions before this one told the hero why something came about."""
    return any(row.get("told_cause") is True for row in _before(session, interaction_id)[-SO_FAR:])


def _before(session: Mapping[str, Any], interaction_id: str) -> list[Mapping[str, Any]]:
    """The turns kept from before ``interaction_id`` that still count, oldest first."""
    rows = turns_told(_d(_sections.runtime_state_of(session)))
    ids = [_s(row.get("interaction_id")) for row in rows]
    return rows[: ids.index(interaction_id)] if interaction_id and interaction_id in ids else rows


def witnesses_of(session: Mapping[str, Any], interaction_id: str) -> dict[str, Any]:
    """Who was there for the turn ``interaction_id`` names and who missed something in it, as its event keeps them."""
    return next((_d(row.get(WITNESSED)) for row in _l(_d(_sections.runtime_state_of(session)).get("recent_interactions"))
                 if isinstance(row, Mapping) and interaction_id and row.get("interaction_id") == interaction_id), {})


def _tellings(session: Mapping[str, Any], rows: list[Mapping[str, Any]], *,
              ask_again: bool = False) -> dict[str, Mapping[str, Any]]:
    """What the player read of each of ``rows`` whose words were not committed with it, by interaction id: the telling
    the turn shows. Such a row itself holds at most the game's own plain line. All are read at once, on the turn's path."""
    campaign_id = _s(_d(session.get("manifest")).get("session_id"))
    wanted = list(dict.fromkeys(_s(row.get("interaction_id")) for row in rows
                                if row.get("interaction_id") and not row.get("narrative_response_id")))
    if not campaign_id or not wanted:
        return {}
    try:
        return {turn_id: visible_projection(response)
                for turn_id, response in chosen_responses(campaign_id, wanted, ask_again=ask_again).items()}
    except Exception:  # presentation context only: a turn without it is still narrated
        logger.warning("rpg_scene_so_far_unreadable campaign=%s", campaign_id, exc_info=True)
        return {}


def shown_text(visible: Mapping[str, Any]) -> str:
    """The narration, then each line said, as the player read them."""
    parts = [_s(visible.get("narration")).strip()]
    for message in _l(visible.get("messages")):
        text = _s(_d(message).get("text")).strip()
        if not text or _d(message).get("in_scene") is True:  # an answer told in the scene is not told again
            continue
        speaker = _label(_s(_d(message).get("speaker")).strip())
        parts.append(f"{speaker}: {text}" if speaker else text)
    return "\n".join(part for part in parts if part)


def _label(speaker: str) -> str:
    """A speaker as a reader names them: a row patched from the response table holds their id ("ent:actors:oren-pike"),
    told by its last part ("Oren pike")."""
    if ":" not in speaker or " " in speaker:
        return speaker
    words = speaker.rsplit(":", 1)[-1].replace("-", " ").replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else ""


PLACE_CHARS = 400  # what the writer is told a place looks like, at most


def moment(simulation: Mapping[str, Any], setup: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The part of the day, whether the hero is indoors, the season and the weather, where they are and what kind of
    world it is, so ambient detail fits them: no sun at midnight, no wind in a cellar, no afternoon heat at twelve below,
    no ale and tallow in a nightclub of 2099. Of the place, what it
    is at first sight: the first paragraph of its description, for the later ones may tell what the hero doesn't
    know."""
    here = routines.hero_location(simulation)
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(here))
    first = _s(row.get("description")).strip().split("\n\n", 1)[0]
    looks = first if len(first) <= PLACE_CHARS else first[:PLACE_CHARS].rsplit(" ", 1)[0]
    looks = described(simulation, here, looks)  # and how it is now (building-and-places.md, 3.1)
    place = {key: value for key, value in (("name", _s(row.get("name"))), ("what_it_is", looks)) if value}
    world = ", ".join(text for key in ("genre", "tone") if (text := _s(_d(setup).get(key)).strip()))[:PLACE_CHARS]

    today = " ".join(told(simulation))  # a contest at the fair, and who won it only if the hero saw it (leisure.md, 4)
    return {"part_of_day": part_of_day(routines.clock(simulation)), "indoors": weather.sheltered(simulation, here),
            **_weather_told(simulation),
            **({"place": place} if place else {}), **({"kind_of_world": world} if world else {}),
            **({"today": today} if today else {})}


def _weather_told(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The season, and the weather outside in plain words, as the rules read it; nothing of a place under no sky."""
    now = weather.here(simulation)
    if now.sky == "none":
        return {}
    sky = now.sky if now.sky == "clear" or now.strength == "light" else f"heavy {now.sky}"
    ground = "" if now.ground == "dry" else f", {now.ground.replace('_', ' ')} on the ground"
    return {"season": now.season, "weather_outside": f"{sky}, {now.warmth}{ground}"}


def creatures_told(simulation: Mapping[str, Any], outcome: str) -> list[dict[str, Any]]:
    """The world's creatures the turn's outcome names, each with what it is to anyone who meets it, so a frost of
    escaped machines is not told as a plant for its name: its line in the world's lore, its kind and its traits; and,
    in a fight, how hurt it stands, so one worn half down is not told as untouched."""
    hurt = _hurt(simulation)
    said = f" {_plain(outcome)} "
    told = []
    for row in _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")).values():
        creature = _d(row)
        name = _plain(_s(creature.get("name")))
        if name and (f" {name} " in said or f" {name}s " in said):
            told.append({key: value for key, value in (
                ("name", _s(creature.get("name"))), ("what_it_is", _s(creature.get("summary"))),
                ("kind", _s(creature.get("kind"))), ("traits", [_s(tag) for tag in _l(creature.get("tags"))][:6]),
                ("how_it_stands", ", ".join(hurt.get(name, ()))),
            ) if value})
    return told[:CREATURES_TOLD]


def names_of(simulation: Mapping[str, Any], entity_ids: Iterable[str]) -> dict[str, str]:
    """What those of ``entity_ids`` are called whose ids carry no name of their own ("ent:threats:001", as World Forge
    numbers them), for the check that a claim is about what its evidence is about (storytelling.md, 3)."""
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    world = _d(_sections.world_model_of(simulation))
    found = {}
    for entity_id in entity_ids:
        bare = entity_id.removeprefix("npc:")
        if bare.rsplit(":", 1)[-1].isdigit():
            rows = (creatures.get(bare), _d(world.get("npcs")).get(bare), _d(world.get("locations")).get(bare))
            name = next((name for row in rows if (name := _s(_d(row).get("name")))), "")
            if name:
                found[entity_id] = name
    return found


def people_fought(simulation: Mapping[str, Any], outcome: str) -> list[dict[str, Any]]:
    """The foes of the fight the outcome names who are people, with how hurt each stands: the outcome gives only names,
    and a person of a hired crew was told as a machine. Two of one name are two rows, as the outcome names them ("the
    second Collector")."""
    said = f" {_plain(outcome)} "
    combat = _d(_sections.combat_state_of(simulation))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    told: list[dict[str, Any]] = []
    for actor_id, row in _d(combat.get("participants")).items():
        row = _d(row)
        name = _plain(_s(row.get("name")))
        if _s(row.get("side")) != "enemy" or _s(row.get("kind")) != "person" or not name or f" {name} " not in said:
            continue
        full, up = int(row.get("max_hp") or 0), _s(row.get("status")) == "active"
        calls = pronouns.of(_d(people.get(actor_id))) or pronouns.of(row)
        told.append({"name": told_apart(combat, actor_id), **({"pronouns": calls} if calls else {}),
                     **({"how_they_stand": health_words(int(row.get("hp") or 0), full)} if up and full > 0 else {})})
    return told[:PEOPLE_TOLD]


def people_told(simulation: Mapping[str, Any], outcome: str, here: Iterable[str]) -> list[dict[str, str]]:
    """What each person of this telling is called, he, she or they, as their maker stated it, or that nothing says
    (never read out of a name), with whether they are awake and when their service can be had (``reach.told``), and
    ``to_the_hero`` for the hero's own family, who were told as strangers met: those the outcome names, then the others
    ``here`` in the order that matters to the hero, until ``SCENE_NAMED`` are told (after-hollowmere-plan.md, 7)."""
    said = f" {_plain(outcome)} "
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    named = [npc_id for npc_id, row in sorted(people.items())
             if (name := _plain(_s(_d(row).get("name")))) and f" {name} " in said]
    kin = kin_of(simulation, kinship.HERO)
    return [{**row, **({"to_the_hero": f"the hero's {_s(kin[npc_id]['word']).replace('_', ' ')}"} if npc_id in kin else {})}
            for npc_id in _told_of(simulation, named, here) for row in here_told(simulation, [npc_id])]


def _told_of(simulation: Mapping[str, Any], named: list[str], here: Iterable[str]) -> list[str]:
    """Those the outcome names, and of the others here as many as leave the scene at ``SCENE_NAMED``."""
    told = named[:PEOPLE_TOLD]
    room = max(0, SCENE_NAMED - len(told))
    return [*told, *named_in_scene(simulation, set(here) - set(told))[:room]]


def people_here(simulation: Mapping[str, Any], outcome: str, here: Iterable[str]) -> dict[str, Any]:
    """The people of a scene for the writer: ``people_here``, the ones it may name, and ``people_here_more``, how many
    others are here, whose names it isn't given. None, no key."""
    around, rows = list(here), people_told(simulation, outcome, here)
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    told = {row["name"] for row in rows}
    more = sum(1 for npc_id in dict.fromkeys(around) if (name := _s(_d(people.get(npc_id)).get("name"))) and name not in told)
    return {key: value for key, value in (("people_here", rows), ("people_here_more", more)) if value}


def _hurt(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """How hurt each foe still up in the fight looks, by its name as ``_plain`` gives it; of two of one name, which
    one is which."""
    hurt: dict[str, list[str]] = {}
    combat = _d(_sections.combat_state_of(simulation))
    for actor_id, row in _d(combat.get("participants")).items():
        row = _d(row)
        full = int(row.get("max_hp") or 0)
        if _s(row.get("side")) != "enemy" or _s(row.get("status")) != "active" or full <= 0:
            continue
        words = health_words(int(row.get("hp") or 0), full)
        if which := which_one(combat, actor_id):
            words = f"the {which}: {words}"
        hurt.setdefault(_plain(_s(row.get("name"))), []).append(words)
    return hurt


def fighting_with(session: Mapping[str, Any], outcome: str) -> dict[str, Any]:
    """What the hero fights with, for the writer: the weapons in their hands, and each ability of theirs the outcome
    names with what it is, so an ability called a needle is not told as a needle gun."""
    simulation = _d(_sections.simulation_state_of(session))
    said = f" {_plain(outcome)} "
    held = [piece["name"] for piece in worn_pieces(simulation) if "hand" in piece["slot"] and piece["name"]]
    used = [{"name": _s(row.get("name")), "what_it_is": what} for row in ability_use.known(session)
            if (what := _s(row.get("description") or row.get("summary"))) and f" {_plain(_s(row.get('name')))} " in said]
    return {"hero_fights_with": {key: value for key, value in (("in_hand", held), ("abilities", used)) if value}}


__all__ = ["CREATURES_TOLD", "SO_FAR", "creatures_told", "fighting_with", "moment", "names_of", "people_fought", "people_here", "people_told", "scene_so_far", "shown_text", "told_before", "told_why", "witnesses_of", "worn_details"]
