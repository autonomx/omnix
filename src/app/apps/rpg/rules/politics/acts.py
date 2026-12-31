"""The hero's political acts (politics.md, section 18): petition, a favour called in, a political bribe, backing a
candidate. Pure: ``choices`` lists the ``politics`` entities on offer where the hero stands, ``act`` resolves one.

Each works on a holder of a polity's office who is present:

- **Petition** ``politics:petition:<polity>:<npc>:<issue>``, on an issue pressing in the polity's ground other than its
  announced matter: heard on ``politics:petition:<turn>:<npc>``, d20 + 2 x the holder's trust points, against 11.
  Heard: +20 pressure on that issue at the next sitting. Not heard: nothing comes of it.
- **Call in a favour** ``politics:favour:<polity>:<npc>``, with an announced matter and a holder who trusts the hero
  50 or more: their vote +2 toward the proposal brought, for that sitting; 10 trust spent (the debt). One sway a
  holder a sitting.
- **Bribe a vote** ``politics:bribe:<polity>:<npc>``, with an announced matter and a holder whose greed is 3 or more:
  the price a season of office pay (x2 for a ruler); ``politics:bribe:<turn>:<npc>``, d20 + 2 x (greed - candour),
  against 11. Taken: the price paid to them and their vote +3. Refused: a ``bribery`` offence with the law where the
  hero stands, and -15 trust. (Its exposure and shared secret come with the hero's government, step 9.)
- **Back a candidate** ``politics:back:<polity>:<office>:<npc>``, for a vacant office and a present person eligible
  for it: their support at the succession gains ``succession.backing``, the hero's standing with the polity ×
  ``BACKING``, weighed against the blocs' support (owner, 2026-12-12).
- **Buy shares** ``politics:shares:<polity>:<npc>``, from a present person holding a corporation's shares: all of
  them, at their asking price (``corporate.asking``); control moves with them (section 17).

The acts of war and government (serve, stand, the court, battle, siege, founding) are ``government``'s, offered and
resolved through here.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    PoliticalActDone,
    PurseChanged,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import economy_figures as F, routines
from app.apps.rpg.rules.crime import law as L, record as R
from app.apps.rpg.rules.crime.law import today
from app.apps.rpg.rules.dialogue.disposition import trust_points
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.events import season_length
from app.apps.rpg.rules.economy.markets import economy_of
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.intrigue.gate import known_first
from app.apps.rpg.rules.politics import corporate, issues as I
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.politics.day import ISSUE_WORDS, proposal_words
from app.apps.rpg.rules.pricing import median_meal
from app.apps.rpg.rules.wording import does

PREFIX = "politics:"
AGAINST = 11
FAVOUR_TRUST, FAVOUR_COST, FAVOUR_SWAY = 50, 10, 2
GREEDY, BRIBE_SWAY, REFUSED_TRUST = 3, 3, -15
PETITIONS_SHOWN = 3
MINUTES = 30


class Acted(RuleOutcome):
    """What a political act came to."""


def _name(simulation: Mapping[str, Any], npc: str) -> str:
    return _s(_d(_d(_world(simulation).get("npcs")).get(npc)).get("name")) or npc


def _present(simulation: Mapping[str, Any]) -> list[str]:
    return sorted(_s(npc) for npc in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")) if _s(npc))


def _trait(simulation: Mapping[str, Any], npc: str, name: str) -> int:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, npc).trait(name)


def _trust(simulation: Mapping[str, Any], npc: str) -> int:
    relation = _d(_d(simulation.get("relationship_state")).get(npc))
    return _int(relation.get("trust"), _int(relation.get("score")))


def holders_here(simulation: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """The office holders present: (polity, office, person), by polity then office, those who take the hero for
    somebody else after the rest (stealth-and-intrigue.md, 7)."""
    present = set(_present(simulation))
    held = [(pid, oid, S.acting(_d(office)))  # a regent acts for a minor heir (family.md, section 10)
            for pid, row in sorted(S.polities(simulation).items())
            for oid, office in sorted(_d(_d(row).get("offices")).items())
            if S.acting(_d(office)) in present]
    order = known_first(simulation, dict.fromkeys(npc for _pid, _oid, npc in held))
    known = {npc: at for at, npc in enumerate(order)} if order != list(dict.fromkeys(npc for *_, npc in held)) else {}
    return sorted(held, key=lambda one: known.get(one[2], 0)) if known else held


def _sitting_open(row: Mapping[str, Any]) -> str:
    """The proposal an announced matter brings, "" for none."""
    return _s(_d(row.get("matter")).get("proposal"))


def price(simulation: Mapping[str, Any], polity_id: str, office_id: str) -> int:
    """A season of the office's pay: a prosperous position's daily wage (in meals) for a season, x2 for a ruler."""
    world = _world(simulation)
    daily = max(1, median_meal(world)) * 3 * F.WAGE_K["prosperous"] // F.K
    kind = _s(_d(_d(S.polity(simulation, polity_id).get("offices")).get(office_id)).get("kind"))
    return daily * max(1, season_length(economy_of(world))) * (2 if kind == "ruler" else 1)


@dataclass(frozen=True)
class Offer:
    id: str
    name: str
    kind: str
    polity: str
    person: str
    office: str = ""
    issue: str = ""
    need: tuple[tuple[str, str], ...] = ()  # an act of war or government: what ``government.act`` reads


def offers(simulation: Mapping[str, Any]) -> list[Offer]:
    """The acts on offer now."""
    if not S.has_politics(simulation):
        return []

    day = today(simulation)
    out: list[Offer] = []
    seen: set[tuple[str, str]] = set()
    for pid, office_id, npc in holders_here(simulation):
        if (pid, npc) in seen:
            continue
        seen.add((pid, npc))
        row = S.polity(simulation, pid)
        name, polity_name = _name(simulation, npc), _s(row.get("name")) or pid
        matter = _s(_d(row.get("matter")).get("issue"))
        pressing = I.signals(simulation, pid, day)
        for issue in sorted((issue for issue, value in pressing.items() if value > 0 and issue != matter),
                            key=lambda issue: (-pressing[issue], issue))[:PETITIONS_SHOWN]:
            out.append(Offer(f"{PREFIX}petition:{pid}:{npc}:{issue}",
                             f"Petition {name} on {ISSUE_WORDS.get(issue, issue)}", "petition", pid, npc,
                             office_id, issue))
        proposal = _sitting_open(row)
        if proposal and npc not in _d(row.get("swayed")):
            words = proposal_words(simulation, pid, proposal)
            if _trust(simulation, npc) >= FAVOUR_TRUST:
                out.append(Offer(f"{PREFIX}favour:{pid}:{npc}", f"Call in {name}'s favour for {words}", "favour",
                                 pid, npc, office_id))
            if _trait(simulation, npc, "greed") >= GREEDY:
                out.append(Offer(f"{PREFIX}bribe:{pid}:{npc}", f"Bribe {name} to vote for {words} in {polity_name}",
                                 "bribe", pid, npc, office_id))
    present = _present(simulation)

    for pid in sorted(S.polities(simulation)):
        row = S.polity(simulation, pid)
        if corporate.is_corporate(row):
            for npc, count in corporate.voting(row, pid).items():
                if npc in present:
                    cost = corporate.asking(simulation, pid, npc) * count
                    out.append(Offer(f"{PREFIX}shares:{pid}:{npc}",
                                     f"Buy {_name(simulation, npc)}'s {count} shares of {_s(row.get('name')) or pid} "
                                     f"for {coins(cost, simulation)}", "shares", pid, npc))
        for office_id in U.open_offices(simulation, pid):
            office = _d(_d(row.get("offices")).get(office_id))
            for npc in (person for person in U.eligible(simulation, pid, office) if person in present):
                out.append(Offer(f"{PREFIX}back:{pid}:{office_id}:{npc}",
                                 f"Back {_name(simulation, npc)} for {_s(office.get('title')) or office_id}", "back",
                                 pid, npc, office_id))
    from app.apps.rpg.rules.politics import government

    for offer_id, offer_name, need in government.offers(simulation, present):
        out.append(Offer(offer_id, offer_name, "government", need.get("polity", ""), "",
                         need=tuple(sorted(need.items()))))
    return out


_NAMED = {"scarcity": r"food|hunger|hungry|famine|starv\w+|rations?|shortages?|scarcity",
          "crime": r"crimes?|gangs?|thie(?:f|ves)|theft|robber\w*|watch patrols?",
          "beasts": r"beasts?|monsters?|creatures?|wolves|vermin",
          "treasury": r"treasury|budget|spending|debts?|tax(?:es|ation)?",
          "trade": r"trade|customs|tariffs?|embargo\w*",
          "order": r"unrest|riots?|curfew|disorder"}


# A post asked for is asked of the one who gives it.
_ASKED_FOR = re.compile(r"^(?!.*\b(?:what|how|why|when|who)\b[^.!?]*\?).*\b(?:would|could|can|will|may|might|let)\b.{0,24}"
                        r"\b(?:give|grant|name|appoint|make|take|have|hold|serve|trust)\b", re.IGNORECASE | re.DOTALL)


def office_asked_for(target_id: str, text: str) -> bool:
    """Whether a question about a post on offer is the asking for it ("Would you give me the post?"), which is how it
    is taken: what its ruler offers the hero is what they would answer."""
    return target_id.startswith(("politics:serve:", "politics:grant:")) and bool(_ASKED_FOR.search(text))


# A vote paid for or called in, which a petition isn't: with no matter announced the petition was the one act on offer.
_SWAYS = (("bribe", re.compile(r"\bbrib(?:e[sd]?|ing)\b|\b(?:pay|offer|give|slip|buy)\b.{0,60}\bvote\b", re.IGNORECASE)),
          ("favour", re.compile(r"\bcall(?:s|ed|ing)? in\b.{0,40}\bfavou?rs?\b", re.IGNORECASE)))


def _sway_said(text: str) -> str:
    """"bribe" or "favour" where the line's words are one, "" where they are neither."""
    if re.search(r"\b(?:petition\w*|without|not?|never|\w+n't)\b", text, re.IGNORECASE):
        return ""
    return next((kind for kind, words in _SWAYS if words.search(text)), "")


