"""The bond (docs/rpg/design/party.md, section 2, build step 2): tiers, deeds judged by leanings and witnessed by
members, the turn's cap, warnings before leaving, the breaking deed, the hireling's offer, the trust history and the
version 32 upgrade."""
from __future__ import annotations

from app.apps.rpg.foundation.state.bond import tier
from app.apps.rpg.foundation.state.changes import (
    CheckResolved,
    CombatAdvanced,
    CompanionFlagged,
    CompanionKindChanged,
    CompanionLeft,
    ItemRemoved,
    MemoryNoted,
    PartyReacted,
    PersonFinished,
    PurseChanged,
    RegardChanged,
    YieldedSettled,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.lore_links import member_reaction, quiet_members
from app.apps.rpg.rules import checks
from app.apps.rpg.rules.dialogue.profiles import checked_profile, leanings_from, profile_of
from app.apps.rpg.rules.interactions.items import give_item
from app.apps.rpg.rules.party import deeds
from app.apps.rpg.rules.party import join as joining
from app.apps.rpg.rules.people_memory import witnessed
from app.apps.rpg.session.upgrades.party_bond import upgrade_party_bond

DACE, INES, MARA, KIN = "npc:dace", "npc:ines", "npc:mara", "npc:kin"
REVISION = 7


def _profile(leanings: dict | None = None, **more) -> dict:
    return {"bio": "Walked the river road.", "manner": "plain", "leanings": leanings or {},
            "temperament": {"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3}, **more}


def _member(npc_id: str, **row) -> dict:
    return {"npc_id": npc_id, "name": npc_id.split(":")[1].title(), "role": "scout", "hp": 100, "max_hp": 100,
            "status": "active", "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0, "warned_at": 0,
            "offer_made": False, **row}


def _simulation(*, members: list[dict], profiles: dict, trust: dict | None = None) -> dict:
    people = {DACE: {"name": "Dace", "role": "guard", "location_id": "loc:square"},
              INES: {"name": "Ines", "role": "scout", "location_id": "loc:square"},
              MARA: {"name": "Mara Venn", "role": "baker", "location_id": "loc:square"},
              KIN: {"name": "Lio Venn", "role": "child", "location_id": "loc:square"}}
    for npc_id, profile in profiles.items():
        people[npc_id]["profile"] = profile
    return {
        "tick": 10, "environment": {"absolute_minutes": 600},
        "player_state": {"location_id": "loc:square", "level": 1,
                         "inventory_state": {"currency": {"gold": 0, "silver": 10, "copper": 0},
                                             "items": [{"item_id": "item:map", "name": "Old river map", "quantity": 1},
                                                       {"item_id": "item:bread", "name": "Bread", "quantity": 1}]},
                         "party_state": {"companions": members, "max_size": 3}},
        "present_npc_state": {"location_id": "loc:square", "present_npc_ids": list(people)},
        "relationship_state": {npc_id: {"trust": value} for npc_id, value in (trust or {}).items()},
        "world_model": {"npcs": people, "locations": {"loc:square": {"name": "Square"}}, "items": []},
        "quest_state": {"quests": []},
    }


def _document(simulation: dict) -> dict:
    return {"manifest": {"id": "session:t"}, "simulation_state": simulation,
            "runtime_state": {"state_revision": REVISION}, "state": {"party": [], "relationships": []}}


def _turn(simulation: dict, changes: list, *, revision: int = REVISION) -> tuple[dict, list, list[str]]:
    """A turn's end as ``turn_consequences`` runs it: the turn's changes, what members saw, then their bond."""
    document, _ = reduce(_document(simulation), changes)
    seen = witnessed(document["simulation_state"], changes, revision=revision)
    document, _ = reduce(document, seen)
    made, lines = deeds.party_deeds(document["simulation_state"], [*changes, *seen], revision=revision)
    document, _ = reduce(document, made)
    return document, made, lines


def _moves(made: list, npc_id: str) -> list[tuple[int, str, str, str]]:
    return [(change.delta, change.reason, change.deed, change.leaning) for change in made
            if isinstance(change, RegardChanged) and change.npc_id == npc_id]


# -- tiers and leanings -------------------------------------------------------------------------------------------


def test_the_tiers_follow_the_plans_bounds() -> None:
    assert [tier(value) for value in (-16, -15, 9, 10, 39, 40, 69, 70)] == [
        "leaving", "strained", "strained", "at ease", "at ease", "friend", "friend", "devoted"]


def test_leanings_keep_the_closed_list_and_at_most_three() -> None:
    assert leanings_from({"law": "for", "kindness": "for", "mercy": "AGAINST", "gain": "maybe", "daring": "for",
                          "caution": "for"}) == (("law", "for"), ("mercy", "against"), ("daring", "for"))
    world = {"npcs": {}, "groups": {}, "locations": {}, "items": []}
    kept, reason = checked_profile(_profile({"law": "for", "luck": "for"}), world, [])
    assert reason == "" and kept["leanings"] == {"law": "for"}


def test_a_deed_is_judged_by_the_strongest_leaning_and_losses_weigh_more() -> None:
    assert deeds.judged((("law", "for"),), "toll") == (3, "law")
    assert deeds.judged((("daring", "for"),), "toll") == (-4, "daring")
    assert deeds.judged((("law", "against"),), "toll") == (-4, "law")  # against what a deed favours
    assert deeds.judged((("gain", "against"),), "toll") == (3, "gain")  # against what it opposes
    assert deeds.judged((("law", "for"), ("gain", "for")), "toll") == (-4, "gain")
    assert deeds.judged((("loyalty", "for"),), "toll") == (0, "")


# -- deeds, witnessed and judged ----------------------------------------------------------------------------------


def test_paying_a_toll_moves_a_law_member_up_and_a_daring_one_down_and_one_reaction_is_told() -> None:
    # Scenario 3: +3 for Dace (law), -4 for Ines (daring); only the larger move is told.
    simulation = _simulation(members=[_member(DACE), _member(INES)], trust={DACE: 20, INES: 20},
                             profiles={DACE: _profile({"law": "for"}), INES: _profile({"daring": "for"})})
    document, made, lines = _turn(simulation, [PurseChanged(delta_copper=-12, reason="toll")])
    assert _moves(made, DACE) == [(3, "deed", "toll", "law")]
    assert _moves(made, INES) == [(-4, "deed", "toll", "daring")]
    assert lines[0] == "Ines objects to what you just did."
    assert PartyReacted(npc_id=INES, deed="toll", approves=False) in made
    memories = document["simulation_state"]["people_memory"]
    assert [row["subject"] for row in memories[DACE]] == [deeds.deed_subject(REVISION, "toll")]
    history = document["simulation_state"]["relationship_state"][INES]["history"]
    assert history[-1] | {"tick": 0} == {"delta": -4, "reason": "deed", "deed": "toll", "leaning": "daring", "tick": 0}
    party = document["simulation_state"]["player_state"]["party_state"]
    assert party["reaction"] == {"npc_id": INES, "deed": "toll", "approves": False}
    # The one who reacted may speak this turn; the other member is only described.
    assert quiet_members(document["simulation_state"]) == [DACE]
    assert member_reaction(document["simulation_state"]) == {"speaker_id": INES, "reaction": "objects"}


def test_a_quiet_turn_clears_the_last_reaction_and_every_member_is_quiet() -> None:
    simulation = _simulation(members=[_member(DACE), _member(INES)], trust={DACE: 20, INES: 20},
                             profiles={DACE: _profile({"law": "for"}), INES: _profile({"daring": "for"})})
    document, _, _ = _turn(simulation, [PurseChanged(delta_copper=-12, reason="toll")])
    document, made, lines = _turn(document["simulation_state"], [], revision=REVISION + 1)
    assert made == [PartyReacted()] and lines == []
    assert "reaction" not in document["simulation_state"]["player_state"]["party_state"]
    assert quiet_members(document["simulation_state"]) == [DACE, INES]
    assert member_reaction(document["simulation_state"]) == {}
    _, made, _ = _turn(document["simulation_state"], [], revision=REVISION + 2)
    assert made == []  # nothing to clear twice


def test_a_member_judges_an_attack_they_saw_and_gains_no_witness_regard_for_it() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 20}, profiles={DACE: _profile({"mercy": "for"})})
    attacked = [RegardChanged(npc_id=MARA, name="Mara Venn", delta=-25, reason="attacked")]
    document, made, _ = _turn(simulation, attacked)
    assert _moves(made, DACE) == [(-4, "deed", "attack", "mercy")]
    events = [row["event"] for row in document["simulation_state"]["people_memory"][DACE]]
    assert events == ["saw_attack"]


def test_the_turns_moves_are_held_to_minus_ten_and_the_other_rules_are_brought_back_to_the_cap() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 50},
                             profiles={DACE: _profile({"honesty": "for", "mercy": "for", "loyalty": "for"})})
    many = [CheckResolved(kind="deceive", target_id=MARA, natural=12, total=12, difficulty=13, band="failure"),
            CheckResolved(kind="intimidate", target_id=KIN, natural=12, total=12, difficulty=13, band="success"),
            ItemRemoved(item_id="item:bread", to_npc=MARA)]  # a gift: mercy favours it, but the cap is spent
    _, made, _ = _turn(simulation, many)
    assert sum(delta for delta, *_ in _moves(made, DACE)) == -8 + 3  # -4, -4, then +3 within the cap
    # Other rules alone past the cap: one balancing move.
    _, made, _ = _turn(simulation, [RegardChanged(npc_id=DACE, name="Dace", delta=-15, reason="intimidate:failure")])
    assert _moves(made, DACE) == [(5, "turn_cap", "", "")]


