"""Influence, succession and challenges (docs/rpg/design/politics.md, sections 12 and 18; build step 6): a vacant
office filled by its rule, a regency when no one may hold it, an authored empty seat left as authored; the weekly
challenge below 25, scaled by the Politics setting and off when Calm; allegiance's weekly moves and a secession that
founds a runtime polity; and the hero's petition, favour, bribe and backing."""
from __future__ import annotations

import copy
from unittest.mock import patch

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.politics import acts as H
from app.apps.rpg.rules.politics import allegiance as L
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import challenges as C
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.rules.politics import succession as U
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _short, _town
from app.apps.rpg.foundation.state.authorities import law_authority_of, sovereign_of

WEEK = 7


class _Fires:
    """A roll that always comes up lowest."""

    def randrange(self, *_: int) -> int:
        return 0


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _day(document: dict) -> int:
    return document["runtime_state"]["day_turned"]


def _dead(document: dict, npc: str) -> dict:
    document = copy.deepcopy(document)
    _sim(document)["world_model"]["npcs"][npc]["dead"] = True
    return document


def _with_members(document: dict, bloc: str, members: list[str]) -> dict:
    document = copy.deepcopy(document)
    _polity(document)["blocs"][bloc]["members"] = members
    return document


def test_a_dead_holder_is_succeeded_and_an_authored_empty_seat_is_left_as_authored() -> None:
    document = _with_members(_dead(_governed(), "npc:elara"), "bloc:traders", ["npc:mira"])
    simulation = _sim(document)
    assert U.vacancies(simulation, COUNCIL) == ["office:market-seat"]  # not the old families' authored empty seat
    [filled] = U.fill(simulation, COUNCIL, _day(document))
    assert (filled.office_id, filled.holder, filled.how) == ("office:market-seat", "npc:mira", "elected")
    after = reduce(document, [filled])[0]
    office = _polity(after)["offices"]["office:market-seat"]
    assert (office["holder"], office["last_holder"], office["since"]) == ("npc:mira", "npc:elara", _day(document))
    assert U.fill(_sim(after), COUNCIL, _day(document) + 1) == []


def test_no_one_eligible_is_a_regency_until_someone_is() -> None:
    document = _dead(_governed(), "npc:elara")
    with patch.object(U, "eligible", return_value=[]):
        [filled] = U.fill(_sim(document), COUNCIL, _day(document))
        assert (filled.holder, filled.how) == ("", "regency")
        after = reduce(document, [filled])[0]
        assert _polity(after)["offices"]["office:market-seat"]["regency"] is True
        assert U.fill(_sim(after), COUNCIL, _day(document) + 1) == []  # still no one: nothing changes
    later = _with_members(after, "bloc:traders", ["npc:mira"])
    [filled] = U.fill(_sim(later), COUNCIL, _day(document) + 2)
    assert filled.holder == "npc:mira"
    assert "regency" not in _polity(reduce(later, [filled])[0])["offices"]["office:market-seat"]


