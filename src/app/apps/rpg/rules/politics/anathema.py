"""Anathema (belief-and-culture.md, section 10.2; Q-477, Q-540): politics' ``excommunicate`` move. Pure.

A polity whose kit allows the move and whose block names its ``creed`` takes up the ``faith`` issue at its sitting:

- **To declare** against the hero, when a ``profaned`` word of the hero's against its creed has reached its seat and
  is not forgiven; against a ruler of another polity, when that ruler is the subject the matter names (no signal
  draws one yet: such a row comes only by a decision naming them).
- **To pardon** (lift) an anathema against the hero once they have been forgiven by its creed since it was declared
  (a penance completed under it).

The sitting decides it as any matter (``sitting.decide``): a ``devout`` bloc leans toward acting on ``faith``. A
passed declaration is ``AnathemaDeclared`` with its word (weight 4, from the seat); a pardon ``AnathemaLifted``
(``sitting``), told as a pardon. Politics' day removes a row whose subject has died or whose ruler subject has left
office (``death``, ``office``), with no word. One anathema a (polity, subject) at a time; politics alone writes them.

Against a ruler, the anathema is the daily cause ``anathema`` of the declared ruler's own polity, once its word has
reached that polity's seat, where its governed hold the creed at a quarter or more (weighted by households) and it
has a ``devout`` bloc; the base is −1 where the devout blocs' influence together is under 50.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import AnathemaDeclared, AnathemaLifted, StateChange
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.state.settlements import settlement_at

ISSUE = "faith"
DECLARE, PARDON = "excommunicate", "pardon"
PRESSURE = 60  # a faith matter presses at this (above the matter's 30)
HERO = "hero"
QUARTER_K = 250
DEVOUT_STRONG = 50
DEVOUT_LEAN = 1  # a devout bloc's stance on the faith issue where it authors none
MINUTES_PER_DAY = 1440


def rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The anathemas in force, by ``<polity>|<subject>``."""
    return {key: _d(row) for key, row in _d(S.section(simulation).get("anathemas")).items()}


def row_of(simulation: Mapping[str, Any], polity_id: str, subject: str) -> dict[str, Any]:
    return rows(simulation).get(f"{polity_id}|{subject}", {})


def in_force_words(simulation: Mapping[str, Any]) -> set[str]:
    """The words of the anathemas in force: word keeps them past its clock (section 10.2)."""
    return {_s(row.get("word")) for row in rows(simulation).values() if _s(row.get("word"))}


def _kit(polity: Mapping[str, Any]) -> K.Kit:
    return K.KITS.get(_s(polity.get("kit"))) or K.kit_of({}, "")


