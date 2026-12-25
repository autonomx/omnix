"""A claim made to somebody (stealth-and-intrigue.md, section 6), as a turn: they look, the lie is rolled as any
``deceive`` is, and what it came to is the claims' rule's (``rules/intrigue/claims.py``). None where the claim has no
use here: it is then only talk."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CheckResolved
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.tries_book import claimed as claimed_about
from app.apps.rpg.rules.checks import check
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.intrigue import claims
from app.apps.rpg.rules.intrigue.names import said_in, tidy
from app.apps.rpg.rules.intrigue.talk import approach
from app.apps.rpg.session.turn.acts.play import not_here
from app.apps.rpg.session.turn.resolved import done_in, next_turn, refuse, Resolution

MINUTES = 5  # a story nobody listens to


def claimed(session: Mapping[str, Any], simulation: Mapping[str, Any], target: str, slots: ReadingSlots,
            text: str = "") -> "Resolution | None":
    from app.apps.rpg.rules.dialogue.disposition import conversation_ended

    if not target:
        return None
    if (away := not_here(session, simulation, target)) is not None:
        return away
    if conversation_ended(simulation, target):
        return refuse(session, ["They won't hear another word from you today."])
    sender = slots.claim_name if said_in(text, tidy(slots.claim_name)) else ""  # whom the line really names
    claim = claims.use(simulation, target, slots.claim, name=sender, topics=slots.topics, step=slots.step)
    if claim is None:
        return None
    if claim.question:
        return refuse(session, [claim.question])
    named = approach(simulation, target, text, slots.given_name, _s(_sections.hero_of(session).get("name")))
    if named.refused:  # a name the hero can't give now, said with the claim
        return refuse(session, [named.refused])
    heard = claims.heard(named.simulation, target, claim.kind)
    first = [*named.changes, *heard.changes]
    if not heard.listens:
        return done_in(session, MINUTES, first, list(heard.lines), needs="standard_turn", paced=True)
    met = _d(_sections.simulation_state_of(reduce(dict(session), first)[0])) if first else simulation
    tried = check(met, "deceive", target, turn_key=str(next_turn(session).turn_count), difficulty=claim.difficulty,
                  subject=claim.subject,
                  about=claimed_about(claim.kind, claim.about, asks=claim.kind == claims.SENT_BY),
                  second_chance=True, quick_work=True)
    changes, lines = claims.landed(met, target, claim, tried.band)
    rolled = [_aimed(change, claim) if isinstance(change, CheckResolved) and tried.band in claims.WON else change
              for change in tried.changes]
    return done_in(session, tried.minutes, [*first, *rolled, *changes], [*tried.lines, *lines], needs="standard_turn",
                action_result={"kind": "check", **tried.record}, paced=True, rolls=tried.rolls)


def _aimed(change: CheckResolved, claim: claims.Use) -> CheckResolved:
    """A roll that won what a person keeps back is an ask of theirs met (rules/dialogue/asks.ask_consequences)."""
    if claim.kind != claims.SENT_BY:
        return change
    return change.model_copy(update={"subject": claim.about, "ask_id": claim.ask_id})


__all__ = ["claimed"]
