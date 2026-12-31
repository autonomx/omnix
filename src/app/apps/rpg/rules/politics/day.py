"""The political day (politics.md, sections 9 to 11): what each polity does at the close of a day. Pure: it reads the
campaign and returns changes, which the scheduler folds before the next day's ``DayBegan``.

For each polity, by id:

1. **Legitimacy** from the day's results (``legitimacy.moved``), with the world week's ``surplus`` and ``quiet`` at its
   end.
2. **The announcement**, three days before its sitting: the matter, the proposal brought and the alternative,
   posted as word in its ground.
3. **The sitting**, when due: the decision (``sitting.decide``) and what it sets from the next day: its policies at
   each settlement of its ground where it holds their authority, and a week's relief paid from its treasury to the
   households. A matter with nothing to answer it costs the opposite of ``answered``.
4. **Succession** for its vacant offices (``succession.fill``).
5. At the world week's end, **a challenge** if its legitimacy is below 25 (``challenges.weekly``), and its
   settlements' **allegiance** and **secession** (``allegiance``), its vassals' **loyalty** and a corporation's
   **dividend** (``relations``, ``corporate``).
6. At its sitting, before its matter, **the offers made to it** are answered (``relations.answer``); a diplomatic
   decision carries its policy, relation or offer (``relations.carried``). Each day, an accepted sale paid in full
   moves sovereignty (``relations.sales_settled``).

A world without politics does nothing here.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    ChallengeResolved,
    LegitimacyMoved,
    PolicyDecided,
    PolicyVetoed,
    PolityFounded,
    SittingAnnounced,
    StateChange,
    WarMoved,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.politics import allegiance as L, posts, war
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import challenges as C
from app.apps.rpg.rules.politics import corporate as O
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules import political_kits as K, routines
from app.apps.rpg.rules.politics.anathema import carried as faith_carried, removed
from app.apps.rpg.rules.politics.told import decision_words, last_decision, marching
from app.apps.rpg.rules.powers import world as powers_world
from app.apps.rpg.rules.wording import does, sentence
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import relations as R
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics import succession as U
from app.apps.rpg.rules.politics import works_matter as B
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.settlements import region_holding, settlement_of
from app.apps.rpg.foundation.state.authorities import LAW, sovereign_of

ISSUE_WORDS = {"scarcity": "the shortage", "crime": "crime on its streets", "beasts": "the beasts", "treasury":
               "its treasury", "trade": "its trade", "order": "the unrest", "security": "a stronger rival",
               "ambition": "a weak neighbour", "loyalty": "a restless vassal", "faith": "a matter of the faith",
               "sickness": "the sickness", "works": "a public work"}
PROPOSAL_WORDS = {"relief": "relief for the households", "tax_cut": "a lighter market tax",
                  "export_ban": "a ban on carrying staples out", "emergency_levy": "an emergency levy for relief",
                  "watch_up": "a larger watch", "crackdown": "a crackdown and a curfew", "ignore": "leaving it be",
                  "tax_up": "a heavier market tax", "watch_down": "a smaller watch", "customs_up": "heavier customs",
                  "customs_down": "lighter customs", "embargo": "an embargo", "lift": "lifting its embargo",
                  "alliance": "an alliance", "tribute": "tribute offered for peace", "demand_tribute": "demanding tribute",
                  "vassalage": "offering vassalage", "sovereignty_sale": "an offer to buy ground", "revoke":
                  "revoking a vassal's ground", "appease": "appeasing a vassal", "war": "war",
                  "levy": "calling up a levy of fighters",
                  "excommunicate": "an anathema", "pardon": "lifting an anathema",
                  "forbid_power": "forbidding a power", "allow_power": "allowing a power again", "quarantine": "a quarantine",
                  "works": "a public work"}
CHALLENGE_WORDS = {"uprising": "rises against its ruler", "coup": "is seized in a coup",
                   "no_confidence": "votes no confidence in its ruler", "schism": "splits in schism"}


def _kit(row: Mapping[str, Any]) -> K.Kit:
    return K.KITS.get(_s(row.get("kit"))) or K.kit_of({}, "")


def _does(row: Mapping[str, Any], polity_id: str, words: str) -> str:
    """What a polity does, as a sentence (``wording.does``)."""
    name = _s(row.get("name")) or polity_id
    return f"{name} {does(name, words)}."


def matter_words(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What a matter or a decision is about, as it is told: a public work by its kind and its settlement."""
    issue = _s(row.get("issue"))
    return B.matter_words(simulation, row.get("target")) if issue == B.ISSUE else ISSUE_WORDS.get(issue, issue)


