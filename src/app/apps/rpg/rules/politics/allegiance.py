"""Allegiance and secession (politics.md, section 12; Q-348, Q-373). Pure.

**Allegiance** is a governed settlement's own loyalty to its sovereign, −100 to 100, starting at 50. It moves at the
world week's end by at most 5, from local causes: a heavy or crushing tax −2; a shortage left unanswered (no relief
paid to its households that week) −3; relief given +3; its sovereign's strongest bloc defied by a decision that week
−1; a quiet week +1 toward 50.

**Secession** doesn't wait on the centre: a settlement below −50 for two weeks, with a credible local organization
(a bloc of the sovereign above 30 influence with a living member who lives there), rolls weekly
(``politics:secession``, keyed by the week and the place): 10% at −50 rising to 40% at −100, times the Politics
setting (Calm: never). Success makes a runtime polity of the place, its member its ruler; failure costs 10 more
allegiance (the force sent waits for the war step).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    AllegianceMoved,
    PolityFounded,
    StateChange,
    TreasuryRequested,
)
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import polities as P
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import nearest_policy as _nearest

START, MOST_A_WEEK, LOW, LOW_WEEKS = 50, 5, -50, 2
HEAVY = frozenset({"heavy", "crushing"})


def of(simulation: Mapping[str, Any], settlement: str) -> dict[str, Any]:
    """A settlement's allegiance row: ``value`` and ``low_since`` (the day it fell below −50, or None)."""
    row = _d(S.part(simulation, S.ALLEGIANCE).get(settlement))
    return {"value": _int(row.get("value"), START), "low_since": row.get("low_since")}


def _relieved(simulation: Mapping[str, Any], settlement: str, day: int, week: int) -> bool:
    rows = _d(_d(_d(_sections.world_economy_of(simulation)).get(_book.LEDGER)).get(_book.OBLIGATIONS))
    obligations = S.part(simulation, S.OBLIGATIONS)
    return any(day - week < _int(_d(row).get("day")) <= day and _s(_d(row).get("result")) in ("paid", "short")
               and _s(_d(obligations.get(_s(_d(row).get("id")))).get("payee")) == _book.households_of(settlement)
               for row in rows.values())


def _defied_strongest(simulation: Mapping[str, Any], polity_id: str, day: int, week: int) -> bool:
    row = S.polity(simulation, polity_id)
    blocs = _d(row.get("blocs"))
    strongest = max(sorted(blocs), key=lambda bid: _int(_d(blocs[bid]).get("influence")), default="")
    return any(_s(_d(decision).get("polity")) == polity_id and day - week < _int(_d(decision).get("day")) <= day
               and strongest in _l(_d(decision).get("defied")) for decision in S.part(simulation, S.DECISIONS).values())


def weekly(simulation: Mapping[str, Any], polity_id: str, day: int, week: int) -> list[StateChange]:
    """The week's allegiance moves in the polity's ground."""
    out: list[StateChange] = []
    for settlement in G.ground_settlements(simulation, polity_id):
        row = of(simulation, settlement)
        value = row["value"]
        move = 0
        if _s(_nearest(simulation, settlement, "tax")) in HEAVY:
            move -= 2
        relieved = _relieved(simulation, settlement, day, week)
        if relieved:
            move += 3
        elif G.short_staples(simulation, settlement):
            move -= 3
        if _defied_strongest(simulation, polity_id, day, week):
            move -= 1
        if move >= 0 and value != START:
            move += 1 if value < START else -1
        move = max(-MOST_A_WEEK, min(MOST_A_WEEK, move))
        after = max(-100, min(100, value + move))
        low_since = row["low_since"] if after < LOW and isinstance(row["low_since"], int) else day if after < LOW else None
        if after != value or low_since != row["low_since"] or settlement not in S.part(simulation, S.ALLEGIANCE):
            out.append(AllegianceMoved(settlement_id=settlement, value=after, low_since=low_since))
    return out


def _local_leader(simulation: Mapping[str, Any], polity_id: str, settlement: str) -> str:
    """A living member of a bloc above 30 who lives at the settlement, by id."""
    from app.apps.rpg.rules.politics.succession import alive

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    world = _d(_sections.world_model_of(simulation))
    for _, bloc in sorted(_d(S.polity(simulation, polity_id).get("blocs")).items()):  # by id, as stored or not
        if _int(_d(bloc).get("influence")) <= 30:
            continue
        for person in sorted(_s(npc) for npc in _l(_d(bloc).get("members"))):
            home = _s(_d(people.get(person)).get("home_location_id") or _d(people.get(person)).get("location_id"))
            if alive(simulation, person) and (home == settlement or settlement_of(world, home) == settlement):
                return person
    return ""


def secession(simulation: Mapping[str, Any], polity_id: str, day: int, week: int) -> list[StateChange]:
    """Each settlement of the polity's ground that may break away rolls once a week."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.settings import amount

    scale = amount(simulation, "politics")
    if not scale:
        return []
    out: list[StateChange] = []
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    world = _d(_sections.world_model_of(simulation))
    for settlement in G.ground_settlements(simulation, polity_id):
        row = of(simulation, settlement)
        since = row["low_since"]
        if not isinstance(since, int) or day - since < LOW_WEEKS * week:
            continue
        leader = _local_leader(simulation, polity_id, settlement)
        if not leader or not P.may_make(simulation):
            continue
        chance_k = (100 + (min(-LOW, -row["value"]) - 50) * 6) * scale // 100  # 10% at −50 to 40% at −100
        roll = rng_for(seed, day // max(1, week), "politics:secession", stable_sub_index(settlement)).randrange(1000)
        if roll >= chance_k:
            out.append(AllegianceMoved(settlement_id=settlement, value=max(-100, row["value"] - 10), low_since=since))
            continue
        sovereign = S.polity(simulation, polity_id)
        kit = K.KITS.get(_s(sovereign.get("kit"))) or K.kit_of({}, "")
        kit = kit if kit.sovereign else K.KITS["frontier"]
        name = _s(_d(_d(world.get("locations")).get(settlement)).get("name")) or settlement
        founder = _s(_d(_d(world.get("npcs")).get(leader)).get("name"))
        new_id = P.runtime_id("seceded", settlement, day)
        record = P.authored({"name": P.runtime_name(kit, name, founder, P.naming(simulation)), "leader": leader, "polity": {
            "kit": kit.id, "ground": [settlement],
            "form": next((form for form in kit.forms if form != K.COUNCIL), kit.forms[0])}})  # its founder rules
        record = {**record, "origin": {"kind": "runtime", "cause": "secession", "founder": leader, "day": day},
                  "next_sitting": day + _int(record.get("sits"), 7)}
        out += [PolityFounded(polity_id=new_id, polity=record), TreasuryRequested(polity_id=new_id),
                *A.won(simulation, settlement, new_id, kit.takes, day),
                AllegianceMoved(settlement_id=settlement, value=START, low_since=None)]
    return out


__all__ = ["LOW", "START", "of", "secession", "weekly"]
