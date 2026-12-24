"""``courtship``: the way there for a pair World lives has chosen (docs/rpg/design/lives-that-change.md, section 2;
undertakings.md, section 5). Pure.

It picks nobody (Q-723): World lives (``family/lives.py``) pairs two of the world's people as a ``couple``; in the
season after, the one of the two with the lower id may court the other, in two talks both keep. Then both
characters and how well they suit (``lives.compatibility``) decide: **warmer** (each side a step warmer and a kept
``courting`` way of knowing each other), or **hurt** (each a step colder; the couple is family's to end, Q-725). Close
kin who are cold toward the other one mind: each such begins a ``quarrel`` with them (Q-724). Adults only, never the
hero's partner or anyone in a romance with the hero (World lives keeps those out already), nothing intimate.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "courtship"
ANSWERS = ()  # no trouble: a pair World lives chose (``candidates``)
LAWLESS = False
SEASON_DAYS = 90
MINDS = -1  # a close kin this cold toward the other one minds
CHANCE_LEAST, CHANCE_MOST = 10, 90  # how well they suit never makes it certain either way


def weight(character: Any) -> int:
    return character.trait("warmth") * 2


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    return []


def candidates(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int
               ) -> list[tuple[dict[str, Any], list[tuple[str, list[str]]]]]:
    """(the pair as a row, its way) when World lives paired them in the last season and they haven't courted."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.family.lives import TIE_PREFIX, on
    from app.apps.rpg.rules.social.ties import row_of

    if not on(simulation):
        return []
    partner = K.current_partner(simulation, npc_id)
    tie = K.partner_tie(simulation, npc_id, partner) if partner else {}
    if not K.is_person(simulation, partner) or npc_id > partner or _s(tie.get("state")) != "couple" \
            or not _s(tie.get("id")).startswith(TIE_PREFIX) or day - int(tie.get("since") or 0) > SEASON_DAYS:
        return []
    if not K.alive(simulation, partner) or K.is_minor(simulation, npc_id) or K.is_minor(simulation, partner):
        return []
    if "courting" in _d(row_of(simulation, npc_id, partner).get("kept")):
        return []
    row = {"id": "", "who": npc_id, "kind": "courting", "about": partner, "sum": 0, "state": "open",
           "life": KIND}
    return [(row, [("meet", [partner])])]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    partner = _s(trouble.get("about"))
    pairs = [(npc_id, partner, T.place_for(simulation, partner, settlement)),
             (partner, npc_id, T.place_for(simulation, npc_id, settlement))]
    steps = T.talks(simulation, pairs, settlement, day)
    if steps is None:
        return None
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"with": partner}, steps=steps)


raised = T.nothing
follows = T.follows


def _minding(simulation: Mapping[str, Any], one: str, other: str, today: int) -> list[StateChange]:
    """Close kin of ``one`` who are cold toward ``other`` begin a quarrel with them, once."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.troubles import open_of

    out: list[StateChange] = []
    for kin in K.close_kin(simulation, one):
        if not K.is_person(simulation, kin) or kin == other or ties.warmth(simulation, kin, other) > MINDS:
            continue
        if any(_s(row.get("kind")) == "quarrel" and _s(row.get("about")) == other for row in open_of(simulation, kin)):
            continue
        out.append(TroubleBegan(trouble={"id": f"trouble:{today}:{kin}:quarrel:{other}", "who": kin, "kind": "quarrel",
                                         "about": other, "sum": 0, "cause": {"from": "courtship"}, "since": today}))
    return out


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.family.lives import compatibility
    from app.apps.rpg.rules.settings import social
    from app.apps.rpg.rules.social import ties

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    one, other = T.leader(undertaking), _s(_d(undertaking.get("aim")).get("with"))
    chance = max(CHANCE_LEAST, min(CHANCE_MOST, 50 + 5 * compatibility(simulation, one, other)))
    warm = T.roll(simulation, "courtship", _s(undertaking.get("id")), today) < chance
    step = 1 if warm else -1
    out: list[StateChange] = []
    if social(simulation):
        out += [*ties.moved(simulation, one, other, step, "courting", today),
                *ties.moved(simulation, other, one, step, "courting", today)]
        if warm:
            out += ties.kept_word(simulation, one, other, "courting", today)
    out += [*_minding(simulation, one, other, today), *_minding(simulation, other, one, today)]
    return [*out, *T.ended(undertaking, today, "worked" if warm else "failed", {"warmer" if warm else "hurt": other})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "candidates", "follows", "means", "raised", "settled", "weight"]
