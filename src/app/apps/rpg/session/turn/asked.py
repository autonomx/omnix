"""What the play screen asks for by name rather than in words (a card, a pack button, a click on the map), and the three
answers an act has for it: the turn it makes (``Act``), why it cannot be done now (``Refused``: no turn is taken), or the
roll the player makes first (``Offered``). The acts themselves are listed in ``structured.py``."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolved import Resolution

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.travel_means import TravelResolution

NOT_NOW = "That cannot be done now."


@dataclass(frozen=True)
class Asked:
    """One structured action, on the campaign its turn starts from."""

    session: dict[str, Any]
    action: Mapping[str, Any]
    text: str = ""
    session_id: str = ""
    trace_id: str = ""

    @property
    def simulation(self) -> dict[str, Any]:
        return _d(_sections.simulation_state_of(self.session))

    @property
    def turn(self) -> int:
        """The turn being played."""
        return _sections.turn_count_of(self.session) + 1

    @property
    def revision(self) -> int:
        return int(_sections.state_revision_of(_sections.runtime_state_of(self.session)) or 0)

    @property
    def fighting(self) -> bool:
        return _d(_sections.combat_state_of(self.simulation)).get("active") is True


@dataclass(frozen=True)
class Act:
    """The turn the action makes. ``resolve`` resolves its plan again on the same campaign (``run_planned_turn``)."""

    planned: PlannedAction
    reading: IntentCandidate
    resolution: Resolution
    resolve: Callable[[PlannedAction], Resolution | None] | None = None


@dataclass(frozen=True)
class Refused:
    """Why it cannot be done now; no turn is taken. ``more`` goes with the answer (what the player could do instead)."""

    error: str
    detail: str = NOT_NOW  # "" for a request that names nothing there is: the error says it
    status_code: int = 409
    more: Mapping[str, Any] = field(default_factory=dict)

    def answer(self) -> dict[str, Any]:
        return {"ok": False, "error": self.error, "status_code": self.status_code,
                **({"detail": self.detail} if self.detail else {}), **self.more}


@dataclass(frozen=True)
class Offered:
    """The player rolls it themselves (dice.md): offered, and nothing taken."""

    offer: Mapping[str, Any]


Answer = Act | Refused | Offered


def button(family: str = "status", *, reason: str, target_id: str | None = None, **more: Any) -> IntentCandidate:
    """The reading of a button: what it says it is, with no doubt about it."""
    return IntentCandidate(family=family, target_id=target_id, confidence=1.0, reason=reason, **more)  # type: ignore[arg-type]


def refused_by(error: str, outcome: RuleOutcome | Resolution | TravelResolution, **more: Any) -> Refused:
    return Refused(error, " ".join(outcome.lines), more=more)


def noted(kind: str, outcome: RuleOutcome, planned: PlannedAction, **shown: Any) -> Answer:
    """What takes no time and asks no model: the rule's changes with the game's own line, or its refusal."""
    if outcome.refused:
        return refused_by(f"{kind}_refused", outcome)
    return Act(planned, button(reason=kind), Resolution(outcome.changes, outcome.lines, told=False, action_result={
        "kind": kind, **shown, "detail": " ".join(outcome.lines)}))


__all__ = ["Act", "Answer", "Asked", "NOT_NOW", "Offered", "Refused", "button", "noted", "refused_by"]