def sway_meant(simulation: Mapping[str, Any], npc_id: str, text: str) -> str:
    """The bribe or favour a line puts to the holder of an office here for their vote, "" for neither. Read as a gift
    of coin, five gold changed hands and bought nothing. A bribe for something else (a way in, a word) is not this."""
    kind = _sway_said(text)
    if not kind or not re.search(r"\b(?:votes?|sitting|council|matter|proposal)\b", text, re.IGNORECASE) or not S.has_politics(simulation):
        return ""
    return next((f"{PREFIX}{kind}:{pid}:{npc}" for pid, _office, npc in holders_here(simulation) if npc == npc_id), "")


def petition_meant(target_id: str, text: str) -> str:
    """The petition a line asks for, by the one matter its own words name: "about the food shortages" was put as one on
    the treasury, the nearest on offer, and nothing said so. ``act`` says when the matter named isn't pressing. A line
    that offers a bribe or calls in a favour is that act, on offer or not: it was put as a petition."""
    head, _, issue = target_id.rpartition(":")
    if not target_id.startswith(f"{PREFIX}petition:") or issue not in I.ISSUES:
        return target_id
    if sway := _sway_said(text):
        return f"{PREFIX}{sway}:{head.removeprefix(f'{PREFIX}petition:')}"
    named = [key for key, words in _NAMED.items() if re.search(rf"\b(?:{words})\b", text, re.IGNORECASE)]
    return f"{head}:{named[0]}" if len(named) == 1 else target_id


