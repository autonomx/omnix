"""What the play screen shows of the hero's guise (stealth-and-intrigue.md, section 18): built from the ``intrigue``
part, which itself never goes to the browser, since it says who was fooled. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.wording import listed
from app.apps.rpg.foundation.state.party_book import person

HOLDS = {B.STRONG: "It looks right from every side.", B.SUCCESS: "It holds, if nobody looks long.",
         B.COST: "It holds from a distance."}


HIDDEN = {B.STRONG: "Nobody would look here.", B.SUCCESS: "Out of sight, if you keep still.",
          B.COST: "Barely out of sight."}


def hidden_card(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """That the hero is hidden, and how well; {} for one in plain sight."""
    from app.apps.rpg.rules.intrigue.hiding import concealed

    now = concealed(simulation)
    return {"how": HIDDEN.get(now.band, HIDDEN[B.COST])} if now else {}


NAMED = 4  # of those who saw through a look, how many are told by name


def told_name(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The false name the hero gave ``npc_id`` as they go now, in the same way whether they believe it or not, until
    they show that they know: then "" ."""
    shown = S.look_now(simulation)
    row = S.looked(simulation, npc_id, shown)
    if row.get("told"):
        return ""
    names = [_s(name) for name in _d(row.get("names")) if _s(name)]
    taken = S.taken(simulation, npc_id)
    if _s(taken.get("look")) == shown and _s(taken.get("name")):
        return _s(taken.get("name"))
    if len(names) > 1:  # the one last used stands last among the look's own
        used = S.names_of(simulation, shown, S.here(simulation))
        names.sort(key=lambda name: used.index(name) if name in used else -1)
    return names[-1] if names else ""


def on_card(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    name = told_name(simulation, npc_id)
    return {"told_name": name} if name else {}


def told(simulation: Mapping[str, Any]) -> list[str]:
    """The guise card in words, for a hero who asks how they stand with people; nothing for one who goes as themself."""
    card = guise_card(simulation)
    if not card:
        return []
    look, name = _s(card.get("look")), _s(card.get("name"))
    said = [f"You go as {look}" + (f", by the name of {name}." if name else ".") if look else
            f"Somebody here has you down as {name}: that is the name you gave them."]
    said += [_s(card["holds"])] if card.get("holds") else []
    said += [f"As that, you are looked for here: {', '.join(card['wanted'])}."] if card.get("wanted") else []
    seen = list(card.get("seen_through") or [])
    if len(seen) > NAMED + 1:  # a whole platform watched it put on: a few by name, and how many more
        seen = [*seen[:NAMED], f"{len(seen) - NAMED} others"]
    return said + ([f"{listed(seen)} {'have' if len(seen) > 1 else 'has'} seen through it."] if seen else [])


def _wanted(simulation: Mapping[str, Any]) -> list[str]:
    """What this look is looked for, as the notices where the hero stands say: "theft"."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import court, law
    from app.apps.rpg.rules.intrigue.arrests import sought_for

    here = routines.hero_location(simulation)
    law_id = law.law_at(simulation, here)
    cases = sought_for(simulation, law_id, here) if law_id else []
    return list(dict.fromkeys(court.offence_words(simulation, case) for case in cases))


def guise_card(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The status row's guise: the look, the name in use, how it holds, what it is looked for where the hero is, and
    who has shown that they see through it; {} for a hero who goes as themself. Never who was fooled."""
    from app.apps.rpg.rules.intrigue.names import in_use

    look, name = S.worn(simulation), in_use(simulation)
    if not look and not name:
        return {}
    out: dict[str, Any] = {"look": S.words(simulation, look) if look else "", "name": name}
    if look:
        row = S.guise(simulation, look)
        if row.get("kind") != B.COVERED:
            out["holds"] = HOLDS.get(_s(row.get("hold")), HOLDS[B.COST])
        wanted = _wanted(simulation)
        if wanted:
            out["wanted"] = wanted
        seen = sorted({_s(person(simulation, npc).get("name")) for npc, one in
                       _d(_d(S.part_of(simulation).get("looks")).get(look)).items()
                       if _d(one).get("told") and _d(one).get("seen") == B.KNOWS} - {""})
        if seen:
            out["seen_through"] = seen
    return out
