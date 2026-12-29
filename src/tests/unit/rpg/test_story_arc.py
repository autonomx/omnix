"""The expanding story (docs/rpg/design/main-story.md): a main thread begun at the campaign's creation, its acts
checked all or nothing on the scope ladder, the force's clock and its moves, reveals and the Stories card, the
thread's end and its sequel, the rewind binding and what leaves the server. The first milestone is one scripted main
thread, Personal to Epic, whose finale sets a world fact the world's own effects answer."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.game_master.arc_call import thread_view
from app.apps.rpg.rules.arc import acts
from app.apps.rpg.foundation.state import arc_book as threads
from app.apps.rpg.rules.arc.choices import choose, offered
from app.apps.rpg.rules.arc.clock import arc_day, ground_changes
from app.apps.rpg.rules.arc.setup import ArcRefused, MAIN_THREAD, begin_main_story, checked_main_story, withheld_offers
from app.apps.rpg.rules.arc.turn import arc_turn
from app.apps.rpg.rules.arc.view import narrator_lines, public_arc_change, stories_view
from app.apps.rpg.rules.consequences import holding, world_facts
from app.apps.rpg.rules.quest import story
from app.apps.rpg.rules.quest import story_package as _package
from tests.unit.rpg.story_arc_campaign import (
    BRINDLE, DAY, GROVE, LIORA, MAIN_STORY, MALREC, MIRI, ORIK, RHEA, VILLAGE, _act, _apply, _begun, _clock,
    _complete, _days, _document, _fold, _main, _quest, _refused, _side, _sim)

SCOPES = ("personal", "local", "regional", "national", "ancient", "epic")


# -- the campaign's creation (section 1) -------------------------------------------------------------------------

def test_an_authors_main_story_is_checked_against_the_canon() -> None:
    canon = {"npcs": [{"id": MALREC}], "quests": [{"id": "quest:first"}],
             "fact_effects": [{"when": {"gate_fate": "sealed"}}]}
    checked = checked_main_story({**MAIN_STORY, "opening": ["quest:first"]}, canon)
    assert checked["force"] == {"id": MALREC, "kind": "person", "aims": "Bleed the villages dry", "hidden_aims": ""}
    for bad in ({"force": {"id": "npc:nobody"}}, {"opening": ["quest:none"]}, {"epic_facts": ["moon_fate"]},
                {"question": ""}):
        with pytest.raises(ArcRefused):
            checked_main_story({**MAIN_STORY, **bad}, canon)


def test_a_main_story_s_force_and_opening_may_be_written_only_as_lore() -> None:
    """A world written as lore (Vesper-9) keeps its groups, people and quests among its entities; an authored world
    keeps its people as ``characters``. Either is a force the check finds."""
    from app.apps.rpg.genesis.worlds.author_main_story import story_canon

    effects = [{"when": {"gate_fate": "sealed"}}]
    authored = {"characters": [{"id": MALREC}], "fact_effects": effects}
    assert checked_main_story(MAIN_STORY, authored)["force"]["kind"] == "person"
    lore = {"entities": [{"id": "ent:groups:board", "kind": "group", "name": "The Board"},
                         {"id": "ent:quests:first", "kind": "quest", "name": "First Night"}], "fact_effects": effects}
    story = {**MAIN_STORY, "force": {"id": "ent:groups:board"}, "opening": ["ent:quests:first"]}
    with pytest.raises(ArcRefused):
        checked_main_story(story, lore)
    checked = checked_main_story(story, story_canon(lore))
    assert (checked["force"]["kind"], checked["opening"]) == ("group", ["ent:quests:first"])
    from app.apps.rpg.genesis.worlds.author_main_story import _choices

    offered = _choices(story_canon(lore))  # World Forge's form: the lore's group and quest, by name
    assert offered["forces"] == [{"id": "ent:groups:board", "name": "The Board", "kind": "group"}]
    assert offered["quests"] == [{"id": "ent:quests:first", "title": "First Night"}]


def test_the_main_thread_begins_from_the_authors_arc_or_the_players_premise_and_not_otherwise() -> None:
    document = _document()
    assert begin_main_story(_sim(document), main_story=None, premise="", revision=0) == []
    author = _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="", revision=4))
    row = _main(author)
    assert (row["status"], row["source"], row["main"], row["wanted"]["act"]["revision"]) == ("running", "author", True, 4)
    assert row["throughline"]["force"]["name"] == "Archon Malrec"
    opening = begin_main_story(_sim(document), main_story={**MAIN_STORY, "opening": ["quest:first-night-in-aurelia"]},
                               premise="", revision=0)
    assert [change.type for change in opening] == ["arc_started"]  # act 1 waits for the prologue
    premise = _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="A thief's redemption",
                                                revision=0))
    row = _main(premise)
    assert (row["status"], row["premise_given"], list(row["wanted"])) == ("forming", "A thief's redemption", ["start"])
    assert row["epic_facts"] == ["gate_fate"]


# -- the milestone: one scripted main thread, Personal to Epic -----------------------------------------------------

def test_a_scripted_main_thread_climbs_from_personal_to_its_epic_finale_which_sets_a_world_fact() -> None:
    document, revision = _begun(), 0
    for number, scope in enumerate(SCOPES, start=1):
        finale = scope == "epic"
        document, folded = _fold(document, number, _act(number, scope, finale=finale))
        quest_id = next(change.quest_id for change in folded if isinstance(change, c.QuestAdded))
        assert _quest(document, quest_id)["status"] == "held" and _quest(document, quest_id)["arc"]["act"] == number
        assert _main(document)["scope"] == scope and _main(document)["act"]["number"] == number
        revision += 1
        document, ended = _complete(document, quest_id, revision=revision)
        record = next(entry for entry in reversed(_main(document)["record"]) if entry["kind"] == "act")
        assert (record["kind"], record["act"], record["status"], record["ending"]["title"]) == (
            "act", number, "completed", "Found out")
        if not finale:
            assert _main(document)["wanted"]["act"] == {"act": number + 1, "revision": revision,
                                                        "since_minute": _sim(document)["environment"]["absolute_minutes"]}
    row = _main(document)
    assert (row["status"], row["ending"]) == ("resolved", "Liora knows where the carts went.")
    assert world_facts(_sim(document))["gate_fate"]["value"] == "sealed"
    assert holding(_sim(document), "place") == [{"location": VILLAGE, "line": "The gate stands sealed above the village."}]
    assert "sequel" in row["wanted"] and "act" not in row["wanted"]  # a sequel is asked for (section 6)
    assert world_facts(_sim(document))[threads.thread_fact(MAIN_THREAD, "asked-3")]["value"] is True


def test_a_later_act_reads_its_own_threads_fact() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    reads = _act(2, "local", endings=[{"title": "As before", "when": {"thread:asked-1": True}, "told": "It holds."},
                                      {"title": "Otherwise", "told": "It does not."}])
    document, _ = _fold(document, 2, reads)


# -- the scope ladder (section 2b) -------------------------------------------------------------------------------

def test_the_scope_ladder_act_one_one_tier_an_act_the_finale_at_epic_and_epic_facts_in_the_finale_only() -> None:
    document = _begun()
    assert "nobody yet" in _refused(document, 1, _act(1, "regional"))
    document, folded = _fold(document, 1, _act(1, "local"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    assert "one tier an act" in _refused(document, 2, _act(2, "national"))
    assert "finale comes only at Epic" in _refused(document, 2, _act(2, "regional", finale=True))
    early = _act(2, "regional")
    early["stages"][2]["ways"][0]["sets"] = [{"fact": "gate_fate", "value": "sealed"}]
    assert "Q-119" in _refused(document, 2, early)
    document, _ = _fold(document, 2, _act(2, "personal"))  # a smaller act folds; the established scope stays
    assert _main(document)["scope"] == "local"


def test_a_returning_person_carries_a_change_and_a_later_act_ties_to_the_story() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    quiet = _act(2, "local", knowledge=[{"npc": MIRI, "text": "The carts left at dawn.", "shares": "freely"}])
    assert "npc:liora-fen comes back unchanged" in _refused(document, 2, quiet)  # the giver again, with nothing new
    _fold(document, 2, _act(2, "local"))  # with something new to tell
    # The returning entry may carry the change itself (Q-109, after the finale gate): a line alone is still no change,
    # its "knows" is her new knowledge, and the line is what the record keeps.
    assert "comes back unchanged" in _refused(document, 2, {**quiet, "returning": {LIORA: "She is warier now."}})
    carried = {**quiet, "returning": {LIORA: {"line": "She is warier since the carts.",
                                              "knows": "The miller paid the carters in glowing coin.",
                                              "topics": ["coin"]}}}
    _, changes = _fold(document, 2, carried)
    told = [fact for change in changes if isinstance(change, c.KnowledgeAdded) and change.npc_id == LIORA
            for fact in change.facts]
    assert [(fact["text"], fact["topics"]) for fact in told] == [("The miller paid the carters in glowing coin.", ["coin"])]
    assert "She is warier since the carts." in json.dumps([change.model_dump() for change in changes])
    # A row the act already gives her, named the short way, is hers: "knows" adds no second one.
    own = {**carried, "knowledge": [*quiet["knowledge"], {"npc": "liora-fen", "text": "Nell owes the carters.",
                                                          "shares": "freely"}]}
    _, changes = _fold(document, 2, own)
    assert [fact["text"] for change in changes if isinstance(change, c.KnowledgeAdded) and change.npc_id == LIORA
            for fact in change.facts] == ["Nell owes the carters."]
    # Past the limit, the refusal names the returning entries, so the writer can mend it.
    crowded = {**carried, "knowledge": [{"npc": MIRI, "text": f"The carts left at dawn {n}.", "shares": "freely"}
                                        for n in range(8)]}
    assert "a returning person's \"knows\" included" in _refused(document, 2, crowded)
    unrelated = _act(2, "local", giver=MIRI, keeper=RHEA, truth="Rhea sold her captain's badge to a smuggler",
                     opposition=[{"npc": RHEA, "summary": "Hide the badge", "beats": [{"chance": 0.5, "rumour": "x."}]}],
                     knowledge=[{"npc": MIRI, "text": "Rhea sails at night.", "shares": "freely"}])
    for stage in unrelated["stages"]:
        for way in stage["ways"]:
            for condition in way["conditions"]:
                condition["subject"] = {ORIK: RHEA, LIORA: MIRI}.get(condition["subject"], condition["subject"])
            way["sets"] = [{"fact": "elsewhere", "value": True}]
    unrelated["stages"][0]["ways"][0]["told"] = unrelated["truth"]
    unrelated["stages"][1]["ways"][0]["conditions"] = [{"kind": "talk", "subject": BRINDLE}]
    unrelated["endings"] = [{"title": "Found", "when": {"elsewhere": True}, "told": "Found."}, {"title": "Lost", "told": "Lost."}]
    why = _refused(document, 2, unrelated)
    assert "does not tie to the story" in why
    # The refusal names who or where would tie it, and the writer is told all of them beforehand.
    ties = thread_view(document["simulation_state"], _main(document), act=2)["ties"]
    assert ties["people"][LIORA] and any(where in why for where in [*ties["places"], *ties["people"]])
    assert "ties" not in thread_view(document["simulation_state"], _main(document), act=1)


def test_the_forces_own_seat_ties_an_act_to_the_story() -> None:
    """The Hollowmere playthrough: an act about the force's own hall was refused twice, and the story stood still."""
    simulation = copy.deepcopy(_begun()["simulation_state"])
    row = next(thread for thread in simulation["arc"]["threads"] if thread["id"] == MAIN_THREAD)
    row["throughline"]["force"] = {"kind": "group", "id": "grp:cut", "name": "The Cut"}
    simulation.setdefault("politics", {})["polities"] = {"grp:cut": {"name": "The Cut", "seat": "loc:hall"}}
    assert acts.ties_to_the_story(simulation, row, [], ["loc:hall"], [])
    assert not acts.ties_to_the_story(simulation, row, [], ["loc:elsewhere"], [])


