"""How each one in a fight on the map likes to stand and move (docs/rpg/design/fight-tactics.md, 6): what its author
says, else what a person's calling does, else what kind of creature it is. Settled once, as somebody is put into a fight
(``fitted``), and the hero learns it by seeing it done (``saw``).

``press`` goes up to its target and stays there. ``surround`` goes for a foe's far side. ``hold`` keeps a place.
``keep_away`` shoots, and stays out of reach."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import distance

HABITS = ("press", "surround", "hold", "keep_away")
BY_ARCHETYPE = {"brute": "press", "striker": "press", "skirmisher": "surround", "swarm": "surround", "guardian": "hold",
                "ranged": "keep_away"}
PACE_OF = {"skirmisher": "quick"}  # how fast a kind walks whose author names no pace (section 9); every other ordinary
_AUTHOR, _CALLING, _KIND = "author", "calling", "kind"


def moves_of(row: Mapping[str, Any]) -> str:
    own = _s(row.get("moves"))
    return own if own in HABITS else "press"


def of_creature(definition: Mapping[str, Any]) -> dict[str, Any]:
    """A creature's habit as it is made, and where it comes from: its author's word, else its archetype's; and its size,
    its reach and its pace (section 9), as its author gave them."""
    from app.apps.rpg.rules.creature_kinds import archetype_of

    own, archetype = _s(definition.get("moves")), archetype_of(definition)
    body = {key: definition[key] for key in ("size", "reach", "pace") if definition.get(key)}
    if own in HABITS:
        return {"moves": own, "moves_from": _AUTHOR, "archetype": archetype, **body}
    return {"moves": BY_ARCHETYPE.get(archetype, "press"), "moves_from": _KIND, "archetype": archetype, **body}


def of_person(person: Mapping[str, Any], *, foe: bool) -> dict[str, str]:
    """A person's: their author's word; else one who shoots keeps away, and of the foes one whose calling is to guard
    holds."""
    from app.apps.rpg.rules.combat.tactics import guards_by_calling

    own = _s(person.get("moves"))
    if own in HABITS:
        return {"moves": own, "moves_from": _AUTHOR}
    if distance.ranged_foe(person):
        return {"moves": "keep_away", "moves_from": _CALLING}
    return {"moves": "hold" if foe and guards_by_calling(person) else "press", "moves_from": _CALLING}


def fitted(row: Mapping[str, Any], *, alone: bool = False, comes_for: bool = False, later: bool = False) -> dict[str, Any]:
    """Somebody's habit settled as they are put into a fight. Nobody keeps away without a shot. A foe ``alone`` holds
    only by its author's word, and so does a person in a fight that came for the hero (``comes_for``: the watch, a
    hunting faction). Nobody who joins ``later`` holds: they come with nowhere of their own to keep."""
    out = dict(row)
    given_by, moves = _s(out.pop("moves_from", "")), moves_of(row)
    if moves == "keep_away" and not distance.ranged_foe(row):
        moves = "press"
    if moves == "hold" and (later or given_by != _AUTHOR and alone or given_by == _CALLING and comes_for):
        moves = "press"
    built = _built(out) if _s(row.get("kind")) != "person" else {}
    return {**out, "moves": moves, **built}


def _built(row: dict[str, Any]) -> dict[str, Any]:
    """A creature's size, reach and pace as a fight has them (section 9): what its author left out by its size and its
    archetype. What every body has anyway, one square, a reach of one and an ordinary pace, isn't written down."""
    said = {key: row.pop(key, None) for key in ("size", "reach", "pace")}
    size = distance.size_of(said)
    reach = said["reach"] if said["reach"] in distance.REACHES else min(size, 2)
    pace = distance.pace_of(said) if said["pace"] else PACE_OF.get(_s(row.get("archetype")), "")
    return {key: value for key, value, usual in (("size", size, 1), ("reach", reach, 1), ("pace", pace, "")) if value != usual}


def sight(combat: Mapping[str, Any], ground: Any, actor_id: str) -> bool:
    """Whether the hero sees somebody where they stand now."""
    return ground is not None and ground.shot(combat, "player", actor_id) is not None


def saw(combat: Mapping[str, Any], ground: Any, actor_id: str, moves: str) -> None:
    """The hero sees somebody do what their habit is (section 15), and knows it from then on."""
    row = _d(_d(combat.get("participants")).get(actor_id))
    if row and moves_of(row) == moves and sight(combat, ground, actor_id):
        row["shown"] = moves


def known(row: Mapping[str, Any]) -> str:
    """The habit the hero has seen of somebody, while it is still theirs."""
    shown = _s(row.get("shown"))
    return shown if shown and shown == moves_of(row) else ""


def _kinds(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.ecology_of(simulation)).get("bestiary"))


def recalled(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A creature as it joins, its habit known already where the hero has seen its kind do the same (Q-960)."""
    noted = _s(_d(_kinds(simulation).get(_s(row.get("definition_id")))).get("habit"))
    return {**row, "shown": noted} if noted and _s(row.get("kind")) != "person" and noted == moves_of(row) else dict(row)


def noticed(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the bestiary learns of how kinds of creature fight: what one was seen to do, where it is what its kind does
    and not what this one alone was brought to (by a phase, or by having no place to hold)."""
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    out: dict[str, dict[str, Any]] = {}
    for row in map(_d, _d(combat.get("participants")).values()):
        kind, shown = _s(row.get("definition_id")), _s(row.get("shown"))
        if not shown or not kind or _s(row.get("kind")) == "person" or _d(_kinds(simulation).get(kind)).get("habit") == shown:
            continue
        definition = campaign_creature_definition(simulation, kind)
        if definition and fitted({**row, **of_creature(definition)})["moves"] == shown:
            out[kind] = {"habit": shown}
    return out


def takes_up(row: dict[str, Any], *, moves: str = "", tactics: str = "", pace: str = "") -> None:
    """A phase begins, and brings its own way of fighting; what it doesn't name stays (section 6)."""
    if moves in HABITS:
        settled = fitted({**row, "moves": moves, "moves_from": _AUTHOR})["moves"]
        if settled != moves_of(row):
            for key in ("post", "idle", "watched", "shown"):
                row.pop(key, None)
        row["moves"] = settled
    for key, value in (("tactics", tactics), ("pace", pace)):
        if value:
            row[key] = value


__all__ = ["BY_ARCHETYPE", "HABITS", "fitted", "known", "moves_of", "noticed", "of_creature", "of_person", "recalled", "saw",
           "sight", "takes_up"]