def creed_of(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The polity's creed where its kit allows the move and the world has that creed, else ""."""
    from app.apps.rpg.rules.belief import world as W

    polity = S.polity(simulation, polity_id)
    creed_id = _s(polity.get("creed"))
    return creed_id if creed_id and DECLARE in _kit(polity).moves and W.creed(simulation, creed_id) else ""


def _seat_settlement(simulation: Mapping[str, Any], polity_id: str) -> str:

    seat = _s(S.polity(simulation, polity_id).get("seat"))
    return settlement_at(simulation, seat) or seat


def _unforgiven_words(simulation: Mapping[str, Any], creed_id: str) -> list[Mapping[str, Any]]:
    """The hero's profaned words against ``creed_id`` that the creed's forgiveness has not reached."""
    from app.apps.rpg.foundation.state import belief_record as B
    from app.apps.rpg.foundation.state import word_book as WS

    through = B.forgiven_through(simulation, creed_id)
    out = []
    for row in WS.words(simulation).values():
        belief = row.get("belief")
        if (_s(row.get("act")) != "profaned" or _s(row.get("actor")) != WS.HERO or not isinstance(belief, Mapping)
                or not any(_s(_d(item).get("kind")) == "creed" and _s(_d(item).get("id")) == creed_id
                           for item in belief.get("violations") or ())):
            continue
        if through is None or int(row.get("minute") or 0) > through:
            out.append(row)
    return out


def _profaned_heard(simulation: Mapping[str, Any], polity_id: str, creed_id: str, day: int) -> bool:
    """A profaned word of the hero's against ``creed_id``, unforgiven, that has reached the polity's seat."""
    from app.apps.rpg.rules.word import telling as T

    seat = _seat_settlement(simulation, polity_id)
    return bool(seat) and any(T.arrived(row, seat, day) for row in _unforgiven_words(simulation, creed_id))


def _judging(simulation: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.belief import world as W

    return W.judging_on(simulation)


def signal(simulation: Mapping[str, Any], polity_id: str, day: int) -> tuple[int, str, str]:
    """The faith issue's (pressure, proposal, subject): 0 when nothing presses."""
    creed_id = creed_of(simulation, polity_id)
    if not creed_id:
        return 0, "", ""
    held = row_of(simulation, polity_id, HERO)
    if held:
        from app.apps.rpg.foundation.state import belief_record as B

        # forgiven for every profanation of the creed, before the declaration or after it: the way back stays open
        forgiven = B.forgiven_through(simulation, creed_id) is not None and not _unforgiven_words(simulation, creed_id)
        return (PRESSURE, PARDON, HERO) if forgiven else (0, "", "")
    if not _judging(simulation):  # no anathema proposal against the hero under Light (section 16)
        return 0, "", ""
    return (PRESSURE, DECLARE, HERO) if _profaned_heard(simulation, polity_id, creed_id, day) else (0, "", "")


def carried(simulation: Mapping[str, Any], polity_id: str, proposal: str, subject: str, day: int
            ) -> list[StateChange]:
    """What a passed faith decision sets: the declaration or the lift (its word made by word's politics step)."""
    creed_id = creed_of(simulation, polity_id)
    if not creed_id or not subject:
        return []
    held = row_of(simulation, polity_id, subject)
    # a sitting decides on the matter as it stands that day: a hero forgiven since the sitting was called is not
    # declared (the proposal was the signal's of days before)
    if proposal == DECLARE and not held and (subject != HERO or (
            _judging(simulation) and _profaned_heard(simulation, polity_id, creed_id, day))):
        return [AnathemaDeclared(polity_id=polity_id, subject=subject, creed=creed_id, day=day,
                                 word_id=f"anathema:{polity_id}:{subject}:{day}")]
    if proposal == PARDON and held:
        return [AnathemaLifted(polity_id=polity_id, subject=subject, why="sitting", day=day)]
    return []


def removed(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The rows whose reason has gone (politics' day): a dead subject, or a ruler subject out of office."""
    from app.apps.rpg.foundation.state import kinship as Kin

    made: list[StateChange] = []
    for row in rows(simulation).values():
        subject, polity_id = _s(row.get("subject")), _s(row.get("polity"))
        if subject == HERO or not subject:
            continue
        if not Kin.alive(simulation, subject):
            made.append(AnathemaLifted(polity_id=polity_id, subject=subject, why="death", day=day))
        elif not ruled_by(simulation, subject):
            made.append(AnathemaLifted(polity_id=polity_id, subject=subject, why="office", day=day))
    return made


def ruled_by(simulation: Mapping[str, Any], person: str) -> str:
    """The polity whose ruler's office ``person`` holds ("" for none)."""
    for polity_id, polity in sorted(S.polities(simulation).items()):
        for office in _d(_d(polity).get("offices")).values():
            if _s(_d(office).get("kind")) == "ruler" and S.acting(_d(office)) == person:
                return polity_id
    return ""


def _quarter_held(simulation: Mapping[str, Any], polity_id: str, creed_id: str) -> bool:
    """The polity's governed hold ``creed_id`` at a quarter or more, weighted by the economy's households."""
    from app.apps.rpg.rules.belief import world as W
    from app.apps.rpg.rules.politics.legitimacy import ground_settlements

    weighted = total = 0
    for sid in ground_settlements(simulation, polity_id):
        households = max(1, _households(simulation, sid))
        share = dict(W.shares(simulation, sid)).get(creed_id, 0)
        weighted += share * households
        total += households
    return bool(total) and weighted >= QUARTER_K * total


def _households(simulation: Mapping[str, Any], settlement: str) -> int:
    from app.apps.rpg.rules.economy.market_trade import model_of

    place = _d(_d(_d(model_of(simulation)).get("settlements")).get(settlement))
    value = place.get("households")
    return value if isinstance(value, int) and not isinstance(value, bool) else 1


def _devout_influence(polity: Mapping[str, Any]) -> int:
    return sum(int(_d(row).get("influence") or 0) for row in _d(polity.get("blocs")).values()
               if _d(row).get("devout") is True)


def cause(simulation: Mapping[str, Any], polity_id: str, day: int) -> tuple[list[str], int | None]:
    """The ``anathema`` cause today for ``polity_id`` (its subjects: the declaring polities) and its base (None for
    the kit's own; −1 where the devout blocs are weak)."""
    from app.apps.rpg.foundation.state import word_book as WS
    from app.apps.rpg.rules.word import telling as T

    polity = S.polity(simulation, polity_id)
    devout = _devout_influence(polity)
    if not any(_d(row).get("devout") is True for row in _d(polity.get("blocs")).values()):
        return [], None
    seat = _seat_settlement(simulation, polity_id)
    found = []
    for row in rows(simulation).values():
        subject, by = _s(row.get("subject")), _s(row.get("polity"))
        if subject == HERO or by == polity_id or ruled_by(simulation, subject) != polity_id:
            continue
        word = WS.word(simulation, _s(row.get("word")))
        if not word or not seat or not T.arrived(word, seat, day):
            continue
        if _quarter_held(simulation, polity_id, _s(row.get("creed"))):
            found.append(by)
    return sorted(set(found)), (-1 if found and devout < DEVOUT_STRONG else None)


__all__ = ["DECLARE", "DEVOUT_LEAN", "HERO", "ISSUE", "PARDON", "PRESSURE", "carried", "cause", "creed_of",
           "in_force_words", "removed", "row_of", "rows", "ruled_by", "signal"]
