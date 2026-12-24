"""What the perks' tests share: one skill that covers every check, perks bought on it, and a die that falls as told."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from app.apps.rpg.foundation.core.d20 import Rolled
from app.apps.rpg.rules import checks

KNACK, OTHER = "knack", "other_knack"


def row(keeps: str, *, stronger: bool = False, skill: str = KNACK, name: str = "") -> dict[str, Any]:
    """A perk as the hero's growth keeps it."""
    return {"ability_id": f"{skill}_{keeps}{'_more' if stronger else ''}", "name": name or keeps.replace("_", " ").title(),
            "keeps": keeps, "skill_id": skill, **({"stronger": True} if stronger else {})}


def simulation_of(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def gifted(document: dict[str, Any], *perks: dict[str, Any], lift: int = 0,
           kinds: tuple[str, ...] = checks.CHECK_KINDS) -> dict[str, Any]:
    """The campaign with a hero whose one check skill covers ``kinds`` at +``lift``, and who has ``perks``."""
    document = copy.deepcopy(document)
    player = simulation_of(document)["player_state"]
    player["progression"] = {"xp": 0, "level": 1}
    player["skills"] = {KNACK: {"level": 1, "xp": 0, "attribute": "wisdom", "role": "check",
                                "checks": [*kinds, "steal", "medicine"],
                                "ranks": [{"rank": 1, "effects": [{"effect": "check", "amount": lift}]}]}}
    player["growth"] = {**player.get("growth", {}), "perks": list(perks)}
    return document


def fall(monkeypatch: pytest.MonkeyPatch, natural: int) -> None:
    """Every check's die shows ``natural``; no other roll is touched."""
    rolled = checks.rolls.d20

    def d20(seed: str, **more: Any) -> Rolled:
        return Rolled(natural) if seed.startswith("check.") else rolled(seed, **more)

    monkeypatch.setattr(checks.rolls, "d20", d20)