def test_the_heros_backing_is_weighed_by_their_standing_and_spent() -> None:
    """The backing adds the hero's standing × ``BACKING`` (owner, 2026-12-12): it tips a close choice, never a lost
    one, and is worth nothing without standing."""
    document = _with_members(_dead(_governed(), "npc:elara"), "bloc:traders", ["npc:aldric", "npc:mira"])
    simulation = _sim(document)
    unbacked, _ = U.choose(simulation, COUNCIL, "office:market-seat", _day(document))
    other = "npc:mira" if unbacked == "npc:aldric" else "npc:aldric"
    gap = U.support(simulation, COUNCIL, unbacked) - U.support(simulation, COUNCIL, other)
    backed = reduce(document, [c.PoliticalActDone(polity_id=COUNCIL, act="back", subject="office:market-seat",
                                                  value=other, day=_day(document))])[0]
    [filled] = U.fill(_sim(backed), COUNCIL, _day(document))
    assert filled.holder == unbacked  # no standing with the council: the backing is worth nothing
    _sim(backed)["group_standing"] = {COUNCIL: gap // U.BACKING + 1}  # just enough to tip it
    assert U.backing(_sim(backed), COUNCIL) > gap
    [filled] = U.fill(_sim(backed), COUNCIL, _day(document))
    assert filled.holder == other
    assert "backed" not in _polity(reduce(backed, [filled])[0])
    _sim(backed)["group_standing"] = {COUNCIL: 100}
    assert U.backing(_sim(backed), COUNCIL) == 100 * U.BACKING  # the most it is worth: a strong rival still wins


def test_the_challenge_chance_follows_legitimacy_and_the_setting() -> None:
    assert (C.chance_k(25, 100), C.chance_k(24, 100), C.chance_k(12, 100), C.chance_k(0, 100)) == (0, 100, 250, 400)
    assert C.chance_k(0, 150) == 600 and C.chance_k(0, 0) == 0  # Turbulent x1.5; Calm: never
    document = _governed()
    calm = copy.deepcopy(document)
    _sim(calm).setdefault("campaign_rules", {}).setdefault("settings", {})["politics"] = "calm"
    with patch("app.apps.rpg.foundation.core.determinism.rng_for", return_value=_Fires()):
        assert C.weekly(_sim(calm), COUNCIL, _day(calm), WEEK, 0, K.KITS["civic"].challenges) == ([], "")


def test_no_confidence_vacates_the_chair_and_succession_fills_it_from_the_seats() -> None:
    document = _governed()
    with patch("app.apps.rpg.foundation.core.determinism.rng_for", return_value=_Fires()):
        [resolved], kind = C.weekly(_sim(document), COUNCIL, _day(document), WEEK, 10, K.KITS["civic"].challenges)
    assert kind == "no_confidence"  # no unrest for an uprising, no bloc above 40 for a coup
    assert (resolved.success, resolved.by, resolved.vacated, resolved.legitimacy) == (
        True, "bloc:traders", ["office:speaker"], C.LEGITIMACY_AFTER["no_confidence"])
    after = reduce(document, [resolved])[0]
    speaker = _polity(after)["offices"]["office:speaker"]
    assert (speaker["holder"], speaker["last_holder"], speaker["vacant"]) == ("", "npc:bran", True)
    assert any(row.get("challenge") == "no_confidence" for row in _sim(after)["politics"]["decisions"].values())
    [filled] = U.fill(_sim(after), COUNCIL, _day(document) + 1)
    assert (filled.office_id, filled.holder) == ("office:speaker", "npc:elara")  # the seat holder left


def test_a_failed_challenge_costs_its_backers_influence() -> None:
    document = _governed()

    class _FiresThenFails:
        draws = iter((0, 999))

        def randrange(self, *_: int) -> int:
            return next(self.draws)

    with patch("app.apps.rpg.foundation.core.determinism.rng_for", return_value=_FiresThenFails()):
        [resolved], _ = C.weekly(_sim(document), COUNCIL, _day(document), WEEK, 10, K.KITS["civic"].challenges)
    assert (resolved.success, resolved.blocs) == (False, {"bloc:traders": 30})
    assert _polity(reduce(document, [resolved])[0])["blocs"]["bloc:traders"]["influence"] == 30


def test_allegiance_moves_weekly_from_local_causes() -> None:
    document = _governed()
    town, day = _town(document), _day(document)
    [quiet] = L.weekly(_sim(document), COUNCIL, day, WEEK)
    assert (quiet.settlement_id, quiet.value, quiet.low_since) == (town, 50, None)
    [short] = L.weekly(_sim(_short(document, 3)), COUNCIL, day, WEEK)
    assert short.value == 47  # a shortage left unanswered
    taxed = copy.deepcopy(document)
    _sim(taxed)["politics"]["policies"] = {town: {"tax": "heavy"}}
    [heavy] = L.weekly(_sim(taxed), COUNCIL, day, WEEK)
    assert heavy.value == 48
    low = reduce(document, [c.AllegianceMoved(settlement_id=town, value=-49)])[0]
    [fell] = L.weekly(_sim(_short(low, 3)), COUNCIL, day, WEEK)
    assert (fell.value, fell.low_since) == (-52, day)


def test_a_settlement_long_below_minus_fifty_with_a_local_leader_may_secede() -> None:
    document = _with_members(_governed(), "bloc:traders", ["npc:mira"])
    town, day = _town(document), _day(document) + 2 * WEEK
    _sim(document)["world_model"]["npcs"]["npc:mira"]["home_location_id"] = town
    document = reduce(document, [c.AllegianceMoved(settlement_id=town, value=-80, low_since=_day(document))])[0]
    with patch("app.apps.rpg.foundation.core.determinism.rng_for", return_value=_Fires()):
        founded, treasury, authority, *watch, reset = L.secession(_sim(document), COUNCIL, day, WEEK)
    assert isinstance(founded, c.PolityFounded) and founded.polity["origin"]["cause"] == "secession"
    assert founded.polity["offices"]["office:ruler"]["holder"] == "npc:mira"
    assert isinstance(treasury, c.TreasuryRequested) and treasury.polity_id == founded.polity_id
    after = reduce(document, [founded, treasury, authority, *watch, reset])[0]
    assert sovereign_of(_sim(after), town) == founded.polity_id
    assert law_authority_of(_sim(after), town) == founded.polity_id  # the frontier's kit takes the law
    assert A.treasury_of_polity(founded.polity_id) in _sim(after)["world_economy"]["treasuries"]
    assert L.of(_sim(after), town) == {"value": L.START, "low_since": None}
    calm = copy.deepcopy(document)
    _sim(calm).setdefault("campaign_rules", {}).setdefault("settings", {})["politics"] = "calm"
    assert L.secession(_sim(calm), COUNCIL, day, WEEK) == []


def _sitting_on(document: dict, proposal: str = "relief") -> dict:
    document = copy.deepcopy(document)
    _polity(document)["matter"] = {"issue": "scarcity", "proposal": proposal, "sitting": _day(document) + 3}
    return document


def test_the_hero_is_offered_acts_on_the_holders_present() -> None:
    document = _sitting_on(_governed())  # the speaker, Bran, is at the inn with the hero
    _sim(document)["relationship_state"] = {"npc:bran": {"trust": 60}}
    offered = dict(H.choices(_sim(document)))
    assert f"politics:favour:{COUNCIL}:npc:bran" in offered
    assert f"politics:bribe:{COUNCIL}:npc:bran" in offered  # greed 3
    assert H.act(_sim(document), "politics:favour:nobody", turn_key="5", day=_day(document)).refused


def test_a_favour_sways_one_vote_for_one_sitting() -> None:
    document = _sitting_on(_governed())
    _sim(document)["relationship_state"] = {"npc:bran": {"trust": 60}}
    acted = H.act(_sim(document), f"politics:favour:{COUNCIL}:npc:bran", turn_key="5", day=_day(document))
    after = reduce(document, acted.changes)[0]
    assert _sim(after)["relationship_state"]["npc:bran"]["trust"] == 50
    polity = _polity(after)
    before = V.member_sum(_sim(document), _polity(document), person="npc:bran", bloc="", proposal="relief",
                          issue="scarcity")
    assert V.member_sum(_sim(after), polity, person="npc:bran", bloc="", proposal="relief",
                        issue="scarcity") == before + 2 * 2000
    assert f"politics:favour:{COUNCIL}:npc:bran" not in dict(H.choices(_sim(after)))  # one a holder a sitting
    decided = reduce(after, [c.PolicyDecided(polity_id=COUNCIL, day=_day(document), legitimacy=60,
                                             next_sitting=_day(document) + 7)])[0]
    assert "swayed" not in _polity(decided)


def test_a_bribe_taken_pays_the_holder_and_a_bribe_refused_is_an_offence() -> None:
    document = _sitting_on(_governed())
    target = f"politics:bribe:{COUNCIL}:npc:bran"
    rich = patch("app.apps.rpg.rules.economy.trade.purse", return_value=10 ** 6)
    with rich, patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=20):
        taken = H.act(_sim(document), target, turn_key="5", day=_day(document))
    kinds = [change.type for change in taken.changes]
    assert kinds == ["purse_changed", "political_act_done"]
    assert taken.changes[0].delta_copper == -H.price(_sim(document), COUNCIL, "office:speaker")
    assert _polity(reduce(document, taken.changes[1:])[0])["swayed"]["npc:bran"]["amount"] == H.BRIBE_SWAY
    with rich, patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=1):
        refused = H.act(_sim(document), target, turn_key="5", day=_day(document))
    assert "regard_changed" in [change.type for change in refused.changes]
    assert next(change for change in refused.changes if change.type == "regard_changed").delta == H.REFUSED_TRUST
    with patch("app.apps.rpg.rules.economy.trade.purse", return_value=0):
        assert H.act(_sim(document), target, turn_key="5", day=_day(document)).refused  # can't pay the price