def proposal_words(simulation: Mapping[str, Any], polity_id: str, proposal: str, target: str = "") -> str:
    """A proposal as it is told: one about a source of power names it, in the world's own word, and a public work its
    kind and its settlement (its ``target``, or that of the matter the polity has before it)."""
    if proposal == B.ISSUE:
        waiting = _d(S.polity(simulation, polity_id).get("matter"))
        return B.proposal_words(simulation, target or (waiting.get("target") if waiting.get("issue") == B.ISSUE else ""))
    source = _s(S.polity(simulation, polity_id).get("distrusts")) if proposal in I.OF_POWER else ""
    if not source:
        return PROPOSAL_WORDS.get(proposal, proposal)
    name = _s(powers_world.source(simulation, source).get("name")) or source
    return f"forbidding {name}" if proposal == "forbid_power" else f"allowing {name} again"


def _forbidden_power(simulation: Mapping[str, Any], polity_id: str, proposal: str, day: int) -> dict[str, dict[str, Any]]:
    """The list of forbidden sources each place gets: the one in force there with the distrusted source, or without it. The
    word of the sitting that forbade a source is kept beside it: whoever hears it knows that law."""
    from app.apps.rpg.rules.crime import forbidden

    source, kept = I.distrusted(simulation, polity_id), S.policies(simulation)
    out: dict[str, dict[str, Any]] = {}
    for place in I.power_places(simulation, polity_id, proposal):
        words = {key: value for key, value in _d(_d(_d(kept.get(place)).get(forbidden.POLICY)).get("words")).items()
                 if key != source}
        now = [name for name in forbidden.forbids(simulation, place) if name != source]
        if proposal == "forbid_power":
            now, words = [*now, source], {**words, source: f"politics:sitting:{polity_id}:{day}"}
        out[place] = {forbidden.POLICY: {"sources": sorted(now), "words": dict(sorted(words.items()))}}
    return out


def _policies(simulation: Mapping[str, Any], polity_id: str, proposal: I.Proposal, day: int = 0) -> dict[str, dict[str, Any]]:
    """What the proposal sets, scope by scope, where the polity holds its authority. A quarantine is set at each
    settlement whose law it keeps as the ``day`` of its decree, so it holds only for the outbreaks begun by then."""
    if proposal.name in I.OF_POWER:
        return _forbidden_power(simulation, polity_id, proposal.name, day)
    world = _d(_sections.world_model_of(simulation))
    out: dict[str, dict[str, Any]] = {}
    law = {policy: value for policy, value in proposal.policies.items() if A.POLICY_AUTHORITY.get(policy) == LAW}
    if law.pop("quarantine", None):
        return {sid: {"quarantine": day} for sid in I.law_settlements(simulation, polity_id)}
    for place in I.law_places(simulation, polity_id) if law else ():  # the law's policies, where it keeps the law
        out.setdefault(place, {}).update(law)
    for sid in G.ground_settlements(simulation, polity_id):
        for policy, value in proposal.policies.items():
            if policy in law:
                continue
            if policy == "customs":
                region = region_holding(world, sid)
                if region and A.customs_authority_of(simulation, region) == polity_id:
                    out.setdefault(region, {})[policy] = value
                continue
            if not A.may_set(simulation, polity_id, policy, sid):
                continue
            if value == "staples":  # the staples short there, banned from leaving
                value = [{"group": group} for group in G.short_staples(simulation, sid)] or None
            out.setdefault(sid, {})[policy] = value
    return out


def _relief(simulation: Mapping[str, Any], polity_id: str, day: int) -> dict[str, dict[str, Any]]:
    """A week's relief from the treasury to each settlement's households, from the next day."""
    account = A.treasury_of_polity(polity_id)
    daily = I.relief_daily(simulation, G.ground_settlements(simulation, polity_id))
    return {f"relief:{polity_id}:{sid}:{day + 1}": {
        "kind": "transfer", "payer": account, "payee": _book.households_of(sid), "amount": amount, "day": day + 1,
        "standing": True, "every": 1, "until": day + I.RELIEF_DAYS, "polity": polity_id, "why": "relief"}
        for sid, amount in sorted(daily.items())}


