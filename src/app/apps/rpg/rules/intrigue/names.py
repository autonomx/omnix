"""A false name (stealth-and-intrigue.md, section 6): what the hero may call themself, who hears it, and who believes
it. The name a reading gives is a proposal: it counts only when the player's own words say it. Pure."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import GuiseLooked, StateChange, TakenFor
from app.apps.rpg.rules.dialogue.names import tells_who_they_are
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import Looked, believers, look, written

ENOUGH = "You have gone by enough names in this coat."
ENOUGH_FACE = "You have gone by enough names here."
WHICH = "What name do you give?"
_INTRODUCES = re.compile(r"\bintroduc\w*\b|\bmy name\b", re.IGNORECASE)


@dataclass(frozen=True)
class Given:
    """What came of a name given in talk: ``name`` as it counts ("" when it is only talk), who made what of it, its
    changes, and ``refused``: why it wasn't taken."""

    name: str = ""
    looks: tuple[Looked, ...] = ()
    changes: list[StateChange] = field(default_factory=list)
    refused: str = ""


def said_in(words: str, name: str) -> bool:
    return bool(name) and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", words, re.IGNORECASE) is not None


def tidy(name: str) -> str:
    """A proposed name without the words around it: one line, no quotes or closing stops."""
    return " ".join(_s(name).split()).strip(" \"'“”‘’.,;:!?")


def a_name(simulation: Mapping[str, Any], said: str, proposed: str, true_name: str, listener: str = "") -> str:
    """The false name a line gives, or "": its words stand in the player's line, it has at most forty letters, and it
    is neither the hero's own (nor a part of it) nor that of a person of this world the listener knows."""
    name = tidy(proposed)
    if not name or len(name) > B.NAME_MOST or not said_in(said, name) or not re.search(r"[^\W\d_]", name):
        return ""
    own = {part.casefold() for part in [true_name, *true_name.split()] if part}
    if name.casefold() in own:
        return ""
    return "" if _somebody_known(simulation, name, listener) else name


def _somebody_known(simulation: Mapping[str, Any], name: str, listener: str) -> bool:
    """Whether the name is that of a person of this world whom ``listener`` knows: somebody of their settlement, of
    their group, their kin, or the listener themself."""
    from app.apps.rpg.rules.crime.law import world_of
    from app.apps.rpg.foundation.state.kin import kin_of

    world = world_of(simulation)
    people = _d(world.get("npcs"))
    own = _d(people.get(listener))
    group = _s(own.get("faction_id"))
    town = S.here(simulation, _s(own.get("location_id")))
    kin = kin_of(simulation, listener) if listener else {}
    for npc_id, row in people.items():
        if _s(_d(row).get("name")).casefold() != name.casefold():
            continue
        if npc_id == listener or npc_id in kin or (group and _s(_d(row).get("faction_id")) == group):
            return True
        if town and S.here(simulation, _s(_d(row).get("location_id") or _d(row).get("home_id"))) == town:
            return True
    return False


def introduces(said: str) -> bool:
    return _INTRODUCES.search(said or "") is not None


def hearers(simulation: Mapping[str, Any], spoken_to: str) -> list[str]:
    """Who hears a name given here: whoever is present and awake, those spoken to first. The party's own know it."""
    from app.apps.rpg.rules.crime.notice import present
    from app.apps.rpg.rules.intrigue.seen_as import knows_whom

    found = present(simulation).awake
    return list(dict.fromkeys([*([spoken_to] if spoken_to and not knows_whom(simulation, spoken_to) else []),
                               *sorted(npc for npc in found if not knows_whom(simulation, npc))]))


def give(simulation: Mapping[str, Any], spoken_to: str, said: str, proposed: str, true_name: str) -> Given:
    """The hero names themself to ``spoken_to`` in the line ``said``. A line that introduces the hero without a name
    gives the one last used with the look worn, or asks for one; with a bare face it is the hero's own, as before."""
    name = a_name(simulation, said, proposed, true_name, spoken_to)
    shown = S.look_now(simulation)
    if not name and tells_who_they_are(said, true_name):
        return Given(changes=owned_up(simulation, spoken_to))
    if not name:
        if not S.worn(simulation) or not introduces(said) or tidy(proposed) or said_in(said, true_name):
            return Given()
        used = S.names_of(simulation, shown)
        if not used:
            return Given(refused=WHICH)
        name = used[-1]
    used = S.names_of(simulation, shown, S.here(simulation))
    kept = next((one for one in used if one.casefold() == name.casefold()), "")
    if not kept and len(used) >= B.NAMES_MOST:
        return Given(refused=ENOUGH if shown != B.FACE else ENOUGH_FACE)
    name = kept or name
    found = [look(simulation, npc, name=name) for npc in hearers(simulation, spoken_to)]
    changes = [change for one in found
               for change in written(simulation, one, name=name, told=one.npc_id == spoken_to)]
    changes += believers(simulation, [one.npc_id for one in found if one.fooled], name=name, first=[spoken_to])
    return Given(name=name, looks=tuple(found), changes=changes)


def owned_up(simulation: Mapping[str, Any], spoken_to: str) -> list[StateChange]:
    """The hero says who they are: whoever hears it and took them for somebody else knows, and nobody is told twice. One
    who had grown wary since learns whom they had believed before."""
    from app.apps.rpg.rules.intrigue.seen_as import seen_as
    from app.apps.rpg.rules.people_memory import today

    if not S.part_of(simulation):
        return []
    out: list[StateChange] = []
    for npc in hearers(simulation, spoken_to):
        seen = seen_as(simulation, npc)
        if not seen.fooled:
            before = _believed_before(simulation, npc)
            if before is not None:
                out.append(GuiseLooked(npc_id=npc, look=S.look_now(simulation), seen=B.KNOWS, day=today(simulation),
                                       told=True, owned=True, name=before))
            continue
        out.append(GuiseLooked(npc_id=npc, look=seen.look, seen=B.KNOWS, day=today(simulation), told=True, owned=True,
                               name=seen.name if seen.look == B.FACE else ""))
        if S.taken(simulation, npc):
            out.append(TakenFor(npc_id=npc, gone=True))
    return out


def _believed_before(simulation: Mapping[str, Any], npc_id: str) -> str | None:
    """The name ("" for a coat's) under which somebody who no longer believes the hero remembers them as they go now;
    ``None`` where there is nothing to find out."""
    from app.apps.rpg.rules.dialogue.names import knows_hero_name
    from app.apps.rpg.rules.intrigue.seen_as import coat_known
    from app.apps.rpg.rules.people_memory import memories_kept

    look = S.look_now(simulation)
    row = S.looked(simulation, npc_id, look)
    names = _d(row.get("names"))
    if row.get("seen") == B.KNOWS or coat_known(simulation, npc_id, look) \
            or look == B.FACE and knows_hero_name(simulation, npc_id):
        return None
    for memory in reversed(memories_kept(simulation, npc_id)):
        guise = _d(memory.get("guise"))
        name = _s(guise.get("name")) if look == B.FACE else ""
        if guise.get("look") == look and memory.get("knew") is not True and names.get(name) != B.KNOWS:
            return name
    return None


def in_use(simulation: Mapping[str, Any], npc_id: str = "") -> str:
    """The name the hero goes by now, for the sheet and the status row: the one ``npc_id`` was given, else the last
    used with the look worn, or with a bare face in this settlement."""
    from app.apps.rpg.rules.intrigue.seen_as import seen_as

    if npc_id:
        return seen_as(simulation, npc_id).name
    used = S.names_of(simulation, S.look_now(simulation), S.here(simulation))
    return used[-1] if used else ""