def test_the_runway_every_act_left_climbs_when_acts_run_short_and_act_twenty_is_a_finale() -> None:
    document = _begun()
    row = {**_main(document), "scope": "regional", "acts": [{"act": n} for n in range(1, 18)]}
    package = acts._ActPackage(document, "q", row, finale=False, scope="regional", crossing_facts=set())
    with pytest.raises(_package.Refused, match="runway"):
        acts._scope_rules(package, row, 18, "regional", False, False)
    acts._scope_rules(package, row, 18, "national", False, False)
    row = {**row, "scope": "ancient"}
    with pytest.raises(_package.Refused, match="act 20 is its finale"):
        acts._scope_rules(package, row, 20, "epic", False, False)


# -- the clock and its moves (section 4) ---------------------------------------------------------------------------

def test_the_ground_fires_moves_at_three_six_and_nine_a_side_thread_stops_at_eight_and_the_main_is_lost_at_ten() -> None:
    row = {"id": MAIN_THREAD, "main": True, "scope": "national", "ground": 2, "moves_fired": []}
    changes = ground_changes(row, 5, minute=10, reason="test", revision=3)
    assert changes[0].fired == [3, 6] and changes[1].job == "move" and changes[1].act == 6
    side = {"id": "side-1", "scope": "regional", "ground": 7, "moves_fired": [3, 6]}
    capped = ground_changes(side, 5, minute=10, reason="test", revision=3)
    assert capped[0].delta == 1 and not any(isinstance(change, c.ArcEnded) for change in capped)
    lost = ground_changes({**row, "ground": 9, "moves_fired": [3, 6, 9]}, 2, minute=10, reason="test", revision=3)
    assert [change.type for change in lost] == ["arc_ground_changed", "arc_ended", "arc_job_wanted", "arc_job_wanted"]
    assert lost[1].outcome == "lost" and {lost[2].job, lost[3].job} == {"move", "sequel"}


