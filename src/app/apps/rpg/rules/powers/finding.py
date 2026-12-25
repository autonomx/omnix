"""What a power finds (docs/rpg/design/powers.md, section 6). Pure.

Each find goes to the rule that owns the thing, and brings only what the hero could have learned some other way: what is
hidden here as a search that succeeded (``rules/exploration.py``), the next danger of a site, what lives here and its
fresh tracks, one true piece of word that reached this place (``rules/word``), or what somebody openly wants
(``rules/aspirations``). Never a person's secret, and nobody comes to like the hero for it.

What was read is kept where it was found: a row on the place for the day (``PlaceRead``: read for hidden things, the
danger that surprises no one now, the tracks and their +2 to the next hunt), and a mark on the talk with a person
(``PersonRead``: +2 to the next try with them), gone with that try, with the talk, or with the day.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import PersonRead, PlaceRead, StateChange
from app.apps.rpg.rules import rolls
from app.apps.rpg.foundation.state.reads import hero_location as _here
from app.apps.rpg.foundation.state.settlements import settlement_of

HELP = 2  # what tracks add to the next hunt, and a want to the next try with them
HIDDEN = frozenset({"hidden_route", "hidden_context"})
WITH_THEM = frozenset({"persuade", "deceive", "intimidate", "haggle"})


@dataclass(frozen=True)
class Found:
    """What came of it: ``refused`` (nothing is paid), or the changes and the lines; ``nothing`` when no find brought
    anything, and the pool and the stamina come back."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: str = ""
    nothing: bool = False


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.word.records import day_of

    return day_of(simulation)


# -- what was read -----------------------------------------------------------------------------------------------------


