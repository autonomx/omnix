"""Between polities (politics.md, sections 8, 11 and 15): relations, offers, vassal loyalty and the diplomatic
proposals' signals and effects. Pure.

**Relations** are kept by ``a|b`` (the ids in order): ``ally``, ``rival``, ``embargo``, ``war``; ``peace`` is the
default and keeps no row. **Neighbours** share a region of their ground, or a vassalage.

**Power** is a polity's levy's capacity until forces come (step 8): its ground's households ÷ 4.

**Signals** (section 11):

- ``security``: 40 when a rival neighbour's power is above its own;
- ``ambition``: for the best neighbour ``n`` (not an ally, liege or vassal), the kit's aggression × (50 × max(0,
  P_own − P_n) ÷ max(P_own, 1) + max(0, 60 − L_n) ÷ 2 + 10 if ``n``'s treasury is the larger), at most 100;
- ``loyalty``: the worst vassal's disloyalty (50 − its loyalty, floored at 0) ÷ 2;
- ``trade`` (the issue exists): its targets are the polity embargoing it.

**Proposals** with a target make **offers**, answered at the target's next sitting by code: a ``demand_tribute`` is
accepted by a polity with half the power or less, or legitimacy below 40; a ``vassalage`` by one with half the power
and legitimacy below 50; a ``sovereignty_sale`` by one whose treasury presses (its signal 30 or more) when the price
covers the settlement's worth; an ``alliance`` by one that isn't the offerer's rival and shares a rival; ``tribute``
offered, always. A refusal makes the offerer and the refuser rivals. ``embargo`` and ``lift`` act at once, as policy
and relation; ``revoke`` ends a vassal's contract and takes its ground back; ``appease`` pays the vassal a week of
its dues and lifts its loyalty 15.

**Vassal loyalty** starts at 50 and moves weekly: −3 while the liege's legitimacy is below 40, −2 while dues above
20% are owed, else +1 toward 50.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import DiplomacyMoved, DuesClosed, DuesOpened, StateChange
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import pair_key as key
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import region_holding
from app.apps.rpg.foundation.state.authorities import sovereign_of

PEACE, ALLY, RIVAL, EMBARGO, WAR = "peace", "ally", "rival", "embargo", "war"
LOYALTY_START, APPEASED = 50, 15
TRIBUTE_K = 50  # a week's tribute: 5% of the payer's treasury, at least 1
TRIBUTE_WEEKS = 12
DUES_K = 200  # a new vassal's dues: 20% of its market tax
OFFERS = ("demand_tribute", "vassalage", "sovereignty_sale", "alliance", "tribute")
WAR_AT = {"calm": 101, "usual": 60, "turbulent": 45}  # the pressure a polity declares war at (Q-362; Calm: never)
RANSOM_MEALS = {"ruler": 400, "chair": 200, "seat": 100, "officer": 100, "commander": 100}


def state_of(simulation: Mapping[str, Any], a: str, b: str) -> str:
    return _s(_d(S.part(simulation, S.RELATIONS).get(key(a, b))).get("state")) or PEACE


def _cash(simulation: Mapping[str, Any], polity_id: str) -> int:
    return _book.cash_of(_d(_sections.world_economy_of(simulation)), A.treasury_of_polity(polity_id))


def _contracts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {cid: _d(row) for cid, row in S.part(simulation, S.VASSALAGES).items()
            if _s(_d(row).get("state")) in ("active", "disputed")}


def vassals(simulation: Mapping[str, Any], polity_id: str) -> dict[str, dict[str, Any]]:
    """Its vassals' contracts, by contract id."""
    return {cid: row for cid, row in _contracts(simulation).items() if _s(row.get("liege")) == polity_id}


def liege_of(simulation: Mapping[str, Any], polity_id: str) -> str:
    return next((_s(row.get("liege")) for row in _contracts(simulation).values() if _s(row.get("vassal")) == polity_id),
                "")


