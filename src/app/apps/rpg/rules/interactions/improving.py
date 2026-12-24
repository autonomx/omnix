"""A piece of gear made one tier better (EV-5, gear-and-items.md section 4): by a seller for coin (``trade.improve``),
or by the hero's own hands (docs/rpg/design/professions.md, sections 6 and 7). Pure."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


def numbers_read(piece: Mapping[str, Any], level: int) -> list[tuple[dict[str, int], dict[str, int]]]:
    """What the hero reads of a piece now and as they grow to its own level: rows below them are past."""
    from app.apps.rpg.rules.interactions import gear

    return [(gear.row_for(piece, wearer), gear.bonuses_for(piece, wearer))
            for wearer in range(level, max(level, int(piece.get("level") or 1)) + 1)]


def one_tier(simulation: Mapping[str, Any], before: Mapping[str, Any]) -> dict[str, Any] | None:
    """``before`` one tier better. A tier is an eighth of the band, so in a narrow band one eighth may change no
    number: the work goes on to the next place where one changes, as one tier. None when nothing changes anywhere (the
    top of its band, or numbers a running campaign's piece kept above it)."""
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import band_of, hero_level

    level, tier = hero_level(simulation), int(before.get("tiers") or 0)
    after = gear.improved(before, band_of(simulation), wearer_level=level)
    old = numbers_read(before, level)
    while numbers_read(after, level) == old and after.get("position") is not None and float(after["position"]) < 1.0:
        after = gear.improved(after, band_of(simulation), wearer_level=level)
    if numbers_read(after, level) == old:
        return None
    if int(after.get("tiers") or 0) != tier + 1:
        after = {**{key: value for key, value in after.items() if key != "fingerprint"}, "tiers": tier + 1}
        after["fingerprint"] = gear.fingerprint(after)
    return after


@dataclass(frozen=True, slots=True)
class Better:
    """A piece one tier better: its change, its new snapshot, and what the hero reads of the gain."""

    change: Any
    after: dict[str, Any]
    gains: str


def made_better(simulation: Mapping[str, Any], item_id: str, before: Mapping[str, Any]) -> Better | None:
    """The carried piece with the snapshot ``before`` one tier better; None when no number would change."""
    from app.apps.rpg.foundation.state.changes import ItemImproved
    from app.apps.rpg.rules.crafts.orders import made_for, marked
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.gear_items import hero_level

    after = one_tier(simulation, before)
    if after is None:
        return None
    level = hero_level(simulation)
    # what the hero reads now: the row's numbers and its properties' strengths (a ring's grow by steps)
    old = {**gear.row_for(before, level), **gear.bonuses_for(before, level)}
    new = {**gear.row_for(after, level), **gear.bonuses_for(after, level)}
    gains = ", ".join(f"{key.replace('_', ' ')} {old.get(key, 0)} to {value}" for key, value in new.items()
                      if value != old.get(key)) or "the gain shows as you grow into it"
    new_id = gear.instance_id(after)
    if order := made_for(simulation, item_id):  # a piece somebody ordered stays theirs (professions.md, 9)
        new_id = marked(new_id, order)
    return Better(ItemImproved(item_id=item_id, tier=int(before.get("tiers") or 0) + 1,
                               new_item_id=new_id, gear=after), after, gains)


__all__ = ["Better", "made_better", "numbers_read", "one_tier"]