def _here(simulation: Mapping[str, Any], polity_id: str) -> bool:
    return sovereign_of(simulation, routines.hero_location(simulation)) == polity_id


def _sit(simulation: Mapping[str, Any], polity_id: str, row: Mapping[str, Any], day: int, legitimacy: int
         ) -> tuple[list[StateChange], str]:
    kit = _kit(row)
    matter = _d(row.get("matter")) or I.matter(simulation, polity_id, day)
    next_sitting = day + max(1, _int(row.get("sits"), kit.sits.get(_s(row.get("form")), 7)))
    if not matter:
        return [PolicyDecided(polity_id=polity_id, day=day, decision={"issue": "", "outcome": "nothing pressed"},
                              legitimacy=legitimacy, next_sitting=next_sitting)], ""
    issue = _s(matter.get("issue"))
    if issue == B.ISSUE:
        return _sit_on_works(simulation, polity_id, row, matter, day, legitimacy, next_sitting)
    if not _s(matter.get("proposal")):  # no means to answer
        moved = max(0, min(100, legitimacy + G.effect(kit, "answered", 1, base=-K.CAUSES["answered"])))
        return [PolicyDecided(polity_id=polity_id, day=day, decision={"issue": issue, "outcome": "no means"},
                              legitimacy=moved, next_sitting=next_sitting)], \
            _does(row, polity_id, f"has no means to answer {ISSUE_WORDS.get(issue, issue)}")
    outcome = V.decide(simulation, polity_id, matter, day)
    if outcome.vetoed:
        return [PolicyVetoed(polity_id=polity_id, day=day, proposal=outcome.vetoed, votes=dict(outcome.votes),
                             next_sitting=next_sitting)], \
            f"The ruler of {row.get('name') or polity_id} vetoes "\
            f"{proposal_words(simulation, polity_id, outcome.vetoed)}."
    if not outcome.passed:
        return [PolicyDecided(polity_id=polity_id, day=day, decision={"issue": issue, "outcome": "rejected",
                                                                      "votes": dict(outcome.votes)},
                              legitimacy=legitimacy, next_sitting=next_sitting)], \
            _does(row, polity_id, f"settles on no answer to {ISSUE_WORDS.get(issue, issue)}")
    proposal = I.PROPOSALS[outcome.passed]
    gained = G.effect(kit, "answered", 1) if proposal.effects.get(issue) else 0
    lost = sum(G.effect(kit, "defied", 1) for _ in outcome.defied)
    moved = max(0, min(100, legitimacy + gained + lost))
    target = _s(matter.get("target"))
    decision = {"issue": issue, "outcome": "passed", "proposal": outcome.passed, "votes": dict(outcome.votes),
                **({"defied": list(outcome.defied)} if outcome.defied else {}), **({"target": target} if target else {})}
    policies, carried = (R.carried(simulation, polity_id, outcome.passed, target, day, issue) if proposal.diplomatic
                         else (_policies(simulation, polity_id, proposal, day), []))
    if issue == "faith":  # an anathema declared or lifted (belief-and-culture.md, 10.2)

        carried = faith_carried(simulation, polity_id, outcome.passed, target, day)
    return [PolicyDecided(polity_id=polity_id, day=day, decision=decision, policies=policies,
                          obligations=_relief(simulation, polity_id, day) if proposal.relief else {},
                          legitimacy=moved, next_sitting=next_sitting), *carried], \
        _does(row, polity_id, f"decides on {proposal_words(simulation, polity_id, outcome.passed)}")


