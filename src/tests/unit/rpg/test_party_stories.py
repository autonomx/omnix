"""A member's own story (docs/rpg/design/party.md, section 7, build step 6): opened at friend, one at a time, the
author's first and the game master's only where the author left stories on; written from the member's public
profile, outside the stories' limit; its steps and end move the bond, and its ending says whether they stay."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.game_master.arc_call import _personal
from app.apps.rpg.narration.game_master.story_call import _lead_view
from app.apps.rpg.rules.dialogue.plan import offerable
from app.apps.rpg.rules.party import stories
from app.apps.rpg.rules.player.requests import accept_quest
from app.apps.rpg.rules.quest import story
from app.apps.rpg.rules.quest.limits import under_way
from app.apps.rpg.rules.quest.leads import lead_id

from tests.unit.rpg.test_story_quests import DAY, LIORA, ORIK, _apply, _clock, _document, _package, _row, _sim

REVISION = 9


def _party(document: dict, trust: int = 45, **row) -> dict:
    simulation = _sim(document)
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": LIORA, "name": "Liora Fen", "role": "scout", "hp": 100, "max_hp": 100, "status": "active",
         "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 0, "warned_at": 0, "offer_made": False, **row}],
        "max_size": 3}
    simulation.setdefault("relationship_state", {})[LIORA] = {"trust": trust}
    simulation["world_model"]["npcs"][LIORA]["profile"] = {
        "temperament": {"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3},
        "bio": "Grew up on the river road.", "wants": "to see the ferry run again", "interests": ["boats"],
        "leanings": {"loyalty": "for"}, "secrets": ["She burned the ferry's moorings herself."]}
    return document


def _opened(document: dict, changes: list | None = None) -> tuple[list, list[str]]:
    return stories.personal_stories(_sim(document), changes or [], revision=REVISION)


def _personal_row(document: dict, **row) -> dict:
    quest = {"quest_id": "gm:s:story-9", "title": "The Ferry's Last Run", "story": True, "status": "active",
             "giver_id": LIORA, "giver_name": "Liora Fen", "personal_of": LIORA, "steps": [{"summary": "a"}],
             "endings": [{"key": "e1", "title": "Behind", "when": {"x": True}, "member": "stays_behind"},
                         {"key": "e2", "title": "With you"}], **row}
    _sim(document)["quest_state"]["quests"].append(quest)
    return quest


# -- opening -------------------------------------------------------------------------------------------------------

def test_at_friend_a_member_without_a_story_gets_a_personal_lead_and_only_one_is_open() -> None:
    assert _opened(_party(_document(), trust=30)) == ([], [])  # at ease: not yet
    document = _party(_document())
    made, _ = _opened(document)
    assert made == [c.LeadNoted(lead_id=lead_id(REVISION, LIORA), npc_id=LIORA, topic="personal", kind="personal",
                                minute=_sim(document)["environment"]["absolute_minutes"])]
    document = _apply(document, made)
    assert _opened(document) == ([], [])  # its lead is open
    assert stories.had_story(_sim(document), LIORA)


def test_the_day_keeps_a_place_for_a_story_that_waits_beside_the_game_masters_other_events() -> None:
    """Three events went on a morning's travel, so nobody's own story could be asked for on any busy day."""
    from app.apps.rpg.rules import direction
    from app.apps.rpg.rules.consequences import fold_fact

    def filled(document: dict) -> tuple[dict, int]:
        for index in range(direction.EVENTS_PER_DAY + 1):
            done = fold_fact(document, {"fact": f"omen_{index}", "value": True})
            if done.refused:
                assert done.refused.startswith(direction.DAY_FULL)
                return document, index
            document = _apply(document, done.changes)
        raise AssertionError("the day has a limit")

    assert filled(_party(_document(), trust=30))[1] == direction.EVENTS_PER_DAY  # nobody waits for a story
    document = _party(_document())
    assert stories.awaiting(_sim(document)) == LIORA
    document, told = filled(document)
    assert told == direction.EVENTS_PER_DAY - 1 and direction.events_left(_sim(document)) == 0
    made, _ = _opened(document)
    assert [type(change) for change in made] == [c.LeadNoted]
    document = _apply(document, made)  # while it is written its place is still its own
    assert stories.awaiting(_sim(document)) == ""
    assert direction.allows(_sim(document), "fact") and not direction.allows(_sim(document), "story")


def test_no_lead_in_a_fight_on_a_turn_that_noted_another_or_where_the_author_switched_stories_off() -> None:
    document = _party(_document())
    _sim(document)["combat_state"] = {"active": True}
    assert _opened(document) == ([], [])
    document = _party(_document())
    other = c.LeadNoted(lead_id=lead_id(REVISION, ORIK), npc_id=ORIK, topic="ferry", kind="reveal", minute=1)
    assert _opened(document, [other]) == ([], [])
    assert _opened(_party(_document(story_quests=False))) == ([], [])


def test_an_authors_personal_story_comes_first_even_with_stories_off_and_is_never_offered_in_talk() -> None:
    document = _party(_document(story_quests=False))
    world = _sim(document)["world_model"]
    world.setdefault("quests", {})["quest:ferry-oath"] = {"title": "The Ferry Oath", "objective": "Keep Liora's oath",
                                            "giver_id": LIORA, "status": "available", "steps": []}
    world["npcs"][LIORA]["personal_story"] = "quest:ferry-oath"
    npc = world["npcs"][LIORA]
    assert "quest:ferry-oath" not in {row.get("quest_id") or row.get("id") or row.get("title")
                                      for row in offerable(_sim(document), world, npc, LIORA)}
    assert all(row.get("title") != "The Ferry Oath" for row in offerable(_sim(document), world, npc, LIORA))
    # Nor by the game master, who is not even shown it.
    from app.apps.rpg.narration.game_master.direction_call import _palette
    from app.apps.rpg.rules.quest.progress import fold_quest_offer

    assert "own story" in fold_quest_offer(document, {"quest_id": "quest:ferry-oath"}).refused
    assert "quest:ferry-oath" not in _palette(_sim(document))["quests"]
    made, lines = _opened(document)
    assert [change.type for change in made] == ["quest_offered"] and made[0].quest["personal_of"] == LIORA
    assert lines == ["Liora Fen has something of their own to ask of you: The Ferry Oath."]
    document = _apply(document, made)
    assert _row(document, "quest:ferry-oath")["personal_of"] == LIORA
    assert _opened(document) == ([], [])


def test_an_authors_personal_story_that_waits_for_an_old_one_is_not_offered_nor_replaced() -> None:
    """The third review of finds and old stories: its owner offered it at ``friend``, whatever it waited for."""
    for waits in ({"requires": {"ferry.known": True}}, {}):
        document = _party(_document())
        world = _sim(document)["world_model"]
        world.setdefault("quests", {})["quest:ferry-oath"] = {
            "title": "The Ferry Oath", "objective": "Keep Liora's oath", "giver_id": LIORA, "status": "available", "steps": [], **waits}
        world["old_stories"] = [{"id": "story:ferry", "pieces": [], "comes_of_it": [{"kind": "fact", "fact": "ferry.known"}]}]
        world["fact_effects"] = [] if waits else [{"when": {"ferry.known": True}, "quest": {"opens": "quest:ferry-oath"}}]
        world["npcs"][LIORA]["personal_story"] = "quest:ferry-oath"
        assert _opened(document) == ([], []), waits  # and no other story is asked for: this one is still to come
        _sim(document)["world_facts"] = {"ferry.known": {"value": True}}
        made, lines = _opened(document)
        assert [change.type for change in made] == ["quest_offered"] and "The Ferry Oath" in lines[0], waits


def test_an_authors_personal_story_the_world_has_ruled_out_leaves_room_for_another() -> None:
    """The fourth review: it was taken for one still to come, so its owner never had a story and could never be wed."""
    from app.apps.rpg.rules.party.romance import _story_behind

    for shut in ({"forbids": {"ferry.burnt": True}}, {}):
        document = _party(_document())
        world = _sim(document)["world_model"]
        world.setdefault("quests", {})["quest:ferry-oath"] = {
            "title": "The Ferry Oath", "objective": "Keep Liora's oath", "giver_id": LIORA, "status": "available", "steps": [], **shut}
        world["fact_effects"] = [] if shut else [{"when": {"ferry.burnt": True}, "quest": {"closes": "quest:ferry-oath"}}]
        world["npcs"][LIORA]["personal_story"] = "quest:ferry-oath"
        assert stories.authored(_sim(document), LIORA) is not None
        _sim(document)["world_facts"] = {"ferry.burnt": {"value": True}}
        made, _ = _opened(document)
        assert [(change.type, change.kind) for change in made] == [("lead_noted", "personal")], shut
        assert _story_behind(_sim(document), LIORA) == "what they carry of their own is not behind them yet"
        _sim(document)["campaign_rules"] = {**_sim(document).get("campaign_rules", {}), "story_quests": False}
        # and where none is written either, only the thirty days are left to wait
        assert "together" in _story_behind(_sim(document), LIORA), shut


def test_a_failed_lead_is_tried_again_on_a_later_day() -> None:
    document = _apply(_party(_document()), _opened(_party(_document()))[0])
    document = _apply(document, [c.LeadUsed(lead_id=lead_id(REVISION, LIORA), outcome="failed")])
    assert stories.had_story(_sim(document), LIORA)
    _clock(document, _sim(document)["environment"]["absolute_minutes"] + DAY)
    assert not stories.had_story(_sim(document), LIORA)


# -- writing it ------------------------------------------------------------------------------------------------------

def test_the_writer_sees_the_members_public_profile_and_never_a_leaning_or_secret() -> None:
    document = _party(_document())
    lead = {"npc_id": LIORA, "topic": "personal", "kind": "personal"}
    view = _lead_view(_sim(document), lead)
    assert view["kind"] == "personal" and view["member"]["bio"] == "Grew up on the river road."
    assert view["member"]["wants"] == "to see the ferry run again"
    assert view["member"]["goals"] == ["Find her brother"]
    text = repr(view)
    assert "loyalty" not in text and "moorings" not in text


def test_a_written_personal_story_is_theirs_one_chapter_and_its_ending_may_leave_them_behind() -> None:
    document = _apply(_party(_document()), _opened(_party(_document()))[0])
    lead = lead_id(REVISION, LIORA)
    package = _package(endings=[
        {"title": "She stays at the ferry", "when": {"returned": True}, "told": "She takes up the ferry.",
         "member": "stays_behind"},
        {"title": "The debt stands", "told": "The ferry stays tied up.", "member": "stays_behind"}])
    folded = story.fold_story(document, {"lead_id": lead, "package": package})
    assert not folded.refused, folded.refused
    added = next(change for change in folded.changes if isinstance(change, c.QuestAdded))
    assert added.quest["personal_of"] == LIORA and added.quest["chapters"] == 1
    assert [row.get("member") for row in added.quest["endings"]] == ["stays_behind", "stays_behind"]
    assert story.public_row({**added.quest, "status": "active"})["personal_of"] == LIORA
    # an ordinary story's ending keeps no such word
    plain = _document()
    noted = c.LeadNoted(lead_id=lead_id(4, ORIK), npc_id=ORIK, topic="ferry", kind="reveal", minute=540)
    plain = _apply(plain, [noted])
    other = story.fold_story(plain, {"lead_id": noted.lead_id, "package": package})
    row = next(change for change in other.changes if isinstance(change, c.QuestAdded)).quest
    assert "personal_of" not in row and all("member" not in ending for ending in row["endings"])


# -- outside the limit -------------------------------------------------------------------------------------------------

def test_a_personal_story_counts_toward_no_limit_and_may_be_taken_with_two_under_way() -> None:
    document = _party(_document())
    quests = _sim(document)["quest_state"]["quests"]
    quests += [{"quest_id": f"gm:s:story-{n}", "title": f"Story {n}", "story": True, "status": "active"} for n in (1, 2)]
    mine = _personal_row(document, status="available")
    assert not under_way({**mine, "status": "active"})
    taken = accept_quest(_sim(document), mine["quest_id"])
    assert not taken.refused and taken.changes == [c.QuestStatusChanged(quest_id=mine["quest_id"], status="active")]
    ordinary = {"quest_id": "gm:s:story-3", "title": "Story 3", "story": True, "status": "available"}
    quests.append(ordinary)
    assert accept_quest(_sim(document), "gm:s:story-3").refused


# -- its steps and its end ---------------------------------------------------------------------------------------------

def test_each_step_moves_the_bond_five_and_its_end_ten_and_the_ending_says_they_stay() -> None:
    document = _party(_document())
    quest = _personal_row(document)
    step = c.QuestStepCompleted(quest_id=quest["quest_id"], stage=1)
    made, _ = _opened(document, [step])
    assert made == [c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=5, reason=stories.STEP)]
    done = c.QuestStatusChanged(quest_id=quest["quest_id"], status="completed")
    made, lines = _opened(document, [done])
    assert made == [c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=10, reason=stories.END)]
    assert lines == ["Liora Fen is glad of what you did for them, and stays at your side."]


def test_an_ending_that_leaves_them_behind_parts_on_good_terms() -> None:
    document = _party(_document())
    quest = _personal_row(document)
    document = _apply(document, [c.FactSet(fact_id=story.ending_fact(quest["quest_id"]), value="e1",
                                           source=quest["quest_id"], known=True)])
    made, lines = _opened(document, [c.QuestStatusChanged(quest_id=quest["quest_id"], status="completed")])
    assert [change.type for change in made] == ["regard_changed", "companion_left"]
    assert made[1].reason == "their_story" and "parts from you as a friend" in lines[0]
    assert "stays here" in lines[0] and "ask them to travel with you again" in lines[0]
    away = next(place for place in _sim(document)["world_model"]["locations"] if place != made[1].home_id)
    _sim(document)["player_state"]["location_id"] = away
    _, lines = _opened(document, [c.QuestStatusChanged(quest_id=quest["quest_id"], status="completed")])
    assert "goes home to " in lines[0] and "stays here" not in lines[0]  # the story ended somewhere else


def test_a_hireling_whose_story_ends_offers_to_stay_without_pay() -> None:
    document = _party(_document(), kind="hireling", wage=5)
    quest = _personal_row(document)
    made, lines = _opened(document, [c.QuestStatusChanged(quest_id=quest["quest_id"], status="completed")])
    assert made[1] == c.CompanionFlagged(npc_id=LIORA, offer_made=True) and "without pay" in lines[0]


def test_a_failed_story_moves_nothing_and_the_end_stands_outside_the_turns_cap() -> None:
    from app.apps.rpg.rules.party.deeds import STANDALONE

    document = _party(_document())
    quest = _personal_row(document)
    assert _opened(document, [c.QuestStatusChanged(quest_id=quest["quest_id"], status="failed")]) == ([], [])
    assert stories.END in STANDALONE and stories.STEP not in STANDALONE


# -- the arc writer ------------------------------------------------------------------------------------------------------

def test_the_arc_writer_is_told_the_open_personal_story_and_not_a_held_one() -> None:
    document = _party(_document())
    assert _personal(_sim(document)) == {}
    _personal_row(document, status="held")
    assert _personal(_sim(document)) == {}
    _sim(document)["quest_state"]["quests"][-1]["status"] = "active"
    shown = _personal(_sim(document))["PERSONAL"]
    assert shown["giver"] == "Liora Fen" and shown["title"] == "The Ferry's Last Run"


def test_a_story_whose_member_left_holds_no_one_elses_back() -> None:
    from app.apps.rpg.rules.party.stories import open_story

    document = _party(_document())
    _personal_row(document, personal_of="npc:gone", giver_id="npc:gone")
    assert open_story(_sim(document)) is None
    assert [change.type for change in _opened(document)[0]] == ["lead_noted"]
    _personal_row(document)
    assert open_story(_sim(document))["personal_of"] == LIORA