@pytest.mark.parametrize(("pace", "days", "gained"), [("waits", 10, 0), ("slow", 6, 2), ("normal", 6, 3), ("fast", 3, 3)])
def test_the_clock_gains_one_each_pace_interval_an_offered_act_goes_untouched(pace: str, days: int, gained: int) -> None:
    document = _begun(story_pace=pace)
    document, folded = _fold(document, 1, _act(1, "personal"))
    quest_id = folded[-2].quest_id
    start = _sim(document)["environment"]["absolute_minutes"]
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available")])
    for day in range(1, days + 1):
        now = start + day * DAY
        _clock(document, now)
        changes, _ = arc_day(_sim(document), before=now - DAY, after=now, revision=1)
        document = _apply(document, changes)
    assert _main(document)["ground"] == gained
    assert _quest(document, quest_id)["status"] == "available"  # an act never expires


def test_an_ignored_act_reaching_three_asks_for_a_move() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    document = _apply(document, [c.QuestStatusChanged(quest_id=folded[-2].quest_id, status="available")])
    start = _sim(document)["environment"]["absolute_minutes"]
    for day in range(1, 7):
        _clock(document, start + day * DAY)
        changes, _ = arc_day(_sim(document), before=start + (day - 1) * DAY, after=start + day * DAY, revision=2)
        document = _apply(document, changes)
    assert _main(document)["ground"] == 3 and _main(document)["wanted"]["move"]["act"] == 3


