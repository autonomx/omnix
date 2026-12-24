"""Cheating at a game for coin (docs/rpg/design/leisure.md, section 2.5). Pure.

``attempt`` is the hero's one check before the first throw, and who noticed it. ``Attempt.answered`` is the crime of it once the
sitting is over: what came of the game decides the act, not the band. The opponent who noticed has lost nothing, so
theirs is a try; a win nobody at the table saw through is done; and a hero who thought better of it, unseen, did
nothing that anybody could answer. ``rules/leisure.play`` is the game around both.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.state.changes import ActCommitted, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import steal as S

KIND = "cheat"
WINS = frozenset({"strong", "success"})
BROKEN_OFF = 10  # minutes until an opponent who has seen it pushes back the chair
BARRED_DAYS = 30


@dataclass(frozen=True)
class Attempt:
    """The check at the table: its band, who noticed, and the scene they noticed it in."""

    band: str
    noticed: tuple[str, ...]
    scene: N.Scene
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    rolls: tuple[dict[str, Any], ...] = ()

    @property
    def caught(self) -> bool:
        """Whether the opponent noticed: the sitting is void, whatever the band."""
        return self.scene.victim in self.noticed

    @property
    def breaks_off(self) -> int:
        """The minutes a void sitting took."""
        return BROKEN_OFF

    @property
    def wins(self) -> bool:
        return not self.caught and self.band in WINS

    def answered(self, simulation: Mapping[str, Any], *, won: int, ended: int, turn_key: str) -> S.Reaction:
        """The act and what those who noticed do, at the minute the sitting ``ended``: ``won`` is the coin the cheat won,
        0 for none."""
        from app.apps.rpg.rules.intrigue import hiding
        from app.apps.rpg.rules.intrigue.marks import marked

        if not won and not self.noticed:
            return S.Reaction()
        scene, who = replace(self.scene, minute=ended), self.scene.victim
        act = marked(simulation, ActCommitted(
            act_id=S.act_id_for(turn_key), law_id=scene.law_id, kind=KIND, place_id=scene.place, victim_id=who,
            taken=[{"item_id": "coin", "quantity": won, "source": "pocket", "target": who, "place_id": scene.place}] if won
            else [], value=won, present=[*scene.present.awake, *scene.present.sleepers],
            companions=list(N.companions_at(simulation)),
            decisions=N.decisions_in(simulation, scene, self.noticed, took=bool(won)),
            band=self.band, outcome="done" if won else "failed", day=ended // L.MINUTES_PER_DAY, minute=ended, doer=""))
        found = hiding.found(simulation, self.noticed) if self.noticed and hiding.concealed(simulation) else []
        reacted = S.react(simulation, act, list(act.decisions), victim=who)
        return replace(reacted, changes=[act, *found, *reacted.changes])

    def kept(self, day: int) -> dict[str, Any]:
        """What the sitting records of it: the band, and who won't play with the hero for a month."""
        return {"cheat": self.band, "barred": list(self.noticed), "barred_until": day + BARRED_DAYS if self.noticed else 0}

    def told(self, name: str) -> str:
        """What came of the cheating itself, as the result says it before the game's own end."""
        if self.caught:
            return f"{name} catches you cheating and breaks off the game. No coin changes hands."
        done = "You cheat" if self.wins else "You think better of cheating halfway, and play on fairly"
        return f"{done}. {'Nobody notices it' if not self.noticed else f'{name} does not notice it, but others do'}."


def attempt(simulation: Mapping[str, Any], who: str, *, turn_key: str) -> Attempt:
    """The hero's hand at the table, and the eyes on it. A lit table: the dark helps neither."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    present = N.present(simulation, who)
    level = S.difficulty(simulation, present, pocket=True, covered=False)
    band, changes, lines, rolls = S._check(simulation, who, turn_key=turn_key, level=level)
    scene = replace(N.hero_scene(simulation, present, law_id=L.law_at(simulation, here)), cover=0)
    noticed = N.notices_in(simulation, scene, band=band, kind=KIND, turn_key=turn_key)
    return Attempt(band, tuple(noticed), scene, changes,
                   [line.replace("You try to steal", "You try to cheat", 1) for line in lines],
                   tuple({**row, "label": str(row.get("label") or "").replace("Steal", "Cheat", 1)} for row in rolls))


__all__ = ["Attempt", "BARRED_DAYS", "BROKEN_OFF", "KIND", "attempt"]