def test_a_petition_heard_adds_pressure_at_the_next_sitting() -> None:
    document = _short(_governed(), 2)
    simulation, day = _sim(document), _day(document)
    assert I.signals(simulation, COUNCIL, day)["scarcity"] == 20 and I.matter(simulation, COUNCIL, day) == {}
    heard = reduce(document, [c.PoliticalActDone(polity_id=COUNCIL, act="petition", subject="scarcity", day=day)])[0]
    assert I.matter(_sim(heard), COUNCIL, day)["issue"] == "scarcity"


def test_a_petition_made_after_the_announcement_waits_for_the_next() -> None:
    """A petition is read once (section 18): by the announcement, or by a sitting that found its own matter; one made
    after an announcement outlives that sitting."""
    document = _governed()
    day = _day(document)
    petition = c.PoliticalActDone(polity_id=COUNCIL, act="petition", subject="scarcity", day=day)
    sitting = c.PolicyDecided(polity_id=COUNCIL, day=day, decision={"proposal": ""}, legitimacy=50, next_sitting=day + 7)
    announcement = c.SittingAnnounced(polity_id=COUNCIL, matter={"issue": "crime"})
    after = reduce(document, [announcement, petition, sitting])[0]
    assert _sim(after)["politics"]["polities"][COUNCIL]["petition"]["issue"] == "scarcity"
    announced = reduce(after, [c.SittingAnnounced(polity_id=COUNCIL, matter={"issue": "scarcity"})])[0]
    assert "petition" not in _sim(announced)["politics"]["polities"][COUNCIL]
    unannounced = reduce(document, [petition, sitting])[0]
    assert "petition" not in _sim(unannounced)["politics"]["polities"][COUNCIL]