# -- reveals, the card and what leaves the server ----------------------------------------------------------------

def test_a_thread_is_hidden_until_its_link_is_revealed_and_its_card_shows_only_what_was_revealed() -> None:
    document = _begun()
    assert stories_view(_sim(document)) == []
    revealing = _act(1, "personal", link="The carts go north to someone's tithe")
    revealing["stages"][2]["ways"][0]["reveals"] = ["link", "title", "premise"]
    document, folded = _fold(document, 1, revealing)
    assert stories_view(_sim(document)) == []  # nothing is told until the way is taken
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    cards = stories_view(_sim(document))
    assert len(cards) == 1
    shown = json.dumps(cards)
    assert cards[0]["title"] and cards[0]["premise"] == MAIN_STORY["premise"] and "question" not in cards[0]
    assert "Archon Malrec" not in shown and "Bleed" not in shown and "ground" not in shown
    assert "carter" not in shown  # the act's hidden truth stays in


def test_the_narrator_is_told_only_the_revealed_parts_and_the_force_s_word_once_it_is_known() -> None:
    document = _begun()
    assert narrator_lines(_sim(document)) == []
    revealing = _act(1, "personal", link="The carts go north to someone's tithe")
    revealing["stages"][2]["ways"][0]["reveals"] = ["link", "title", "premise"]
    document, folded = _fold(document, 1, revealing)
    assert narrator_lines(_sim(document)) == []  # nothing before the link is revealed
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    (told,) = narrator_lines(_sim(document))
    assert told.startswith('The hero\'s main story "') and MAIN_STORY["premise"] in told
    assert "The carts go north to someone's tithe." in told
    assert MAIN_STORY["question"] not in told  # not yet revealed
    assert "Malrec" not in told and "Bleed" not in told and "ground" not in told and "carter" not in told
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    (told,) = narrator_lines(_sim(document))
    assert "Behind it: Archon Malrec, quiet now." in told and "Bleed" not in told  # the name and word, not the aims
    # The turn's narration request carries them for the writer; a campaign with no known story carries no key.
    from app.apps.rpg.session.narrative_engine_bridge import _known_stories

    assert _known_stories({"session": document}) == {"known_stories": [told]}
    assert _known_stories({"session": _begun()}) == {}
    # An ended thread is history: not told every turn.
    ended = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="The tithe is broken.")])
    assert narrator_lines(_sim(ended)) == []


