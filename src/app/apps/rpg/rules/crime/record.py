"""What the law does with an offence (docs/rpg/design/crime-and-law.md, sections 4, 5, 8 and 0c). Pure.

- ``identify`` is the one owner of the record, the fine and standing: an identified offence's fine is assessed once
  (at most 200 meals, smuggling's combined parts included), and standing with the law's group is charged once
  (-5 x severity), recording what the clamp actually took.
- ``settle_property`` is the one restitution order, used by paying, going to the cells and confessing: the stolen
  things the hero can still hand over go back first, their value parts are remitted, and only then is anything owed
  worked out.
- ``collect`` pays what is outstanding: coin first, then the hero's own trade goods sold at the market's bid (never a
  marked thing); the base to the treasury of the settlement where it is paid, the value part to the victim.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    DecisionSetAside, FinePaid, FineRemitted, IncidentKnown, ItemRemoved, ItemsReturned, OffenceIdentified,
    OffenceSettled, PurseChanged, StandingChanged, StandingLost, StateChange, StockTaken,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.foundation.safe_values import whole_of_number as _int
from app.apps.rpg.rules.economy import carrying, market_trade, quotes
from app.apps.rpg.rules.economy.laws import treasury_of_faction
from app.apps.rpg.rules.economy.livelihood import payer_for_place
from app.apps.rpg.rules.economy.markets import good_name

SEVERITY = {"trespass": 1, "curfew": 1, "quarantine": 1, "break_in": 2, "theft": 2, "pickpocket": 2, "bribery": 2, "threat": 2, "smuggling": 2,
            "forbidden_power": 2, "assault": 3, "resisting": 3, "escape": 3, "sabotage": 3, "burn": 4, "killing": 5,
            "impersonation": 2, "perjury": 2, "jailbreak": 3,  # stealth-and-intrigue.md, 8.3
            "cheat": 1,  # at a game for coin (leisure.md, 2.5)
            "accomplice": 1}  # helping another's theft: one step less than the theft (undertakings.md, 11; Q-692)
BASE_MEALS = {"trespass": 2, "curfew": 1, "quarantine": 2, "break_in": 5, "theft": 5, "pickpocket": 5, "bribery": 10, "threat": 10, "smuggling": 0,
              "forbidden_power": 5, "assault": 20, "resisting": 10, "escape": 20, "sabotage": 20, "burn": 40, "killing": 0, "accomplice": 3,
              "impersonation": 10, "perjury": 15, "jailbreak": 20, "cheat": 2}
VALUE_TIMES = {"theft": 2, "pickpocket": 2, "cheat": 2, "burn": 1}  # the value part: twice the value taken; a fire's damage once
STANDING_PER_SEVERITY = -5
KINDS = tuple(SEVERITY)
# What each is called when the hero is told what they are wanted for.
CHARGES = {"curfew": "breaking curfew", "quarantine": "breaking quarantine", "break_in": "breaking in",
           "pickpocket": "picking a pocket", "threat": "threats", "forbidden_power": "using a forbidden power",
           "resisting": "resisting the watch", "burn": "setting a fire", "jailbreak": "freeing a prisoner",
           "cheat": "cheating at a game", "accomplice": "helping a thief"}


def charge(kind: str) -> str:
    """An offence's kind in words ("picking a pocket")."""
    return CHARGES.get(kind) or kind.replace("_", " ")
SETTLES_WITH_COIN = frozenset(KINDS) - {"killing"}
MARKS = ("stolen_from", "stolen_owner", "act_id")


def incident_of(act_id: str) -> str:
    """The case an act reported becomes (section 16)."""
    return f"inc:{act_id}"


SACRED_FINE = (3, 2)  # a sacred offence's base fine times 3/2, rounded down (belief-and-culture.md, 9, Q-475)


