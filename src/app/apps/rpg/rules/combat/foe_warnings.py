"""What the player is told of a power a foe is preparing (docs/rpg/design/powers.md, section 7): what is coming, whom or
where it will strike, when, and what would stop or soften it.

It is worded from the fight as it stands at the very end of the turn, once its squares are known, and told once. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CombatAdvanced, StateChange
from app.apps.rpg.rules.combat import distance, foe_powers
from app.apps.rpg.rules.combat.exchange_lines import fighter_name
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.rules.powers import world


def _listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _where(combat: dict[str, Any], kept: Mapping[str, Any]) -> str:
    """Whom or what it will strike, ending the sentence."""
    if "squares" in kept:
        aimed = _s(kept.get("target_id"))
        if not kept.get("middle") or not distance.in_the_fight(participant(combat, aimed)):
            return "it breaks over the squares marked on the map"
        return f"it breaks over the squares marked around {fighter_name(combat, aimed, subject=False)}"
    names = [one for one in map(_s, _l(kept.get("names"))) if distance.in_the_fight(participant(combat, one))]
    if not names:
        return "it comes, though no one it was meant for is still there"
    return f"it strikes {_listed([fighter_name(combat, one, subject=False) for one in names])}"


def _answers(simulation: Mapping[str, Any], combat: dict[str, Any], foe_id: str, kept: Mapping[str, Any]) -> str:
    """What would stop it, what gets those it named clear, and what softens it."""
    shock = world.harm_kinds(simulation).get("shock")
    stops = ["hurting it badly", "silencing or stunning it", *([f"a strong hit with {shock.casefold()}"] if shock else [])]
    said = f"{', '.join(stops[:-1])} or {stops[-1]} would scatter it"
    said = said[:1].upper() + said[1:]
    names = [_s(one) for one in _l(kept.get("names")) if distance.in_the_fight(participant(combat, _s(one)))]
    party = [one for one in names if _s(participant(combat, one).get("side")) == "party"]
    at_you = _s(kept.get("target_id")) == "player"
    if "squares" in kept:  # whoever stands in them then, of either side (fight-tactics.md, 11)
        clear = "stepping out of those squares would spare you" if at_you else "whoever is out of those squares by then is spared"
    elif distance.on_the_grid(combat) and party:  # on the map one aimed at somebody names nobody else
        clear = ("getting out of its reach or its sight would spare you" if at_you
                 else "getting them out of its reach or its sight would spare them")
    elif party:
        whom = "you" if party == ["player"] else "you both" if len(party) == 2 and "player" in party else (
            "you all" if "player" in party else "them")
        clear = f"falling back would spare {whom}"
    else:
        clear = ""
    one = _s(foe_powers.powers_of(participant(combat, foe_id))[int(kept.get("power") or 0)].get("shape")) in {"", "one"}
    softer = "a raised guard would soften it" if ("squares" in kept and at_you) or "player" in party else (
        "guarding them would take it on yourself" if one and party else "")
    return "; ".join(part for part in (said, clear, softer) if part) + "."


def announced(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What the player is told at the turn's end, once the squares are known: each foe that took a place to hold
    (fight-tactics.md, 15), and what each began to prepare; and the fight with it marked as told."""
    fight = _d(_sections.combat_state_of(simulation))
    if fight.get("active") is not True:
        return [], []
    combat = deepcopy(fight)
    lines = []
    for foe_id, row in _d(combat.get("participants")).items():
        if _d(row).pop("took_place", None) and distance.in_the_fight(row):
            lines.append(f"{fighter_name(combat, foe_id, subject=True)} takes its stand, and holds its place.")
        kept = foe_powers.preparing(_d(row))
        if not kept or kept.get("told") or not distance.in_the_fight(row):
            continue
        row["preparing"]["told"] = True
        who, power = fighter_name(combat, foe_id, subject=True), _s(kept.get("name")) or "a power"
        lines.append(f"{who} gathers {power}: when its next turn comes, {_where(combat, kept)}."
                     # Of one the hero's own creature prepares: what it will do, and not how to stop it (12).
                     + (f" {_answers(simulation, combat, foe_id, kept)}" if distance.is_foe(combat, foe_id) else ""))
    return ([CombatAdvanced(combat_state=combat)], lines) if lines else ([], [])


__all__ = ["announced"]