def test_one_person_fills_one_office_on_a_day() -> None:
    document = copy.deepcopy(_governed())
    offices = _sim(document)["politics"]["polities"][COUNCIL]["offices"]
    for office_id in ("office:a", "office:b"):
        offices[office_id] = {"title": office_id, "kind": "officer", "holder": "", "vacant": True,
                              "succession": "heir", "eligibility": "member"}
    filled = [change.holder for change in U.fill(_sim(document), COUNCIL, _day(document))
              if change.office_id in ("office:a", "office:b")]
    assert len(filled) == 2 and filled[0] != filled[1]


def test_what_the_hero_rolls_in_politics_is_a_die_the_play_screen_can_show() -> None:
    """A petition was saved and then answered with a server error: its roll was no die of the play screen's."""
    from app.apps.rpg.narration.presentation.turn_outcome import DiceRoll

    document = _short(_governed(), 2)
    target = next(offer for offer, _ in H.choices(_sim(document)) if ":petition:" in offer)
    for natural, result in ((20, "success"), (1, "failure")):
        with patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=natural):
            acted = H.act(_sim(document), target, turn_key="5", day=_day(document))
        [die] = [DiceRoll(**row) for row in acted.rolls]
        assert (die.natural, die.against, die.result) == (natural, H.AGAINST, result) and die.label.startswith("Petition")
        assert acted.lines[0].startswith("You petition ") and bool(acted.changes) is (natural == 20)
    with patch("app.apps.rpg.rules.economy.trade.purse", return_value=10 ** 6):
        bribed = H.act(_sim(_sitting_on(document)), f"politics:bribe:{COUNCIL}:npc:bran", turn_key="5", day=_day(document))
    assert [DiceRoll(**row).label.split(" ")[0] for row in bribed.rolls] == ["Bribe"]
    waiting = reduce(document, [c.PoliticalActDone(polity_id=COUNCIL, act="petition", subject="unrest", day=_day(document))])[0]
    with patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=20):
        assert "in place of your petition on " in H.act(_sim(waiting), target, turn_key="6", day=_day(document)).lines[1]