def sacred(simulation: Mapping[str, Any], act: Mapping[str, Any]) -> bool:
    """Whether ``act`` is its own offence marked ``sacred``: theft, violence or killing at a sacred place under sacred
    law (``rules/belief/law.sacred_act``)."""
    from app.apps.rpg.rules.belief.law import sacred_act

    return sacred_act(simulation, _s(act.get("kind")), _s(act.get("place_id")))


def fine_of(simulation: Mapping[str, Any], law_id: str, kind: str, value: int = 0, *,
            sacred: bool = False) -> tuple[int, int]:
    """(assessed, base) for an offence: the base fine and the value part, scaled by the Law setting and the row's
    strictness, at most 200 meals; a ``sacred`` one's base × 3 ÷ 2."""
    meal = L.meal(simulation)
    scale = L.scale(simulation, law_id)
    base = int(round(BASE_MEALS.get(kind, 0) * meal * scale))
    if sacred:
        base = base * SACRED_FINE[0] // SACRED_FINE[1]
    value_part = int(round(VALUE_TIMES.get(kind, 0) * value * scale))
    cap = L.CAP_MEALS * meal
    assessed = min(cap, base + value_part)
    return assessed, min(base, assessed)


def known(law_id: str, incident_id: str, kind: str, *, act_id: str = "", how: str = "reported", place_id: str = "",
          victim_id: str = "", value: int = 0, day: int = 0,
          simulation: Mapping[str, Any] | None = None, guise: Mapping[str, Any] | None = None) -> IncidentKnown:
    """The case known, with the law's notice from its place worked out now (news-and-reputation.md, section 4), and
    the look it is known under (``guise``)."""
    notice = L.notice_for(simulation, law_id, place_id) if simulation is not None else {}
    return IncidentKnown(incident_id=incident_id, law_id=law_id, act_id=act_id, how=how, kind=kind,  # type: ignore[arg-type]
                         place_id=place_id, victim_id=victim_id, value=max(0, value), day=day, notice=notice,
                         guise={key: _s(one) for key, one in _d(guise).items()})


def identify(simulation: Mapping[str, Any], *, law_id: str, incident_id: str, kind: str, how: str, value: int = 0,
             assessed: int | None = None, paid: int = 0, standing_now: int | None = None,
             sacred: bool = False, tying: bool = False) -> list[StateChange]:
    """The offence on the record (section 8): ``OffenceIdentified`` with its fine assessed once, and standing with the
    law's group charged once, what the clamp actually took recorded beside it. A ``sacred`` one (belief-and-culture.md,
    9) is marked so, its severity one higher (at most 5) and its base fine × 3 ÷ 2. Nothing for a case that has a
    look, on its own row or its act's (stealth-and-intrigue.md, section 8): only ``tie`` names those (``tying``)."""
    if not tying and guise_of(simulation, law_id, incident_id):
        return []
    if assessed is None:
        assessed, base = fine_of(simulation, law_id, kind, value, sacred=sacred)
    else:  # an assessed amount given (smuggling's, as the economy reckons it), capped like every fine
        assessed = min(L.CAP_MEALS * L.meal(simulation), max(0, assessed))
        base = assessed
    severity = min(5, SEVERITY.get(kind, 1) + (1 if sacred else 0))
    changes: list[StateChange] = [OffenceIdentified(
        law_id=law_id, incident_id=incident_id, how=how, assessed=assessed, base=base,  # type: ignore[arg-type]
        paid=min(paid, assessed), severity=severity, day=L.today(simulation), sacred=sacred)]
    group = L.group_of(law_id)
    if group:
        delta = STANDING_PER_SEVERITY * severity
        standing = _int(_d(_sections.group_standing_of(simulation)).get(group)) if standing_now is None else standing_now
        took = standing - max(-100, min(100, standing + delta))
        changes.append(StandingChanged(group_id=group, delta=delta, source=f"crime:{kind}"))
        if took > 0:
            changes.append(StandingLost(group_id=group, delta=took))
    return changes