def test_joined_stands_outside_the_cap_and_a_join_never_warns() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 5}, profiles={DACE: _profile()})
    _, made, lines = _turn(simulation, [RegardChanged(npc_id=DACE, name="Dace", delta=5, reason="joined")])
    assert made == [] and lines == []


# -- warnings and leaving -----------------------------------------------------------------------------------------


def test_a_drop_into_strained_warns_once_and_back_at_ease_clears_it() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 12}, profiles={DACE: _profile({"mercy": "for"})})
    document, made, lines = _turn(simulation, [CheckResolved(kind="intimidate", target_id=MARA, natural=3, total=3,
                                                             difficulty=13, band="failure")])
    assert CompanionFlagged(npc_id=DACE, warned_at=REVISION) in made
    assert "not sure about this" in lines[-1]
    row = document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert row["warned_at"] == REVISION
    eased = document["simulation_state"]
    eased["relationship_state"][DACE]["trust"] = 15
    _, made, _ = _turn(eased, [], revision=REVISION + 1)
    assert made == [CompanionFlagged(npc_id=DACE, unwarned=True), PartyReacted()]  # and the last reaction cleared


def test_leaving_comes_after_a_warning_on_an_earlier_turn() -> None:
    # Scenario 4: a member never warned warns on entering leaving, and goes at a later turn's end if still there.
    simulation = _simulation(members=[_member(DACE)], trust={DACE: -20}, profiles={DACE: _profile()})
    document, made, lines = _turn(simulation, [])
    assert made == [CompanionFlagged(npc_id=DACE, warned_at=REVISION)] and "warns you" in lines[0]
    _, made, lines = _turn(document["simulation_state"], [], revision=REVISION + 1)
    assert made == [CompanionLeft(npc_id=DACE, reason="bond", home_id="loc:square")]
    assert "leaves your party" in lines[0]