def test_a_turns_report_carries_the_threads_private_changes_by_type_and_ids_only() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    started = begin_main_story(_sim(_document()), main_story=MAIN_STORY, premise="", revision=0)
    report = json.dumps([story.public_change(change).model_dump(mode="json") for change in [*started, *folded]])
    assert "Malrec" not in report and "Bleed" not in report and "carter" not in report
    hidden = c.FactSet(fact_id=threads.thread_fact(MAIN_THREAD, "asked-1"), value=True, known=False)
    assert story.public_change(hidden).value == ""
    assert public_arc_change(c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link")).link == "A link"
    # A stall's reasons name hidden titles and world entries: the report keeps the stall, not why.
    stall = c.ArcStalled(thread_id=MAIN_THREAD, failed_days=1, minute=0, refused="'The Sunken Vault' clashes with an entry the world has")
    assert story.public_change(stall).refused == "" and story.public_change(stall).thread_id == MAIN_THREAD


def test_the_player_view_carries_stories_and_never_the_arc_section() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    viewed = player_session_view(_begun())
    assert "arc" not in viewed["simulation_state"] and viewed["stories"] == []


# -- the job's binding to its timeline (section 3) ---------------------------------------------------------------

def test_an_act_from_another_timeline_or_out_of_turn_is_refused_and_a_failed_job_stalls_the_thread() -> None:
    document = _begun()
    stale = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 7, "package": _act(1, "personal")})
    assert "another timeline" in str(stale.refused)
    early = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 2, "revision": 0, "package": _act(2, "local")})
    assert early.refused
    failed = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 0, "failed": True})
    document = _apply(document, failed.changes)
    assert _main(document)["status"] == "stalled"
    document, _ = _fold(document, 1, _act(1, "personal"))  # the retry's act resumes it
    assert _main(document)["status"] == "running"


def test_retrying_a_stalled_story_is_offered_again_only_if_that_try_fails_too() -> None:
    document = _begun()
    for _ in range(3):
        failed = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 0, "failed": True})
        document = _apply(document, failed.changes)
    assert offered(_main(document)) == ["retry", "let_go"]
    document = _apply(document, choose(_sim(document), MAIN_THREAD, "retry", revision=9).changes)
    assert offered(_main(document)) == [], "an act is being written: a second press would set it aside"
    failed = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 9, "failed": True})
    document = _apply(document, failed.changes)
    assert offered(_main(document)) == ["retry", "let_go"]


# -- the end and the sequel (section 6) ----------------------------------------------------------------------------

def test_a_sequel_offered_is_begun_or_declined_as_a_turn_and_any_other_choice_is_refused() -> None:
    document = _begun()
    assert choose(_sim(document), MAIN_THREAD, "begin", revision=1).refused
    document = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done."),
                                 c.ArcSequelOffered(thread_id=MAIN_THREAD, offer="A new trouble stirs.",
                                                    sequel={"title": "After", "premise": "p", "question": "q",
                                                            "force": {"id": MALREC, "kind": "person"}})])
    begun = choose(_sim(document), MAIN_THREAD, "begin", revision=2)
    assert not begun.refused
    after = _apply(document, begun.changes)
    sequel = threads.main_thread(_sim(after))
    assert sequel["id"] != MAIN_THREAD and sequel["source"] == "sequel" and sequel["wanted"]["act"]["act"] == 1


# -- Q-118: the opening's seeds held back --------------------------------------------------------------------------