def _petition_unlisted(simulation: Mapping[str, Any], target_id: str, day: int) -> Offer | Acted:
    """A petition not among the few shown: on offer when its matter presses at all, else why not and what does."""
    head, _, issue = target_id.rpartition(":")
    shown = [offer for offer in offers(simulation) if offer.kind == "petition" and offer.id.rpartition(":")[0] == head]
    if not shown:
        return Acted(lines=["That isn't open to you here and now."], refused=True)
    pid, npc = shown[0].polity, shown[0].person
    row = S.polity(simulation, pid)
    name = _s(row.get("name")) or pid
    words = ISSUE_WORDS.get(issue, issue)
    if _s(_d(row.get("matter")).get("issue")) == issue:
        return Acted(lines=[f"{name[:1].upper()}{name[1:]} sits on {words} already."], refused=True)
    if I.signals(simulation, pid, day).get(issue, 0) > 0:
        return Offer(target_id, "", "petition", pid, npc, shown[0].office, issue)
    pressing = " and ".join([", ".join(ISSUE_WORDS.get(o.issue, o.issue) for o in shown[:-1]),
                             ISSUE_WORDS.get(shown[-1].issue, shown[-1].issue)]) if len(shown) > 1 else \
        ISSUE_WORDS.get(shown[0].issue, shown[0].issue)
    return Acted(lines=[f"{name[:1].upper()}{name[1:]} counts {words} as no pressing matter now. "
                        f"What presses on it: {pressing}."], refused=True)


