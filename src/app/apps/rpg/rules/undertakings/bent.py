"""A bent: the character of someone nobody has met (docs/rpg/design/undertakings.md, section 4; Q-695). Pure.

Temperament and leanings are written by the model, and only for people who have been in a scene with the hero, so
everyone else would read as 3 in everything and no rule that asks for character would ever pick them. A bent is five
traits and perhaps one leaning, worked out from the campaign's seed and the person's id: the same every time, stored
nowhere. Once it has decided something that happened, the person is kept in ``bents`` (``CharacterKept``) and it is
who they are: ``profiles.profile_of`` reads it where it would have said 3, and a profile that comes in later has its
temperament replaced by it and its leanings give way to the bent's one.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import undertaking_figures as F
from app.apps.rpg.foundation.state.character_book import on_a_bent

TRAITS = ("warmth", "caution", "greed", "candour", "temper")


@dataclass(frozen=True)
class Bent:
    temperament: dict[str, int]
    leaning: tuple[str, str] | None = None  # (leaning, "for" or "against")

    def trait(self, name: str) -> int:
        return int(self.temperament.get(name, 3))

    def leans(self, name: str, stance: str = "for") -> bool:
        return self.leaning == (name, stance)


def bent_of(simulation: Mapping[str, Any], npc_id: str) -> Bent:
    """``npc_id``'s bent: seeded by the campaign and the id alone, so it never changes."""
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    rng = rng_for(seed, 0, "undertakings:bent", stable_sub_index(npc_id))
    values = range(1, 6)
    temperament = {trait: rng.choices(values, weights=F.BENT_WEIGHTS)[0] for trait in TRAITS}
    leaning = None
    if rng.randrange(100) < F.BENT_LEANING_IN:
        leaning = (rng.choice(F.BENT_LEANINGS), rng.choice(("for", "against")))
    return Bent(temperament, leaning)


def kept(simulation: Mapping[str, Any]) -> set[str]:
    """Whose bent is who they are."""
    return {_s(npc) for npc in _l(_d(_sections.undertakings_of(simulation)).get("bents")) if _s(npc)}


def on_bent(simulation: Mapping[str, Any]) -> set[str]:
    """Everyone read through their bent: those it is kept for, and those a change of character was laid over theirs
    (conduct-and-character.md, section 6; Q-850), however many are kept."""
    return kept(simulation) | on_a_bent(simulation)


def character_of(simulation: Mapping[str, Any], npc_id: str) -> Bent:
    """The character the choice reads: their written profile where they have one, else their bent."""
    from app.apps.rpg.rules.dialogue.profiles import has_profile, profile_of

    if has_profile(simulation, npc_id) or npc_id in on_bent(simulation):
        profile = profile_of(simulation, npc_id)
        leaning = next((row for row in profile.leanings if row[0] in F.BENT_LEANINGS), None)
        return Bent(dict(profile.temperament), leaning)
    return bent_of(simulation, npc_id)


def folded(simulation: Mapping[str, Any], npc_id: str, raw: Mapping[str, Any]) -> dict[str, Any]:
    """A profile coming into this campaign for someone in ``bents``: its temperament the bent's five numbers, its
    leanings giving way to the bent's one where the two disagree. As it was for anyone else."""
    if npc_id not in on_bent(simulation):
        return dict(raw)
    bent = bent_of(simulation, npc_id)
    out = {**raw, "temperament": dict(bent.temperament)}
    if bent.leaning and isinstance(raw.get("leanings"), Mapping):
        name, stance = bent.leaning
        out["leanings"] = {name: stance, **{key: value for key, value in _d(raw.get("leanings")).items() if key != name}}
    return out


__all__ = ["Bent", "TRAITS", "bent_of", "character_of", "folded", "kept", "on_bent"]
