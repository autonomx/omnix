"""The campaign as a turn has it so far: one document, the changes made to it in order, and what they have to say.

Every step of a turn does the same thing: a rule reads the document as the steps before left it and returns changes;
the reducer writes them (AL019); the turn's pass over its facts notes them (``rules/later.py``); and they are kept, in
order, for the turn's record and for the steps after. ``TurnWorld.fold`` is that, once, for the runner
(``run.py``), what the turn led to (``consequences.py``) and the world's tick (``world_tick.py``). Nothing is saved
until the turn commits.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.reducer import copy_campaign, reduce
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.later import FactPass
from app.apps.rpg.rules.places.aftermath import aftermath
from app.apps.rpg.rules.stamp import Stamp
from app.apps.rpg.rules.word.nearest import Nearest
from app.apps.rpg.world.causal_runtime import pull_levers


class TurnWorld:
    """``document`` is the turn's own, changed in place: a caller whose document is somebody else's starts with
    :meth:`of`. ``facts``: the turn's pass over its facts. ``towns``: every place's nearest settlement, worked out once
    for as long as nothing written here changes the roads. ``minute``: when the stretch it stands for began, if the turn
    passes days (``rules/stamp.py``)."""

    def __init__(self, document: dict[str, Any], facts: FactPass | None = None, *, minute: int | None = None) -> None:
        self._held = [document]  # one cell, shared by the turn's parts
        self.facts = facts or FactPass(self.simulation)
        self.towns = Nearest()
        self.changes: list[StateChange] = []
        self.lines: list[str] = []
        self.minute = minute

    @classmethod
    def of(cls, document: Mapping[str, Any], facts: FactPass | None = None, *, minute: int | None = None) -> "TurnWorld":
        """One on a copy, ``document`` left as it is."""
        return cls(copy_campaign(document), facts, minute=minute)

    @property
    def document(self) -> dict[str, Any]:
        return self._held[0]

    @property
    def simulation(self) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(self.document))

    @property
    def runtime(self) -> dict[str, Any]:
        return _d(_sections.runtime_state_of(self.document))

    @property
    def revision(self) -> Stamp:
        """The campaign's revision, with the stretch's minute: what the ids made here are made of."""
        return Stamp(int(_sections.state_revision_of(self.runtime) or 0), self.minute)

    def fold(self, changes: Iterable[StateChange], lines: Sequence[str] = ()) -> list[StateChange]:
        """``changes`` written, noted and kept, with what is said of them; the changes, as they were kept."""
        made = list(changes)
        if made:
            self._held[0], patch = reduce(self.document, made, owned=True)
            self.towns.wrote(op["path"] for op in patch)
            self.changes += made
            self.facts.note(made)
        self.lines += lines
        return made

    def part(self) -> "TurnWorld":
        """A stretch of the same turn that keeps its own changes and lines, on the same document and the same facts: what
        one writes the other reads. Whoever asked for it places its changes and lines among the turn's."""
        made = TurnWorld(self.document, self.facts, minute=self.minute)
        made._held, made.towns = self._held, self.towns
        return made

    def anew(self, minute: int) -> "TurnWorld":
        """The next stretch of a turn in which days pass, from ``minute``: the same document, with its own changes, and a
        pass of its own over what comes true from here (``days.py``)."""
        made = TurnWorld(self.document, FactPass(self.simulation), minute=minute)
        made._held, made.towns = self._held, self.towns
        return made

    def lead_on(self, hero_at: str | None = None) -> None:
        """What the facts changed since the last pass lead to, that day (delayed-consequences.md, 3)."""
        made, said = facts_lead_on(self.facts, self.simulation)
        self.fold(made, said)
        self.fold(*aftermath(self.simulation, made, routines.clock(self.simulation), hero_at=hero_at))


def facts_lead_on(facts: FactPass, simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A pass over the turn's facts, with the causal runtime to pull the pressures they move, and the reducer to show
    it the world between two changes of one fact (a copy: the caller folds what the pass returns)."""
    def fold(world: Mapping[str, Any], changes: list[StateChange]) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(reduce({"simulation_state": dict(world)}, changes)[0]))

    return facts.run(simulation, fold=fold,
                     pull=lambda runtime, pulls, cause: pull_levers(runtime, pulls, cause=cause))


__all__ = ["TurnWorld", "facts_lead_on"]
