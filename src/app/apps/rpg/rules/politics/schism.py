"""The ``schism`` challenge (belief-and-culture.md, section 10.3; Q-478, Q-518, Q-551). Pure.

It comes to a ``theocratic`` or ``sect`` polity that keeps a creed, at the world week's challenge roll
(``challenges.weekly``), after an uprising and a coup are ruled out: a bloc not the ruler's, above 30 influence, with
a living member whose home is in the polity's ground. Success is the challenge's own second draw; the member's
settlement breaks away under a runtime polity that keeps a runtime creed, both built by code:

- **The creed**: the parent's fields copied, ``relations`` set to ``heresy_of`` the parent, its observance places left
  to the parent (a place is one creed's), its secret dropped, and one tenet changed by the roll
  ``schism|<polity>|<day>``: one of the parent's flipped, or, where it has none, one of the eight leanings added with
  a stance from the same roll. Its name is built from the parent's and the place's.
- **The record**: ``{"id", "parent_creed", "new_creed", "seceding_settlements", "share", "seed", "day"}``, its share
  in thousandths the backing bloc's influence × 10: the part of the parent's believers there who turn (the resolver's
  schism stage, ``rules/belief/creeds.py``).
- **The polity**: the sovereign's kit (theocratic where it holds no ground of its own), ruled by the member, its creed
  the new one; it takes the settlement as a secession does. The backing bloc's influence is halved in the old polity.

Politics writes all of it (``CreedFounded``, ``SchismRecorded``, ``PolityFounded``) in the turn of the challenge, so the
polity, its creed and its record are saved in the turn's one commit or not at all. A runtime creed outlives its
polity (its believers resolve through the record), so the creeds a campaign ever founds are capped
(``RUNTIME_CREEDS_MOST``) besides the runtime polities it keeps.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ChallengeResolved,
    CreedFounded,
    RUNTIME_CREEDS_MOST,
    PolityFounded,
    SchismRecorded,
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

KIND = "schism"
KITS = ("theocratic", "sect")
BACKING_ABOVE = 30
LEGITIMACY_AFTER = 40


def parent_creed(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The creed a theocratic or sect polity keeps, "" for any other or one the campaign doesn't hold."""
    from app.apps.rpg.rules.belief import world as W

    row = S.polity(simulation, polity_id)
    creed_id = _s(row.get("creed"))
    return creed_id if _s(row.get("kit")) in KITS and W.creed(simulation, creed_id) else ""


def backer_in(simulation: Mapping[str, Any], polity_id: str, bloc_id: str) -> tuple[str, str]:
    """The member of ``bloc_id`` who would rule a break-away (living, at home in the polity's ground; members by id),
    and their settlement; ("", "") when none."""
    from app.apps.rpg.rules.politics.succession import alive

    world = _d(_sections.world_model_of(simulation))
    people = _d(world.get("npcs"))
    ground = set(G.ground_settlements(simulation, polity_id))
    bloc = _d(_d(S.polity(simulation, polity_id).get("blocs")).get(bloc_id))
    for person in sorted(_s(npc) for npc in _l(bloc.get("members"))):
        home = _s(_d(people.get(person)).get("home_location_id") or _d(people.get(person)).get("location_id"))
        settlement = home if home in ground else settlement_of(world, home)
        if alive(simulation, person) and settlement in ground:
            return person, settlement
    return "", ""


def backer(simulation: Mapping[str, Any], polity_id: str, ruler_bloc: str) -> str:
    """The bloc behind a schism: the strongest not the ruler's above 30 (ties by id) with a member who would rule a
    break-away; "" when none."""
    blocs = _d(S.polity(simulation, polity_id).get("blocs"))
    for bloc_id in sorted((bid for bid in blocs if bid != ruler_bloc),
                          key=lambda bid: (-_int(_d(blocs[bid]).get("influence")), bid)):
        if _int(_d(blocs[bloc_id]).get("influence")) <= BACKING_ABOVE:
            break
        if backer_in(simulation, polity_id, bloc_id)[0]:
            return bloc_id
    return ""


def may_come(simulation: Mapping[str, Any], polity_id: str, ruler_bloc: str, founded: int = 0) -> str:
    """The bloc behind a schism that may come to the polity this week ("" for none): it keeps a creed, a backer
    stands, and a runtime polity and creed may still be made (``founded``: polities already made at this week's end)."""
    creeds = len(_d(_d(_sections.politics_of(simulation)).get("runtime_creeds")))
    if (not parent_creed(simulation, polity_id) or P.runtime_count(simulation) + founded >= P.RUNTIME_MOST
            or creeds + founded >= RUNTIME_CREEDS_MOST):
        return ""
    return backer(simulation, polity_id, ruler_bloc)