def test_attacking_someone_they_shield_is_a_breaking_deed_and_closes_asking_for_thirty_days() -> None:
    # Scenario 5.
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 60},
                             profiles={DACE: _profile({"daring": "for"}, shields=[MARA])})
    attacked = [RegardChanged(npc_id=MARA, name="Mara Venn", delta=-25, reason="attacked")]
    document, made, lines = _turn(simulation, attacked)
    assert _moves(made, DACE) == [(-30, "breaking_deed", "attack", "")]
    assert CompanionLeft(npc_id=DACE, reason="breaking_deed", home_id="loc:square") in made
    after = document["simulation_state"]
    assert after["player_state"]["party_state"]["companions"] == []
    assert joining.refusal(after, DACE) == "not_after_that"
    after["environment"]["absolute_minutes"] = 600 + 31 * 24 * 60
    assert joining.refusal(after, DACE) == ""


# -- the hireling's offer -----------------------------------------------------------------------------------------


def test_a_hireling_at_friend_offers_to_stay_unpaid_and_taking_it_up_makes_them_a_companion() -> None:
    simulation = _simulation(members=[_member(DACE, kind="hireling", wage=18)], trust={DACE: 42},
                             profiles={DACE: _profile()})
    document, made, lines = _turn(simulation, [])
    assert made == [CompanionFlagged(npc_id=DACE, offer_made=True)] and "without pay" in lines[0]
    assert {"bond": "friend", "offer": True}.items() <= document["state"]["party"][0].items()
    accepted = joining.join(document["simulation_state"], DACE, revision=REVISION + 1)
    assert accepted.changes == [CompanionKindChanged(npc_id=DACE, kind="companion")]
    row = reduce(document, accepted.changes)[0]["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert (row["kind"], row["wage"], row["offer_made"]) == ("companion", 0, False)
    # Below friend again, the offer is withdrawn.
    document["simulation_state"]["relationship_state"][DACE]["trust"] = 30
    _, made, _ = _turn(document["simulation_state"], [], revision=REVISION + 1)
    assert made == [CompanionFlagged(npc_id=DACE, offer_made=False)]


# -- other sources, for a member ----------------------------------------------------------------------------------


def test_persuading_a_member_gains_no_trust_and_a_gift_only_when_it_suits_them_once_a_day() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 20},
                             profiles={DACE: _profile(interests=["old river maps"])})
    changes, _, _ = checks._consequence(simulation, "persuade", "strong", "person", DACE, {"name": "Dace"})
    assert changes == []
    bread = give_item(simulation, "item:bread", DACE)
    assert not [change for change in bread.changes if isinstance(change, RegardChanged)]
    mapped = give_item(simulation, "item:map", DACE)
    assert [change.delta for change in mapped.changes if isinstance(change, RegardChanged)] == [2]
    simulation["people_memory"] = {DACE: [{"memory_id": "m:1", "kind": "saw", "event": "gift", "subject": "hero",
                                           "day": 1, "text": "A gift."}]}
    again = give_item(simulation, "item:map", DACE)
    assert not [change for change in again.changes if isinstance(change, RegardChanged)]


