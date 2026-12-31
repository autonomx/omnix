"""Hiding that lasts, and striking from it (stealth-and-intrigue.md, section 10), on the crime tests' town."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import routines
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue import guise, hiding, state as S
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.word.deeds import presence
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.stealth_cards import stealth_cards
from .test_crime_places import FLAGON, HILDE, HOME, ORIK, SMITHY, SQUARE, TOWN, _at, _of, _sim

BRAN = "npc:bran"


def there(place: str = FLAGON, hour: float = 20) -> dict[str, Any]:
    """The town with everybody whose day puts them there."""
    doc = _at(place, hour)
    found = routines.whereabouts(_sim(doc), L.now(_sim(doc)))
    return _at(place, hour, tuple(npc for npc, at in found.items() if at.location_id == place))


def hidden(doc: dict[str, Any], band: str = "success") -> dict[str, Any]:
    return reduce(doc, [c.HeroHid(place_id=_sim(doc)["location_id"], band=band, minute=L.now(_sim(doc)))])[0]


def turn(doc: dict[str, Any], mechanic: str, target: str = "", **more: Any):
    result = resolve_turn(PlannedAction(mechanic=mechanic, target_id=target, **more), doc, "")
    assert result is not None
    return result, reduce(doc, result.changes)[0]


def tried(doc: dict[str, Any], wanted: Any) -> hiding.Tried:
    for n in range(300):
        got = hiding.hide(_sim(doc), turn_key=f"k{n}")
        if wanted(got):
            return got
    raise AssertionError("no such roll")


def test_hiding_keeps_the_band_and_everybody_awake_looks_once() -> None:
    doc = there()
    sim = _sim(doc)
    assert hiding.difficulty(sim, hiding.N.present(sim).awake) == 10 + 4  # five awake: one free, the most is four
    got = tried(doc, lambda one: one.hidden)
    [hid] = _of(got.changes, c.HeroHid)
    after = _sim(reduce(doc, got.changes)[0])
    held = hiding.concealed(after)
    assert held is not None and held.band == hid.band and got.lines[-1] == hiding.HIDDEN
    assert hiding.hide(after, turn_key="k").refused  # already hidden


def test_one_who_sees_the_hero_hide_asks_and_it_costs_once_a_day() -> None:
    doc = there()
    got = tried(doc, lambda one: any(isinstance(change, c.HeroFound) for change in one.changes))
    [found] = _of(got.changes, c.HeroFound)
    assert not _of(got.changes, c.HeroHid) and hiding.BACK_THERE in got.lines[-1]
    regard = {change.npc_id: change.delta for change in _of(got.changes, c.RegardChanged)}
    assert regard == dict.fromkeys(found.by, hiding.FOUND_TRUST)
    after = reduce(doc, got.changes)[0]
    assert hiding.concealed(_sim(after)) is None
    again = tried(after, lambda one: any(set(change.by) == set(found.by) for change in _of(one.changes, c.HeroFound)))
    assert not _of(again.changes, c.RegardChanged)


def test_there_is_nothing_to_hide_behind_by_day_unless_nobody_looks() -> None:
    got = hiding.hide(_sim(there(SQUARE, 10)), turn_key="k")
    assert got.refused and got.lines[0].startswith(hiding.NOTHING_TO_HIDE_BEHIND[:-1]) and not got.changes
    alone = tried(_at(SQUARE, 10), lambda one: one.hidden)
    assert alone.lines[-1] == "You are hidden."


def test_whoever_comes_later_looks_once_as_they_come_and_only_then() -> None:
    """Scenario 6: one comes in and doesn't notice, another does."""
    seen = unseen = 0
    for day in range(1, 60):
        doc = there(FLAGON, 18.5 + 24 * day)
        doc = hidden(doc, "cost")
        now = L.now(_sim(doc))
        changes, lines = hiding.arrivals(_sim(doc), before=now, after=now + 60)  # Elara comes at seven
        by = [npc for change in _of(changes, c.HeroFound) for npc in change.by]
        assert set(by) <= {"npc:elara"}
        seen, unseen = seen + bool(by), unseen + (not by)
        assert bool(lines) == bool(by) and (not lines or "comes in and sees you" in lines[0])
        assert hiding.arrivals(_sim(doc), before=now, after=now + 20) == ([], [])
    assert seen and unseen