def test_a_giverless_seed_held_back_is_offered_once_after_act_one_where_it_lies() -> None:
    document = _document()
    _sim(document)["world_model"]["quests"] = {"quest:seed": {"title": "Voices", "locations": [VILLAGE]}}
    document = _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="",
                                                 withheld=["quest:seed"], revision=0))
    assert withheld_offers(_sim(document)) == ([], [])  # act 1 has not ended
    document, folded = _fold(document, 1, _act(1, "personal"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    _sim(document)["player_state"]["location_id"] = GROVE
    _sim(document)["location_id"] = _sim(document)["current_location_id"] = GROVE
    assert withheld_offers(_sim(document))[0] == []  # not where it lies
    _sim(document)["player_state"]["location_id"] = VILLAGE
    _sim(document)["location_id"] = _sim(document)["current_location_id"] = VILLAGE
    offers, lines = withheld_offers(_sim(document))
    assert [change.quest_id for change in offers] == ["quest:seed"] and lines
    document = _apply(document, offers)
    assert withheld_offers(_sim(document)) == ([], [])  # once


# -- side threads: merges, neglect, sleep, a stalled job (sections 7 and 3) ------------------------------------------

def _climbed(acts_done: int) -> dict:
    document = _begun()
    for number, scope in enumerate(SCOPES[:acts_done], start=1):
        document, folded = _fold(document, number, _act(number, scope))
        document, _ = _complete(document, folded[-2].quest_id, revision=number)
    return document


def test_a_side_thread_merges_into_the_main_thread_which_keeps_its_id_and_both_records() -> None:
    document = _side(_climbed(4))  # the main thread at National
    assert _main(document)["scope"] == "national"
    document, folded = _fold(document, 5, _act(5, "national", merges="side-1"))
    assert any(isinstance(change, c.ArcMerged) for change in folded)
    side = threads.thread(_sim(document), "side-1")
    assert (side["status"], side["merged_into"]) == ("merged", MAIN_THREAD)
    assert _main(document)["record"][-1]["kind"] == "merge" and _main(document)["scope"] == "national"


def test_a_merge_is_refused_tiers_apart_out_of_the_main_thread_or_of_the_heros_own() -> None:
    document = _climbed(4)
    local = _side(document, scope="local")
    assert "a tier apart" in _refused(local, 5, _act(5, "national", merges="side-1"))
    own = _side(document, source="pledge")
    assert "the hero's own" in _refused(own, 5, _act(5, "national", merges="side-1"))
    regional = _side(document)
    side_act = _act(6, "regional", merges=MAIN_THREAD)  # an act whose truth no one keeps yet
    assert "keeps its identity" in _refused(regional, 1, side_act, thread_id="side-1")
    older = _side(_side(document, "side-0"), "side-1")
    assert "the older survives" in _refused(older, 1, _act(6, "regional", merges="side-0"), thread_id="side-1")


def test_a_failed_act_records_its_ending_and_the_force_gains_two() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    quest_id = folded[-2].quest_id
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="active")])
    ended, _ = story.ending_changes(_sim(document), _quest(document, quest_id), world_facts(_sim(document)))
    failed = [*ended, c.QuestStatusChanged(quest_id=quest_id, status="failed")]
    document = _apply(document, failed)
    more, _ = arc_turn(_sim(document), failed, revision=1)
    document = _apply(document, more)
    record = _main(document)["record"][-1]
    assert (record["status"], record["ending"]["title"], _main(document)["ground"]) == ("failed", "Unknown", 2)
    assert _main(document)["wanted"]["act"]["act"] == 2


def test_an_act_never_lapses_and_a_held_act_whose_giver_stays_away_is_offered_by_word_on_day_three() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal", giver=BRINDLE))  # someone not with the hero
    quest_id = folded[-2].quest_id
    start = _sim(document)["environment"]["absolute_minutes"]
    _clock(document, start + 2 * DAY)
    changes, _ = story.story_turn(_sim(document), [])
    assert not [change for change in changes if getattr(change, "quest_id", "") == quest_id]
    _clock(document, start + 3 * DAY)
    changes, lines = story.story_turn(_sim(document), [])
    assert any(isinstance(change, c.QuestOffered) and change.quest_id == quest_id for change in changes)
    assert any("Word comes from Brindle" in str(line) for line in lines)
    document = _apply(document, changes)
    _clock(document, start + 13 * DAY)
    changes, _ = story.story_turn(_sim(document), [])
    assert not any(isinstance(change, c.QuestStatusChanged) and change.quest_id == quest_id for change in changes)


def test_a_neglected_side_thread_stops_at_eight_and_fades_fourteen_days_later() -> None:
    document = _side(_begun())
    document, folded = _fold(document, 1, _act(1, "regional"), thread_id="side-1")
    document = _apply(document, [c.QuestStatusChanged(quest_id=folded[-2].quest_id, status="available")])
    document = _days(document, 20)
    side = threads.thread(_sim(document), "side-1")
    assert (side["ground"], side["status"]) == (8, "running")  # its force never wins
    document = _days(document, 14)
    side = threads.thread(_sim(document), "side-1")
    assert (side["status"], side["faded"]) == ("faded", "neglected")