def _regions(simulation: Mapping[str, Any], polity_id: str) -> set[str]:
    world = _d(_sections.world_model_of(simulation))
    return {region_holding(world, sid) for sid in G.ground_settlements(simulation, polity_id)} - {""}


def neighbours(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The polities sharing a region of its ground, or a vassalage with it, by id."""
    mine = _regions(simulation, polity_id)
    tied = {_s(row.get("liege")) for row in _contracts(simulation).values() if _s(row.get("vassal")) == polity_id}
    tied |= {_s(row.get("vassal")) for row in vassals(simulation, polity_id).values()}
    return sorted(pid for pid in S.polities(simulation)
                  if pid != polity_id and (pid in tied or mine & _regions(simulation, pid)))


def power(simulation: Mapping[str, Any], polity_id: str) -> int:
    """Its levy's capacity (forces come in step 8): its ground's households ÷ 4."""
    from app.apps.rpg.rules.economy.markets import economy_of

    settlements = _d(economy_of(_d(_sections.world_model_of(simulation))).get("settlements"))
    return sum(_int(_d(settlements.get(sid)).get("households")) for sid in G.ground_settlements(simulation, polity_id)) // 4


def _legitimacy(simulation: Mapping[str, Any], polity_id: str) -> int:
    return _int(S.polity(simulation, polity_id).get("legitimacy"), 60)


def _kit(simulation: Mapping[str, Any], polity_id: str) -> K.Kit:
    return K.KITS.get(_s(S.polity(simulation, polity_id).get("kit"))) or K.kit_of({}, "")


def signals(simulation: Mapping[str, Any], polity_id: str) -> tuple[dict[str, int], dict[str, str]]:
    """The diplomatic issues' pressures and each one's target polity."""
    found: dict[str, int] = {}
    targets: dict[str, str] = {}
    own = power(simulation, polity_id)
    near = neighbours(simulation, polity_id)
    rivals = [pid for pid in near if state_of(simulation, polity_id, pid) in (RIVAL, EMBARGO, WAR)]
    stronger = [pid for pid in rivals if power(simulation, pid) > own]
    if stronger:
        found["security"], targets["security"] = 40, max(stronger, key=lambda pid: (power(simulation, pid), pid))
    liege, mine = liege_of(simulation, polity_id), set(_s(row.get("vassal")) for row in vassals(simulation, polity_id).values())
    best, score = "", 0
    aggression = _kit(simulation, polity_id).aggression_k
    for pid in near:
        if pid == liege or pid in mine or state_of(simulation, polity_id, pid) == ALLY:
            continue
        theirs = power(simulation, pid)
        raw = (50 * max(0, own - theirs) // max(own, 1) + max(0, 60 - _legitimacy(simulation, pid)) // 2
               + (10 if _cash(simulation, pid) > _cash(simulation, polity_id) else 0))
        value = min(100, aggression * raw // 1000)
        if value > score:
            best, score = pid, value
    if best:
        found["ambition"], targets["ambition"] = score, best
    worst = min(vassals(simulation, polity_id).values(), key=lambda row: (_int(row.get("loyalty"), LOYALTY_START),
                                                                          _s(row.get("vassal"))), default=None)
    if worst is not None:
        disloyal = max(0, LOYALTY_START - _int(worst.get("loyalty"), LOYALTY_START)) // 2
        if disloyal:
            found["loyalty"], targets["loyalty"] = disloyal, _s(worst.get("vassal"))
    against = [pid for pid in near if state_of(simulation, polity_id, pid) == EMBARGO]
    if against:
        targets["trade"] = against[0]
    return found, targets


def bringable(simulation: Mapping[str, Any], polity_id: str, proposal: str, target: str) -> bool:
    """A diplomatic proposal's own condition on its target."""
    if proposal in OFFERS or proposal in ("embargo", "revoke", "appease", "war"):
        if not target or target == polity_id:
            return False
    if proposal == "war":
        from app.apps.rpg.rules.settings import settings

        pressing = signals(simulation, polity_id)[0]
        at = WAR_AT.get(settings(simulation).get("politics", "usual"), 60)
        return state_of(simulation, polity_id, target) != WAR and max(
            pressing.get("ambition", 0), pressing.get("security", 0)) >= at
    if proposal == "levy":
        from app.apps.rpg.rules.politics.war import forces

        return not any(_s(row.get("polity")) == polity_id for row in forces(simulation).values())
    if proposal == "lift":
        return any(state_of(simulation, polity_id, pid) == EMBARGO and _embargoes(simulation, polity_id, pid)
                   for pid in neighbours(simulation, polity_id))
    if proposal == "embargo":
        return not _embargoes(simulation, polity_id, target)
    if proposal in ("revoke", "appease"):
        return any(_s(row.get("vassal")) == target for row in vassals(simulation, polity_id).values())
    if proposal == "sovereignty_sale":
        return bool(_for_sale(simulation, polity_id, target)) and _cash(simulation, polity_id) >= worth(
            simulation, _for_sale(simulation, polity_id, target))
    if proposal in OFFERS:
        return not any(_s(_d(row).get("from")) == polity_id and _s(_d(row).get("to")) == target
                       for row in S.part(simulation, S.OFFERS).values())
    return True


def _embargoes(simulation: Mapping[str, Any], polity_id: str, target: str) -> bool:
    """Whether the polity's own policy embargoes the target somewhere in its ground."""
    return any(target in [_s(item) for item in (_d(S.policies(simulation).get(sid)).get("embargo") or [])]
               for sid in G.ground_settlements(simulation, polity_id))


def _for_sale(simulation: Mapping[str, Any], buyer: str, seller: str) -> str:
    """The seller's settlement nearest the buyer: the first of its ground sharing a region with the buyer's."""
    world = _d(_sections.world_model_of(simulation))
    mine = _regions(simulation, buyer)
    return next((sid for sid in G.ground_settlements(simulation, seller) if region_holding(world, sid) in mine), "")


def worth(simulation: Mapping[str, Any], settlement: str) -> int:
    """A settlement's sovereignty's price: a season of its households' meals."""
    from app.apps.rpg.rules.economy.events import season_length
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.pricing import median_meal

    world = _d(_sections.world_model_of(simulation))
    model = economy_of(world)
    households = _int(_d(_d(model.get("settlements")).get(settlement)).get("households"))
    return max(1, households * max(1, median_meal(world)) * max(1, season_length(model)))


def _tribute(simulation: Mapping[str, Any], payer: str, payee: str, day: int, why: str, ref: str = ""
             ) -> dict[str, dict[str, Any]]:
    """A season's weekly tribute, keyed by what made it (``ref``: an offer or a war) so two on one day stand apart."""
    amount = max(1, _cash(simulation, payer) * TRIBUTE_K // 1000)
    return {f"{why}:{payer}:{payee}:{day + 1}" + (f":{ref}" if ref else ""): {
        "kind": "transfer", "payer": A.treasury_of_polity(payer), "payee": A.treasury_of_polity(payee),
        "amount": amount, "day": day + 1, "standing": True, "every": 7, "until": day + 7 * TRIBUTE_WEEKS,
        "polity": payer, "why": why}}


def _paying(simulation: Mapping[str, Any], payer: str, payee: str, day: int) -> bool:
    """Whether the payer already owes the payee a tribute running on ``day``."""
    return any(_s(_d(row).get("why")) == "tribute" and _s(_d(row).get("payer")) == A.treasury_of_polity(payer)
               and _s(_d(row).get("payee")) == A.treasury_of_polity(payee) and _int(_d(row).get("until"), day) >= day
               for row in S.part(simulation, S.OBLIGATIONS).values())


def carried(simulation: Mapping[str, Any], polity_id: str, proposal: str, target: str, day: int, issue: str = ""
            ) -> tuple[dict[str, dict[str, Any]], list[StateChange]]:
    """What a passed diplomatic proposal does: the policies it sets, and its changes."""
    from app.apps.rpg.rules.politics import war

    policies: dict[str, dict[str, Any]] = {}
    out: list[StateChange] = []
    ground = G.ground_settlements(simulation, polity_id)
    if proposal == "war":
        out += war.declared(simulation, polity_id, target, issue, day)
    elif proposal == "levy":
        levy = war.raised(simulation, polity_id, day)
        out += [levy] if levy is not None else []
    elif proposal == "embargo":
        for sid in ground:
            policies[sid] = {"embargo": sorted({*(_d(S.policies(simulation).get(sid)).get("embargo") or []), target})}
        out.append(DiplomacyMoved(polity_id=polity_id, day=day, relations={
            key(polity_id, target): {"state": EMBARGO, "since": day, "why": "embargo"}}))
    elif proposal == "lift":
        lifted = [pid for pid in neighbours(simulation, polity_id) if _embargoes(simulation, polity_id, pid)]
        for sid in ground:
            policies[sid] = {"embargo": None}
        out.append(DiplomacyMoved(polity_id=polity_id, day=day, relations={
            key(polity_id, pid): {"state": RIVAL, "since": day, "why": "lifted"} for pid in lifted}))
    elif proposal in OFFERS:
        terms = {"settlement": _for_sale(simulation, polity_id, target)} if proposal == "sovereignty_sale" else {}
        if terms:
            terms["price"] = worth(simulation, terms["settlement"])
        out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={
            f"offer:{proposal}:{polity_id}:{target}:{day}": {"kind": proposal, "from": polity_id, "to": target,
                                                              "day": day, **terms}}))
    elif proposal == "revoke":
        out += revoked(simulation, polity_id, target, day)
    elif proposal == "appease":
        contract = next(cid for cid, row in vassals(simulation, polity_id).items() if _s(row.get("vassal")) == target)
        row = vassals(simulation, polity_id)[contract]
        out.append(DiplomacyMoved(
            polity_id=polity_id, day=day,
            vassalages={contract: {**row, "loyalty": min(100, _int(row.get("loyalty"), LOYALTY_START) + APPEASED)}},
            obligations={f"appease:{polity_id}:{target}:{day + 1}": {
                "kind": "transfer", "payer": A.treasury_of_polity(polity_id), "payee": A.treasury_of_polity(target),
                "amount": max(1, _cash(simulation, polity_id) * TRIBUTE_K // 1000), "day": day + 1,
                "polity": polity_id, "why": "appeasement"}}))
    return policies, out


def revoked(simulation: Mapping[str, Any], liege: str, vassal: str, day: int) -> list[StateChange]:
    """A vassal's contract ended and its ground taken back: the liege sovereign there, its dues closed."""
    contract = next(cid for cid, row in vassals(simulation, liege).items() if _s(row.get("vassal")) == vassal)
    out: list[StateChange] = [DiplomacyMoved(
        polity_id=liege, day=day, vassalages={contract: {**vassals(simulation, liege)[contract], "state": "ended",
                                                         "ended": day}},
        relations={key(liege, vassal): {"state": RIVAL, "since": day, "why": "revoked"}})]
    for sid in G.ground_settlements(simulation, vassal):
        out += A.won(simulation, sid, liege, _kit(simulation, liege).takes, day)
        if _book.DUES in _book.record(_d(_sections.world_economy_of(simulation)), _book.treasury_of(sid)):
            out.append(DuesClosed(settlement_id=sid, payee=A.treasury_of_polity(liege)))
    return out


def granted(simulation: Mapping[str, Any], liege: str, holder: str, settlement: str, day: int) -> list[StateChange]:
    """The ``grant`` move (section 8): ground given to a holder, who rules it as a runtime vassal polity of the
    liege's kit, under a vassalage owing dues; [] where the liege isn't sovereign there, may not grant, or the
    campaign keeps as many runtime polities as it may."""
    from app.apps.rpg.foundation.state.changes import PolityFounded, TreasuryRequested
    from app.apps.rpg.rules.politics import polities as P

    kit = _kit(simulation, liege)
    if "grant" not in kit.moves or sovereign_of(simulation, settlement) != liege or not P.may_make(simulation):
        return []
    world = _d(_sections.world_model_of(simulation))
    place = _s(_d(_d(world.get("locations")).get(settlement)).get("name")) or settlement
    founder = "you" if holder == "hero" else _s(_d(_d(world.get("npcs")).get(holder)).get("name"))
    new_id = P.runtime_id("granted", settlement, day)
    record = P.authored({"name": P.runtime_name(kit, place, founder, P.naming(simulation)), "leader": holder, "polity": {
        "kit": kit.id, "ground": [settlement], "form": next((f for f in kit.forms if f != K.COUNCIL), kit.forms[0])}})
    record = {**record, "origin": {"kind": "runtime", "cause": "grant", "founder": holder, "day": day},
              "next_sitting": day + _int(record.get("sits"), 7)}
    return [PolityFounded(polity_id=new_id, polity=record), TreasuryRequested(polity_id=new_id),
            DiplomacyMoved(polity_id=liege, day=day, vassalages={f"{liege}>{new_id}": {
                "liege": liege, "vassal": new_id, "state": "active", "since": day, "owes": {"dues": DUES_K},
                "loyalty": LOYALTY_START}}),
            *A.won(simulation, settlement, new_id, kit.takes, day),
            DuesOpened(settlement_id=settlement, payee=A.treasury_of_polity(liege), share_k=DUES_K)]


def _accepts(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> bool:
    kind, giver, taker = _s(offer.get("kind")), _s(offer.get("from")), _s(offer.get("to"))
    ours, theirs = power(simulation, taker), power(simulation, giver)
    legitimacy = _legitimacy(simulation, taker)
    if kind == "demand_tribute":
        return 2 * ours <= theirs or legitimacy < 40
    if kind == "vassalage":
        return 2 * ours <= theirs and legitimacy < 50 and not liege_of(simulation, taker)
    if kind == "sovereignty_sale":
        from app.apps.rpg.rules.politics.issues import signals as pressures

        settlement = _s(offer.get("settlement"))
        return (sovereign_of(simulation, settlement) == taker and _int(offer.get("price")) >= worth(simulation, settlement)
                and pressures(simulation, taker, _int(offer.get("day"))).get("treasury", 0) >= 30)
    if kind == "alliance":
        if state_of(simulation, giver, taker) != PEACE:
            return False
        theirs_rivals = {pid for pid in S.polities(simulation) if state_of(simulation, giver, pid) in (RIVAL, WAR)}
        return any(state_of(simulation, taker, pid) in (RIVAL, WAR) for pid in theirs_rivals)
    if kind == "peace":  # refused while the loser's forces outnumber the winner's
        from app.apps.rpg.rules.politics.war import forces

        bands = {side: sum(_int(row.get("strength")) for row in forces(simulation).values()
                           if _s(row.get("polity")) == side) for side in (giver, taker)}
        return bands[taker] <= bands[giver]
    if kind == "ransom":
        return _cash(simulation, taker) >= _int(offer.get("price"))
    return kind == "tribute"


def ransoms(simulation: Mapping[str, Any], captor: str, day: int) -> list[StateChange]:
    """The captor's sitting offers each captive it holds back to their polity, priced by rank (section 16)."""
    from app.apps.rpg.rules.pricing import median_meal

    meal = max(1, median_meal(_d(_sections.world_model_of(simulation))))
    offers = S.part(simulation, S.OFFERS)
    made: dict[str, dict[str, Any] | None] = {}
    for person, row in sorted(S.part(simulation, S.CAPTIVES).items()):
        row = _d(row)
        offer_id = f"offer:ransom:{person}"
        if _s(row.get("captor")) != captor or offer_id in offers or not _s(row.get("polity")):
            continue
        made[offer_id] = {"kind": "ransom", "from": captor, "to": _s(row.get("polity")), "day": day,
                          "person": person, "price": meal * RANSOM_MEALS.get(_s(row.get("rank")), 100)}
    return [DiplomacyMoved(polity_id=captor, day=day, offers=made)] if made else []


def answer(simulation: Mapping[str, Any], polity_id: str, day: int) -> tuple[list[StateChange], list[str]]:
    """The offers made to the polity, answered at its sitting: the changes and, by offer kind, whether accepted."""
    out: list[StateChange] = []
    answered: list[str] = []
    liege = liege_of(simulation, polity_id)  # one liege, one tribute a pair, one sale a settlement (this answer's too)
    paying: set[tuple[str, str]] = set()
    sold = {_s(_d(row).get("settlement")) for row in S.part(simulation, S.OFFERS).values()
            if _s(_d(row).get("kind")) == "sovereignty_sale" and _s(_d(row).get("state")) == "accepted"}
    for offer_id, offer in sorted(S.part(simulation, S.OFFERS).items()):
        offer = _d(offer)
        if _s(offer.get("to")) != polity_id or _s(offer.get("state")) == "accepted":
            continue
        kind, giver = _s(offer.get("kind")), _s(offer.get("from"))
        if _s(offer.get("state")) == "refused":
            continue
        if (kind == "vassalage" and liege) or (kind == "sovereignty_sale" and _s(offer.get("settlement")) in sold):
            out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}))  # spoken for already
            answered.append(f"refused {kind}")
            continue
        if not _accepts(simulation, offer):
            if kind in ("peace", "ransom"):  # the war goes on; offered again after a week
                out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={
                    offer_id: {**offer, "state": "refused", "day": day}}))
            else:
                out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}, relations={
                    key(giver, polity_id): {"state": RIVAL, "since": day, "why": f"refused {kind}"}}))
            answered.append(f"refused {kind}")
            continue
        answered.append(f"accepted {kind}")
        if kind in ("demand_tribute", "tribute"):
            payer, payee = (polity_id, giver) if kind == "demand_tribute" else (giver, polity_id)
            owed = {} if (payer, payee) in paying or _paying(simulation, payer, payee, day) else \
                _tribute(simulation, payer, payee, day, "tribute", offer_id)
            paying.add((payer, payee))
            out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}, obligations=owed,
                                      relations={key(giver, polity_id): None} if kind == "tribute" else {}))
        elif kind == "alliance":
            out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}, relations={
                key(giver, polity_id): {"state": ALLY, "since": day, "why": "alliance"}}))
        elif kind == "vassalage":
            liege = giver
            out.append(DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}, vassalages={
                f"{giver}>{polity_id}": {"liege": giver, "vassal": polity_id, "state": "active", "since": day,
                                         "owes": {"dues": DUES_K}, "loyalty": LOYALTY_START}}))
            out += [DuesOpened(settlement_id=sid, payee=A.treasury_of_polity(giver), share_k=DUES_K)
                    for sid in G.ground_settlements(simulation, polity_id)]
        elif kind == "peace":
            out += _peace_terms(simulation, offer_id, offer, day)
        elif kind == "ransom":
            from app.apps.rpg.foundation.state.changes import WarMoved

            out += [DiplomacyMoved(polity_id=polity_id, day=day, offers={offer_id: None}, obligations={
                        f"ransom:{_s(offer.get('person'))}:{day + 1}": {
                            "kind": "transfer", "payer": A.treasury_of_polity(polity_id),
                            "payee": A.treasury_of_polity(giver), "amount": _int(offer.get("price")), "day": day + 1,
                            "polity": polity_id, "why": "ransom"}}),
                    WarMoved(polity_id=polity_id, day=day, captives={_s(offer.get("person")): None})]
        elif kind == "sovereignty_sale":  # paid the next day; sovereignty moves the day after payment
            sold.add(_s(offer.get("settlement")))
            out.append(DiplomacyMoved(
                polity_id=polity_id, day=day, offers={offer_id: {**offer, "state": "accepted", "pay_day": day + 1}},
                obligations={f"sale:{offer_id}": {
                    "kind": "transfer", "payer": A.treasury_of_polity(giver), "payee": A.treasury_of_polity(polity_id),
                    "amount": _int(offer.get("price")), "day": day + 1, "polity": giver, "why": "sovereignty_sale"}}))
    return out, answered