def _sit_on_works(simulation: Mapping[str, Any], polity_id: str, row: Mapping[str, Any], matter: Mapping[str, Any],
                  day: int, legitimacy: int, next_sitting: int) -> tuple[list[StateChange], str]:
    """A sitting on a public work (building-and-places.md, 10.2): asked again whether it can be, then voted on. One
    against something that pressed counts as an answer to it."""
    from app.apps.rpg.rules.places.public_works import opened

    name, target = _s(row.get("name")) or polity_id, _s(matter.get("target"))
    words = B.proposal_words(simulation, target)
    decision: dict[str, Any] = {"issue": B.ISSUE, "target": target, "proposal": B.ISSUE}
    if why := B.refusal(simulation, polity_id, target, day):
        decision = {**decision, "outcome": B.NOT_NOW, "why": why}
        return [PolicyDecided(polity_id=polity_id, day=day, decision=decision, legitimacy=legitimacy,
                              next_sitting=next_sitting)], _does(row, polity_id, put_off(words, why))
    outcome = V.decide(simulation, polity_id, matter, day)
    if outcome.vetoed:
        return [PolicyVetoed(polity_id=polity_id, day=day, proposal=outcome.vetoed, votes=dict(outcome.votes),
                             next_sitting=next_sitting)], f"The ruler of {name} vetoes {words}."
    decision = {**decision, "votes": dict(outcome.votes), "outcome": "passed" if outcome.passed else "rejected",
                **({"asked_for": matter["asked_for"]} if matter.get("asked_for") else {}),
                **({"defied": list(outcome.defied)} if outcome.defied else {})}
    if not outcome.passed:
        return [PolicyDecided(polity_id=polity_id, day=day, decision=decision, legitimacy=legitimacy,
                              next_sitting=next_sitting)], _does(row, polity_id, f"decides against {words}")
    kit = _kit(row)
    moved = legitimacy + (G.effect(kit, "answered", 1) if matter.get("asked_for") else 0) + \
        sum(G.effect(kit, "defied", 1) for _ in outcome.defied)
    settlement, kind = B.parsed(target)
    return [PolicyDecided(polity_id=polity_id, day=day, decision=decision, legitimacy=max(0, min(100, moved)),
                          next_sitting=next_sitting), opened(simulation, settlement, kind, day)], \
        _does(row, polity_id, f"decides on {words}")


def put_off(words: str, why: str) -> str:
    """A public work that was announced and can't be opened: "puts off building a granary in Aldermoor: ..."."""
    return f"puts off {words}: " + ("the treasury can't bear it now" if why == B.TREASURY else "it can't be done now")


