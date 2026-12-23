"""The outcome card's facts (RQ-7.2; narration/presentation/outcome_facts.py): what a turn changed, in plain words."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import (
    CheckResolved,
    CombatAdvanced,
    ConditionsChanged,
    ExperienceGained,
    HpChanged,
    ItemAdded,
    ItemRemoved,
    LevelReached,
    PurseChanged,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    TurnCounted,
)
from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts

DOCUMENT = {"simulation_state": {
    "quest_state": {"quests": [{"quest_id": "quest:rats", "title": "Rats in the Cellar"}]},
    "world_model": {"items": [{"id": "item:torch", "name": "Torch"}]}}}


def test_each_change_the_player_should_see_is_one_plain_fact_with_its_tone() -> None:
    facts = outcome_facts([
        TurnCounted(turn_count=4),  # bookkeeping: not shown
        PurseChanged(delta_copper=-125, reason="bought"), ItemAdded(item_id="item:rope", name="Rope", quantity=2),
        ItemRemoved(item_id="item:torch"), HpChanged(delta=-6), HpChanged(delta=0),
        ConditionsChanged(actor_id="player", conditions=({"kind": "wounded"},)),
        ConditionsChanged(actor_id="npc:mira", conditions=()),
        ExperienceGained(amount=50), LevelReached(level=3, xp=0, xp_to_next=300),
        QuestOffered(quest_id="quest:wolves", npc_id="npc:bran", quest={"title": "Wolves on the Road"}),
        QuestStepCompleted(quest_id="quest:rats", stage=1, next_objective="Tell Bran"),
        QuestStatusChanged(quest_id="quest:rats", status="completed"),
        CheckResolved(kind="pick_lock", natural=12, bonus=-1, total=11, difficulty=13, band="cost"),
        RegardChanged(npc_id="npc:bran", name="Bran", delta=-5),
        CombatAdvanced(combat_state={"active": False, "ended_reason": "evaded"}),
    ], DOCUMENT)
    assert [(fact.kind, fact.text, fact.tone) for fact in facts] == [
        ("coin", "-1 gold, 2 silver, 5 copper", "loss"), ("item", "+Rope x2", "gain"), ("item", "-Torch", "loss"),
        ("health", "-6 health", "loss"), ("condition", "Wounded", "loss"), ("experience", "+50 experience", "gain"),
        ("level", "Level 3", "gain"), ("offer", "Offered: Wolves on the Road", "neutral"),
        ("quest", "Rats in the Cellar: step done; next, Tell Bran", "gain"),
        ("quest", "Rats in the Cellar: complete", "gain"),
        ("check", "Pick lock: d20 12 - 1 = 11 against 13, a success at a cost", "gain"),
        ("regard", "Bran trusts you less", "loss"), ("fight", "Slipped past", "gain")]


def test_a_fight_going_on_shows_each_foe_s_health() -> None:
    """The playtest: eight rounds against the Rootbound Knight showed only the hero's wounds."""
    round_ = CombatAdvanced(combat_state={"active": True, "participants": {
        "player": {"name": "You", "side": "party", "hp": 68, "max_hp": 110},
        "enemy:1": {"name": "Rootbound Knight", "side": "enemy", "hp": 28, "max_hp": 40}}})
    assert [(fact.kind, fact.text) for fact in outcome_facts([round_], DOCUMENT)] == [
        ("fight", "Rootbound Knight: 28 of 40 health")]
    begun = CombatAdvanced(combat_state={**round_.combat_state, "participants": {
        "enemy:1": {"name": "Rootbound Knight", "side": "enemy", "hp": 40, "max_hp": 40}}})
    assert [fact.text for fact in outcome_facts([begun, round_], DOCUMENT)] == [
        "Rootbound Knight: 28 of 40 health"]  # a fight begun and struck in one turn: as the turn leaves it, once


def test_an_illness_nobody_can_see_shows_no_fact_and_a_recovery_does() -> None:
    """The review of the disease build: a caught fever, still waiting, was shown as "Recovered"."""
    from tests.unit.rpg.health_worlds import campaign, ill

    def body(*rows: dict) -> ConditionsChanged:
        return ConditionsChanged(actor_id="player", conditions=rows)

    def said(before: dict, *changes: ConditionsChanged) -> list[tuple[str, str]]:
        return [(fact.text, fact.tone) for fact in outcome_facts(changes, before, before=before)]

    now = 10 * 1440 + 600
    waits, shows = {**ill(), "shows": now + 1440}, ill()
    assert said(campaign(), body(waits)) == []
    assert said(campaign(waits), body(shows)) == [("Feverish and weak", "loss")]
    assert said(campaign(shows), body(shows, {**ill("bite"), "shows": now + 1440})) == []  # a bite that carried one
    assert said(campaign(shows), body({"kind": "immune", "illness": "fever", "until": now + 9000})) == [("Recovered", "gain")]
    assert said(campaign({"kind": "wounded"}), body()) == [("Recovered", "gain")]
    grave = ill(grave_in=0)
    mending = {**grave, "recovers": now - 60, "ends": now + 1440}
    [(_, eased)] = said(campaign(grave), body(mending))
    assert eased == "gain"  # the worst of it is over
    assert said(campaign(shows, {"kind": "wounded"}), body(shows)) == [("Feverish and weak", "gain")]  # one of the two gone