def _peace_terms(simulation: Mapping[str, Any], offer_id: str, offer: Mapping[str, Any], day: int
                 ) -> list[StateChange]:
    """A peace accepted (section 15): the war ended, a conquest's place ceded, tribute or an indemnity owed."""
    from app.apps.rpg.rules.politics.war import ended

    winner, loser, aim = _s(offer.get("from")), _s(offer.get("to")), _s(offer.get("aim"))
    place = _s(offer.get("place")) if aim == "conquest" else ""
    out: list[StateChange] = [DiplomacyMoved(polity_id=loser, day=day, offers={offer_id: None})]
    out += ended(simulation, _s(offer.get("war")), day, ceded=place, to=winner)
    if aim == "tribute":
        out.append(DiplomacyMoved(polity_id=loser, day=day, obligations=_tribute(simulation, loser, winner, day,
                                                                                  "tribute", offer_id)))
    elif aim in ("punishment", "conquest") and not place:
        out.append(DiplomacyMoved(polity_id=loser, day=day, obligations={f"indemnity:{loser}:{winner}:{day + 1}": {
            "kind": "transfer", "payer": A.treasury_of_polity(loser), "payee": A.treasury_of_polity(winner),
            "amount": max(1, _cash(simulation, loser) // 10), "day": day + 1, "polity": loser, "why": "indemnity"}}))
    return out


def sales_settled(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Accepted sales whose price was paid in full on their day: sovereignty moves (the day after payment, as the
    close of the payment's day is that day's end)."""
    rows = _d(_d(_d(_sections.world_economy_of(simulation)).get(_book.LEDGER)).get(_book.OBLIGATIONS))
    out: list[StateChange] = []
    for offer_id, offer in sorted(S.part(simulation, S.OFFERS).items()):
        offer = _d(offer)
        if _s(offer.get("state")) != "accepted" or _int(offer.get("pay_day"), -1) != day:
            continue
        result = _s(_d(rows.get(f"{day}:sale:{offer_id}")).get("result"))
        moved: list[StateChange] = [DiplomacyMoved(polity_id=_s(offer.get("to")), day=day, offers={offer_id: None})]
        if result == "paid":
            buyer = _s(offer.get("from"))
            moved += A.won(simulation, _s(offer.get("settlement")), buyer, _kit(simulation, buyer).takes, day)
        out += moved
    return out


def weekly_loyalty(simulation: Mapping[str, Any], liege: str, day: int) -> list[StateChange]:
    """The liege's vassals' loyalty after the week."""
    patch: dict[str, dict[str, Any] | None] = {}
    low = _legitimacy(simulation, liege) < 40
    for contract, row in vassals(simulation, liege).items():
        loyalty = _int(row.get("loyalty"), LOYALTY_START)
        heavy = _int(_d(row.get("owes")).get("dues")) > DUES_K
        move = -3 if low else -2 if heavy else (1 if loyalty < LOYALTY_START else -1 if loyalty > LOYALTY_START else 0)
        if move or "loyalty" not in row:
            patch[contract] = {**row, "loyalty": max(-100, min(100, loyalty + move))}
    return [DiplomacyMoved(polity_id=liege, day=day, vassalages=patch)] if patch else []


__all__ = ["ALLY", "EMBARGO", "OFFERS", "PEACE", "RIVAL", "WAR", "answer", "bringable", "carried", "granted", "key", "ransoms",
           "liege_of", "neighbours", "power", "revoked", "sales_settled", "signals", "state_of", "vassals",
           "weekly_loyalty", "worth"]