@pytest.mark.parametrize("mechanic,target,more", [
    ("wait", "", {}), ("check", "", {"reason": "notice"}), ("stealth", "guise:off", {}),
])
def test_what_fits_with_staying_hidden_keeps_the_hero_there(mechanic, target, more) -> None:
    result, after = turn(hidden(there()), mechanic, target, **more)
    assert hiding.concealed(_sim(after)) is not None and hiding.COME_OUT not in result.lines


def test_anything_else_comes_out_first_and_says_so_and_a_refusal_does_not() -> None:
    result, after = turn(hidden(there()), "rest", slots=ReadingSlots(rest="while"))
    assert result.lines[0] == hiding.COME_OUT and _of(result.changes, c.HeroFound)[0].reason == "came_out"
    assert hiding.concealed(_sim(after)) is None and not _of(result.changes, c.RegardChanged)
    gone, _ = turn(hidden(there()), "travel", "location:nowhere")
    assert gone.refused and hiding.COME_OUT not in gone.lines and not _of(gone.changes, c.HeroFound)


def test_sneaking_on_arrives_hidden_and_walking_on_does_not() -> None:
    doc = hidden(there(FLAGON, 20))  # the square is empty at eight
    for _ in range(40):
        result, after = turn(doc, "travel", SQUARE, entering="sneak")
        if _of(result.changes, c.HeroHid):
            break
        doc = reduce(doc, [c.TurnCounted(turn_count=doc["runtime_state"].get("turn_count", 0) + 1)])[0]
    held = hiding.concealed(_sim(after))
    assert held is not None and held.place_id == SQUARE and hiding.COME_OUT not in result.lines
    walked, after = turn(doc, "travel", SQUARE)
    assert hiding.concealed(_sim(after)) is None and walked.lines[0] == hiding.COME_OUT


def test_coming_out_where_the_hero_may_not_be_is_seen_as_the_trespass_it_is() -> None:
    doc = there(HOME, 20)
    sim = _sim(doc)
    act = c.ActCommitted(act_id="act:3:0", law_id=TOWN, kind="trespass", place_id=HOME, victim_id=ORIK, band="strong",
                         day=L.today(sim), minute=L.now(sim))
    doc = reduce(doc, [act, c.VisitChanged(visit={"place_id": HOME, "act_id": "act:3:0", "manner": "hidden",
                                                  "band": "strong", "warned": False})])[0]
    assert hiding.concealed(_sim(doc)).visit
    out, said = hiding.come_out(_sim(doc), turn=1)
    assert [change.npc_id for change in _of(out, c.ActNoticed)] == [ORIK]
    assert said[0] == hiding.COME_OUT and _of(out, c.VisitChanged)[0].visit["manner"] == "open"
    assert hiding.concealed(_sim(reduce(doc, out)[0])) is None


def test_nobody_is_a_witness_of_a_hidden_hero() -> None:
    doc = there()
    assert presence(_sim(doc))["awake"] and not presence(_sim(hidden(doc)))["awake"]


def test_striking_from_hiding_goes_before_every_foe_for_the_whole_fight() -> None:
    doc = hidden(there(SMITHY, 10))
    sim = _sim(doc)
    begun = fight(sim, action="attack", target_ref=HILDE, turn_key="t1")
    assert begun is not None
    combat = next(change for change in begun.changes if isinstance(change, c.CombatAdvanced)).combat_state
    if combat.get("active"):
        order = [row["actor_id"] for row in combat["initiative_order"]]
        assert order[0] == "player"
    after = _sim(reduce(doc, begun.changes)[0])
    assert not S.part_of(after).get("hidden") and hiding.concealed(after) is None
    assert any(isinstance(change, c.HeroFound) and change.reason == "struck" for change in begun.changes)


def test_the_same_look_again_the_same_day_earns_no_practice(monkeypatch) -> None:
    from .test_intrigue_guise import COAT, put_on, simulation

    sim = simulation(COAT)
    earned = (c.ExperienceGained, c.SkillProgressed)
    done, after = put_on(sim, "guise:dressed", "a")
    looked = S.worn(after)
    assert looked
    off = _sim(reduce({"simulation_state": after}, [c.GuiseDropped(look=looked, reason="taken_off")])[0])
    choice = next(one for one, _ in guise.choices(off) if one.startswith("guise:dressed"))
    keys = [f"k{n}" for n in range(40)]
    again = [guise.act(off, choice, turn_key=key) for key in keys]
    assert any(_of(one.changes, c.GuiseMade) for one in again)
    assert not any(isinstance(change, earned) for one in again for change in one.changes)
    first = [guise.act(sim, choice, turn_key=key) for key in keys]
    assert any(isinstance(change, earned) for one in first for change in one.changes)


