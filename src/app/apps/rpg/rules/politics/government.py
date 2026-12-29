"""The hero at war and in power (politics.md, sections 16, 18 and 19; Q-338, Q-357, Q-364). Pure: ``offers`` lists
what is open where the hero stands, ``act`` resolves one; ``acts`` carries both as the ``politics`` mechanic.

**At war:**

- **Fight for a side** ``politics:side:<polity>`` where forces at war stand at the hero's settlement: a battle scene
  of three fights (the vanguard, an officer, the line), each a check, d20 + half the hero's level against 11
  (``war:scene:<turn>:<n>``): each won +10% to the side's power in that night's battle, each lost −10%.
- **Command** ``politics:tactic:<force>:<tactic>`` a force the hero commands (they rule a kit that leads its host):
  ``hold`` (+20% holding the place), ``charge`` (+20% attacking, losses doubled), ``flank`` (+25%, after the place
  was scouted), ``feint`` (+15% on a check against the enemy commander's level).
- **At a siege:** outside, ``scout`` (a check: the place scouted for a flank); inside, ``sally`` (a battle scene on
  the defenders' side) or ``gate`` (opened for the besiegers: the place falls that night, a ``sabotage`` offence
  against the defender's law).
- **Under an occupation** (``resistance``): an ``ambush`` ``politics:ambush:<place>`` on a patrol of the garrison, for
  a job of someone loyal; and the ``promise`` ``politics:promise:<place>`` to fight in the week's rising, given to one.

**In power:**

- **Serve** ``politics:serve:<polity>:<office>``: a vacant officer's or seat's office, offered by a ruler present who
  trusts the hero 50 or more.
- **A fief** ``politics:grant:<polity>:<settlement>``: holding an office in a polity whose kit may ``grant``, the hero
  asks its ruler, present and trusting them 50 or more, for a settlement of its ground other than its seat; the ruler
  grants it (``relations.granted``) and the hero rules it as a vassal polity, under a vassalage owing dues. One fief:
  a hero who rules a polity already isn't offered it.
- **Stand** ``politics:stand:<polity>:<office>``: for a vacant chosen or elected office in the ground the hero is in,
  where a bloc of 15 or more backs them (a person of it trusts the hero 25 or more): the hero is a candidate, their
  support the backing blocs' influence and their own backing. The first place (a ruler's or a chair's) asks standing
  25 or more with the polity too, and one who holds a lesser office of it may stand for it.
- **The court:** ruling a polity with a matter announced and in its ground, the hero decides it
  (``politics:decide:<polity>:<proposal>``, the proposal, the alternative or neither) or sets a standing order for
  its issue (``politics:order:<polity>:<issue>:<proposal>``). Absent, the steward follows the standing orders, else
  decides as any ruler would (``sitting``). A seat the hero holds votes only when they attend.
- **Found** ``politics:found:<settlement>:<kit>``, at an ungoverned settlement, when all hold (Q-364): the hero's
  band has held it 7 days with no hostile force or occupier; 5 sworn (the party and people present who trust the
  hero 50 or more); local support, a third of its people (at least 5) who know the hero trusting them 20 or more; and
  capital, eight weeks of the new polity's office pay from the hero's purse into its treasury. The hero rules it in
  the kit chosen among those the world's era suggests.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    HeroPoliticsMoved,
    OfficeFilled,
    PolityFounded,
    PoliticalActDone,
    PurseChanged,
    StateChange,
    TreasuryRequested,
    WarMoved,
)
from app.apps.rpg.rules.crime import law as L, record as R
from app.apps.rpg.rules.economy.markets import economy_of
from app.apps.rpg.rules.politics import authority as A, corporate, polities as P, resistance, war
from app.apps.rpg.rules import economy_figures as F, political_kits as K, routines
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import posts
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.rules.politics.acts import rolled
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.reads import hero_level as _level
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.authorities import occupier_of, sovereign_of
from app.apps.rpg.rules.politics.day import proposal_words
from app.apps.rpg.rules.politics.relations import granted
from app.apps.rpg.rules.politics.works_matter import ISSUE as WORKS
from app.apps.rpg.rules.pricing import median_meal

HERO = "hero"
SERVE_TRUST, STAND_TRUST, STAND_BLOC, STAND_STANDING = 50, 25, 15, 25
HIGH = ("ruler", "chair")  # the offices a polity is led from
SCENE_FIGHTS, SCENE_STEP_K = 3, 100
TACTICS = {"hold": 200, "charge": 200, "flank": 250, "feint": 150}
HOLD_DAYS, SWORN, SWORN_EMPTY, SUPPORT_TRUST, CAPITAL_WEEKS = 7, 5, 10, 20, 8


def trust_with_hero(simulation: Mapping[str, Any], npc: str) -> int:
    relation = _d(_d(simulation.get("relationship_state")).get(npc))
    return _int(relation.get("trust"), _int(relation.get("score")))


def _here(simulation: Mapping[str, Any]) -> str:
    location = routines.hero_location(simulation)
    return settlement_of(_world(simulation), location) or location


def hero_record(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return S.part(simulation, S.HERO)


def rules(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The polities whose rule the hero holds: (polity, office), the ruler's office first, else the chair."""
    out = []
    for pid, row in sorted(S.polities(simulation).items()):
        for kind in ("ruler", "chair"):
            office = next((oid for oid, item in sorted(_d(_d(row).get("offices")).items())
                           if _s(_d(item).get("kind")) == kind and _s(_d(item).get("holder")) == HERO), "")
            if office:
                out.append((pid, office))
                break
    return out