def place_row(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """What was read of the place today; {} for nothing, or on another day."""
    row = _d(_d(_d(_sections.exploration_of(simulation)).get("read")).get(place_id))
    return row if row and row.get("day") == _day(simulation) else {}


def danger_read(simulation: Mapping[str, Any], room_id: str) -> bool:
    """Whether the room's danger was named to the hero today: it surprises no one."""
    today = _day(simulation)
    return bool(room_id) and any(_d(row).get("day") == today and room_id in _l(_d(row).get("dangers"))
                                 for row in _d(_d(_sections.exploration_of(simulation)).get("read")).values())


def tracks_here(simulation: Mapping[str, Any]) -> str:
    """The creature whose fresh tracks a power read here today, until a hunt follows them."""
    return _s(place_row(simulation, _here(simulation)).get("tracks"))


def followed(simulation: Mapping[str, Any]) -> list[StateChange]:
    """The hunt that went after the tracks read here uses them up."""
    return ([PlaceRead(place_id=_here(simulation), day=_day(simulation), followed=True)] if tracks_here(simulation) else [])


def tracks_terms(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [rolls.term("Tracks a power read", HELP)] if tracks_here(simulation) else []


def wants_read(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a power read what they want in this talk, and no try has used it."""
    row = _d(_d(_sections.dialogue_of(simulation)).get("read"))
    return bool(npc_id) and (_s(row.get("npc_id")), _s(row.get("place_id")), row.get("day")) == (
        npc_id, _here(simulation), _day(simulation))


def wants_terms(simulation: Mapping[str, Any], kind: str, npc_id: str) -> list[dict[str, Any]]:
    return [rolls.term("You know what they want", HELP)] if kind in WITH_THEM and wants_read(simulation, npc_id) else []


def wants_used(simulation: Mapping[str, Any], kind: str, npc_id: str) -> list[StateChange]:
    """The first try with them uses it, whatever comes of it."""
    return [PersonRead(npc_id=npc_id, used=True)] if wants_terms(simulation, kind, npc_id) else []


# -- the finds ---------------------------------------------------------------------------------------------------------


def _hidden(simulation: Mapping[str, Any]) -> Found:
    from app.apps.rpg.rules.exploration import hidden_here, site_found

    hidden = hidden_here(simulation)
    if not hidden:
        return Found(lines=["Nothing is hidden here."], nothing=True)
    here = _here(simulation)
    if place_row(simulation, here).get("hidden") is True:
        return Found(refused="You have read this place for hidden things already today.")
    told = [f"You find the way to {row['name']}." for row in hidden]
    return Found([*(site_found(simulation, row["id"], line) for row, line in zip(hidden, told, strict=True)),
                  PlaceRead(place_id=here, day=_day(simulation), hidden=True)], told)


def _danger(simulation: Mapping[str, Any]) -> Found:
    from app.apps.rpg.rules.exploration import next_danger

    room = next_danger(simulation)
    if not room:
        return Found(lines=["No danger waits further on here."], nothing=True)
    here, room_id = _here(simulation), _s(room.get("id"))
    if danger_read(simulation, room_id):
        return Found(refused="You know the next danger here already.")
    return Found([PlaceRead(place_id=here, day=_day(simulation), danger=room_id)],
                 [f"The next danger is in {_s(room.get('where'))}: {'; '.join(room['what'])}. It will not surprise you now."])


def _tracks(simulation: Mapping[str, Any], turn_key: str) -> Found:
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.ecology import chosen_here, definitions
    from app.apps.rpg.rules.exploration import huntable
    from app.apps.rpg.rules.routines import is_wild

    here = _here(simulation)
    living = huntable(simulation, here) if is_wild(simulation, here) else []
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    freshest = chosen_here(simulation, here, rng_for(seed, 0, f"power:tracks:{turn_key}", stable_sub_index(here)),
                           among=living) if living else ""
    if not freshest:
        return Found(lines=["Nothing to hunt has left its tracks here."], nothing=True)
    if tracks_here(simulation):
        return Found(refused="You have fresh tracks to follow here already.")
    rows = definitions(simulation)
    names = [_s(_d(rows.get(creature)).get("name")) or creature for creature in living]
    name = _s(_d(rows.get(freshest)).get("name")) or freshest
    return Found([PlaceRead(place_id=here, day=_day(simulation), tracks=freshest)],
                 [f"What lives here: {', '.join(names)}. The freshest tracks are the {name}'s, and they are not far ahead."])


def _word(simulation: Mapping[str, Any]) -> Found:
    from app.apps.rpg.rules.word import records, travel
    from app.apps.rpg.foundation.state import word_book as state

    here = _here(simulation)
    settlement = settlement_of(travel.world_of(simulation), here)
    day = _day(simulation)
    for word_id, row in sorted(state.words(simulation).items(),
                               key=lambda item: (-int(item[1].get("day") or 0), item[0])) if settlement else ():
        if (row.get("true") is False or word_id.startswith(("lie:", "deny:")) or state.about_hero(row)
                or state.heard(simulation, word_id)):
            continue
        changes, line = records.hear(simulation, row, settlement=settlement, day=day, how="power")
        if changes:
            return Found(changes, [f"Word comes to you: {line}"])
    return Found(lines=["There is no word here you had not heard."], nothing=True)


def _wants(simulation: Mapping[str, Any], npc_id: str) -> Found:
    from app.apps.rpg.rules.aspirations.view import goals_told, known, words

    if not npc_id:
        return Found(refused="Whom do you mean? It needs someone here.")
    name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or "They"
    if wants_read(simulation, npc_id):
        return Found(refused=f"You know what {name} wants already.")
    aspiration = known(simulation, npc_id)
    wants = next((_s(goal.get("summary")) for goal in goals_told(simulation, npc_id) if _s(goal.get("summary"))),
                 words(simulation, aspiration) if aspiration else "")
    if not wants:
        return Found(lines=[f"{name} wants nothing that shows."], nothing=True)
    return Found([PersonRead(npc_id=npc_id, place_id=_here(simulation), day=_day(simulation))],
                 [f"What {name} openly wants: {wants.rstrip('.')}."])


def someone_here(document: Mapping[str, Any], named: str) -> str:
    """The person a power that reads someone is for: the one named, else the one being talked with, else the only one
    here; "" when that is nobody present."""
    from app.apps.rpg.rules.routines import present_now

    simulation = _d(_sections.simulation_state_of(document))
    present = present_now(simulation)[1]
    if named:
        return named if named in present else ""
    focus = _s(_d(_d(_sections.runtime_state_of(document)).get("dialogue_focus")).get("target_id"))
    return focus if focus in present else present[0] if len(present) == 1 else ""


def find(document: Mapping[str, Any], finds: Sequence[str], *, target: str = "", turn_key: str = "") -> Found:
    """What a power's finds bring, each from its own rule: refused when any of them is asked for again too soon and no
    other brings something; ``nothing`` when all came back empty."""
    simulation = _d(_sections.simulation_state_of(document))
    came: list[Found] = []
    for tag in dict.fromkeys("hidden_route" if tag in HIDDEN else tag for tag in finds):
        came.append(_hidden(simulation) if tag in HIDDEN else _danger(simulation) if tag == "hidden_threat"
                    else _tracks(simulation, turn_key) if tag == "local_tracks" else _word(simulation) if tag == "local_rumor"
                    else _wants(simulation, someone_here(document, target)))
    brought = [found for found in came if found.changes]
    refused = next((found.refused for found in came if found.refused), "")
    if refused and not brought:
        return Found(refused=refused)
    return Found([change for found in brought for change in found.changes],
                 [line for found in came for line in ([found.refused] if found.refused else found.lines)], nothing=not brought)


__all__ = ["Found", "HELP", "danger_read", "find", "followed", "place_row", "someone_here", "tracks_here", "tracks_terms",
           "wants_read", "wants_terms", "wants_used"]