def guise_of(simulation: Mapping[str, Any], law_id: str, incident_id: str) -> dict[str, Any]:
    """The look a case is known under: its own row's, else its act's; {} for a bare face."""
    section = L.state(simulation)
    row = LB.case(section, law_id, incident_id)
    act_id = _s(row.get("act_id")) or incident_id.removeprefix("inc:")
    return _d(row.get("guise")) or _d(LB.act(section, act_id).get("guise"))


def pending_cases(pending: Sequence[StateChange]) -> tuple[set[str], set[str]]:
    """The incidents ``pending`` (changes of the same turn or tick, not yet applied) makes known, and identifies."""
    known = {change.incident_id for change in pending if isinstance(change, IncidentKnown)}
    identified = {change.incident_id for change in pending if isinstance(change, OffenceIdentified)}
    return known, identified


def reported(simulation: Mapping[str, Any], act: Mapping[str, Any], *, how: str = "witness",
             standing_now: int | None = None, pending: Sequence[StateChange] = ()) -> list[StateChange]:
    """An act reported by someone who saw it: its case, known and identified at once. Nothing when the act fell under
    no law, or its case is already identified (one act, one offence), on the record or by ``pending``."""
    law_id, act_id = _s(act.get("law_id")), _s(act.get("act_id"))
    if not law_id or not act_id:
        return []
    incident_id = incident_of(act_id)
    existing = LB.case(L.state(simulation), law_id, incident_id)
    known_now, identified_now = pending_cases(pending)
    if existing.get("identified") or incident_id in identified_now:
        return []
    changes: list[StateChange] = []
    guise = _d(act.get("guise"))
    if not existing and incident_id not in known_now:
        changes.append(known(law_id, incident_id, _s(act.get("kind")), act_id=act_id, how="reported",
                             place_id=_s(act.get("place_id")), victim_id=_s(act.get("victim_id")),
                             value=_int(act.get("value")), day=L.today(simulation), simulation=simulation, guise=guise))
    if guise:  # known under the look; whether it is the hero's is ``rules/intrigue/tie``'s to say
        return changes
    # A bare face seen by a witness names this one case, one that came to be known under a look too.
    return [*changes, *identify(simulation, law_id=law_id, incident_id=incident_id, kind=_s(act.get("kind")),
                                how=how, value=_int(act.get("value")), standing_now=standing_now,
                                sacred=sacred(simulation, act), tying=True)]


# How a case that isn't counted against the hero closes: never identified, or nothing found by a court.
ANONYMOUS_ENDS = frozenset({"cold", "returned", "acquitted"})


def count_of(simulation: Mapping[str, Any], law_id: str, kind: str) -> int:
    """How many offences of ``kind`` the law has identified: its cases and its history's summaries and counts."""
    section = L.state(simulation)
    cases = sum(1 for row in L.cases(simulation, law_id).values()
                if _s(row.get("kind")) == kind and row.get("identified") and row.get("status") != "acquitted")
    history = _d(_d(section.get(LB.HISTORY)).get(law_id))
    summaries = sum(1 for row in _l(history.get("summaries")) if _s(_d(row).get("kind")) == kind
                    and _s(_d(row).get("status")) not in ANONYMOUS_ENDS and not _d(row).get("unnamed"))  # cold or returned: never identified
    return cases + summaries + _int(_d(history.get("counts")).get(kind))


# -- restitution (section 4) ------------------------------------------------------------------------------------------


