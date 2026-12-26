"""Freeing somebody held (docs/rpg/design/stealth-and-intrigue.md, section 15): their price, talk, the dress of those
who hold them, the lock, a fight; a law's prisoner and a captive; and a visit to the cells."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.crime import law as L, others, visiting
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.intrigue import captives, captives_day, free_ways as W, guise, looks
from app.apps.rpg.session.turn.hidden import stays_hidden
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.session.turn.planning import PlannedAction, plan_action
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn
from app.apps.rpg.session.turn.stealth_cards import stealth_cards

from tests.unit.rpg.test_intrigue_captives import CAVE, KAEL, MIRA, WAYS, _caught, _fled, _there, _with_mira
from tests.unit.rpg.test_crime_reach import ALDRIC, SQUARE, TOWN
from tests.unit.rpg.test_intrigue_court_others import LAW, _taken
from tests.unit.rpg.test_undertakings_law import TOMAS as ORIK
from tests.unit.rpg.test_undertakings_law import _sim
from app.apps.rpg.foundation.state.party_book import active_members

RHEA = "npc:captain-rhea-sunward"
CROWN = "faction:meridian-crown"
CHECK = checks.check  # before any test bends it
COAT = {"look": "look:dressed:coat", "name": ""}


def _band(monkeypatch: pytest.MonkeyPatch, band: str) -> None:
    def rolled(*args: Any, **kwargs: Any) -> Any:
        kwargs["difficulty"] = {"failure": 99, "strong": -99}[band]
        return CHECK(*args, **kwargs)

    monkeypatch.setattr(checks, "check", rolled)


def _jail(doc: dict | None = None, present: tuple[str, ...] = (ORIK, RHEA)) -> dict:
    doc = doc or _taken()
    place = captives.held(_sim(doc))[ORIK].place_id
    return reduce(doc, [c.LocationChanged(location_id=place, location_name="The village"),
                        c.PresenceChanged(location_id=place, present_npc_ids=list(present)),
                        c.PurseChanged(delta_copper=5000, reason="found")])[0]


def _cave(present: tuple[str, ...] = (MIRA, *WAYS), **more: Any) -> dict:
    return reduce(_there(_caught(**more)), [c.PresenceChanged(location_id=CAVE, present_npc_ids=list(present)),
                                            c.PurseChanged(delta_copper=5000, reason="found")])[0]


def _unguarded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.apps.rpg.rules.crime.reach.on_duty", lambda *args, **kwargs: [])


def _does(doc: dict, way: str, npc: str) -> tuple[dict, Resolution]:
    done = resolve_turn(PlannedAction(mechanic="stealth", target_id=f"free:{way}|{npc}", ticks=0), doc, "I do.")
    assert done is not None
    return reduce(doc, done.changes)[0], done


def _of(done: Resolution, kind: type) -> list[Any]:
    return [change for change in done.changes if isinstance(change, kind)]


def _coated(monkeypatch: pytest.MonkeyPatch, *groups: str, fooled: bool = True) -> None:
    monkeypatch.setattr(guise, "passes_for", lambda simulation: groups)
    seen = B.FOOLED if fooled else B.KNOWS
    monkeypatch.setattr(looks, "look", lambda simulation, npc, **more: looks.Looked(npc, seen, True))
    monkeypatch.setattr(looks, "written", lambda *args, **kwargs: [])


# -- a law's prisoner ----------------------------------------------------------------------------------------------

def test_a_prisoner_s_fine_is_paid_at_the_desk_and_nobody_did_anything_wrong() -> None:
    doc = _jail()
    ways = dict(W.choices(_sim(doc)))
    assert set(ways) == {f"free:{way}|{ORIK}" for way in ("pay", "lock", "force")}  # they are spoken for in court
    after, done = _does(doc, "pay", ORIK)
    assert not _of(done, c.ActCommitted) and not _of(done, c.RegardChanged) and not captives.led(_sim(after))
    assert ORIK not in captives.held(_sim(after)) and ORIK not in others.sought_now(_sim(after))
    paid = -sum(change.delta_copper for change in _of(done, c.PurseChanged))
    assert paid == W.price(_sim(doc), captives.held(_sim(doc))[ORIK]) > 0


def test_a_killer_has_no_price_and_an_empty_purse_pays_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    killer = _jail(_taken(kind="killing"))
    assert f"free:pay|{ORIK}" not in dict(W.choices(_sim(killer)))
    poor = _jail()
    _sim(poor)["player_state"].get("currency", {}).update(copper=0, silver=0, gold=0)
    monkeypatch.setattr("app.apps.rpg.rules.economy.trade.purse", lambda simulation: 0)
    assert _does(poor, "pay", ORIK)[1].refused


def test_a_cell_opened_in_secret_makes_them_sought_and_the_hero_leads_them(monkeypatch: pytest.MonkeyPatch) -> None:
    _band(monkeypatch, "strong")
    _unguarded(monkeypatch)
    after, done = _does(_jail(present=(ORIK,)), "lock", ORIK)
    act = _of(done, c.ActCommitted)[0]
    assert (act.kind, act.outcome, act.victim_id, act.decisions) == ("jailbreak", "done", "", [])
    assert ORIK in others.sought_now(_sim(after)) and captives.led(_sim(after)) == ORIK
    assert not [one for one in _of(done, c.RegardChanged) if one.npc_id == ORIK]  # no thanks for a crime
    assert not _of(done, c.CombatAdvanced)


def test_a_failed_lock_is_an_arrest_and_the_cell_stays_shut(monkeypatch: pytest.MonkeyPatch) -> None:
    _band(monkeypatch, "failure")
    after, done = _does(_jail(), "lock", ORIK)
    act = _of(done, c.ActCommitted)[0]
    assert (act.kind, act.outcome) == ("jailbreak", "failed")
    assert _of(done, c.CombatAdvanced)[-1].combat_state["law"] == LAW and ORIK in captives.held(_sim(after))
    assert "free:" not in " ".join(done.lines)


def test_a_fight_for_a_prisoner_frees_them_only_when_it_is_won() -> None:
    after, done = _does(_jail(), "force", ORIK)
    fight = _of(done, c.CombatAdvanced)[-1].combat_state
    assert fight["frees"] == ORIK and fight["law"] == LAW and ORIK in captives.held(_sim(after))
    won = c.CombatAdvanced(combat_state={**fight, "active": False, "ended_reason": "enemy_side_defeated"})
    made, lines = captives_day.captives_turn(_sim(after), [won])
    freed = reduce(after, made)[0]
    assert ORIK in others.sought_now(_sim(freed)) and captives.led(_sim(freed)) == ORIK
    assert lines == ["Orik Stonewake is out of the cell, and comes with you until they are safe."]
    lost = c.CombatAdvanced(combat_state={**fight, "active": False, "ended_reason": "player_defeated"})
    assert captives_day.captives_turn(_sim(after), [lost]) == ([], [])


def test_a_coat_of_the_watch_takes_a_prisoner_out_and_the_cell_is_counted_in_the_morning(
        monkeypatch: pytest.MonkeyPatch) -> None:
    doc = _jail()
    assert f"free:dress|{ORIK}" not in dict(W.choices(_sim(doc)))
    _coated(monkeypatch, CROWN)
    monkeypatch.setattr("app.apps.rpg.rules.intrigue.marks.marked",
                        lambda sim, act: act.model_copy(update={"guise": COAT}))
    _band(monkeypatch, "strong")
    after, done = _does(doc, "dress", ORIK)
    act = _of(done, c.ActCommitted)[0]
    assert (act.kind, act.outcome, act.guise) == ("jailbreak", "done", COAT)
    assert [(row["npc_id"], row["decision"]) for row in act.decisions] == [(RHEA, "report_later")]
    assert act.decisions[0]["due"] % 1440 == 8 * 60 and act.decisions[0]["due"] > L.now(_sim(doc))
    assert ORIK in others.sought_now(_sim(after)) and not _of(done, c.CombatAdvanced)
    _band(monkeypatch, "failure")
    _, failed = _does(doc, "dress", ORIK)
    assert _of(failed, c.ActCommitted)[0].outcome == "failed"


def test_a_guard_who_knows_the_face_under_the_coat_hands_nobody_over(monkeypatch: pytest.MonkeyPatch) -> None:
    _coated(monkeypatch, CROWN, fooled=False)
    after, done = _does(_jail(), "dress", ORIK)
    assert not done.refused and done.minutes == W.MINUTES and not _of(done, c.ActCommitted)
    assert ORIK in captives.held(_sim(after)) and "won't let Orik Stonewake go" in done.lines[0]


# -- a captive -----------------------------------------------------------------------------------------------------

def test_a_ransom_is_paid_to_the_one_who_speaks_for_them() -> None:
    doc = _cave()
    after, done = _does(doc, "pay", MIRA)
    assert _of(done, c.PurseChanged)[0].delta_copper == -captives.ransom_of(_sim(doc), MIRA) < 0
    assert MIRA in [row["npc_id"] for row in active_members(_sim(after))]
    assert [(one.npc_id, one.delta) for one in _of(done, c.RegardChanged)] == [(MIRA, 20)]
    assert not _of(done, c.ActCommitted)  # nobody's law is broken by it


def test_an_author_who_names_no_price_leaves_it_to_their_level() -> None:
    doc = _with_mira()
    doc = reduce(doc, [c.CaptiveTaken(npc_id=KAEL, place_id=CAVE, by=WAYS[0], since=0, why="authored")])[0]
    sim = _sim(doc)
    sim["world_model"]["npcs"][KAEL]["level"] = 2
    assert captives.ransom_of(sim, KAEL) == 60 * L.meal(sim)


@pytest.mark.parametrize("way", ["speak", "threaten"])
def test_talk_frees_them_or_costs_only_what_the_talk_costs(way: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _band(monkeypatch, "strong")
    _, done = _does(_cave(), way, MIRA)
    assert [one.how for one in _of(done, c.CaptiveFreed)] == ["spoken"]
    _band(monkeypatch, "failure")
    after, failed = _does(_cave(), way, MIRA)
    assert not _of(failed, c.CaptiveFreed) and captives.is_held(_sim(after), MIRA)


def test_the_road_s_captors_have_no_dress_to_wear_and_a_gang_s_does_free(monkeypatch: pytest.MonkeyPatch) -> None:
    gang = "gang:mill"
    _coated(monkeypatch, gang)
    assert f"free:dress|{MIRA}" not in dict(W.choices(_sim(_cave())))
    doc = _with_mira()
    world = _sim(doc)["world_model"]
    world.setdefault("groups", {})[gang] = {"name": "The Mill Gang"}
    monkeypatch.setattr("app.apps.rpg.rules.consequences.group_members", lambda simulation: {WAYS[0]: gang})
    monkeypatch.setattr(captives, "watching", lambda simulation, npc: [WAYS[0]])
    doc = reduce(_there(doc), [c.CaptiveTaken(npc_id=KAEL, place_id=CAVE, by=gang, since=0, why="authored")])[0]
    _band(monkeypatch, "strong")
    after, done = _does(doc, "dress", KAEL)
    assert [one.how for one in _of(done, c.CaptiveFreed)] == ["disguise"] and captives.led(_sim(after)) == KAEL
    # and one at a time: another prisoner is let out only once this one is safe
    more = reduce(after, [c.CaptiveTaken(npc_id="npc:bran", place_id=CAVE, by=gang, since=0, why="authored")])[0]
    assert _does(more, "speak", "npc:bran")[1].lines == [W.ONE_AT_A_TIME]


def test_freed_unseen_or_fought_for_by_those_who_saw(monkeypatch: pytest.MonkeyPatch) -> None:
    _band(monkeypatch, "strong")
    monkeypatch.setattr(N, "NOTICE", {band: dict.fromkeys(row, 0) for band, row in N.NOTICE.items()})
    _, done = _does(_cave(), "lock", MIRA)
    assert [one.how for one in _of(done, c.CaptiveFreed)] == ["secret"]
    assert [one.npc_id for one in _of(done, c.RegardChanged)] == [MIRA]  # nobody bears a grudge for what they missed
    monkeypatch.setattr(N, "NOTICE", {band: dict.fromkeys(row, 100) for band, row in N.NOTICE.items()})
    after, seen = _does(_cave(), "lock", MIRA)
    assert not _of(seen, c.CaptiveFreed) and captives.is_held(_sim(after), MIRA)
    fight = _of(seen, c.CombatAdvanced)[-1].combat_state
    assert {row.get("npc_id") for row in fight["participants"].values() if row["side"] == "enemy"} == set(WAYS)


def test_a_fight_for_a_captive_is_no_crime_and_the_captors_who_live_remember_it() -> None:
    doc = _cave()
    after, done = _does(doc, "force", MIRA)
    assert _of(done, c.CombatAdvanced) and not _of(done, c.ActCommitted)
    won = c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated",
                                         "participants": _fled(WAYS)["participants"]})
    made, _ = captives_day.captives_turn(_sim(doc), [won])
    grudges = [(one.npc_id, one.delta) for one in made if isinstance(one, c.RegardChanged)
               and one.reason == "took_captive"]
    assert grudges == [(way, -10) for way in WAYS] and not [one for one in made if isinstance(one, c.StandingChanged)]


def test_nobody_on_guard_means_nobody_to_pay_talk_to_or_fight(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(captives, "watching", lambda simulation, npc: [])
    assert [way for way, _ in W.choices(_sim(_cave()))] == [f"free:lock|{MIRA}"]
    helper = _caught((ALDRIC,), law=TOWN, doc=_with_mira(SQUARE))
    assert MIRA in captives.held(_sim(helper)) and W.choices(_sim(helper)) == []  # let go at eight anyway


# -- reading, hiding, cards ----------------------------------------------------------------------------------------

def test_the_reading_plans_it_and_only_the_lock_is_tried_from_hiding() -> None:
    doc = _cave()
    planned = plan_action(IntentCandidate(family="stealth", target_id=f"free:lock|{MIRA}", target_kind="stealth",
                                          confidence=1.0))
    assert (planned.mechanic, planned.reason) == ("stealth", "free")
    assert stays_hidden(doc, planned)
    assert not stays_hidden(doc, planned.model_copy(update={"target_id": f"free:pay|{MIRA}"}))
    assert _does(doc, "climb", MIRA)[1].refused and _does(doc, "pay", KAEL)[1].refused


def test_a_card_for_every_way_says_which_needs_a_roll() -> None:
    labels = [one.label for one in stealth_cards(_sim(_cave()))]
    assert "Free Mira by force" in labels and "Free Mira without being seen (a roll)" in labels
    assert not [label for label in labels if label.startswith("Ask to see")]
    assert "Ask to see Orik Stonewake in the cells" in [one.label for one in stealth_cards(_sim(_jail()))]


# -- a visit -------------------------------------------------------------------------------------------------------

def test_a_guard_lets_one_in_while_the_jail_is_open(monkeypatch: pytest.MonkeyPatch) -> None:
    sim = _sim(_jail())
    assert visiting.refusal(sim, ORIK) == "" and visiting.may_ask(sim) == [ORIK]
    monkeypatch.setattr("app.apps.rpg.rules.crime.places.open_at", lambda *args, **kwargs: False)
    assert "at this hour" in visiting.refusal(sim, ORIK) and visiting.may_ask(sim) == []
    talk = resolve_turn(PlannedAction(mechanic="talk", target_id=ORIK), _jail(), "Hello.")
    assert talk is not None and talk.refused
    _unguarded(monkeypatch)
    assert visiting.refusal(sim, ORIK).startswith("Nobody of the watch")
    monkeypatch.setattr("app.apps.rpg.rules.crime.trespass.visit", lambda simulation: {"manner": "hidden"})
    assert visiting.refusal(sim, ORIK) == ""  # whoever is in there unasked needs nobody's leave
    assert visiting.refusal(sim, RHEA) == "" and visiting.refusal(_sim(_cave()), MIRA) == ""


def test_one_small_thing_a_day_and_nothing_to_fight_with(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.interactions import gear_items, items
    from app.apps.rpg.rules import people_memory

    sim = _sim(_jail())
    monkeypatch.setattr(items, "inventory_items", lambda simulation: [{"item_id": "i", "name": "It"}])
    kinds = {"kind": "food"}
    monkeypatch.setattr(gear_items, "derived", lambda world, item: kinds)
    assert visiting.gift_refusal(sim, "i", ORIK) == "" and visiting.gift_refusal(sim, "i", RHEA) == ""
    assert visiting.gift_refusal(sim, "i", ORIK, quantity=2) and visiting.gift_refusal(sim, "i", ORIK, everything=True)
    kinds["kind"] = "blade"
    assert "The guard" in visiting.gift_refusal(sim, "i", ORIK)
    kinds["kind"] = "food"
    monkeypatch.setattr(people_memory, "memories_kept",
                        lambda simulation, npc: [{"event": "gift", "day": people_memory.today(simulation)}])
    assert "already" in visiting.gift_refusal(sim, "i", ORIK)