def test_a_petition_is_on_the_matter_the_line_names() -> None:
    """ "About the food shortages" was put as a petition on the treasury, the nearest on offer, and nothing said so."""
    document = _short(_governed(), 2)
    simulation, day = _sim(document), _day(document)
    shown = next(offer for offer, _ in H.choices(simulation) if offer.endswith(":scarcity"))
    head = shown.rpartition(":")[0]
    assert H.petition_meant(f"{head}:treasury", "I petition Bran about the food shortages") == shown
    assert H.petition_meant(shown, "I petition Bran to do something") == shown
    assert H.petition_meant(f"politics:back:{COUNCIL}:x:npc:bran", "I back him over the food shortages").endswith("npc:bran")
    with patch("app.apps.rpg.foundation.core.d20.deterministic_roll", return_value=20):
        refused = H.act(simulation, f"{head}:beasts", turn_key="5", day=day)
        assert refused.refused and "counts the beasts as no pressing matter now" in refused.lines[0]
        assert "the shortage" in refused.lines[0] and not refused.changes
        with patch.object(H, "PETITIONS_SHOWN", 1), patch.object(H.I, "signals", return_value={"scarcity": 90, "crime": 5}):
            assert H.act(simulation, f"{head}:crime", turn_key="5", day=day).changes[0].subject == "crime"  # not shown, yet pressing


def test_a_post_asked_for_of_its_giver_is_taken() -> None:
    """ "Would you give me the post?" was talk: the union's coordinator said no, and gave it a line later."""
    post = "politics:serve:p:office:steward"
    for text in ("Juno, I hear the union has no cargo steward. Would you give me the post?", "May I take the office?",
                 "Could I serve as your steward?"):
        assert H.office_asked_for(post, text), text
    for text in ("What would the post ask of me?", "Who would give me the post?", "How could I take the office?"):
        assert not H.office_asked_for(post, text), text
    assert not H.office_asked_for("politics:petition:p:food", "Would you give them food?")


def test_a_bribe_or_a_favour_with_no_matter_announced_says_so_and_is_no_petition() -> None:
    """The Hollowmere playtest: "I offer Dall a bribe of five gold to back the treasury matter" petitioned Dall again,
    since a petition was the one act on offer."""
    document = _short(_governed(), 2)
    shown = next(choice for choice, _name in H.choices(_sim(document)) if choice.startswith("politics:petition:"))
    who = shown.removeprefix("politics:petition:").rpartition(":")[0]
    bribe = H.petition_meant(shown, "I offer Bran a bribe of five gold to back the treasury matter")
    assert bribe == f"politics:bribe:{who}"
    assert H.petition_meant(shown, "I call in Bran's favour for it") == f"politics:favour:{who}"
    assert H.petition_meant(shown, "I petition Bran to stop the bribes").startswith("politics:petition:")
    for target in (bribe, f"politics:favour:{who}"):
        acted = H.act(_sim(document), target, turn_key="5", day=_day(document))
        assert acted.refused and "to vote on yet" in acted.lines[0], acted.lines


def test_a_petition_already_heard_isnt_rolled_for_again() -> None:
    document = _short(_governed(), 2)
    shown = next(choice for choice, _name in H.choices(_sim(document)) if choice.startswith("politics:petition:"))
    polity, issue = shown.split(":", 2)[2].partition(":npc:")[0], shown.rpartition(":")[2]
    _sim(document)["politics"]["polities"][polity]["petition"] = {"issue": issue, "proposal": "", "day": _day(document)}
    acted = H.act(_sim(document), shown, turn_key="5", day=_day(document))
    assert acted.refused and "has your petition on" in acted.lines[0] and not acted.changes
    _sim(document)["politics"]["polities"][polity]["name"] = "The Heartbeat Wardens"
    acted = H.act(_sim(document), shown, turn_key="5", day=_day(document))
    assert acted.lines[0].startswith("The Heartbeat Wardens have your petition on ")