class _Folded:
    """The close's working state: the campaign with the close's changes so far applied, as a trial (nothing is
    saved). The first fold copies the campaign; later ones apply in place on that copy."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.now: Mapping[str, Any] = simulation
        self._owned = False

    def fold(self, changes: list[StateChange]) -> Mapping[str, Any]:
        if changes:
            document, _ = reduce({"simulation_state": self.now}, list(changes), owned=self._owned)
            self.now, self._owned = _d(_sections.simulation_state_of(document)), True
        return self.now


def announced_ahead(row: Mapping[str, Any]) -> int:
    """How many days before its sitting a polity announces its matter: three, or one day after its last sitting where
    it sits more often (a ruler sits every three days)."""
    return max(1, min(I.ANNOUNCE_DAYS, _int(row.get("sits"), 7) - 1))


def close(simulation: Mapping[str, Any], *, day: int, hero_at: str | None = None
          ) -> tuple[list[StateChange], list[str]]:
    """Every polity's close of ``day``: its changes, and the word the hero hears of those whose ground they're in.
    ``hero_at``: ``""`` while the hero is on the road, where no word told in a town reaches them."""
    if not S.has_politics(simulation):
        return [], []
    from app.apps.rpg.rules.economy.market_trade import week

    week_end = (day + 1) % max(1, week(simulation)) == 0
    changes: list[StateChange] = []
    lines: list[str] = []
    days = max(1, week(simulation))
    changes += R.sales_settled(simulation, day)

    changes += removed(simulation, day)  # anathemas whose subject died or left office (belief-and-culture.md, 10.2)
    from app.apps.rpg.rules.politics import government

    ruled = {pid for pid, _ in government.rules(simulation)}  # word of these reaches the hero wherever they are
    changes += government.held(simulation, day)
    state, pending = _Folded(simulation), list(changes)  # each sitting reads the ones before it (one close, in order)
    for polity_id, row in sorted(S.polities(simulation).items()):
        row = _d(row)
        legitimacy, causes = G.moved(simulation, polity_id, day, week_end=week_end)
        mine: list[StateChange] = []
        if legitimacy != _int(row.get("legitimacy"), -1) or causes != _d(row.get("causes")):
            mine.append(LegitimacyMoved(polity_id=polity_id, legitimacy=legitimacy, causes=causes))
        mine += U.fill(simulation, polity_id, day)
        sitting = _int(row.get("next_sitting"), -1)
        here = _here(simulation, polity_id)
        messenger = "" if here else MESSENGER
        ahead = announced_ahead(row)
        if sitting - day == ahead:
            matter = I.matter(simulation, polity_id, day)
            if matter:
                mine.append(SittingAnnounced(polity_id=polity_id, matter={**matter, "sitting": sitting}))
                if here or polity_id in ruled:
                    lines.append(f"{messenger or 'Word is posted: '}{row.get('name') or polity_id} will sit in council "
                                 f"in {ahead} day{'s' if ahead != 1 else ''} over "
                                 f"{matter_words(simulation, matter)}."
                                 + (" Decide it at court, or your steward will." if polity_id in ruled else ""))
        if sitting == day:  # the sitting sees the day's legitimacy (section 10, step 11), and the sittings before it
            seen = state.fold([*pending, *mine])
            pending, row = [], S.polity(seen, polity_id)
            answered, said = R.answer(seen, polity_id, day)
            answered += R.ransoms(seen, polity_id, day)
            mine = [*mine, *answered]
            if here and said:
                lines.append(sentence(_does(row, polity_id, f"has {', '.join(said)}")))
            decided, line = _sit(seen, polity_id, row, day, legitimacy)
            mine += decided
            if here and line:
                lines.append(sentence(line))
            state.fold([*answered, *decided])
        else:
            pending += mine
        changes += mine
    state.fold(pending)
    if week_end:
        weekly: list[StateChange] = []
        ended = state.now
        for polity_id, row in sorted(S.polities(ended).items()):
            row = _d(row)
            here = _here(ended, polity_id)
            messenger = "" if here else MESSENGER
            challenge, kind = C.weekly(ended, polity_id, day, days, _int(row.get("legitimacy"), 50),
                                       _kit(row).challenges,
                                       sum(1 for change in weekly if isinstance(change, PolityFounded)))
            weekly += challenge
            if (here or polity_id in ruled) and challenge and isinstance(challenge[0], ChallengeResolved):
                who = _s(row.get("name")) or polity_id
                outcome = "" if challenge[0].success else f", and {does(who, 'fails')}"
                lines.append(sentence(f"{messenger}{who} {does(who, CHALLENGE_WORDS.get(kind, kind))}{outcome}."))
            weekly += L.weekly(ended, polity_id, day, days)
            weekly += R.weekly_loyalty(ended, polity_id, day)
            weekly += O.dividend(ended, polity_id, day)
        state.fold(weekly)
        changes += weekly
        for polity_id in sorted(S.polities(state.now)):  # each break-away is seen by the next (the cap on new polities)
            seceded = L.secession(state.now, polity_id, day, days)
            state.fold(seceded)
            changes += seceded

    names = {pid: _s(_d(row).get("name")) or pid for pid, row in S.polities(state.now).items()}
    for change in changes:  # a war declared on a polity the hero rules
        if isinstance(change, WarMoved):
            for row in change.wars.values():
                if row and _int(_d(row).get("since"), -1) == day and _s(_d(row).get("b")) in ruled:
                    lines.append(f"{MESSENGER}{names.get(_s(row['a']), _s(row['a']))} declares war on "
                                 f"{names.get(_s(row['b']), _s(row['b']))}.")
    fought, events = war.day(state.now, day=day, week=days, week_end=week_end, hero_at=hero_at)
    changes += fought
    lines += _war_words(state.now, events, ruled, on_road=hero_at == "")

    location = routines.hero_location(state.now)
    stands = settlement_of(_d(_sections.world_model_of(state.now)), location) or location
    known = marching(simulation, stands)
    lines += [f"Word runs through the streets: {line[0].lower()}{line[1:]}" for line in marching(state.now, stands)
              if line not in known]
    lines += own_office_words(simulation, state.now)
    # The day's politics and war as word (news-and-reputation.md, section 10): released where each happens and
    # travelling by weight; the lines above stay as they are and mark nothing heard.
    from app.apps.rpg.rules.word.world import politics_word

    changes += politics_word(simulation, state.now, changes, events, day=day, hero_at=hero_at)
    return changes, lines


def own_office_words(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    """The offices the day gave the hero, took from them, or gave to another they stood against: word is sent to them,
    wherever they are (the playtest: elected councillor in the night, and never told)."""
    then, lines = S.polities(before), []
    people = _d(_d(_sections.world_model_of(after)).get("npcs"))
    for polity_id, row in sorted(S.polities(after).items()):
        old = _d(then.get(polity_id))
        for office_id, office in sorted(_d(_d(row).get("offices")).items()):
            was, holder = _s(_d(_d(old.get("offices")).get(office_id)).get("holder")), _s(_d(office).get("holder"))
            if was == holder:
                continue
            post = f"{_s(_d(office).get('title')) or office_id} in {_s(_d(row).get('name')) or polity_id}"
            taker = _s(_d(people.get(holder)).get("name")) or "someone else"
            if holder == U.HERO:
                lines.append(f"Word is sent to you: you now hold the office of {post}. {posts.said(_d(row), office_id)}")
            elif was == U.HERO:
                lines.append(f"Word is sent to you: you are no longer {post}" + (f"; {taker} is." if holder else "."))
            elif holder and _s(_d(_d(old.get("backed")).get(office_id)).get("candidate")) == U.HERO:
                lines.append(f"Word is sent to you: {taker} is now {post}, the office you stood for.")
        decision = last_decision(after, polity_id)
        if decision and decision != last_decision(before, polity_id) and (
                vote := decision_words(after, polity_id, decision, vote_only=True)):
            # what their own vote came to (the playtest: a councillor's vote was cast and never heard of again)
            lines.append(vote if _here(after, polity_id) else
                         f"Word is sent to you: {decision_words(after, polity_id, decision)}")
    return lines


MESSENGER = "A messenger rides in: "
WAR_WORDS = {"battle": "{winner} wins a battle against {loser} at {place}.",
             "besieged": "{by} lays siege to {place}.",
             "sallied": "The sally from {place} costs {by} bands and a day of its siege.",
             "lifted": "{by} gives up the siege of {place}.",
             "occupied": "{by} takes {place}; its law holds it now.",
             "liberated": "{place} rises and throws out its occupiers.",
             "left": "The garrison is gone from {place}; its own law holds it again.",
             "rising_failed": "{place} rises against {by}, and the rising is put down.",
             "rising_off": "The night comes, and {place} doesn't rise after all.",
             "rising_missed": "The night you promised to {place} has passed without you."}


def war_line(kind: str, names: Mapping[str, Any]) -> str:
    """A day of war in one line (``WAR_WORDS``), its first name's verb as many or as one."""
    who, _, rest = WAR_WORDS[kind].partition("} ")
    name = _s(names.get(who[1:])) if who.startswith("{") and who != "{place" else ""
    return (f"{name} {does(name, rest, its=False)}" if name else WAR_WORDS[kind]).format(**names)