def _sway_unlisted(simulation: Mapping[str, Any], target_id: str) -> Acted:
    """Why a holder's vote can't be bought or called in now."""
    _prefix, kind, rest = target_id.split(":", 2)
    pid, npc = next(((pid, npc) for pid, _office, npc in holders_here(simulation) if rest == f"{pid}:{npc}"), ("", ""))
    if not npc:
        return Acted(lines=["That isn't open to you here and now."], refused=True)
    row, name = S.polity(simulation, pid), _name(simulation, npc)
    council = _s(row.get("name")) or pid
    if not _sitting_open(row):
        why = f"Nothing is before {council} to vote on yet: a vote can be swayed once its next matter is announced."
    elif npc in _d(row.get("swayed")):
        why = f"{name}'s vote at this sitting is swayed already."
    elif kind == "favour":
        why = f"{name} doesn't trust you enough to owe you a favour."
    else:
        why = f"{name} isn't one whose vote is for sale."
    return Acted(lines=[why], refused=True)


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The ``politics`` entities on offer now: (id, name)."""
    return [(offer.id, offer.name) for offer in offers(simulation)]


def rolled(purpose: str, label: str, bonus: int, against: int = AGAINST, *, chosen: bool = True,
           ) -> tuple[bool, dict[str, Any]]:
    """A d20 of the hero's under ``purpose``: whether it made it, and its die as the play screen shows it (a row of
    another shape failed the reply of every petition, bribe and battle, after the turn was saved)."""
    natural = roll_d20(purpose).natural
    won = natural + bonus >= against
    return won, die(label, natural, bonus=bonus, against=against, result="success" if won else "failure", chosen=chosen)


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str, day: int) -> Acted:
    """The ``politics`` mechanic's turn: the chosen act on offer, refused when it isn't."""
    offer = next((offer for offer in offers(simulation) if offer.id == target_id), None)
    if offer is None and target_id.startswith(f"{PREFIX}petition:"):
        found = _petition_unlisted(simulation, target_id, day)
        if isinstance(found, Acted):
            return found
        offer = found
    if offer is None and target_id.startswith((f"{PREFIX}bribe:", f"{PREFIX}favour:")):
        return _sway_unlisted(simulation, target_id)
    if offer is None:
        return Acted(lines=["That isn't open to you here and now."], refused=True)
    kind, pid, npc, office_id = offer.kind, offer.polity, offer.person, offer.office
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, npc or dict(offer.need).get("ruler", "")):
        return Acted(lines=[stranger], refused=True)
    if kind == "government":
        from app.apps.rpg.rules.politics import government

        changes, lines, rolls, refused = government.act(simulation, dict(offer.need), turn_key=turn_key, day=day)
        return Acted(changes, lines, minutes=0 if refused else MINUTES, refused=refused, rolls=rolls)
    row = S.polity(simulation, pid)
    name, until = _name(simulation, npc), _int(row.get("next_sitting"), day)
    if kind == "shares":
        from app.apps.rpg.rules.economy.trade import purse

        moved: list[Any] = corporate.bought(simulation, pid, npc)  # the coin, then the board
        cost = -moved[0].delta_copper if moved else 0
        if not moved or purse(simulation) < cost:
            return Acted(lines=[f"{name}'s shares cost more than you carry."], refused=True)
        control = moved[1].controller == corporate.HERO
        return Acted(moved, [f"{name} signs the shares over to you."
                             + (f" You control {_s(row.get('name')) or pid}'s board." if control else "")],
                     minutes=MINUTES)
    if kind == "back":
        title = _s(_d(_d(row.get("offices")).get(office_id)).get("title")) or office_id
        return Acted([PoliticalActDone(polity_id=pid, act="back", subject=office_id, value=npc, day=day)],
                     [f"You let it be known you stand behind {name} for {title}."], minutes=MINUTES)
    if kind == "petition":
        issue = offer.issue
        if _s(_d(row.get("petition")).get("issue")) == issue:  # heard once, it was asked and rolled for again
            council = _s(row.get("name")) or pid
            has = does(council, f"has your petition on {ISSUE_WORDS.get(issue, issue)} already.")
            return Acted(lines=[f"{council[:1].upper()}{council[1:]} {has} It is weighed when the next matter is "
                                "announced."], refused=True)
        heard, roll = rolled(f"politics:petition:{turn_key}:{npc}", f"Petition · {name}",
                             2 * _trust_points(simulation, npc))
        asked = f"You petition {name} on {ISSUE_WORDS.get(issue, issue)}."
        if not heard:
            return Acted(lines=[asked, f"{name} hears you out and promises nothing."], minutes=MINUTES, rolls=(roll,))
        return Acted([PoliticalActDone(polity_id=pid, act="petition", subject=issue, day=day, until=until)],
                     [asked, f"{name} agrees to put it before {_s(row.get('name')) or pid}"
                      # One petition waits on a sitting: a later one takes its place, and nothing said so.
                      + (f", in place of your petition on {ISSUE_WORDS.get(before, before)}."
                         if (before := _s(_d(row.get("petition")).get("issue"))) and before != issue else ".")],
                     minutes=MINUTES, rolls=(roll,))
    proposal = _sitting_open(row)
    if kind == "favour":
        return Acted([RegardChanged(npc_id=npc, name=name, delta=-FAVOUR_COST, reason="politics:favour"),
                      PoliticalActDone(polity_id=pid, act="favour", subject=npc, value=proposal, amount=FAVOUR_SWAY,
                                       day=day, until=until)],
                     [f"{name} owes you, and says so: their vote is yours this once."], minutes=MINUTES)
    return _bribe(simulation, pid, npc, office_id, proposal, turn_key=turn_key, day=day, until=until)


def _trust_points(simulation: Mapping[str, Any], npc: str) -> int:
    return trust_points(_trust(simulation, npc))


def _bribe(simulation: Mapping[str, Any], pid: str, npc: str, office_id: str, proposal: str, *, turn_key: str,
           day: int, until: int) -> Acted:
    from app.apps.rpg.rules.economy.trade import purse

    cost = price(simulation, pid, office_id)
    name = _name(simulation, npc)
    if purse(simulation) < cost:
        return Acted(lines=[f"{name}'s vote would take {coins(cost, simulation)}, more than you carry."], refused=True)
    taken, roll = rolled(f"politics:bribe:{turn_key}:{npc}", f"Bribe · {name}",
                         2 * (_trait(simulation, npc, "greed") - _trait(simulation, npc, "candour")))
    if taken:
        account = (market_trade.household_of_person(simulation, npc, "sink:bribes")
                   if market_trade.active(simulation) else "sink:bribes")
        return Acted([PurseChanged(delta_copper=-cost, reason="bribe", counterparty=account),
                      PoliticalActDone(polity_id=pid, act="bribe", subject=npc, value=proposal, amount=BRIBE_SWAY,
                                       day=day, until=until)],
                     [f"{name} pockets {coins(cost, simulation)}. Their vote will go your way."], minutes=MINUTES,
                     rolls=(roll,))
    place = routines.hero_location(simulation)
    changes: list[StateChange] = [RegardChanged(npc_id=npc, name=name, delta=REFUSED_TRUST,
                                                reason="politics:bribe_refused")]
    law_id = L.law_at(simulation, place)
    if law_id:
        offence = ActCommitted(act_id=f"act:{turn_key}:bribery", law_id=law_id, kind="bribery", place_id=place,
                               victim_id=npc, companions=routines.with_hero(simulation), outcome="done",
                               day=L.today(simulation), minute=L.now(simulation))
        changes = [offence, *R.reported(simulation, offence.model_dump(), how="caught"), *changes]
    return Acted(changes, [f"{name} refuses the coin, and makes sure people hear of it."], minutes=MINUTES,
                 rolls=(roll,))


__all__ = ["PREFIX", "Acted", "Offer", "act", "choices", "holders_here", "offers", "petition_meant", "price", "rolled",
           "sway_meant"]