def test_the_cards_offer_only_what_can_be_done() -> None:
    offered = [row.label for row in stealth_cards(_sim(there()))]
    assert "Try to hide here (a roll)" in offered and "Come out of hiding" not in offered
    assert not any("hide" in row.label for row in stealth_cards(_sim(there(SQUARE, 10))))
    inside = [row.label for row in stealth_cards(_sim(hidden(there())))]
    assert inside[0] == "Come out of hiding" and any(label.startswith("Strike ") for label in inside)


def test_the_writer_is_told_that_nobody_sees_the_hero() -> None:
    from app.apps.rpg.session.narrative_engine_bridge import _scene_telling

    doc = there()
    seen = _scene_telling({"session": doc}, "i1", "")
    unseen = _scene_telling({"session": hidden(doc)}, "i1", "")
    assert "hero_hidden" not in seen and unseen["hero_hidden"] is True
    assert set(hiding.N.present(_sim(doc)).awake) <= set(unseen["quiet_members"]) and BRAN not in unseen["quote_speakers"]


def test_a_hero_in_a_law_s_hands_is_hidden_no_longer() -> None:
    from app.apps.rpg.rules.crime import cells

    doc = hidden(there())
    assert hiding.concealed(_sim(doc)) is not None and hiding.ends(_sim(doc)) == []
    jail = c.Jailed(law_id=TOWN, place_id=FLAGON, until=L.now(_sim(doc)) + 600)
    held = _sim(reduce(doc, [jail])[0])
    assert cells.held(held) and hiding.concealed(held) is None
    assert [change.type for change in hiding.ends(held)] == ["hero_found"]


def test_a_sneak_a_quest_asks_for_here_is_its_check_and_not_a_hiding() -> None:
    """The Hollowmere playtest: "I slip along behind the reserve cart" was refused, by day, for want of cover, though the
    quest's own step was to shadow it."""
    doc = there(SQUARE, 10)
    refused, _ = turn(doc, "check", reason="sneak")
    assert refused.refused and not _of(refused.changes, c.CheckResolved)
    _sim(doc)["quest_state"] = {"quests": [{"quest_id": "q", "title": "The Cart", "status": "active", "steps": [
        {"id": "s1", "summary": "Shadow the cart", "all_of": [{"reach": SQUARE}, {"check": "sneak"}]}]}]}
    rolled, _ = turn(doc, "check", reason="sneak")
    assert [change.kind for change in _of(rolled.changes, c.CheckResolved)] == ["sneak"]


@pytest.mark.parametrize("hour", [10, 20])
def test_a_journey_sneaked_for_a_quest_is_the_try_its_step_asks_for(hour) -> None:
    """The Hollowmere month: "I walk back with the bread cart, keeping to its shadow so nobody sees me" carried, and the
    step to shadow the cart there stayed open. By day the square has no cover, and the way in is still tried."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
    from app.apps.rpg.session.turn.intent_quests import sneaked_by_step
    from app.apps.rpg.session.turn.planning import plan_action

    step = "Shadow the bread cart to the square"
    doc = there(FLAGON, hour)
    _sim(doc)["quest_state"] = {"quests": [{"quest_id": "q", "title": "The Cart", "status": "active", "steps": [
        {"id": "s1", "summary": step, "all_of": [{"reach": SQUARE}, {"check": "sneak", "about": [step]}]}]}]}
    scene = SceneView((SceneEntity(SQUARE, "place", ("the Square",), here=False),))
    move = IntentCandidate(family="move", target_id=SQUARE, target_kind="place", confidence=0.9, reason="check:sneak")
    read = sneaked_by_step(move, scene, "I walk to the square with the bread cart, keeping to its shadow", _sim(doc))
    assert read and read.slots.topics == ("q",)
    assert sneaked_by_step(move, scene, "I sneak to the square", _sim(doc)) is None
    planned = plan_action(read)
    assert planned.entering == "sneak" and planned.slots.topics == ("q",)
    rolled, _ = turn(doc, "travel", SQUARE, entering="sneak", slots=read.slots)
    assert [(change.kind, change.subject) for change in _of(rolled.changes, c.CheckResolved)] == [("sneak", "q")]
