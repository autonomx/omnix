"""The family card (docs/rpg/design/family.md, sections 12 and 17, step 7). Pure.

What the hero could tell of their own household, in words: the home and who keeps it, the children in their care and
how each is cared for, their own kin as a small tree (the hero's own and those met), a marriage's state, carers, a
spouse's request and feuds; and the family acts open now, each a command the player may send. Never a number (no
closeness, no trust), a wish not shown in play, or a person the hero has not met who is not their own kin.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.place_condition import out_of_use
from app.apps.rpg.rules.routines import hero_location

CARE_WORDS = {"cared": "cared for at home", "grace": "waiting for someone to care for them",
              "taken_in": "taken in by others", "with": "living with their other parent"}
TREE = (("parents", ("parent",)), ("siblings", ("sibling",)), ("partner", ("partner",)), ("children", ("child",)))


def _name(simulation: Mapping[str, Any], person: str) -> str:
    return _s(_d(K.people(simulation).get(person)).get("name")) or "someone"


def _known(simulation: Mapping[str, Any], person: str) -> bool:
    row = _d(K.people(simulation).get(person))
    return bool(row.get("hero_kin")) or person in _d(simulation.get("relationship_state")) or bool(
        _d(K.family_of(simulation).get("care")).get(person))


def _told(feud: Mapping[str, Any]) -> bool:
    """An open feud the hero knows of: its price was cried (``bounty``), or its avenger met them on the road."""
    return feud.get("status") == "open" and (feud.get("means") == "bounty" or feud.get("met") is not None)


def family_card(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The card, or {} for a hero with no household and no kin known."""
    family = K.family_of(simulation)
    home = _d(family.get("home"))
    card: dict[str, Any] = {}
    if home:
        keeper = _s(home.get("keeper"))
        locations = _d(_d(simulation.get("world_model")).get("locations"))
        card["home"] = {"place": _s(_d(locations.get(_s(home.get("place")))).get("name")) or "your home",
                        **({"keeper": _name(simulation, keeper)} if keeper and K.alive(simulation, keeper) else {}),
                        **({"away": "It can't be lived in as it is; the family stays with others until it is whole."}
                           if out_of_use(simulation, _s(home.get("place"))) else {})}
    children = []
    for child, care in sorted(_d(family.get("care")).items()):
        if not K.alive(simulation, child):
            continue
        state = _s(_d(care).get("state"))
        words = CARE_WORDS["with"] if _s(_d(care).get("with")) and state == "cared" else CARE_WORDS.get(state, "")
        children.append({"name": _name(simulation, child), "stage": K.stage_of(simulation, child),
                         **({"care": words} if words else {}),
                         **({"unnamed": True} if _d(K.people(simulation).get(child)).get("unnamed") is True else {})})
    if children:
        card["children"] = children
    close = K.close_kin(simulation, K.HERO)
    tree: dict[str, list[str]] = {}
    for branch, kin_words in TREE:
        names = [_name(simulation, other) for other, word in sorted(close.items())
                 if word in kin_words and _known(simulation, other)]
        if names:
            tree[branch] = names
    if tree:
        card["tree"] = tree
    spouse = K.current_partner(simulation, K.HERO)
    separated = next((K.other_end(tie, K.HERO) for tie in K.partner_ties(simulation, K.HERO)
                      if tie.get("state") == "separated"), "")
    if spouse:
        state = _s(K.partner_tie(simulation, K.HERO, spouse).get("state"))
        card["bond"] = f"{'married to' if state == 'wed' else 'with'} {_name(simulation, spouse)}"
    elif separated:
        card["bond"] = (f"separated from {_name(simulation, separated)}: still married by their custom; neither may "
                        "marry again")
    carers = [("a hand of the town" if carer.startswith("carer:hand:") else _name(simulation, carer))
              for carer in sorted(_d(family.get("carers")))]
    if carers:
        card["carers"] = carers
    requests = [_name(simulation, npc) for npc in sorted(_d(family.get("requests")))]
    if requests:
        card["requests"] = [f"{name} asks to end your marriage" for name in requests]
    feuds = [_name(simulation, _s(_d(row).get("avenger"))) for row in _d(family.get("feuds")).values()
             if _told(_d(row))]
    if feuds:
        card["feuds"] = [f"{name} seeks redress from you" for name in sorted(feuds)]
    acts = family_acts(simulation)
    if acts:
        card["acts"] = acts
    return card


def family_acts(simulation: Mapping[str, Any]) -> list[dict[str, str]]:
    """The family acts open now (section 17's ``kin`` acts), each a label and the command the player may send."""
    from app.apps.rpg.rules.economy.property import keeps_here

    family = K.family_of(simulation)
    out: list[dict[str, str]] = []
    if keeps_here(simulation) and _s(_d(family.get("home")).get("place")) != hero_location(simulation):
        # a house or room of the hero's own here, not yet their home: theirs to make so, partner or none (section 7)
        out.append({"label": "Make this your home", "command": "I make this place my home"})
    for child, care in sorted(_d(family.get("care")).items()):
        if not K.alive(simulation, child):
            continue
        if _d(K.people(simulation).get(child)).get("unnamed") is True:
            out.append({"label": "Name your child", "command": "I name my child "})
        if _s(_d(care).get("state")) == "taken_in":
            name = _name(simulation, child)
            out.append({"label": f"Bring {name} home", "command": f"I bring {name} home"})
    if _d(family.get("care")) and family.get("home") and not _d(family.get("carers")):
        out.append({"label": "Hire a carer", "command": "I hire someone to look after my children"})
    for npc in sorted(_d(family.get("requests"))):
        name = _name(simulation, npc)
        out += [{"label": f"Talk {name} round", "command": f"I try to talk {name} round about our marriage"},
                {"label": f"Agree with {name} to end it", "command": f"I agree to end my marriage to {name}"}]
    for row in sorted((_d(row) for row in _d(family.get("feuds")).values()), key=lambda row: _s(row.get("avenger"))):
        if _told(row) and K.alive(simulation, _s(row.get("avenger"))):
            name = _name(simulation, _s(row.get("avenger")))
            out.append({"label": f"Offer {name} a blood price", "command": f"I offer {name} a blood price"})
    first: dict[str, dict[str, Any]] = {}
    for act in out:
        first.setdefault(act["label"], act)
    return list(first.values())


__all__ = ["CARE_WORDS", "family_acts", "family_card"]