def _pack(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.interactions.items import inventory_items

    return [_d(row) for row in inventory_items(simulation)]


def stolen_held(simulation: Mapping[str, Any], *, law_id: str = "") -> list[tuple[dict[str, Any], bool]]:
    """The stolen things the hero can still hand over, by ``act_id``: the pack's, then the evidence chest's (each with
    whether it is in the chest); only those of ``law_id``'s acts when given."""
    acts = _d(L.state(simulation).get(LB.ACTS))
    out = []
    for row, held in [*((row, False) for row in _pack(simulation)),
                      *((_d(row), True) for row in _l(L.state(simulation).get(LB.HELD)))]:
        act_id = _s(row.get("act_id"))
        if not act_id or act_id not in acts:
            continue
        act_law = _s(_d(acts[act_id]).get("law_id"))
        if held and _s(row.get(LB.HELD_BY)) not in {"", act_law}:  # in another law's chest: out of this law's reach
            continue
        if not law_id or act_law == law_id:
            out.append((row, held))
    return out


def return_changes(simulation: Mapping[str, Any], row: Mapping[str, Any], *, by: str, held: bool = False,
                   restocked: dict[str, int] | None = None) -> list[StateChange]:
    """One stolen stack given back to its source, and its value part remitted on its case."""
    act_id = _s(row.get("act_id"))
    act = LB.act(L.state(simulation), act_id)
    item_id = _s(row.get("item_id") or row.get("id"))
    quantity = max(1, _int(row.get("qty") or row.get("quantity")))
    taken = next((_d(item) for item in _l(act.get("taken")) if _s(_d(item).get("item_id")) == item_id), {})
    source = _s(taken.get("source")) or "floor"
    changes: list[StateChange] = [ItemsReturned(
        owner_id=_s(act.get("victim_id")), act_id=act_id, item_ids=[item_id], quantity=quantity, to=source,  # type: ignore[arg-type]
        by=by, place_id=_s(taken.get("place_id") or act.get("place_id")), target=_s(taken.get("target")),  # type: ignore[arg-type]
        market=_s(taken.get("market")), definition_id=_s(taken.get("definition_id")), from_held=held)]
    if source == "offer":
        from app.apps.rpg.rules.economy.trade import stock_left

        offer_id = _s(taken.get("target"))
        offer = _offer(simulation, offer_id)
        left = stock_left(simulation, offer) if offer else None
        if left is not None:  # ``restocked``: what this restitution already put back on the offer
            back = (restocked or {}).get(offer_id, 0) + quantity
            if restocked is not None:
                restocked[offer_id] = back
            changes.append(StockTaken(offer_id=offer_id, remaining=left + back, day=L.today(simulation),
                                      returned=True))
    law_id = _s(act.get("law_id"))
    incident_id = incident_of(act_id)
    case = LB.case(L.state(simulation), law_id, incident_id) if law_id else {}
    if case:
        fine = _d(case.get("fine"))
        value_part = max(0, _int(fine.get("assessed")) - _int(fine.get("base"))) if case.get("identified") else int(
            round(VALUE_TIMES.get(_s(act.get("kind")), 0) * _int(act.get("value")) * L.scale(simulation, law_id)))
        coins = share_of(act, item_id, quantity, value_part)
        changes.append(FineRemitted(law_id=law_id, incident_id=incident_id, coins=coins, item_ids=[item_id]))
    return changes


def share_of(act: Mapping[str, Any], item_id: str, quantity: int, value_part: int) -> int:
    """The part of an act's ``value_part`` that ``quantity`` of the stack ``item_id`` returned stands for: its worth's
    share of all that was taken. A row keeps its worth (``value``); coin is worth its count; a thing whose row keeps
    none takes an even share of the act's worth past its coin. Coin is never returned, so its share stays owed."""
    rows = [_d(item) for item in _l(act.get("taken"))]
    coin = sum(_int(row.get("quantity")) for row in rows if _s(row.get("item_id")) == "coin")
    things = [row for row in rows if _s(row.get("item_id")) != "coin"]
    units = sum(max(1, _int(row.get("quantity"))) for row in things) or 1
    each = max(0, _int(act.get("value")) - coin) / units

    def worth(row: Mapping[str, Any]) -> float:
        if "value" in row:
            return float(_int(row.get("value")))
        if _s(row.get("item_id")) == "coin":
            return float(_int(row.get("quantity")))
        return each * max(1, _int(row.get("quantity")))

    total = sum(worth(row) for row in rows)
    mine = [row for row in things if _s(row.get("item_id")) == item_id]  # one stack may be several rows of the act
    if not mine or total <= 0:  # an act that kept no row of it: an even share by count
        return value_part * min(quantity, units) // units
    count = sum(max(1, _int(row.get("quantity"))) for row in mine)
    return int(value_part * sum(worth(row) for row in mine) * min(quantity, count) / count // total)


SETTLED_BY_RETURN = frozenset({"report_later", "ask_back", "let_go"})  # the owner's own response a return settles


def given_back(simulation: Mapping[str, Any], row: Mapping[str, Any], recipient_id: str) -> list[StateChange] | None:
    """A stolen stack the hero gives to its owner: a return (section 4), not a gift (``restored``). ``None`` when the
    thing isn't stolen from ``recipient_id``."""
    act_id = _s(row.get("act_id"))
    act = LB.act(L.state(simulation), act_id)
    if not act_id or not act or recipient_id not in {_s(row.get("stolen_owner")), _s(act.get("victim_id"))}:
        return None
    return restored(simulation, row, recipient_id, by="hero")


def restored(simulation: Mapping[str, Any], row: Mapping[str, Any], owner: str, *, by: str, held: bool = False,
             done: dict[str, Any] | None = None) -> list[StateChange]:
    """A stolen stack back with its owner (section 4), by the hero or by the law: it goes back to its source and its
    value part is remitted. Before the law knows, the return opens the case unidentified, so it is on the record:
    with the whole act back (``whole_back``: all it took, counting what this restitution returns, ``done["back"]``)
    and nobody else to report it, the case closes ``returned`` at once; else its value part starts
    remitted, so a report still due finds only the rest. A known anonymous incident closes ``returned`` the same
    way. The owner's own stored response is set aside once the whole act is back; nobody else's. ``done`` carries one
    restitution's bookkeeping across its stacks (incidents opened, acts closed, decisions set aside, stock put
    back)."""
    done = {} if done is None else done
    act_id = _s(row.get("act_id"))
    act = LB.act(L.state(simulation), act_id)
    item_id = _s(row.get("item_id") or row.get("id"))
    changes = return_changes(simulation, row, by=by, held=held, restocked=done.setdefault("stock", {}))
    law_id = _s(act.get("law_id"))
    incident_id = incident_of(act_id)
    case = LB.case(L.state(simulation), law_id, incident_id) if law_id else {}
    opened: set[str] = done.setdefault("opened", set())
    closed: set[str] = done.setdefault("closed", set())
    others = report_due(simulation, {**act, "act_id": act_id}, owner=owner)
    back = done.setdefault("back", {}).get(act_id) or {item_id: max(1, _int(row.get("qty") or row.get("quantity")))}
    whole = whole_back(act, back)  # all that was taken is back with this: not merely all that is still held
    if law_id and not case and act_id not in closed:
        # Before the law knows: the case is opened, unidentified, so the return is on the record. With the whole
        # act back and nobody else to report it, it closes ``returned`` at once (nothing reaches the record, and
        # nothing is found missing or confessed later); else its value part starts remitted, so a report still
        # due (another's, or the owner's for what is still missing) finds only the rest.
        if incident_id not in opened:
            opened.add(incident_id)
            changes = [known(law_id, incident_id, _s(act.get("kind")), act_id=act_id,
                             place_id=_s(act.get("place_id")), victim_id=_s(act.get("victim_id")),
                             value=_int(act.get("value")), day=L.today(simulation), simulation=simulation), *changes]
        if whole and not others:
            closed.add(act_id)
            changes.append(OffenceSettled(law_id=law_id, incident_ids=[incident_id], how="returned"))
        else:
            quantity = max(1, _int(row.get("qty") or row.get("quantity")))
            value_part = int(round(VALUE_TIMES.get(_s(act.get("kind")), 0) * _int(act.get("value"))
                                   * L.scale(simulation, law_id)))
            changes.append(FineRemitted(law_id=law_id, incident_id=incident_id, item_ids=[item_id],
                                        coins=share_of(act, item_id, quantity, value_part)))
    elif (case and case.get("status") == LB.OPEN and not case.get("identified") and not others and whole
            and act_id not in closed):
        closed.add(act_id)  # nobody else will report it: the known incident closes
        changes.append(OffenceSettled(law_id=law_id, incident_ids=[incident_id], how="returned"))
    aside: set[str] = done.setdefault("aside", set())
    if act_id not in aside and whole:  # the owner's own response, once all that was taken from them is back
        aside.add(act_id)
        for decision in _l(act.get("decisions")):
            decision = _d(decision)
            if (_s(decision.get("npc_id")) == owner and not _s(decision.get("done"))
                    and _s(decision.get("decision")) in SETTLED_BY_RETURN):
                changes.append(DecisionSetAside(act_id=act_id, npc_id=owner, why="returned"))
    return changes


def whole_back(act: Mapping[str, Any], returning: Mapping[str, int]) -> bool:
    """Whether all an act took is back once ``returning`` (item id to count) is: every thing it took, counted against
    what earlier returns brought back (the act's ``returned``), and no coin, which is never returned. A thing sold,
    dropped or given away keeps the act from being whole (section 4)."""
    need: dict[str, int] = {}
    for row in _l(act.get("taken")):
        item_id = _s(_d(row).get("item_id"))
        if item_id == "coin":
            return False
        need[item_id] = need.get(item_id, 0) + max(1, _int(_d(row).get("quantity")))
    before = _d(act.get("returned"))
    return all(_int(before.get(item_id)) + _int(returning.get(item_id)) >= count for item_id, count in need.items())


REPORTING = frozenset({"report_later", "hush", "arrest", "call"})  # decisions that come to a report unless set aside


def report_due(simulation: Mapping[str, Any], act: Mapping[str, Any], *, owner: str = "") -> bool:
    """Whether a report of ``act`` is still due or already made: crime's one answer to "will anyone report it?"
    (news-and-reputation.md, section 9). An act identified (its case on the record as the hero's, or an ``arrest`` or a
    ``call`` at the act) or reported is made; a ``report_later`` not done is due; a ``hush`` is due unless paid (read
    from the law book, so a paid hush is not due before the tick marks it done). ``owner``: leave that person's own
    decision out (restitution, section 4: the owner's own response stands)."""
    section = L.state(simulation)
    act_id = _s(act.get("act_id"))
    law_id = _s(act.get("law_id"))
    if law_id and act_id and _d(LB.case(section, law_id, incident_of(act_id))).get("identified"):
        return True
    hushed = _d(section.get(LB.HUSHED))
    return any(reports(hushed, act_id, _d(row)) for row in _l(act.get("decisions"))
               if not owner or _s(_d(row).get("npc_id")) != owner)


def reports(hushed: Mapping[str, Any], act_id: str, row: Mapping[str, Any]) -> bool:
    """Whether one person's decision on an act is a report, made or due: the one question ``report_due`` and a
    court's witnesses (stealth-and-intrigue.md, section 13) both ask."""
    npc, decision, done = _s(row.get("npc_id")), _s(row.get("decision")), _s(row.get("done"))
    if done or decision not in REPORTING:
        return done == "reported"
    return not (decision == "hush" and _s(_d(hushed.get(f"{act_id}|{npc}")).get("status")) == "paid")


def answer_open(simulation: Mapping[str, Any], act: Mapping[str, Any]) -> bool:
    """Whether crime's answer about ``act`` can still change (section 9): a hush neither paid nor lapsed, or an
    ``ask_back`` not yet answered."""
    hushed = _d(L.state(simulation).get(LB.HUSHED))
    act_id = _s(act.get("act_id"))
    for row in _l(act.get("decisions")):
        row = _d(row)
        if _s(row.get("done")):
            continue
        decision = _s(row.get("decision"))
        if decision == "ask_back":
            return True
        if decision == "hush" and _s(_d(hushed.get(f"{act_id}|{_s(row.get('npc_id'))}")).get("status")) == LB.OPEN:
            return True
    return False


def _offer(simulation: Mapping[str, Any], offer_id: str) -> dict[str, Any]:
    for rows in _d(_d(_sections.world_model_of(simulation)).get("offers")).values():
        for offer in _l(rows):
            if _s(_d(offer).get("offer_id")) == offer_id:
                return _d(offer)
    return {}


def applied(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> dict[str, Any]:
    """The campaign's state with ``changes`` applied, as a trial (nothing is saved): what a step that follows reads,
    such as the fines once restitution has remitted their value parts."""
    if not changes:
        return dict(simulation)
    document, _ = reduce({"simulation_state": dict(simulation)}, list(changes))
    return _d(_sections.simulation_state_of(document))


def settle_property(simulation: Mapping[str, Any], *, law_id: str = "") -> list[StateChange]:
    """The one restitution order (section 4): every stolen stack the hero can still hand over (pack, worn, evidence
    chest) given back to its source, its value part remitted. Its callers then work out ``fine_due`` again."""
    changes: list[StateChange] = []
    done: dict[str, Any] = {}
    acts = _d(L.state(simulation).get(LB.ACTS))
    stacks = stolen_held(simulation, law_id=law_id)
    back: dict[str, dict[str, int]] = done.setdefault("back", {})  # all this restitution returns, by act
    for row, _ in stacks:
        mine = back.setdefault(_s(row.get("act_id")), {})
        item_id = _s(row.get("item_id") or row.get("id"))
        mine[item_id] = mine.get(item_id, 0) + max(1, _int(row.get("qty") or row.get("quantity")))
    for row, held in stacks:
        owner = _s(_d(acts.get(_s(row.get("act_id")))).get("victim_id"))
        changes += restored(simulation, row, owner, by="law", held=held, done=done)
    return changes


# -- paying (section 9) ------------------------------------------------------------------------------------------------


def treasury_here(simulation: Mapping[str, Any], place_id: str, amount: int) -> str:
    """Who keeps a fine's base paid at ``place_id``: the settlement's treasury by ``bounty_payer``'s rule, else the
    law's sink (section 0c)."""
    if not market_trade.active(simulation):
        return "sink:law"
    account, _ = payer_for_place(simulation, place_id, max(0, amount))
    return account or "sink:law"


def payee_of(simulation: Mapping[str, Any], law_id: str, row: Mapping[str, Any], place_id: str
             ) -> tuple[str, str]:
    """(where the base goes, where the value part goes) for an offence paid at ``place_id``."""
    if not market_trade.active(simulation):
        return "sink:law", "sink:law"
    if _s(row.get("kind")) == "smuggling":
        return market_trade.payee(simulation, treasury_of_faction(L.group_of(law_id)), "sink:law"), "sink:law"
    victim = _s(row.get("victim_id"))
    return (treasury_here(simulation, place_id, 0),
            market_trade.household_of_person(simulation, victim, "sink:law") if victim else "sink:law")


def pay_with_coin(simulation: Mapping[str, Any], law_id: str, offences: Sequence[Mapping[str, Any]], coins: int,
                  *, place_id: str, reason: str = "fine") -> tuple[list[StateChange], int]:
    """``coins`` paid against the offences in order: each's value part first to the victim, then its base to the
    treasury. Returns the changes and what was paid."""
    changes: list[StateChange] = []
    left = coins
    for row in offences:
        owed = LB.fine_outstanding(row)
        if owed <= 0 or left <= 0:
            continue
        pay = min(owed, left)
        fine = _d(row.get("fine"))
        value_left = max(0, _int(fine.get("assessed")) - _int(fine.get("base")) - _int(fine.get("remitted")))
        paid_before = _int(fine.get("paid"))
        to_victim = max(0, min(pay, value_left - paid_before))
        base_payee, victim_payee = payee_of(simulation, law_id, row, place_id)
        if to_victim:
            changes.append(PurseChanged(delta_copper=-to_victim, reason=f"{reason}: compensation",
                                        counterparty=victim_payee))
        if pay - to_victim:
            changes.append(PurseChanged(delta_copper=-(pay - to_victim), reason=reason, counterparty=base_payee))
        changes.append(FinePaid(law_id=law_id, incident_id=_s(row.get("incident_id")), coins=pay))
        left -= pay
    return changes, coins - left


def collect(simulation: Mapping[str, Any], law_id: str, offences: Sequence[Mapping[str, Any]], *, place_id: str,
            goods: bool, reason: str = "fine", purse_left: int | None = None
            ) -> tuple[list[StateChange], int, list[str]]:
    """What is outstanding, collected: coin first (at most ``purse_left``, when other collections this turn have
    already taken from the purse), then (``goods``, where there is a market) the hero's own trade goods carried, as
    few as cover it, sold at the market's bid; never a marked thing. Returns the changes, the coin paid in all, and
    the goods sold, said."""
    from app.apps.rpg.rules.economy.credit import sell_to_market
    from app.apps.rpg.rules.economy.trade import purse

    due = L.fine_due(list(offences))
    coin = min(purse(simulation) if purse_left is None else max(0, purse_left), due)
    changes, paid = pay_with_coin(simulation, law_id, offences, coin, place_id=place_id, reason=reason)
    sold_said: list[str] = []
    rest = due - paid
    market = market_trade.market_here(simulation)
    if rest > 0 and goods and market and market_trade.active(simulation):
        model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
        spent: dict[str, int] = {}
        sold: dict[str, int] = {}
        marked = {_s(row.get("item_id") or row.get("id")) for row in _pack(simulation) if _s(row.get("act_id"))}
        raised = 0
        for item_id, definition, count, _ in carrying.goods_carried(simulation, traded=True):
            if rest - raised <= 0:
                break
            if item_id in marked:
                continue
            need = quotes.fewest_covering(
                lambda n, d=definition: quotes.hero_sells(model, book, market, d, n, sold.get(d, 0)), count,
                rest - raised)
            units, worth, moved = sell_to_market(simulation, market, definition, need, "hero", spent=spent, sold=sold)
            if not units:
                continue
            changes += [ItemRemoved(item_id=item_id, quantity=units, definition_id=definition), moved,
                        PurseChanged(delta_copper=worth, reason="goods sold for a fine", counterparty="diff")]
            raised += worth
            sold_said.append(f"{units} × {good_name(L.world_of(simulation), model, definition)}")
        if raised:
            # The coin the goods raised went to the hero's purse in the move; it now pays the rest, in order.
            reopened = [{**row, "fine": {**_d(row.get("fine")), "paid": _int(_d(row.get("fine")).get("paid")) + sum(
                change.coins for change in changes if isinstance(change, FinePaid)
                and change.incident_id == _s(row.get("incident_id")))}} for row in offences]
            more, extra = pay_with_coin(simulation, law_id, reopened, min(raised, rest), place_id=place_id,
                                        reason=reason)
            changes += more
            paid += extra
    return changes, paid, sold_said


__all__ = ["BASE_MEALS", "KINDS", "MARKS", "REPORTING", "SETTLES_WITH_COIN", "SEVERITY", "answer_open", "applied", "charge", "collect", "count_of", "fine_of", "identify",
           "incident_of", "known", "pay_with_coin", "payee_of", "report_due", "reported", "restored", "return_changes", "settle_property", "share_of", "whole_back",
           "stolen_held", "treasury_here"]