def test_a_members_standing_is_shown_by_tier_without_its_number_and_the_history_keeps_twenty() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 45}, profiles={DACE: _profile()})
    document, _ = reduce(_document(simulation),
                         [RegardChanged(npc_id=DACE, name="Dace", delta=1, reason=f"r{n}") for n in range(25)])
    relation = document["simulation_state"]["relationship_state"][DACE]
    assert len(relation["history"]) == 20 and relation["history"][-1]["reason"] == "r24"
    assert document["state"]["relationships"] == [{"name": "Dace", "stance": "Devoted", "member": True}]
    assert document["state"]["party"][0]["bond"] == "devoted"
    assert profile_of(simulation, DACE).leanings == ()


def test_the_version_32_upgrade_gives_empty_histories_and_no_flags() -> None:
    document = {"simulation_state": {"relationship_state": {DACE: {"trust": 50}},
                                     "player_state": {"party_state": {"companions": [{"npc_id": DACE}]}}}}
    upgraded = upgrade_party_bond(document)["simulation_state"]
    assert upgraded["relationship_state"][DACE] == {"trust": 50, "history": []}
    assert upgraded["player_state"]["party_state"]["companions"][0] == {
        "npc_id": DACE, "warned_at": 0, "offer_made": False}
    shown = {"state": {"relationships": [{"name": "Dace", "stance": "Ally", "score": 50},
                                         {"name": "Ines", "stance": "Neutral", "score": 0}]},
             "simulation_state": {"relationship_state": {DACE: {"trust": 50}},
                                  "player_state": {"party_state": {"companions": [{"npc_id": DACE, "name": "Dace"}]}}}}
    assert upgrade_party_bond(shown)["state"]["relationships"] == [  # a member's number hidden (Q-164)
        {"name": "Dace", "stance": "Friend", "member": True}, {"name": "Ines", "stance": "Neutral", "score": 0}]


def test_deed_memories_are_left_out_of_a_quiet_turn() -> None:
    simulation = _simulation(members=[_member(DACE)], trust={DACE: 20}, profiles={DACE: _profile({"law": "for"})})
    document, made, lines = _turn(simulation, [])
    assert made == [] and lines == []
    assert not any(isinstance(change, MemoryNoted) for change in made)


# -- profile_extension ----------------------------------------------------------------------------------------------


