"""The polity card (politics.md, sections 4 and 21): who is sovereign at a place, every authority there that differs
from the sovereign, the sovereign's kit and form, its holders, and its legitimacy in its kit's word.

Pure: it reads the campaign and returns a view. Holders the hero hasn't met are named by their office alone, and a
bloc's private stances, numbers and secrets are never shown. It carries the sovereign's policies here, its relations,
vassalages and wars, and its next sitting's matter and day.

**The court card** (``court_cards``), for each polity the hero rules: the matter and its proposals in words, the blocs'
public stances on its issue, the treasury, the obligations due within a week, the polity's forces and the standing
orders. **The war card** (``war_cards``), for each war a polity the hero rules or stands in fights: its sides, aim and
score, the forces the hero knows of (at the place they are in, or of a side they rule), sieges, occupations and
captives (by name where met).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.state.settlements import region_holding
from app.apps.rpg.foundation.state.authorities import (
    CUSTOMS, LAW, MARKET, OCCUPIER, chain, law_authority_of, market_authority_of, occupier_of, sovereign_of,
)

FORM_WORDS = {K.RULER: "rule by one", K.COUNCIL: "a council", K.RULER_AND_COUNCIL: "a ruler with a council"}


def _name(simulation: Mapping[str, Any], holder: str, names: Mapping[str, str]) -> str:
    return _s(_d(S.polity(simulation, holder)).get("name")) or _s(names.get(holder)) or holder


def polity_card(simulation: Mapping[str, Any], place: str, *, met: Mapping[str, str],
                names: Mapping[str, str] | None = None) -> dict[str, Any] | None:
    """The card for ``place``; None where the world keeps no politics. ``met`` names the people the hero has met (id
    to name); ``names`` the world's groups that aren't polities (a watch row's group), by id."""
    if not S.has_politics(simulation):
        return None
    names = names or {}
    sovereign = sovereign_of(simulation, place)
    readings = {LAW: law_authority_of(simulation, place), MARKET: market_authority_of(simulation, place),
                OCCUPIER: occupier_of(simulation, place)}
    region = region_holding(_d(_sections.world_model_of(simulation)), place)
    if region:
        readings[CUSTOMS] = A.customs_authority_of(simulation, region)
    differs = [{"authority": kind, "holder": _name(simulation, holder, names)}
               for kind, holder in readings.items() if holder and holder != sovereign]
    card: dict[str, Any] = {"place": place, "sovereign": _name(simulation, sovereign, names) if sovereign else "",
                            "differs": differs}
    row = S.polity(simulation, sovereign) if sovereign else {}
    if not row:
        return card
    kit = K.KITS.get(_s(row.get("kit"))) or K.kit_of({}, "")
    known = {**met, "hero": "you"}  # the hero's own office is theirs
    holders = [{"office": _s(_d(office).get("title")),
                **({"name": known[_s(_d(office).get("holder"))]} if _s(_d(office).get("holder")) in known else {}),
                **({"vacant": True} if not _s(_d(office).get("holder")) else {}),
                **({"regent": known.get(_s(_d(office).get("regent")), "a regent")}
                   if _s(_d(office).get("regent")) else {})}
               for _, office in sorted(_d(row.get("offices")).items())]
    words = _d(row.get("words"))
    return {**card, "kit": kit.id, "form": _s(words.get("form")) or FORM_WORDS.get(_s(row.get("form")), ""),
            "holders": holders, "legitimacy": {"word": kit.legitimacy_word,
                                               "tier": kit.tier(int(row.get("legitimacy") or 0))},
            **_standing(simulation, sovereign, place, names)}


def _standing(simulation: Mapping[str, Any], pid: str, place: str, names: Mapping[str, str]) -> dict[str, Any]:
    """A polity's policies at ``place``, its relations, vassalages and wars, and its next sitting."""
    from app.apps.rpg.rules.politics.day import matter_words, proposal_words

    from app.apps.rpg.rules.crime import forbidden

    row = S.polity(simulation, pid)
    scopes = chain(simulation, place)
    policies = {}
    for scope in reversed(scopes):  # the nearest scope's policy wins
        policies.update({_s(key): value for key, value in _d(S.policies(simulation).get(scope)).items()
                         if key != forbidden.POLICY})
    if told := forbidden.known_here(simulation, place):  # only the powers the hero knows to be forbidden
        policies[forbidden.POLICY] = ", ".join(told)
    relations = []
    for key, rel in sorted(S.part(simulation, S.RELATIONS).items()):
        a, _, b = _s(key).partition("|")
        if pid in (a, b) and _s(_d(rel).get("state")) not in ("", "peace"):
            relations.append({"with": _name(simulation, b if a == pid else a, names), "state": _s(_d(rel)["state"])})
    vassalages = [{"liege": _name(simulation, _s(_d(v).get("liege")), names),
                   "vassal": _name(simulation, _s(_d(v).get("vassal")), names)}
                  for _, v in sorted(S.part(simulation, S.VASSALAGES).items())
                  if pid in (_s(_d(v).get("liege")), _s(_d(v).get("vassal"))) and _s(_d(v).get("state")) == "active"]
    wars = [_name(simulation, _s(w.get("b")) if _s(w.get("a")) == pid else _s(w.get("a")), names)
            for _, w in sorted(S.part(simulation, S.WARS).items())
            if _s(_d(w).get("state")) == "on" and pid in (_s(_d(w).get("a")), _s(_d(w).get("b")))]
    matter = _d(row.get("matter"))
    out: dict[str, Any] = {}
    if policies:
        out["policies"] = {key: value for key, value in sorted(policies.items()) if value not in (None, "", [], {})}
    if relations:
        out["relations"] = relations
    if vassalages:
        out["vassalages"] = vassalages
    if wars:
        out["wars"] = wars
    if row.get("next_sitting") is not None:
        out["sitting"] = {"day": int(row.get("next_sitting") or 0),
                          **({"matter": matter_words(simulation, matter),
                              "proposals": [proposal_words(simulation, pid, name) for name in
                                            (_s(matter.get("proposal")), _s(matter.get("alternative"))) if name]}
                             if matter else {})}
    return out


def _public(value: int) -> str:
    return {-2: "firmly against", -1: "against", 0: "undecided", 1: "for", 2: "firmly for"}[max(-2, min(2, value))]


def _payments(obligation: Mapping[str, Any], day: int) -> int:
    """How many times an obligation falls due in the week from ``day``: on its first day, and a standing one every
    ``every`` days after, through ``until`` (as the economy executes them)."""
    start = int(obligation.get("day") or 0)
    until = obligation.get("until")
    every = max(1, int(obligation.get("every") or 1))
    return sum(1 for when in range(day, day + 7)
               if when >= start and (until is None or when <= int(until))
               and (when == start or (obligation.get("standing") and (when - start) % every == 0)))


def court_cards(simulation: Mapping[str, Any], *, day: int) -> list[dict[str, Any]]:
    """The court card of each polity the hero rules."""
    from app.apps.rpg.rules.politics import government, war
    from app.apps.rpg.rules.politics.day import ISSUE_WORDS, matter_words, proposal_words
    from app.apps.rpg.rules.politics.works_matter import ISSUE as WORKS

    if not S.has_politics(simulation):
        return []
    world = _d(_sections.world_model_of(simulation))
    places = {key: _s(_d(row).get("name")) or key for key, row in _d(world.get("locations")).items()}
    book = _d(_sections.world_economy_of(simulation))
    out = []
    for pid, office in government.rules(simulation):
        row = S.polity(simulation, pid)
        matter = _d(row.get("matter"))
        issue = _s(matter.get("issue"))
        blocs = [{"name": _s(_d(bloc).get("name")) or bid,
                  "stance": _public(int(_d(_d(bloc).get("public")).get(issue) or 0))}
                 for bid, bloc in sorted(_d(row.get("blocs")).items())] if issue else []
        due = [(_d(ob), _payments(_d(ob), day)) for ob in S.part(simulation, S.OBLIGATIONS).values()
               if _s(_d(ob).get("payer")) == A.treasury_of_polity(pid)]
        due = [(ob, times) for ob, times in due if times]
        forces = [{"strength": int(force.get("strength") or 0), "at": places.get(_s(force.get("at")), _s(force.get("at"))),
                   "orders": _s(_d(force.get("orders")).get("kind")),
                   **({"commanded": True} if _s(force.get("commander")) == government.HERO else {})}
                  for _, force in sorted(war.forces(simulation).items()) if _s(force.get("polity")) == pid]
        card = {"polity": _s(row.get("name")) or pid, "office": _s(_d(_d(row.get("offices")).get(office)).get("title")),
                "treasury": _treasury(book, pid), "due": len(due),
                "due_total": sum(int(ob.get("amount") or 0) * times for ob, times in due), "forces": forces,
                "orders": {ISSUE_WORDS.get(_s(key), _s(key)): (  # an order on works is a yes or a no to any
                    ("yes" if _s(value) else "no") if _s(key) == WORKS else proposal_words(simulation, pid, _s(value)))
                           for key, value in sorted(_d(row.get("orders")).items())}}
        if matter:
            card["matter"] = {"issue": matter_words(simulation, matter), "sitting": int(matter.get("sitting") or 0),
                              "proposals": [proposal_words(simulation, pid, name) for name in
                                            (_s(matter.get("proposal")), _s(matter.get("alternative"))) if name],
                              "blocs": blocs}
            court = _d(row.get("court"))
            if court and _s(court.get("issue")) == issue:
                card["matter"]["chosen"] = proposal_words(simulation, pid, _s(court.get("proposal"))) \
                    if _s(court.get("proposal")) else "none of it"
        out.append(card)
    return out


def _treasury(book: Mapping[str, Any], pid: str) -> int:
    from app.apps.rpg.foundation.state import coin_book

    return int(coin_book.cash_of(book, A.treasury_of_polity(pid)) or 0)


def war_cards(simulation: Mapping[str, Any], *, met: Mapping[str, str], here: str) -> list[dict[str, Any]]:
    """The war card of each war a polity the hero rules, or the sovereign where they stand, is fighting."""
    from app.apps.rpg.rules.politics import government, war

    if not S.has_politics(simulation):
        return []
    world = _d(_sections.world_model_of(simulation))
    places = {key: _s(_d(row).get("name")) or key for key, row in _d(world.get("locations")).items()}
    ruled = {pid for pid, _ in government.rules(simulation)}
    concerned = ruled | ({sovereign_of(simulation, here)} - {""})
    out = []
    for wid, row in sorted(S.part(simulation, S.WARS).items()):
        row = _d(row)
        a, b = _s(row.get("a")), _s(row.get("b"))
        if _s(row.get("state")) != "on" or not ({a, b} & concerned):
            continue
        forces = [{"side": _name(simulation, _s(force.get("polity")), {}), "strength": int(force.get("strength") or 0),
                   "at": places.get(_s(force.get("at")) or _s(force.get("to")), _s(force.get("at")))}
                  for _, force in sorted(war.forces(simulation).items())
                  if _s(force.get("war")) == wid or _s(force.get("polity")) in (a, b)
                  if _s(force.get("polity")) in ruled or _s(force.get("at")) == here]
        sieges = [places.get(_s(_d(siege).get("place")), _s(_d(siege).get("place")))
                  for siege in S.part(simulation, S.SIEGES).values()
                  if _s(_d(war.forces(simulation).get(_s(_d(siege).get("by")))).get("polity")) in (a, b)]
        captives = [{"name": met.get(cid, "someone of rank"), "held_by": _name(simulation, _s(_d(c).get("captor")), {})}
                    for cid, c in sorted(S.part(simulation, S.CAPTIVES).items())
                    if _s(_d(c).get("captor")) in (a, b)]
        out.append({"sides": [_name(simulation, a, {}), _name(simulation, b, {})], "aim": _s(row.get("aim")),
                    "score": [war.score(row, a), war.score(row, b)], "forces": forces, "sieges": sorted(sieges),
                    "occupied": sorted(places.get(place, place) for place in _d(row.get("occupied"))),
                    "captives": captives})
    return out


__all__ = ["FORM_WORDS", "court_cards", "polity_card", "war_cards"]