def council_seat(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The seat the hero holds in a council that decides by its seats' votes, by office id, else ""."""
    row = S.polity(simulation, polity_id)
    if _s(row.get("form")) == K.RULER:
        return ""
    return next((oid for oid, office in sorted(_d(row.get("offices")).items())
                 if _s(_d(office).get("kind")) == "seat" and _s(_d(office).get("holder")) == HERO), "")


def strong_blocs(simulation: Mapping[str, Any], polity_id: str) -> list[tuple[str, list[str]]]:
    """The polity's blocs of 15 or more, each with its people: its named members and the holders of its offices."""
    row = S.polity(simulation, polity_id)
    holders = {}
    for office in _d(row.get("offices")).values():
        holders.setdefault(_s(_d(office).get("bloc")), set()).add(_s(_d(office).get("holder")))
    return [(bid, sorted({*(_s(npc) for npc in _l(_d(bloc).get("members"))), *holders.get(bid, set())} - {""}))
            for bid, bloc in sorted(_d(row.get("blocs")).items())
            if _int(_d(bloc).get("influence")) >= STAND_BLOC]


def backing_blocs(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The strong blocs with a person of theirs who trusts the hero 25 or more."""
    return [bid for bid, people in strong_blocs(simulation, polity_id)
            if any(trust_with_hero(simulation, person) >= STAND_TRUST for person in people)]


# -- what is offered -------------------------------------------------------------------------------------------


def offers(simulation: Mapping[str, Any], present: list[str]) -> list[tuple[str, str, dict[str, str]]]:
    """The acts of war and government open now: (id, name, what the act needs)."""
    out: list[tuple[str, str, dict[str, str]]] = []
    here = _here(simulation)
    names = {pid: _s(_d(row).get("name")) or pid for pid, row in S.polities(simulation).items()}
    held = {pid for pid, row in S.polities(simulation).items()
            if any(_s(_d(office).get("holder")) == HERO for office in _d(_d(row).get("offices")).values())}
    ruling = bool(rules(simulation))
    for pid, row in sorted(S.polities(simulation).items()):
        row = _d(row)
        ruler = next((S.acting(_d(item)) for _, item in sorted(_d(row.get("offices")).items())
                      if _s(_d(item).get("kind")) in ("ruler", "chair") and _s(_d(item).get("holder"))), "")
        known = _int(_d(_sections.group_standing_of(simulation)).get(pid)) >= STAND_STANDING
        for office_id in U.open_offices(simulation, pid):
            office = _d(_d(row.get("offices")).get(office_id))
            title = _s(office.get("title")) or office_id
            high = _s(office.get("kind")) in HIGH
            if pid in {ruled for ruled, _ in rules(simulation)} or (pid in held and not high) or (high and not known):
                continue
            if _s(office.get("kind")) in ("officer", "seat") and ruler in present and \
                    trust_with_hero(simulation, ruler) >= SERVE_TRUST:
                out.append((f"politics:serve:{pid}:{office_id}", f"Take the office of {title} in {names[pid]}",
                            {"kind": "serve", "polity": pid, "office": office_id, "ruler": ruler}))
            standing = _s(_d(_d(row.get("backed")).get(office_id)).get("candidate")) == HERO
            if not standing and _s(office.get("succession")) in ("chosen", "elected") and sovereign_of(simulation, here) == pid \
                    and backing_blocs(simulation, pid):
                out.append((f"politics:stand:{pid}:{office_id}", f"Stand for {title} in {names[pid]}",
                            {"kind": "stand", "polity": pid, "office": office_id}))
        fief = _fief(simulation, pid) if pid in held and ruler in present and not ruling else ""
        if fief and trust_with_hero(simulation, ruler) >= SERVE_TRUST:
            place = _s(_d(_d(_world(simulation).get("locations")).get(fief)).get("name")) or fief
            who = _s(_d(_d(_world(simulation).get("npcs")).get(ruler)).get("name")) or "the ruler"
            out.append((f"politics:grant:{pid}:{fief}", f"Ask {who} for {place} as a fief",
                        {"kind": "grant", "polity": pid, "place": fief, "ruler": ruler}))

    ruled = [pid for pid, _ in rules(simulation)]
    boards = [pid for pid, row in sorted(S.polities(simulation).items()) if pid not in ruled
              and corporate.is_corporate(_d(row)) and HERO in corporate.seats(_d(row), pid)]
    councils = [pid for pid in sorted(S.polities(simulation)) if pid not in ruled and pid not in boards
                and council_seat(simulation, pid)]
    for pid in [*ruled, *boards, *councils]:  # the hero's court, and the votes of their seats (section 17 for a board's)
        row = S.polity(simulation, pid)
        matter = _d(row.get("matter"))
        if not matter or sovereign_of(simulation, here) != pid:
            continue
        issue = _s(matter.get("issue"))
        brought = [name for name in dict.fromkeys((_s(matter.get("proposal")), _s(matter.get("alternative")))) if name]
        seated = pid not in ruled
        for proposal in [*brought, ""] if brought else []:  # a matter with no means to answer has nothing to decide
            words = proposal_words(simulation, pid, proposal) if proposal else "none of it"
            out.append((f"politics:decide:{pid}:{proposal or 'none'}",
                        (f"Vote for {words} in {names[pid]}" if proposal else f"Vote against it all in {names[pid]}")
                        if seated else f"Decide on {words} at court",
                        {"kind": "decide", "polity": pid, "issue": issue, "proposal": proposal}))
            if issue == WORKS:  # an order on public works is a yes or a no to any of them, wherever
                out.append((f"politics:order:{pid}:{issue}:{proposal or 'none'}",
                            f"Order your steward to {'agree to' if proposal else 'refuse'} every public work",
                            {"kind": "order", "polity": pid, "issue": issue, "proposal": proposal}))
            elif proposal:
                out.append((f"politics:order:{pid}:{issue}:{proposal}",
                            f"Leave word that your vote in {names[pid]} is for {words} whenever this comes up"
                            if seated else f"Order your steward to choose {words} whenever this comes up",
                            {"kind": "order", "polity": pid, "issue": issue, "proposal": proposal}))
    at_war = {}
    for fid, force in sorted(war.forces(simulation).items()):
        if _s(force.get("at")) == here:
            at_war.setdefault(_s(force.get("polity")), []).append(fid)
    for side in sorted(at_war):
        if any(war.enemies(simulation, side, other) for other in at_war if other != side):
            out.append((f"politics:side:{side}", f"Fight for {names.get(side, side)} in the coming battle",
                        {"kind": "side", "polity": side}))
        for fid in at_war[side]:
            if _s(war.forces(simulation)[fid].get("commander")) == HERO:
                for tactic in sorted(TACTICS):
                    out.append((f"politics:tactic:{fid}:{tactic}", f"Order your host to {tactic}",
                                {"kind": "tactic", "force": fid, "tactic": tactic, "polity": side}))
    for siege in sorted(S.part(simulation, S.SIEGES).values(), key=lambda row: _s(_d(row).get("place"))):
        siege = _d(siege)
        if _s(siege.get("place")) != here:
            continue
        besieger = _s(_d(war.forces(simulation).get(_s(siege.get("by")))).get("polity"))
        defender = sovereign_of(simulation, here)
        for act, words in (("scout", "Scout the walls"), ("sally", "Join a sally from the walls"),
                           ("gate", "Open a gate to the besiegers")):
            out.append((f"politics:siege:{here}:{act}", words,
                        {"kind": "siege", "act": act, "place": here, "besieger": besieger, "defender": defender}))
    if here and not sovereign_of(simulation, here) and here in _d(_economy(simulation).get("settlements")):
        for kit in founding_kits(simulation):
            out.append((f"politics:found:{here}:{kit}", f"Found your own {kit} rule here",
                        {"kind": "found", "place": here, "kit": kit}))
    from app.apps.rpg.rules.politics import matches

    out += resistance.acts(simulation, present)
    out += matches.offers(simulation, present)  # the ``marriage`` move: a match (family.md, section 6)
    return out


def _fief(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The settlement a polity's ruler may grant as a fief: the first of its ground, by id, other than its seat; ""
    where its kit may not grant or the world keeps as many new polities as it may."""
    if not posts.may_grant(S.polity(simulation, polity_id)) or not P.may_make(simulation):
        return ""
    seat = war.seat_of(simulation, polity_id)
    return next((sid for sid in sorted(G.ground_settlements(simulation, polity_id)) if sid != seat), "")


def _economy(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return economy_of(_world(simulation))


def founding_kits(simulation: Mapping[str, Any]) -> list[str]:
    """The kits a founding may choose: the one the world's era suggests, then the frontier's and a warlord's."""
    era = _s(_d(_world(simulation).get("travel")).get("era"))
    first = K.ERA_KITS.get(era, "frontier")
    return list(dict.fromkeys((first, "frontier", "warlord")))


# -- the acts --------------------------------------------------------------------------------------------------


def _fought_today(record: Mapping[str, Any], place: str, day: int) -> bool:
    """Whether the hero has had their part in the day's fighting at ``place``: one scene a day, never rolled again."""
    row = _d(record.get("battle"))
    return _s(row.get("place")) == place and _int(row.get("day"), -9) == day


FOUGHT = "You have had your part in today's fighting here; what comes of it is known by morning."


def _scene(simulation: Mapping[str, Any], turn_key: str) -> tuple[int, list[dict[str, Any]]]:
    """A battle scene of three fights: the power it adds to the hero's side, in thousandths; ground they have scouted
    is a fight already won."""
    bonus, rolls = 0, []
    for fight in range(SCENE_FIGHTS):
        won, roll = rolled(f"war:scene:{turn_key}:{fight}", "In the thick of it", _level(simulation) // 2,
                           chosen=fight == 0)
        bonus += SCENE_STEP_K if won else -SCENE_STEP_K
        rolls.append(roll)
    scouted = _s(_d(hero_record(simulation).get("scouted")).get("place")) == _here(simulation)
    return min(SCENE_FIGHTS * SCENE_STEP_K, bonus + (SCENE_STEP_K if scouted else 0)), rolls


def founding_blockers(simulation: Mapping[str, Any], place: str, day: int) -> list[str]:
    """What still stands between the hero and founding a polity at ``place`` ([] when nothing does)."""
    from app.apps.rpg.rules.economy.trade import purse

    out = []
    holding = _d(hero_record(simulation).get("holding"))
    if _s(holding.get("place")) != place or day - _int(holding.get("since"), day) < HOLD_DAYS:
        out.append("your band must hold the place a week")
    if occupier_of(simulation, place) or any(_s(row.get("at")) == place for row in war.forces(simulation).values()):
        out.append("no other force may stand here")
    people = [npc for npc, row in sorted(_d(_world(simulation).get("npcs")).items())
              if settlement_of(_world(simulation), _s(_d(row).get("home_location_id") or _d(row).get("location_id")))
              == place and _d(row).get("dead") is not True]
    sworn = len(routines.with_hero(simulation)) + sum(1 for npc in people if trust_with_hero(simulation, npc) >= SERVE_TRUST)
    if sworn < (SWORN if people else SWORN_EMPTY):
        out.append(f"you need {SWORN if people else SWORN_EMPTY} sworn to you")
    if people and sum(1 for npc in people if trust_with_hero(simulation, npc) >= SUPPORT_TRUST) < max(SWORN, len(people) // 3):
        out.append("too few of its people stand with you")
    if purse(simulation) < capital(simulation):
        out.append("you lack the capital for eight weeks of its offices")
    return out


def capital(simulation: Mapping[str, Any]) -> int:
    """Eight weeks of a new polity's office pay: a ruler's daily pay, as the political bribe prices it."""
    daily = max(1, median_meal(_world(simulation))) * 3 * F.WAGE_K["prosperous"] // F.K
    return daily * 2 * 7 * CAPITAL_WEEKS


def _giver(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Who gives an office, as its first words: the polity's ruler or chair, by name."""
    ruler = next((S.acting(_d(item)) for _, item in sorted(_d(row.get("offices")).items())
                  if _s(_d(item).get("kind")) in ("ruler", "chair") and _s(_d(item).get("holder"))), "")
    name = _s(_d(_d(_world(simulation).get("npcs")).get(ruler)).get("name"))
    return f"{name} gives you their word on it. " if name else ""


def act(simulation: Mapping[str, Any], need: Mapping[str, str], *, turn_key: str, day: int
        ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...], bool]:
    """One act of war or government: (changes, lines, rolls, refused)."""
    kind, pid = need.get("kind", ""), need.get("polity", "")
    row = S.polity(simulation, pid) if pid else {}
    record = dict(hero_record(simulation))
    if kind in ("match", "decline_match"):
        from app.apps.rpg.rules.politics import matches

        changes, said, refused = (matches.made(simulation, pid, need.get("person", ""), day) if kind == "match"
                                  else matches.declined(simulation, pid, day))
        return changes, said, (), refused
    if kind == "serve":
        office = _d(_d(row.get("offices")).get(need["office"]))
        return [OfficeFilled(polity_id=pid, office_id=need["office"], holder=HERO, how="appointed", day=day)], \
            [f"{_giver(simulation, row)}You take the office of {_s(office.get('title')) or need['office']}"
             f"{' in ' + _s(row.get('name')) if _s(row.get('name')) else ''}. "
             + posts.said(row, need["office"])], (), False
    if kind == "grant":
        changes = granted(simulation, pid, HERO, need["place"], day)
        if not changes:
            return [], ["Not now: that ground is not the ruler's to give."], (), True
        place = _s(_d(_d(_world(simulation).get("locations")).get(need["place"])).get("name")) or need["place"]
        fief = next((change.polity for change in changes if isinstance(change, PolityFounded)), {})
        return changes, [f"You kneel and rise lord of {place}: yours to rule, as a vassal owing dues. "
                         + posts.said_of_rule(fief)], (), False
    if kind == "stand":
        office = _d(_d(row.get("offices")).get(need["office"]))
        title, name = _s(office.get("title")) or need["office"], _s(row.get("name")) or pid
        return [PoliticalActDone(polity_id=pid, act="back", subject=need["office"], value=HERO, day=day)], \
            [f"You stand for the office of {title} in {name}. Those who back you spread the word; it is decided at the day's close."], (), False
    seated = kind in ("decide", "order") and pid not in {ruled for ruled, _ in rules(simulation)}
    if kind == "decide":
        return [PoliticalActDone(polity_id=pid, act="decide", subject=need["issue"], value=need["proposal"], day=day)], \
            ["Your vote is given; it is counted at the sitting." if seated else
             "Your court has its answer; it is announced at the sitting."], (), False
    if kind == "order":
        return [PoliticalActDone(polity_id=pid, act="order", subject=need["issue"], value=need["proposal"], day=day)], \
            ["Your vote will be cast so whenever it comes up, unless you vote otherwise." if seated else
             "Your steward will follow that order while you are away."], (), False
    if kind == "side":
        if _fought_today(record, _here(simulation), day):
            return [], [FOUGHT], (), True
        bonus, rolls = _scene(simulation, turn_key)
        record["battle"] = {"place": _here(simulation), "side": pid, "bonus_k": bonus, "day": day}
        said = "You fight in the vanguard, at the officers and in the line"
        return [HeroPoliticsMoved(hero=record)], [f"{said}: your side is {'stronger' if bonus > 0 else 'weaker'} "
                                                  "for it."], tuple(rolls), False
    if kind == "tactic":
        fid, tactic = need["force"], need["tactic"]
        force = dict(war.forces(simulation)[fid])
        rolls: tuple[dict[str, Any], ...] = ()
        if tactic == "flank" and _s(_d(record.get("scouted")).get("place")) != _s(force.get("at")):
            return [], ["A flank needs the ground scouted first."], (), True
        if tactic == "feint":
            enemy = max((_int(_d(_d(_world(simulation).get("npcs")).get(_s(row.get("commander")))).get("level"), 1)
                         for row in war.forces(simulation).values() if war.enemies(simulation, pid, _s(row.get("polity")))),
                        default=1)
            won, roll = rolled(f"war:feint:{turn_key}", "The feint", _level(simulation), 10 + enemy)
            rolls = (roll,)
            if not won:
                tactic = "hold"
        return [WarMoved(polity_id=pid, day=day, forces={fid: {**force, "tactic": tactic, "tactic_day": day}})], \
            [f"Your host is ordered to {tactic}."], rolls, False
    if kind == "siege":
        return _siege(simulation, need, record, turn_key=turn_key, day=day)
    if kind in ("ambush", "promise"):
        return resistance.act(simulation, need, turn_key=turn_key, day=day)
    if kind == "found":
        return _found(simulation, need, turn_key=turn_key, day=day)
    return [], ["That isn't open to you here and now."], (), True


def _siege(simulation: Mapping[str, Any], need: Mapping[str, str], record: dict[str, Any], *, turn_key: str,
           day: int) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...], bool]:
    from app.apps.rpg.rules.intrigue.marks import shown_now

    place, act_kind = need["place"], need["act"]
    if act_kind == "scout":
        won, roll = rolled(f"war:scout:{turn_key}", "Scout the walls", _level(simulation) // 2)
        if won:
            record["scouted"] = {"place": place, "day": day}
        return ([HeroPoliticsMoved(hero=record)] if won else []), \
            ["You learn the lie of the walls: it will tell in a fight here." if won else "You find nothing you can use."], (roll,), False
    if act_kind == "sally":
        if _fought_today(record, place, day):
            return [], [FOUGHT], (), True
        bonus, rolls = _scene(simulation, turn_key)
        record["battle"] = {"place": place, "side": need["defender"], "bonus_k": bonus, "day": day}
        return [HeroPoliticsMoved(hero=record)], [
            "You go out with the sally " + ("and it tells: the besiegers are the worse for it." if bonus > 0 else
                                            "and are driven back in: the besiegers are none the worse for it.")], tuple(rolls), False
    record["gate"] = {"place": place, "for": need["besieger"], "day": day}
    out: list[StateChange] = [HeroPoliticsMoved(hero=record)]
    law_id = L.law_at(simulation, routines.hero_location(simulation))
    if law_id:
        offence = ActCommitted(act_id=f"act:{turn_key}:sabotage", law_id=law_id, kind="sabotage",
                               place_id=routines.hero_location(simulation), victim_id="",
                               companions=routines.with_hero(simulation), outcome="done", day=L.today(simulation),
                               minute=L.now(simulation))
        guise = shown_now(simulation)
        offence = offence.model_copy(update={"guise": guise}) if guise else offence
        out += [offence, *R.reported(simulation, offence.model_dump(), how="named")]
    return out, ["You slip the bar from a postern gate; the besiegers will be in tonight."], (), False


def _found(simulation: Mapping[str, Any], need: Mapping[str, str], *, turn_key: str, day: int
           ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...], bool]:
    place, kit_id = need["place"], need["kit"]
    blockers = founding_blockers(simulation, place, day)
    if not P.may_make(simulation):
        blockers.append("the world keeps as many new polities as it may")
    if blockers:
        return [], [f"Not yet: {'; '.join(blockers)}."], (), True
    kit = K.KITS[kit_id]
    name = _s(_d(_d(_world(simulation).get("locations")).get(place)).get("name")) or place
    new_id = P.runtime_id("founded", place, day)
    hero_name = _s(_d(_sections.player_state_of(simulation)).get("name")) or "your"
    record = P.authored({"name": P.runtime_name(kit, name, hero_name, P.naming(simulation)), "leader": HERO, "polity": {
        "kit": kit.id, "ground": [place], "form": next((f for f in kit.forms if f != K.COUNCIL), kit.forms[0])}})
    record = {**record, "origin": {"kind": "runtime", "cause": "founded", "founder": HERO, "day": day},
              "next_sitting": day + _int(record.get("sits"), 7)}
    cost = capital(simulation)
    return [PolityFounded(polity_id=new_id, polity=record), TreasuryRequested(polity_id=new_id),
            *A.won(simulation, place, new_id, kit.takes, day),
            PurseChanged(delta_copper=-cost, reason="founding", counterparty=A.treasury_of_polity(new_id))], \
        [f"You found {record['name']}, and rule it. {posts.said_of_rule(record)}"], (), False


def held(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The close's record of the ungoverned settlement the hero's band holds, kept while they stay there."""
    here = _here(simulation)
    record = dict(hero_record(simulation))
    holding = _d(record.get("holding"))
    ungoverned = bool(here) and not sovereign_of(simulation, here) and here in _d(_economy(simulation).get("settlements"))
    if ungoverned and _s(holding.get("place")) == here:
        return []
    if not ungoverned and not holding:
        return []
    if ungoverned:
        record["holding"] = {"place": here, "since": day}
    else:
        record.pop("holding", None)
    return [HeroPoliticsMoved(hero=record)]


__all__ = ["HERO", "TACTICS", "act", "backing_blocs", "capital", "founding_blockers", "founding_kits", "held",
           "hero_record", "offers", "rules"]