def new_creed(simulation: Mapping[str, Any], parent_id: str, polity_id: str, day: int, place_name: str,
              founder_name: str) -> tuple[dict[str, Any], int]:
    """The runtime creed built from its parent, and the roll that changed its tenet."""
    from app.apps.rpg.rules.belief import world as W
    from app.apps.rpg.rules.belief.creeds import roll_k
    from app.apps.rpg.rules.dialogue.profiles import LEANINGS, STANCES

    parent = W.creed(simulation, parent_id)
    roll = roll_k(simulation, "schism", f"{polity_id}|{day}")
    tenets = {_s(key): _s(value) for key, value in _d(parent.get("tenets")).items()}
    if tenets:
        leaning = sorted(tenets)[roll % len(tenets)]
        tenets[leaning] = STANCES[1 - STANCES.index(tenets[leaning])] if tenets[leaning] in STANCES else STANCES[0]
    else:
        tenets[LEANINGS[roll % len(LEANINGS)]] = STANCES[(roll // len(LEANINGS)) % len(STANCES)]
    parent_name = _s(parent.get("name")) or parent_id
    creed = {key: value for key, value in parent.items() if key not in ("secret", "observance_places", "relations")}
    creed.update({
        "id": f"creed:{polity_id.removeprefix('polity:')}",
        "name": f"the {place_name} reform of {parent_name.removeprefix('the ')}",
        "description": f"Those of {place_name} who broke from {parent_name}"
                       f"{f' with {founder_name}' if founder_name else ''}, keeping it their own way.",
        "tenets": dict(sorted(tenets.items())), "observance_places": [], "relations": [{"heresy_of": parent_id}],
        "origin": {"kind": "runtime", "cause": KIND, "polity": polity_id, "day": day}})
    return creed, roll


def founded(simulation: Mapping[str, Any], polity_id: str, day: int, by: str, backing: int) -> list[StateChange]:
    """A schism that succeeded: the challenge settled, the break-away polity, its runtime creed and the record."""
    world = _d(_sections.world_model_of(simulation))
    sovereign = S.polity(simulation, polity_id)
    leader, settlement = backer_in(simulation, polity_id, by)
    parent_id = parent_creed(simulation, polity_id)
    if not (leader and settlement and parent_id):
        return []
    kit = K.KITS.get(_s(sovereign.get("kit"))) or K.KITS["theocratic"]
    kit = kit if kit.sovereign else K.KITS["theocratic"]
    place_name = _s(_d(_d(world.get("locations")).get(settlement)).get("name")) or settlement
    founder = _s(_d(_d(world.get("npcs")).get(leader)).get("name"))
    new_id = P.runtime_id(KIND, settlement, day)
    creed, roll = new_creed(simulation, parent_id, new_id, day, place_name, founder)
    block = {"kit": kit.id, "ground": [settlement], "creed": creed["id"],
             "form": next((form for form in kit.forms if form != K.COUNCIL), kit.forms[0])}  # its founder rules
    if sovereign.get("honours_sanctuary") is True:
        block["honours_sanctuary"] = True
    record = P.authored({"name": P.runtime_name(kit, place_name, founder, P.naming(simulation)), "leader": leader,
                         "polity": block})
    record = {**record, "origin": {"kind": "runtime", "cause": KIND, "founder": leader, "day": day},
              "next_sitting": day + _int(record.get("sits"), 7)}
    schism = {"id": f"schism:{new_id.removeprefix('polity:')}", "parent_creed": parent_id, "new_creed": creed["id"],
              "seceding_settlements": [settlement], "share": max(0, min(1000, backing * 10)), "seed": roll, "day": day}
    return [ChallengeResolved(polity_id=polity_id, challenge=KIND, success=True, day=day, by=by,
                              legitimacy=LEGITIMACY_AFTER, blocs={by: backing // 2}),
            CreedFounded(creed=creed), PolityFounded(polity_id=new_id, polity=record), TreasuryRequested(polity_id=new_id),
            *A.won(simulation, settlement, new_id, kit.takes, day), SchismRecorded(record=schism)]


__all__ = ["KIND", "backer", "backer_in", "founded", "may_come", "new_creed", "parent_creed"]