def test_a_side_thread_asleep_past_thirty_days_fades_and_a_main_thread_wakes_instead() -> None:
    document = _side(_begun())
    document = _apply(document, [c.ArcDormant(thread_id="side-1", until={"reach": VILLAGE}, minute=540),
                                 c.ArcDormant(thread_id=MAIN_THREAD, until={"reach": VILLAGE}, minute=540)])
    document = _days(document, 31)
    assert threads.thread(_sim(document), "side-1")["faded"] == "dormant_expired"
    assert _main(document)["status"] == "running" and "act" in _main(document)["wanted"]


def test_a_stalled_thread_retries_each_day_and_after_three_failed_days_offers_retry_and_let_go() -> None:
    from app.apps.rpg.rules.arc.choices import offered

    document = _side(_begun())
    for day in range(3):
        wanted = threads.thread(_sim(document), "side-1")["wanted"]["act"]
        failed = acts.fold_act(document, {"thread_id": "side-1", "act": 1, "revision": wanted["revision"], "failed": True})
        document = _days(_apply(document, failed.changes), 1, revision=day + 1)
    side = threads.thread(_sim(document), "side-1")
    assert (side["status"], side["failed_days"], side["ground"]) == ("stalled", 3, 0)  # its clock stood still
    assert offered(side) == ["retry", "let_go"]
    gone = choose(_sim(document), "side-1", "let_go", revision=9)
    assert threads.thread(_sim(_apply(document, gone.changes)), "side-1")["faded"] == "let_go"


# -- the author's main story and the campaign's launch (section 1, step 3) ---------------------------------------

CANON = {"npcs": [{"id": MALREC, "name": "Archon Malrec"}], "quests": [{"id": "quest:first", "title": "First Night"}],
         "fact_effects": [{"when": {"gate_fate": "sealed"}}]}


