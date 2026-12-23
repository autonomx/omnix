"""Where the hero could let a power of their own off, and whom it would catch (docs/rpg/design/powers.md, section 4): what
a choice shows before anything is spent. The answers are the fight rule's own (``hero_acts.aimed``), so whoever a choice
names is whoever it strikes. Pure."""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import areas, hero_acts
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids
from app.apps.rpg.rules.powers.contract import Power

FOES_SHOWN = 2  # for a power aimed at one, how many it is offered against


@dataclass(frozen=True)
class Aim:
    target: str = ""  # the foe it is aimed at
    to: tuple[int, int] | None = None  # or the square a burst is centred on
    caught: areas.Caught = areas.Caught()


def ways_to_aim(simulation: Mapping[str, Any], effect: FightEffect, ground: Any = None) -> list[Aim]:
    """Where a power aimed at foes would do the most from where the hero stands, the best first; one refused when it can
    be aimed at nobody. For a power at one foe, the first two it can touch; for an area, the aim that catches the most,
    and for a burst also the empty square that catches more."""
    combat, power = _d(_sections.combat_state_of(simulation)), effect.power
    if power is None or not effect.aimed or not power.own:
        return []
    scene = hero_acts.Scene(simulation=simulation, combat=dict(combat), conditions={}, ground=ground)
    tried = [Aim(foe, caught=hero_acts.aimed(scene, foe, effect)) for foe in living_enemy_ids(dict(combat))]
    good = [aim for aim in tried if not aim.caught.refused]
    if not power.area:
        return good[:FOES_SHOWN] or tried[:1]
    best = sorted(good, key=lambda aim: -_worth(aim.caught))[:1]
    if power.shape == "burst" and scene.on_map:
        squares = sorted({cell for foe in ground.standing(combat).values() for cell in ground.burst(foe)})
        apart = [Aim(to=cell, caught=found) for cell in squares
                 if not (found := hero_acts.aimed(scene, "", effect, to=cell)).refused]
        wider = max(apart, key=lambda aim: _worth(aim.caught), default=None)
        if wider is not None and _worth(wider.caught) > max((_worth(aim.caught) for aim in best), default=0):
            best.append(wider)
    return best or tried[:1]


def _worth(caught: areas.Caught) -> int:
    """How much of it lands: two for the one aimed at, one for each other."""
    return 2 * bool(caught.aimed) + len(caught.others)


def caught_words(combat: Mapping[str, Any], power: Power, caught: areas.Caught) -> str:
    """The line under the choice: whom an area catches, who takes half of it, and whom it does nothing to."""
    if caught.refused or not power.area:
        return ""
    whole, half = _names(combat, caught.struck[:1] if caught.aimed else ()), _names(combat, caught.others)
    said = f"Catches {whole}" if whole else ""
    if half:
        said = f"{said}, and {half} by half" if said else f"Catches {half} by half"
    passed = _names(combat, caught.passed)
    return f"{said}; does nothing to {passed}" if passed else said


def _names(combat: Mapping[str, Any], foes: tuple[str, ...]) -> str:
    counted = Counter(hero_acts.called(combat, foe) for foe in foes)
    rows = [name if count == 1 else f"{name.removeprefix('the ')} ×{count}" for name, count in counted.items()]
    return rows[0] if len(rows) == 1 else f"{', '.join(rows[:-1])} and {rows[-1]}" if rows else ""


__all__ = ["Aim", "caught_words", "ways_to_aim"]
