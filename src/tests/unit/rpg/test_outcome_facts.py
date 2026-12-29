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
    SkillProgressed,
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


def test_a_person_s_regard_is_told_once_as_the_turn_leaves_it() -> None:
    """The playtest: a companion won over read "trusts you more", "trusts you more", "trusts you less" (the turn's limit)."""
    def moved(*deltas: int) -> list[str]:
        return [fact.text for fact in outcome_facts(
            [RegardChanged(npc_id="npc:bran", name="Bran", delta=delta) for delta in deltas], DOCUMENT)]

    assert moved(10, 5, -5) == ["Bran trusts you more"]
    assert moved(2, -5) == ["Bran trusts you less"] and moved(5, -5) == []


def test_the_last_of_a_stack_is_named_by_what_it_was_made_from() -> None:
    # The Vesper playtest: "-light round" and "-stim patch~5cdfcf594d08", for the pack no longer held a name.
    facts = outcome_facts([ItemRemoved(item_id="ammo:light_round", quantity=3), ItemRemoved(item_id="item:torch~5cdfcf594d08"),
                           ItemRemoved(item_id="gear:one", definition_id="item:torch"),
                           ItemRemoved(item_id="item:old-key~5cdfcf594d08")], DOCUMENT)
    assert [fact.text for fact in facts] == ["-Pistol rounds x3", "-Torch", "-Torch", "-old key"]


def test_a_thing_given_away_is_named_as_it_was_held() -> None:
    """A "trimmed memory reel" was handed over as a "cut reel", the words of its id."""
    held = {"simulation_state": {"player_state": {"inventory_state": {"items": [
        {"item_id": "item:cut-reel", "name": "Trimmed memory reel", "quantity": 1}]}}}}
    [gone] = outcome_facts([ItemRemoved(item_id="item:cut-reel")], DOCUMENT, before=held)
    assert gone.text == "-Trimmed memory reel"


def test_a_vow_a_wedding_and_a_child_are_on_the_card_and_a_townspersons_are_not() -> None:
    """The playtest: the hero's wedding said only "-18 credits"."""
    from app.apps.rpg.foundation.state.changes import (
        ChildBorn, ChildExpected, ChildNamed, RomanceEnded, RomanceStageChanged, Wed,
    )

    ties = {"tie:mine": {"id": "tie:mine", "kind": "partner", "a": "hero", "b": "npc:bran", "state": "wed"},
            "tie:theirs": {"id": "tie:theirs", "kind": "partner", "a": "npc:ada", "b": "npc:cal", "state": "wed"}}
    document = {"simulation_state": {"world_model": {"npcs": {"npc:bran": {"name": "Bran"}}}, "family": {"ties": ties}}}

    def born(parent: str) -> ChildBorn:
        return ChildBorn(expecting_id="e", person={"id": "person:1"}, ties=[
            {"id": "t", "kind": "parent", "a": parent, "b": "person:1"}])

    facts = outcome_facts([
        RomanceStageChanged(npc_id="npc:bran", stage="interested", day=1),
        RomanceStageChanged(npc_id="npc:bran", stage="committed", day=1),
        Wed(tie_id="tie:mine", day=1), Wed(tie_id="tie:theirs", day=1),
        ChildExpected(expecting={"id": "e", "parents": ["hero", "npc:bran"], "day": 1, "due": 61}),
        ChildExpected(expecting={"id": "f", "parents": ["npc:ada", "npc:cal"], "day": 1, "due": 61}),
        born("hero"), born("npc:ada"), ChildNamed(npc_id="person:1", name="Wren"),
        RomanceEnded(npc_id="npc:bran", by="hero", reason="parted", day=2, until=32),
    ], document)
    assert [fact.text for fact in facts] == [
        "You and Bran are bound by a vow", "You and Bran are wed", "You are expecting a child, in 60 days",
        "Your child is born", "Your child is named Wren", "You and Bran have parted"]
    from app.apps.rpg.foundation.state.changes import CarerSet, HomeSet

    home = {"place": "loc:home", "kind": "holding"}
    facts = outcome_facts([HomeSet(home=home), HomeSet(home={**home, "keeper": "npc:bran"}),
                           CarerSet(carer_id="npc:bran", carer={"named": True, "wage": 0}),
                           CarerSet(carer_id="carer:hand:loc:town", carer={"named": False, "wage": 7})], document)
    assert [fact.text for fact in facts][:3] == ["You have a home here", "Bran keeps your home", "Bran looks after your children"]
    assert facts[3].text.startswith("A hand of the town looks after your children, for ") and facts[3].text.endswith("a week")


def test_what_a_companion_is_found_to_have_is_a_fact_by_their_name() -> None:
    """The Vesper-9 playtest: a healer paid to look at Rhee named a septic wound, the prose left the name out, and
    nothing else on the screen said it."""
    from tests.unit.rpg.health_worlds import MIRA, campaign, ill, member

    def said(before: dict, *rows: dict) -> list[tuple[str, str]]:
        change = ConditionsChanged(actor_id=MIRA, conditions=rows)
        return [(fact.text, fact.tone) for fact in outcome_facts([change], before, before=before)]

    hurt = {"kind": "wounded", "dressed": False}
    before = campaign(members=(member(MIRA, hurt, ill()),))
    assert said(before, hurt, ill(known=True)) == [("Mira: ill with a fever", "neutral")]
    assert said(before, hurt, ill()) == []
    assert said(before, {**hurt, "dressed": True}, ill()) == [("Mira: wounded, the wound dressed", "neutral")]
    assert said(before, hurt, ill(), {"kind": "battered"}) == [("Mira: battered", "loss")]
    assert said(before, hurt) == [("Mira: wounded, the wound not dressed", "gain")]
    assert said(before) == [("Mira: recovered", "gain")]


def test_a_crowds_regard_is_one_fact() -> None:
    """A theft in a full square was told as twenty-five facts, one for each who saw it."""
    crowd = [RegardChanged(npc_id=f"npc:{at}", name=f"Person {at}", delta=-5) for at in range(9)]
    told = [fact.text for fact in outcome_facts([*crowd, RegardChanged(npc_id="npc:friend", name="Mira", delta=3)], DOCUMENT)]
    assert told == ["Person 0, Person 1, Person 2, Person 3 and 5 others trust you less", "Mira trusts you more"]
    assert len(outcome_facts(crowd[:5], DOCUMENT)) == 5


def test_a_skills_full_practice_is_told_on_the_card() -> None:
    """The narrator is not told of it, so the player read of it nowhere (the Hollowmere playtest)."""
    def campaign(**row: int) -> dict:
        return {"simulation_state": {"player_state": {"skills": {"blades": {"name": "Blades", "level": 0, **row}}}}}

    before = campaign(xp=45, practiced=0)
    full = SkillProgressed(skill_id="blades", level=0, xp=0, xp_to_next=100, practiced=1)
    assert [fact.text for fact in outcome_facts([full], campaign(xp=0, practiced=1), before=before)] == [
        "Blades practice full: a point buys rank 1"]
    grows = SkillProgressed(skill_id="blades", level=0, xp=50, xp_to_next=50, practiced=0)
    assert outcome_facts([grows], campaign(xp=50, practiced=0), before=before) == ()