def test_world_forge_saves_a_checked_main_story_into_the_worlds_metadata_and_removes_it(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import author_main_story as authoring

    world = {"world_id": "world:test", "metadata": {"director_stories": [{"key": "kept"}]}}
    monkeypatch.setattr(authoring, "world_and_revision", lambda world_id, database: (world, {"canon": CANON}))

    def write(world_id, change, *, database):
        world["metadata"] = change(dict(world["metadata"]))

    monkeypatch.setattr(authoring, "_write_metadata", write)
    page = authoring.main_story_page("world:test")
    assert page["main_story"] is None and page["choices"]["forces"] == [
        {"id": MALREC, "name": "Archon Malrec", "kind": "person"}]
    assert page["choices"]["facts"] == [{"id": "gate_fate"}]
    with pytest.raises(ValueError, match="main_story_refused"):
        authoring.save_main_story("world:test", {**MAIN_STORY, "force": {"id": "npc:nobody"}})
    authoring.save_main_story("world:test", {**MAIN_STORY, "opening": ["quest:first"]})
    assert world["metadata"]["main_story"]["opening"] == ["quest:first"]
    assert world["metadata"]["director_stories"] == [{"key": "kept"}]  # the rest of the metadata kept
    assert authoring.main_story_page("world:test")["problem"] == ""
    world["metadata"]["main_story"]["epic_facts"] = ["moon_fate"]  # the world changed under it
    assert "epic fact" in authoring.main_story_page("world:test")["problem"]
    assert authoring.remove_main_story("world:test") is True
    assert "main_story" not in world["metadata"] and authoring.remove_main_story("world:test") is False


def test_a_campaign_launched_begins_the_worlds_main_story_or_the_players_premise_instead() -> None:
    from app.apps.rpg.genesis.worlds.published_launch import _begin_main_story, _main_story

    world = {"world_id": "world:test", "metadata": {"main_story": MAIN_STORY}}
    premise, story = _main_story(world, CANON, {})
    assert premise == "" and story["force"]["id"] == MALREC
    premise, _ = _main_story(world, CANON, {"main_story_premise": "  A thief's   redemption  "})
    assert premise == "A thief's redemption"
    unfit = {"world_id": "world:test", "metadata": {"main_story": {**MAIN_STORY, "force": {"id": "npc:gone"}}}}
    assert _main_story(unfit, CANON, {}) == ("", None)  # left out of the campaign, not a failed launch
    document = _begin_main_story(_document(), main_story=story, premise="", withheld=["quest:seed"])
    assert _main(document)["source"] == "author" and _main(document)["withheld"] == ["quest:seed"]
    document = _begin_main_story(_document(), main_story=story, premise="A thief's redemption", withheld=[])
    assert _main(document)["source"] == "premise"
    untouched = _document()
    assert _begin_main_story(untouched, main_story=None, premise="", withheld=[]) is untouched


def test_each_opening_may_begin_the_main_story_on_its_own_first_quest(monkeypatch) -> None:
    """Q-144: an opening that is not the story's own starts on its own first quest, at its own place; the rest start
    on the story's ``opening``. A lore opening's scenario, qualified by the world on a second import, still matches."""
    from app.apps.rpg.genesis.worlds import author_main_story as authoring
    from app.apps.rpg.genesis.worlds.published_launch import _main_story
    from app.apps.rpg.rules.arc.setup import for_opening

    canon = {**CANON, "quests": [*CANON["quests"], {"id": "quest:market", "title": "A Spilled Load"}]}
    own = {"scenario:town:market": ["quest:market"], "scenario:dock": ["quest:market"]}
    story = {**MAIN_STORY, "opening": ["quest:first"], "openings": own}
    checked = checked_main_story(story, canon)
    assert checked["openings"] == own
    # A quest the world no longer has is dropped, not refused (the form doesn't edit openings), and an opening left
    # with none starts on the story's own.
    stale = {"scenario:town:market": ["quest:none", "quest:market"], "scenario:gone": ["quest:none"]}
    assert checked_main_story({**story, "openings": stale}, canon)["openings"] == {"scenario:town:market": ["quest:market"]}
    assert "openings" not in checked_main_story({**story, "openings": {"scenario:gone": ["quest:none"]}}, canon)
    assert for_opening(checked, "scenario:town:market")["opening"] == ["quest:market"]
    assert for_opening(checked, "scenario:dock")["opening"] == ["quest:market"]
    # A second import's lore opening is qualified by its own world; only that world's segment matches the bare key.
    assert for_opening(checked, "scenario:town-copy:dock", "town-copy")["opening"] == ["quest:market"]
    assert for_opening(checked, "scenario:town-copy:dock")["opening"] == ["quest:first"]  # no world named
    assert for_opening(checked, "scenario:town:dock", "town-copy")["opening"] == ["quest:first"]  # an authored one
    assert for_opening(checked, "scenario:other:market", "other")["opening"] == ["quest:first"]  # same slug, 3 parts
    assert _main_story({"metadata": {"main_story": story}}, canon, {}, "scenario:world-copy:dock",
                       "world:copy")[1]["opening"] == ["quest:market"]  # the launch passes its world's segment
    assert for_opening(checked, "scenario:town:tavern")["opening"] == ["quest:first"]  # the story's own opening
    world = {"world_id": "world:test", "metadata": {"main_story": story}}
    assert _main_story(world, canon, {}, "scenario:town:market")[1]["opening"] == ["quest:market"]
    assert _main_story(world, canon, {}, "scenario:town:tavern")[1]["opening"] == ["quest:first"]
    # World Forge's form edits the story's own opening; each opening's own stays as saved.
    monkeypatch.setattr(authoring, "world_and_revision", lambda world_id, database: (world, {"canon": canon}))
    monkeypatch.setattr(authoring, "_write_metadata",
                        lambda world_id, change, *, database: world.update(metadata=change(dict(world["metadata"]))))
    authoring.save_main_story("world:test", {**MAIN_STORY, "opening": ["quest:first"]})
    assert world["metadata"]["main_story"]["openings"] == own
    # A stale opening never blocks the form's save: it is dropped from what is saved.
    world["metadata"]["main_story"] = {**world["metadata"]["main_story"], "openings": {**own, "scenario:gone": ["quest:none"]}}
    authoring.save_main_story("world:test", {**MAIN_STORY, "opening": ["quest:first"]})
    assert world["metadata"]["main_story"]["openings"] == own
    authoring.save_main_story("world:test", {**MAIN_STORY, "opening": ["quest:first"], "openings": {}})
    assert "openings" not in world["metadata"]["main_story"]  # cleared when a caller sends them empty