HERO_ROSE = {"liberated": " You were in it, as you promised.", "rising_failed": " You were in it, and got away."}


def _war_words(simulation: Mapping[str, Any], events: list[dict[str, str]], ruled: Collection[str] = frozenset(), *,
               on_road: bool = False) -> list[str]:
    """What the hero hears of the day's war: at the settlement they are in, and by messenger in the ground of a polity
    they rule. A night they promised and weren't there for is theirs to know wherever they are."""
    world = _d(_sections.world_model_of(simulation))
    location = routines.hero_location(simulation)
    here = settlement_of(world, location) or location
    names = {pid: _s(_d(row).get("name")) or pid for pid, row in S.polities(simulation).items()}
    places = {pid: _s(_d(row).get("name")) or pid for pid, row in _d(world.get("locations")).items()}
    out = []
    for event in events:
        place = event.get("place", "")
        if event.get("kind") not in WAR_WORDS:
            continue
        if here and place == here and not on_road or event["kind"] == "rising_missed":
            prefix = ""
        elif sovereign_of(simulation, place) in ruled:
            prefix = MESSENGER
        else:
            continue
        words = {key: names.get(value, value) for key, value in event.items()}
        out.append(prefix + war_line(event["kind"], {**words, "place": places.get(place, place)})
                   + (HERO_ROSE.get(event["kind"], "") if event.get("hero") else ""))
    return out


__all__ = ["CHALLENGE_WORDS", "ISSUE_WORDS", "PROPOSAL_WORDS", "close", "proposal_words", "war_line"]