def test_a_profile_written_without_leanings_is_extended_once_and_an_authors_own_win() -> None:
    from app.apps.rpg.rules.dialogue.profiles import as_record, fold_profile_extension, wants_extension

    # written before leanings (with romance, which test_party_romance extends)
    older = {key: value for key, value in _profile(romance="open").items() if key != "leanings"}
    simulation = _simulation(members=[], profiles={}, trust={})
    simulation["npc_profiles"] = {INES: older}
    document = _document(simulation)
    assert wants_extension(simulation, INES) and not wants_extension(simulation, MARA)  # Mara has no profile
    folded = fold_profile_extension(document, {"npc_id": INES, "fields": {"leanings": {"daring": "for",
                                                                                       "luck": "for"}}})
    assert not folded.refused
    extended, _ = reduce(document, folded.changes)
    assert profile_of(extended["simulation_state"], INES).leanings == (("daring", "for"),)
    assert not wants_extension(extended["simulation_state"], INES)
    assert fold_profile_extension(extended, {"npc_id": INES, "fields": {"leanings": {}}}).refused
    # An author's profile with none set: the extension fills them; one that set them (even none) is never extended.
    authored = _simulation(members=[], profiles={DACE: older, MARA: _profile({}, romance="open")})
    assert wants_extension(authored, DACE) and not wants_extension(authored, MARA)
    folded = fold_profile_extension(_document(authored), {"npc_id": DACE, "fields": {"leanings": {"law": "for"}}})
    extended, _ = reduce(_document(authored), folded.changes)
    assert profile_of(extended["simulation_state"], DACE).leanings == (("law", "for"),)
    assert "leanings" not in extended["simulation_state"]["world_model"]["npcs"][DACE]["profile"]
    # A record keeps "none" once asked, and nothing when never asked.
    assert as_record(profile_of(authored, MARA))["leanings"] == {}
    assert "leanings" not in as_record(profile_of(authored, DACE))


# -- finishing a beaten person (Q-182) -------------------------------------------------------------------------------


def _after_a_won_fight(simulation: dict, beaten: str = KIN) -> dict:
    """``simulation`` the turn after a fight the hero won, in which ``beaten`` (a person) yielded."""
    simulation["combat_state"] = {
        "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "c:1",
        "participants": {"player": {"actor_id": "player", "side": "player", "hp": 30, "max_hp": 30},
                         beaten: {"actor_id": beaten, "npc_id": beaten, "kind": "person", "side": "enemy",
                                  "name": "Lio Venn", "hp": 0, "max_hp": 12}}}
    return simulation


def test_naming_a_yielded_person_after_the_fight_finishes_them_and_a_mercy_member_minds() -> None:
    from app.apps.rpg.rules import routines
    from tests.support.rpg_fights import fight
    from app.apps.rpg.rules.combat.yielded import yielded
    from app.apps.rpg.rules.routines import gone
    from app.apps.rpg.rules.people_memory import SAW_KILLING

    simulation = _after_a_won_fight(_simulation(members=[_member(DACE)], trust={DACE: 30},
                                                profiles={DACE: _profile({"mercy": "for"})}))
    assert yielded(simulation) == [KIN]
    turn = fight(simulation, action="attack", target_ref="Lio Venn", turn_key="9")
    assert turn is not None and not turn.refused and turn.lines == ["You finish Lio Venn, who had yielded."]
    assert PersonFinished(npc_id=KIN, name="Lio Venn") in turn.changes
    assert YieldedSettled(npc_id=KIN, finished=True) in turn.changes
    assert RegardChanged(npc_id=MARA, name="Mara Venn", delta=-15, reason="saw_an_attack") in turn.changes
    document, made, lines = _turn(simulation, turn.changes)
    after = document["simulation_state"]
    assert _moves(made, DACE) == [(-4, "deed", "finished", "mercy")]
    assert lines[0] == "Dace objects to what you just did."
    assert after["world_model"]["npcs"][KIN]["dead"] is True and gone(after, KIN)
    assert KIN not in routines.present_now(after)[1]
    assert routines.whereabouts(after, 600)[KIN].location_id == ""
    assert yielded(after) == []
    saw = {row["subject"] for npc_id in (DACE, MARA) for row in after["people_memory"][npc_id]
           if row.get("event") == SAW_KILLING}
    assert saw == {KIN}
    # The dead are nowhere: naming them again is answered as for anyone not here, and takes no time.
    again = fight(after, action="attack", target_ref="Lio Venn", turn_key="10")
    assert again is not None and again.refused and again.lines == ["Lio Venn is not here."]


def test_a_yielded_person_is_let_go_by_the_next_turn_that_does_anything_else() -> None:
    from app.apps.rpg.rules.combat.yielded import let_go, yielded

    simulation = _after_a_won_fight(_simulation(members=[_member(DACE)], trust={DACE: 30},
                                                profiles={DACE: _profile({"mercy": "for"})}))
    # Not on the turn the fight ended: the hero has not had a word yet.
    ended = CombatAdvanced(combat_state=simulation["combat_state"])
    assert let_go(simulation, [ended]) == ([], [])
    made, lines = let_go(simulation, [])
    assert made == [YieldedSettled(npc_id=KIN)] and lines == ["You let Lio Venn go."]
    document, judged, _ = _turn(simulation, made)
    assert _moves(judged, DACE) == [(3, "deed", "spared", "mercy")]
    assert document["simulation_state"]["combat_state"]["settled"] == {KIN: "spared"}
    assert yielded(document["simulation_state"]) == [] and let_go(document["simulation_state"], []) == ([], [])
    assert "dead" not in document["simulation_state"]["world_model"]["npcs"][KIN]


def test_a_yielded_person_waits_while_the_hero_only_talks() -> None:
    """Asked "what do I do with the two who yielded?", the game had let them go (the Hollowmere playtest)."""
    from app.apps.rpg.foundation.state.changes import DialogueExchanged, LocationChanged
    from app.apps.rpg.rules.combat.yielded import let_go, spared_in_words

    simulation = _after_a_won_fight(_simulation(members=[_member(DACE)], profiles={}))
    asked = DialogueExchanged(npc_id=KIN, name="Lio Venn", player_line="Who sent you?", npc_line="No one.")
    assert let_go(simulation, [asked]) == ([], [])
    gone_on = LocationChanged(location_id="loc:mill", location_name="Mill")
    assert let_go(simulation, [asked, gone_on])[0] == [YieldedSettled(npc_id=KIN)]
    assert spared_in_words(simulation, "I spare Lio Venn and let him go") == KIN


def test_finishing_someone_a_member_shields_is_a_breaking_deed() -> None:
    from tests.support.rpg_fights import fight

    simulation = _after_a_won_fight(_simulation(members=[_member(DACE)], trust={DACE: 60},
                                                profiles={DACE: _profile({"law": "for"}, shields=[KIN])}))
    turn = fight(simulation, action="attack", target_ref=KIN, turn_key="9")
    _, made, _ = _turn(simulation, turn.changes)
    assert RegardChanged(npc_id=DACE, name="Dace", delta=deeds.BREAKING, reason="breaking_deed",
                         deed="finished") in made
    assert any(isinstance(change, CompanionLeft) and change.npc_id == DACE for change in made)


def test_a_companion_who_added_a_line_to_a_joined_conversation_is_the_turns_one_member_speaker() -> None:
    # ambient-talk.md, 6: the deed still moves their regard, but no reaction is spoken that turn.
    from app.apps.rpg.foundation.state.changes import ConversationJoined

    simulation = _simulation(members=[_member(DACE), _member(INES)], trust={DACE: 20, INES: 20},
                             profiles={DACE: _profile({"law": "for"}), INES: _profile({"daring": "for"})})
    simulation["ambient_talk"] = {"open": {"talk:5:x": {"place": "loc:x", "minute": 1, "speakers": [INES, "npc:a"],
                                                         "kind": "small_talk", "gave": False}},
                                  "heard": [], "recent": [], "said": {}, "passed": {}, "last": {}}
    _, made, lines = _turn(simulation, [PurseChanged(delta_copper=-12, reason="toll"),
                                        ConversationJoined(conversation_id="talk:5:x", also_by=INES)])
    assert _moves(made, INES) == [(-4, "deed", "toll", "daring")]
    assert not any(isinstance(change, PartyReacted) and change.npc_id for change in made)
    assert not any("objects to" in line for line in lines)
    _, made, _ = _turn(simulation, [PurseChanged(delta_copper=-12, reason="toll"),
                                    ConversationJoined(conversation_id="talk:5:x", also_by="npc:a-local")])
    assert PartyReacted(npc_id=INES, deed="toll", approves=False) in made  # a local's line takes no member's turn
