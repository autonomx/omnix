"""The expanding story (docs/rpg/design/main-story.md): a main thread begun at the campaign's creation, its acts
checked all or nothing on the scope ladder, the force's clock and its moves, reveals and the Stories card, the
thread's end and its sequel, the rewind binding and what leaves the server. The first milestone is one scripted main
thread, Personal to Epic, whose finale sets a world fact the world's own effects answer."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.arc import acts, threads
from app.apps.rpg.rules.arc.choices import choose
from app.apps.rpg.rules.arc.clock import arc_day, ground_changes
from app.apps.rpg.rules.arc.setup import ArcRefused, MAIN_THREAD, begin_main_story, checked_main_story, withheld_offers
from app.apps.rpg.rules.arc.turn import arc_turn
from app.apps.rpg.rules.arc.view import narrator_lines, public_arc_change, stories_view
from app.apps.rpg.rules.consequences import holding, world_facts
from app.apps.rpg.rules.later import FactPass
from app.apps.rpg.rules.quest import story
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.world_tick import facts_lead_on

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
VILLAGE, GROVE = "location:aurelia:starfall-village", "location:aurelia:arrival-grove"
LIORA, ORIK, MALREC = "npc:liora-fen", "npc:orik-stonewake", "npc:archon-malrec"
MIRI, RHEA, BRINDLE = "npc:miri-kestrel", "npc:captain-rhea-sunward", "npc:brindle-gearwing"
DAY = 24 * 60
SCOPES = ("personal", "local", "regional", "national", "ancient", "epic")
TRUTHS = ("Orik paid the carter to drive the cart south and keep quiet",
          "The mill's ledgers were burned by the miller's own nephew",
          "A river guild buys stolen grain through the abbey's cellar",
          "The governor's seal was copied by a forger in the capital",
          "An old oath binds the founders' heirs to feed the deep gate",
          "Sealing the gate for good starves the valley of its warm springs")
MAIN_STORY = {"title": "The Long Tithe", "premise": "Carts vanish on the north road.", "question": "Who takes them?",
              "force": {"id": MALREC, "kind": "person", "aims": "Bleed the villages dry", "hidden": True},
              "opening": [], "epic_facts": ["gate_fate"]}


def _document(**rules) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = document["simulation_state"]["world_model"]
    world["fact_effects"] = [{"when": {"gate_fate": "sealed"},
                              "place": {"location": VILLAGE, "line": "The gate stands sealed above the village."}}]
    if rules:
        document["simulation_state"]["campaign_rules"] = {"settings": dict(rules)}
    return document


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _apply(document: dict, changes: list) -> dict:
    return reduce(document, list(changes))[0]


def _led(document: dict, applied: list) -> tuple[list, list[str]]:
    """What the facts ``applied`` wrote lead to, once (``rules/later.py``)."""
    return facts_lead_on(FactPass.after(_sim(document), applied), _sim(document))


def _main(document: dict) -> dict:
    return threads.thread(_sim(document), MAIN_THREAD)


def _begun(**rules) -> dict:
    document = _document(**rules)
    return _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="", revision=0))


def _clock(document: dict, minute: int) -> dict:
    _sim(document)["environment"]["absolute_minutes"] = minute
    return document


def _act(number: int, scope: str, *, finale: bool = False, **changed) -> dict:
    """One act of the scripted main thread: Orik returns in each with a new goal against the hero, and each act's way
    sets a thread fact the next one may read."""
    truth = TRUTHS[number - 1]
    package = {
        "title": f"The Tithe, Part {number}", "scope": scope, "giver": LIORA,
        "premise": f"Liora asks after the carts again ({number}).", "stakes": "The village's winter stores.",
        "truth": truth, "keeper": ORIK,
        "stages": [
            {"summary": "Ask Orik", "ways": [{"label": "Ask Orik", "conditions": [{"kind": "talk", "subject": ORIK}],
                                              "told": truth, "sets": [{"fact": f"thread:asked-{number}", "value": True}]}]},
            {"summary": "Find the tracks", "ways": [{"label": "Search the grove", "conditions": [
                {"kind": "reach", "subject": GROVE}], "sets": [{"fact": "tracks", "value": True}]}]},
            {"summary": "Tell Liora", "ways": [{"label": "Tell Liora", "conditions": [
                {"kind": "talk", "subject": LIORA}], "sets": [{"fact": "told", "value": True}]}]}],
        "reveal_stage": 0,
        "opposition": [{"npc": ORIK, "summary": f"Keep the mill's secret, try {number}",
                        "beats": [{"chance": 0.5, "rumour": "Orik counts coins late."}]}],
        "knowledge": [{"npc": LIORA, "text": f"The carts left at dawn ({number}).", "shares": "freely"}],
        "endings": [{"title": "Found out", "when": {"told": True}, "told": "Liora knows where the carts went."},
                    {"title": "Unknown", "told": "The carts stay a mystery."}],
        "reward": {"xp": 40, "copper": 60}}
    if finale:
        package["finale"] = True
        package["stages"][2]["ways"][0]["sets"] = [{"fact": "told", "value": True}, {"fact": "gate_fate", "value": "sealed"}]
    package.update(changed)
    return package


def _fold(document: dict, number: int, package: dict, *, revision: int | None = None,
          thread_id: str = MAIN_THREAD) -> tuple[dict, list]:
    wanted = threads.thread(_sim(document), thread_id)["wanted"]["act"]
    folded = acts.fold_act(document, {"thread_id": thread_id, "act": number,
                                      "revision": wanted["revision"] if revision is None else revision,
                                      "package": package})
    assert not folded.refused, folded.refused
    assert any(isinstance(change, c.ArcActLinked) for change in folded.changes), "the act was refused: the thread stalled"
    return _apply(document, folded.changes), folded.changes


def _refused(document: dict, number: int, package: dict, *, thread_id: str = MAIN_THREAD) -> str:
    """An act this timeline waits for, refused: the fold stalls the thread (Q-115); the reason is the check's."""
    row = threads.thread(_sim(document), thread_id)
    wanted = row["wanted"]["act"]
    folded = acts.fold_act(document, {"thread_id": thread_id, "act": number, "revision": wanted["revision"],
                                      "package": package})
    assert not folded.refused and [type(change) for change in folded.changes] == [c.ArcStalled], "the act folded"
    try:
        acts.check_act(document, row, package, act=number, revision=wanted["revision"],
                       replaces=number <= threads.act_number(row))
    except story._Refused as exc:
        return str(exc)
    raise AssertionError("the act folded")


def _quest(document: dict, quest_id: str) -> dict:
    return next(row for row in _sim(document)["quest_state"]["quests"] if row.get("quest_id") == quest_id)


def _complete(document: dict, quest_id: str, *, revision: int) -> tuple[dict, list]:
    """The act played through: offered, taken up, each stage's way taken (its facts set), its ending, then the arc's
    step of the turn."""
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="active")])
    quest = _quest(document, quest_id)
    sets = [c.FactSet(fact_id=fact["fact"], value=fact.get("value", True), source=quest_id)
            for step in quest["steps"] for way in (step.get("any_of") or [step]) for fact in way.get("sets") or ()]
    stepped = [c.QuestStepCompleted(quest_id=quest_id, stage=index + 1, step_id=step["id"])
               for index, step in enumerate(quest["steps"])]
    document = _apply(document, [*sets, *stepped])
    ended, _ = story.ending_changes(_sim(document), _quest(document, quest_id), world_facts(_sim(document)))
    applied = [*sets, *stepped, *ended, c.QuestStatusChanged(quest_id=quest_id, status="completed")]
    document = _apply(document, [*ended, c.QuestStatusChanged(quest_id=quest_id, status="completed")])
    more, _ = arc_turn(_sim(document), applied, revision=revision)
    return _apply(document, more), more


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
    assert "does not tie to the story" in _refused(document, 2, unrelated)


def test_the_runway_every_act_left_climbs_when_acts_run_short_and_act_twenty_is_a_finale() -> None:
    document = _begun()
    row = {**_main(document), "scope": "regional", "acts": [{"act": n} for n in range(1, 18)]}
    package = acts._ActPackage(document, "q", row, finale=False, scope="regional", crossing_facts=set())
    with pytest.raises(story._Refused, match="runway"):
        acts._scope_rules(package, row, 18, "regional", False, False)
    acts._scope_rules(package, row, 18, "national", False, False)
    row = {**row, "scope": "ancient"}
    with pytest.raises(story._Refused, match="act 20 is its finale"):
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

def _side(document: dict, thread_id: str = "side-1", *, scope: str = "regional", source: str = "grown") -> dict:
    return _apply(document, [
        c.ArcStarted(thread_id=thread_id, source=source, thread={
            "scope": scope, "throughline": {"title": "The Captain's Badge", "premise": "A badge is sold.",
                                            "question": "Who bought it?", "force": {"id": RHEA, "kind": "person"}}}),
        c.ArcJobWanted(thread_id=thread_id, job="act", act=1, revision=0, minute=0)])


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


def _days(document: dict, days: int, *, revision: int = 1) -> dict:
    start = _sim(document)["environment"]["absolute_minutes"]
    for day in range(1, days + 1):
        _clock(document, start + day * DAY)
        changes, _ = arc_day(_sim(document), before=start + (day - 1) * DAY, after=start + day * DAY, revision=revision)
        document = _apply(document, changes)
    return document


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


# -- review round 1: a thread never stuck, never leaking (Q-115, section 2, Redaction) ---------------------------

PRESSURE = "pressure:roads:starfall-march"


def test_every_arc_prompt_renders() -> None:
    from app.apps.rpg.narration.game_master import arc_call

    for template in (arc_call._ACT, arc_call._START, arc_call._MOVE, arc_call._SEQUEL, arc_call._GROW):
        assert '"dormant_until"' in template.format() or template is not arc_call._ACT
    for template in (arc_call._ACT, arc_call._START):  # the example the model copies keeps the act's own rules
        rendered = template.format()
        assert '"giver": "npc id", "scope": "personal"' in rendered
        assert '"creatures": [], ' in rendered and '"damage_max"' not in rendered
        assert '{"kind": "talk", "subject": "clerk", "about": ["ledger"]}]}' in rendered  # a talk's own way
        assert '"conditions": [{"kind": "check", "subject": "persuade", "target": "clerk"}]}' in rendered
        assert '"reveals": [], ' in rendered and "An act has 3 to 5 stages" in rendered
        assert '"standing"' not in rendered.split('"endings"')[1].split("]}")[0]  # the example ending is Personal
        assert "PACING" in rendered and "THREAD.acts[].stakes" in rendered  # the sample's pace, stakes not repeated
        assert "Once two acts share a shape" in rendered and "an id of GIVERS" in rendered
        assert "\"revealed\" (the truth came out)" in rendered  # the rules' own facts, named so none is set


@pytest.mark.parametrize("pair", [
    ({"kind": "talk", "subject": LIORA}, {"kind": "talk", "subject": ORIK}),  # two talks are two turns
    ({"kind": "give", "subject": "item:gateborn-compass", "target": ORIK}, {"kind": "talk", "subject": ORIK}),  # no talk
    ({"kind": "check", "subject": "persuade", "target": ORIK},
     {"kind": "give", "subject": "item:gateborn-compass", "target": ORIK}),
    ({"kind": "defeat", "subject": "creature:echo-wolf"}, {"kind": "check", "subject": "notice"})])  # a fight: no check
def test_an_acts_way_does_one_thing_on_a_turn(pair) -> None:
    package = _act(1, "personal")
    package["stages"][2]["ways"][0]["conditions"] = list(pair)
    assert "one mechanic" in _refused(_begun(), 1, package)


def test_a_package_reads_the_rules_own_story_facts_and_never_sets_them() -> None:
    for name in ("revealed", "ending"):  # set early, "revealed" would pass the truth off as told
        package = _act(1, "personal")  # its reveal stage is the first
        package["stages"][1]["ways"][0]["sets"] = [{"fact": name, "value": True}]
        assert "the rules' own fact" in _refused(_begun(), 1, package)
    package = _act(1, "personal")
    package["stages"][0]["ways"][0]["sets"].append({"fact": "ending", "value": True})  # never, even there
    assert "the rules' own fact" in _refused(_begun(), 1, package)


def test_a_reveal_stage_way_that_says_the_truth_came_out_loses_only_that_line() -> None:
    package = _act(1, "personal")  # what the rules set as the way is taken: dropped, the act folds
    package["stages"][0]["ways"][0]["sets"].append({"fact": "revealed", "value": True})
    document, folded = _fold(_begun(), 1, package)
    quest_id = next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))
    assert _quest(document, quest_id)["steps"][0]["sets"] == [{"fact": "arc:main-1:asked-1", "value": True}]


def test_an_act_reads_that_its_truth_came_out_once_its_reveal_stage_is_done() -> None:
    out = {"kind": "fact", "subject": "revealed"}
    read = _act(1, "personal", endings=[{"title": "Out in the open", "when": {"revealed": True}, "told": "Everyone knows."},
                                        {"title": "Unknown", "told": "The carts stay a mystery."}])
    read["stages"][1]["ways"][0]["conditions"].append(out)  # stage 2, after the reveal stage (the first)
    _fold(_begun(), 1, read)
    early = _act(1, "personal", reveal_stage=1)  # read on the reveal stage's own turn: not yet out
    early["stages"][1]["ways"][0]["conditions"].append(out)
    assert "which nothing sets first" in _refused(_begun(), 1, early)


def _told_on_the_last_turn() -> dict:
    """Act 1 with its truth told at its last stage, and an ending that reads it."""
    package = _act(1, "personal", reveal_stage=2,
                   endings=[{"title": "Out in the open", "when": {"revealed": True}, "told": "Everyone knows."},
                            {"title": "Unknown", "told": "The carts stay a mystery."}])
    package["stages"][0]["ways"][0]["told"] = "Orik shrugs and pours."  # the truth is told at the last stage only
    package["stages"][2]["ways"][0]["told"] = TRUTHS[0]
    return package


def test_an_ending_reads_the_truth_told_on_the_acts_last_turn() -> None:
    from app.apps.rpg.rules.quest.arrival import quest_rewards
    from app.apps.rpg.rules.quest.progress import quest_progress

    document, folded = _fold(_begun(), 1, _told_on_the_last_turn())
    quest_id = next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked))
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available"),
                                 c.QuestStatusChanged(quest_id=quest_id, status="active")])
    _quest(document, quest_id)["progress"] = {"stage": 2}
    simulation = _sim(document)
    changes, _ = quest_progress(simulation, [c.DialogueExchanged(npc_id=LIORA)],
                                lambda quest: quest_rewards(simulation, quest))
    ended = [change.value for change in changes if isinstance(change, c.FactSet)
             and change.fact_id == story.ending_fact(quest_id)]
    assert ended == [_quest(document, quest_id)["endings"][0]["key"]]  # "Out in the open", not the fallback


def test_the_act_writer_may_send_the_hero_to_the_givers_it_is_shown() -> None:
    document = _begun()
    simulation = document["simulation_state"]
    givers = acts.act_givers(simulation, _main(document))
    assert LIORA in givers and ORIK in givers
    for giver in givers:  # every one passes the fold's own check
        _fold(_begun(), 1, _act(1, "personal", giver=giver))


def test_the_givers_shown_leave_out_the_hidden_the_unrecorded_and_the_unrevealed_force() -> None:
    document = _begun()
    simulation = document["simulation_state"]
    world = simulation["world_model"]
    world["npcs"][ORIK]["hidden"] = True  # kept from the hero
    world.setdefault("routines", []).append({"npc_id": "npc:no-row", "schedule": [{"location_id": GROVE}]})
    world["npcs"][MALREC]["location_id"] = world["npcs"][LIORA]["location_id"]  # the force's leader, close by
    givers = acts.act_givers(simulation, _main(document))
    assert LIORA in givers and not {ORIK, "npc:no-row", MALREC} & set(givers)
    assert "giver is the story's force" in _refused(_begun_with_malrec_near(), 1, _act(1, "personal", giver=MALREC))


def test_the_unrevealed_force_works_against_the_hero_again_and_stays_off_the_cards() -> None:
    def against(summary: str) -> list[dict]:
        return [{"npc": MALREC, "summary": summary, "beats": [{"chance": 0.5, "rumour": "Grey men count carts."}]}]

    document, folded = _fold(_begun(), 1, _act(1, "personal", opposition=against("Bleed the mill")))
    document, _ = _complete(document, next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked)),
                            revision=1)
    document, folded = _fold(document, 2, _act(2, "local", opposition=against("Bleed the mill again")))  # it returns
    document, _ = _complete(document, next(change.quest_id for change in folded if isinstance(change, c.ArcActLinked)),
                            revision=2)
    assert "force" not in threads.revealed(_main(document))
    assert MALREC in [entry.get("person") for entry in _main(document)["record"]]  # recorded as returning
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="link")])  # the card is shown
    cards = stories_view(_sim(document))
    assert cards and "Malrec" not in json.dumps(cards)  # its person entry stays off the player's record
    shown = [entry.get("person") for card in cards for entry in card.get("record") or () if entry.get("kind") == "person"]
    assert shown and MALREC not in shown and set(shown) <= {LIORA, ORIK}


def _begun_with_malrec_near() -> dict:
    document = _begun()
    world = document["simulation_state"]["world_model"]
    world["npcs"][MALREC]["location_id"] = world["npcs"][LIORA]["location_id"]
    return document


def test_an_acts_way_does_one_thing_on_a_turn_and_the_rest_are_states() -> None:
    document = _begun()
    there = _act(1, "personal")  # a talk where the hero stands: one mechanic and a state
    there["stages"][2]["ways"][0]["conditions"] = [{"kind": "talk", "subject": LIORA}, {"kind": "reach", "subject": GROVE}]
    _fold(document, 1, there)


def test_the_writers_world_names_the_ids_a_price_effect_takes() -> None:
    from app.apps.rpg.narration.game_master.story_call import _context
    from app.apps.rpg.rules.quest import story

    world = _context(_begun())["WORLD"]
    assert world["regions"] and all(key.startswith("region:") for key in world["regions"])
    assert world["sellers"] and all(row["name"] for row in world["sellers"].values())
    region, seller = next(iter(world["regions"])), next(iter(world["sellers"]))
    package = type("Package", (), {"simulation": _begun()["simulation_state"]})()
    for effect in ({"price": {"region": region, "percent": 5}}, {"price": {"provider": seller, "percent": -5}}):
        assert story._act_effect(package, effect)["price"]["percent"] == effect["price"]["percent"]


def test_the_act_writer_sees_each_earlier_acts_stakes() -> None:
    from app.apps.rpg.narration.game_master.arc_call import thread_view

    document, _ = _fold(_begun(), 1, _act(1, "personal"))
    simulation = document["simulation_state"]
    seen = thread_view(simulation, _main(document), act=2)["acts"]
    assert [entry["stakes"] for entry in seen] == [_act(1, "personal")["stakes"]] and seen[0]["stakes"]
    people = simulation["world_model"]["npcs"]
    view = thread_view(simulation, _main(document), act=2)
    assert view["people"][ORIK] == people[ORIK]["description"][:240]  # who they are, kept act to act, once each


def test_an_act_refused_in_its_own_timeline_stalls_the_thread_and_the_next_day_asks_again() -> None:
    document = _begun()
    refused = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": 0,
                                       "package": _act(1, "national")})  # act 1 is never National
    document = _apply(document, refused.changes)
    assert _main(document)["status"] == "stalled"
    document = _days(document, 1, revision=3)
    assert _main(document)["wanted"]["act"]["revision"] == 3  # a new key: the job is asked again


def test_a_job_lost_to_an_undone_turn_is_asked_again_under_a_new_key_a_day_later() -> None:
    from app.apps.rpg.narration.game_master.arc_call import jobs_wanted

    document = _begun()  # act 1 wanted at revision 0; say its job ran, and the turn that folded it was undone
    before = {key for _, _, _, key in jobs_wanted(document)}
    document = _days(document, 1, revision=5)
    row = _main(document)
    assert (row["status"], row["wanted"]["act"]["revision"]) == ("running", 5)
    assert {key for _, _, _, key in jobs_wanted(document)} - before == {f"{MAIN_THREAD}:act:1:5"}
    same = _days(document, 1, revision=5)  # this turn's own revision: the same key, nothing asked twice
    assert _main(same)["wanted"]["act"]["revision"] == 5


def test_a_sequel_that_failed_or_was_refused_is_asked_again_daily_and_its_offer_shows_on_the_card() -> None:
    from app.apps.rpg.rules.arc.choices import fold_sequel

    document = _apply(_begun(), [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done."),
                                 c.ArcJobWanted(thread_id=MAIN_THREAD, job="sequel", act=0, revision=0, minute=0)])
    sequel = {"title": "After the Tithe", "premise": "The carters still refuse.", "question": "Who feeds the March?",
              "force": {"id": MALREC}}
    naming = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": sequel,
                                    "offer": "Archon Malrec stirs again."})
    assert naming.refused and "does not know" in naming.refused
    document = _days(document, 1, revision=4)  # the model failed, or its offer was refused: asked again
    assert _main(document)["wanted"]["sequel"]["revision"] == 4
    offered = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 4, "throughline": sequel,
                                     "offer": "The carters of the March have not stopped refusing."})
    document = _apply(document, offered.changes)
    waiting = stories_view(_sim(document))  # the link was never revealed: a bare card, its offer and its choices
    assert waiting == [{"id": MAIN_THREAD, "main": True, "status": "waiting", "waiting": True, "title": "", "record": [],
                        "choices": ["begin", "decline"], "offer": "The carters of the March have not stopped refusing."}]


def test_a_hidden_stalled_thread_offers_its_choices_without_a_word_of_itself() -> None:
    document = _side(_begun())
    for day in range(3):
        wanted = threads.thread(_sim(document), "side-1")["wanted"]["act"]
        failed = acts.fold_act(document, {"thread_id": "side-1", "act": 1, "revision": wanted["revision"], "failed": True})
        document = _days(_apply(document, failed.changes), 1, revision=day + 1)
    cards = stories_view(_sim(document))
    assert [(card["id"], card["choices"]) for card in cards] == [("side-1", ["retry", "let_go"])]
    assert "Badge" not in json.dumps(cards) and "Rhea" not in json.dumps(cards)


def test_neglect_counts_again_from_a_stage_done_at_the_cap_and_never_without_an_open_act() -> None:
    document = _side(_begun())
    document, folded = _fold(document, 1, _act(1, "regional"), thread_id="side-1")
    quest_id = folded[-2].quest_id
    document = _apply(document, [c.QuestStatusChanged(quest_id=quest_id, status="available")])
    document = _days(document, 20)  # ground 8
    document = _apply(document, [c.ArcProgressed(thread_id="side-1", minute=_sim(document)["environment"]["absolute_minutes"])])
    document = _days(document, 13)
    assert threads.thread(_sim(document), "side-1")["status"] == "running"  # 13 days since the stage, not 33 at 8
    document = _days(document, 1)
    assert threads.thread(_sim(document), "side-1")["faded"] == "neglected"
    between = _side(_begun())  # no act yet (being written): nothing to neglect, however long at 8
    between = _apply(between, [c.ArcGroundChanged(thread_id="side-1", delta=8, reason="t", at_cap_since=0, minute=0)])
    assert threads.thread(_sim(_days(between, 20)), "side-1")["status"] == "running"


def _crossing_side(document: dict) -> dict:
    return _apply(_side(document), [c.ArcDormant(thread_id="side-1", until={"thread_fact": threads.thread_fact(
        MAIN_THREAD, "asked-1"), "value": True}, minute=0)])


def test_a_crossing_says_nothing_of_the_other_threads_unrevealed_names_and_shows_without_its_changes() -> None:
    document = _crossing_side(_begun())
    rhea = threads.force_names(_sim(document), threads.thread(_sim(document), "side-1"))[0]
    crossing = {"thread": "side-1", "changes": [{"fact": threads.thread_fact(MAIN_THREAD, "asked-1")}]}
    assert "does not know" in _refused(document, 1, _act(1, "personal", crosses=[{**crossing, "through": f"{rhea}'s badge"}]))
    document, folded = _fold(document, 1, _act(1, "personal", crosses=[{**crossing, "through": "Orik's ledger"}]))
    quest_id = folded[-2].quest_id
    assert _quest(document, quest_id)["crossings_waiting"][0]["through"] == "Orik's ledger"
    document, ended = _complete(document, quest_id, revision=1)  # the act sets the fact the side thread sleeps on
    crossed = [change for change in ended if isinstance(change, c.ArcCrossed)]
    assert [(change.thread_ids, change.quest_id) for change in crossed] == [([MAIN_THREAD, "side-1"], quest_id)]
    assert threads.thread(_sim(document), "side-1")["status"] == "running"
    entry = next(entry for entry in threads.thread(_sim(document), "side-1")["record"] if entry["kind"] == "crossing")
    assert entry["changes"]  # kept for the writers
    from app.apps.rpg.rules.arc.view import _player_record

    hidden_main = _player_record(_apply(document, [c.ArcRevealed(thread_id="side-1", part="link", link="A badge")])
                                 ["simulation_state"], threads.thread(_sim(document), "side-1"))
    assert not [item for item in hidden_main if item["kind"] == "crossing"]  # the main thread is still hidden
    both = _apply(document, [c.ArcRevealed(thread_id=thread_id, part="link", link="A link")
                             for thread_id in ("side-1", MAIN_THREAD)])
    shown = _player_record(_sim(both), threads.thread(_sim(both), "side-1"))
    assert [item for item in shown if item["kind"] == "crossing"][0] == {
        "kind": "crossing", "threads": [MAIN_THREAD, "side-1"], "through": "Orik's ledger", "quest_id": quest_id}


def test_a_wake_set_off_by_something_else_credits_no_act() -> None:
    document = _crossing_side(_begun())
    crossing = {"thread": "side-1", "through": "Orik's ledger",
                "changes": [{"fact": threads.thread_fact(MAIN_THREAD, "asked-1")}]}
    document, folded = _fold(document, 1, _act(1, "personal", crosses=[crossing]))
    fact = threads.thread_fact(MAIN_THREAD, "asked-1")
    document = _apply(document, [c.FactSet(fact_id=fact, value=True, source="game_master")])
    more, _ = arc_turn(_sim(document), [], revision=2)
    assert any(isinstance(change, c.ArcWoke) for change in more)
    assert not any(isinstance(change, c.ArcCrossed) for change in more)


def test_the_report_keeps_the_ground_a_move_fired_at_and_the_finale_flag_in() -> None:
    move = public_arc_change(c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=9, revision=1, minute=0))
    linked = public_arc_change(c.ArcActLinked(thread_id=MAIN_THREAD, quest_id="q", act=7, scope="epic", finale=True,
                                              replaces=True, title="The End"))
    assert (move.act, linked.finale, linked.replaces, linked.scope, linked.title) == (0, False, False, "personal", "")


def test_a_woven_story_that_names_the_threads_unrevealed_force_loses_its_weave() -> None:
    from app.apps.rpg.narration.game_master.story_call import _weaving
    from app.apps.rpg.rules.arc.growth import weave_free

    document = _begun()
    naming = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "Archon Malrec wants the ledger."})]
    plain = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "Orik wants the ledger."})]
    assert not weave_free(_sim(document), MAIN_THREAD, naming) and weave_free(_sim(document), MAIN_THREAD, plain)
    assert "force" not in _weaving(_sim(document), MAIN_THREAD)["WEAVE"]["THREAD"]
    known = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    assert _weaving(_sim(known), MAIN_THREAD)["WEAVE"]["THREAD"]["force"] == MALREC
    assert weave_free(_sim(known), MAIN_THREAD, naming)


def test_a_pressure_as_the_force_is_named_from_the_worlds_pressures_and_guarded() -> None:
    document = _document()
    story_of_roads = {**MAIN_STORY, "force": {"id": PRESSURE, "kind": "pressure"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_roads, premise="", revision=0))
    name = "Danger on the roads of Starfall March"
    assert _main(document)["throughline"]["force"]["name"] == name
    assert name in threads.force_names(_sim(document), _main(document))
    told = _act(1, "personal")
    told["stages"][1]["ways"][0]["told"] = f"{name} keeps the carts in."
    assert "force" in _refused(document, 1, told)
    checked = acts.check_throughline(_sim(document), {"title": "T", "premise": "P", "question": "Q?", "force": {"id": PRESSURE}})
    assert checked["force"] == {"kind": "pressure", "id": PRESSURE, "name": name, "aims": "", "hidden_aims": ""}


def test_a_returning_person_s_line_goes_into_the_record_when_the_act_ends_and_onto_the_card() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    document, _ = _complete(document, folded[-2].quest_id, revision=1)
    naming = _act(2, "local", returning={ORIK: "Orik now carries Archon Malrec's seal."})
    assert "force" in _refused(document, 2, naming)
    document, folded = _fold(document, 2, _act(2, "local", returning={ORIK: "Orik keeps the mill's books now."}))
    document, _ = _complete(document, folded[-2].quest_id, revision=2)
    people = [entry for entry in _main(document)["record"] if entry["kind"] == "person"]
    assert {(entry["act"], entry["person"], entry["line"]) for entry in people} >= {(2, ORIK, "Orik keeps the mill's books now.")}
    shown = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link")])
    assert any(entry.get("line") == "Orik keeps the mill's books now." for entry in stories_view(_sim(shown))[0]["record"])


def test_a_force_move_folds_within_its_scope_and_one_refused_is_a_move_that_did_not_come() -> None:
    from app.apps.rpg.rules.arc.clock import fold_move

    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    act_quest = folded[-2].quest_id
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0)])
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5}
    assert fold_move(document, {**payload, "revision": 4}).refused  # another timeline
    for effect in ({"pressure": {"id": PRESSURE, "delta": 20}},  # a pressure moved by more than 10: National
                   {"quest": {"closes": act_quest}}):  # never an act (Q-120)
        failed = fold_move(document, {**payload, "move": {"fact": "carts-stop", "rumour": "No carts today.",
                                                          "effects": [effect]}})
        assert [change.entry for change in failed.changes] == [{"kind": "move", "at": 3, "failed": True}]
    moved = fold_move(document, {**payload, "move": {"fact": "carts-stop", "rumour": "Brindle shuts his stall.",
                                                     "effects": [{"closes": {"provider": BRINDLE}}]}})
    document = _apply(document, moved.changes)
    assert "move" not in _main(document).get("wanted", {})
    assert _main(document)["record"][-1] == {"kind": "move", "at": 3, "rumour": "Brindle shuts his stall.",
                                             "fact": threads.thread_fact(MAIN_THREAD, "move-3-carts-stop")}


def test_a_force_move_waits_out_the_breath_after_a_peak_and_is_asked_for_again_a_day_on() -> None:
    from app.apps.rpg.rules import direction
    from app.apps.rpg.rules.arc.clock import _reasked, fold_move
    from app.apps.rpg.rules.routines import MINUTES_PER_DAY

    document = _begun()
    turns = int(document["state"].get("turn_count") or 0)
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0),
                                 c.DirectionTracked(last_event_turn=turns, last_peak_turn=turns, last_peak_kind="fight")])
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5,
               "move": {"fact": "carts-stop", "rumour": "No carts today.", "effects": []}}
    held = fold_move(document, payload)
    assert held.refused == direction.BREATH and not held.changes  # no failed move in the thread's record
    assert "move" in _main(document)["wanted"]
    assert _reasked(_main(document), MINUTES_PER_DAY - 1, 9) == []
    again = [change for change in _reasked(_main(document), MINUTES_PER_DAY, 9) if change.job == "move"]
    assert [(change.act, change.revision) for change in again] == [(3, 9)]
    document["state"]["played_turns"] = turns + direction.BREATH_TURNS  # folded in on P+4
    # The day's limit of the game master's events is not the story threads': a full day holds no move.
    document["simulation_state"]["direction"]["events"] = {str(day): 99 for day in range(40)}
    assert not fold_move(document, payload).refused


def test_a_premise_s_first_call_folds_the_throughline_and_act_one_or_stalls() -> None:
    document = _document()
    document = _apply(document, begin_main_story(_sim(document), main_story=None, premise="A thief's redemption", revision=0))
    throughline = {"title": "The Long Tithe", "premise": "Carts vanish.", "question": "Who takes them?",
                   "force": {"id": MALREC, "aims": "Bleed the villages"}}
    bad = acts.fold_start(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": {**throughline, "force": {"id": "x"}},
                                     "package": _act(1, "personal")})
    assert [type(change) for change in bad.changes] == [c.ArcStalled]
    started = acts.fold_start(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": throughline,
                                         "notes": ["the ferryman lied"], "package": _act(1, "personal")})
    document = _apply(document, started.changes)
    row = _main(document)
    assert (row["status"], row["throughline"]["premise_given"], row["act"]["number"]) == ("running", "A thief's redemption", 1)
    assert row["throughline"]["force"]["name"] == "Archon Malrec" and row["notes"] == ["the ferryman lied"]


def test_a_held_act_closed_by_a_world_effect_is_recorded_and_replaced_with_the_same_number() -> None:
    document = _begun()
    document, folded = _fold(document, 1, _act(1, "personal"))
    quest_id = folded[-2].quest_id
    _sim(document)["world_model"]["fact_effects"].append({"when": {"mill_burned": True}, "quest": {"closes": quest_id}})
    burned = c.FactSet(fact_id="mill_burned", value=True, source="world")
    document = _apply(document, [burned])
    closed, _ = _led(document, [burned])
    assert c.QuestStatusChanged(quest_id=quest_id, status="expired") in closed
    document = _apply(document, closed)
    more, _ = arc_turn(_sim(document), [burned, *closed], revision=2)
    document = _apply(document, more)
    row = _main(document)
    assert row["record"][-1]["kind"] == "interruption" and row["wanted"]["act"] == {
        "act": 1, "revision": 2, "since_minute": _sim(document)["environment"]["absolute_minutes"]}
    document, _ = _fold(document, 1, _act(3, "personal", title="The Tithe, Again"))  # act 3's script: a new truth
    assert [item["title"] for item in _main(document)["acts"]] == ["The Tithe, Again"]


def test_a_failed_check_on_a_way_with_on_failure_sets_its_facts_and_a_given_item_comes_with_its_way() -> None:
    from app.apps.rpg.rules.quest.progress import _failed_forward, _given

    document = _begun()
    step = {"id": "s1", "any_of": [
        {"label": "Press Orik", "all_of": [{"check": "persuade", "target": ORIK}],
         "on_failure": {"told": "Orik clams up, but glances at the mill.", "sets": [{"fact": "quest:q:glanced", "value": True}]}},
        {"label": "Press Liora", "all_of": [{"check": "persuade", "target": LIORA}],
         "on_failure": {"told": "Liora walks off.", "sets": [{"fact": "quest:q:walked", "value": True}]}}]}
    quest = {"quest_id": "quest:q", "story": True, "steps": [step]}
    failing = c.CheckResolved(kind="persuade", target_id=ORIK, natural=3, band="failure")
    changes, lines = _failed_forward(quest, step, _sim(document), [failing], {})
    assert [(change.fact_id, change.source) for change in changes] == [("quest:q:glanced", "quest:q:on_failure")]
    assert lines == ["Orik clams up, but glances at the mill."]
    assert _failed_forward(quest, step, _sim(document), [failing.model_copy(update={"band": "success"})], {}) == ([], [])
    _sim(document)["world_model"]["items"].append({"id": "item:ledger", "name": "The Ledger", "type": "document"})
    given = _given(_sim(document), {"gives": ["item:ledger"]})  # made, an instance of the package's item
    assert [(change.item_id, change.name, change.category, change.definition_id, change.made) for change in given] == [
        ("item:ledger", "The Ledger", "document", "item:ledger", True)]


def test_a_pressure_fact_effect_moves_its_pressure_once_with_the_package_s_source() -> None:
    from app.apps.rpg.rules.pressures import last_move_source

    document = _document()
    _sim(document)["world_model"]["fact_effects"].append({"when": {"arc:main-1:raid": True},
                                                          "pressure": {"id": PRESSURE, "delta": 8},
                                                          "source": {"quest_id": "gm:act-1", "thread_id": MAIN_THREAD}})
    raid = c.FactSet(fact_id="arc:main-1:raid", value=True, source="gm:act-1")
    document = _apply(document, [raid])

    moved, _ = _led(document, [raid])
    assert [(change.cause, change.moves[0]["severity_after"] - change.moves[0]["severity_before"]) for change in moved] == [
        (f"fact_effect|gm:act-1|{MAIN_THREAD}", 8.0)]
    document = _apply(document, moved)
    assert last_move_source(_sim(document), PRESSURE) == {"quest_id": "gm:act-1", "thread_id": MAIN_THREAD}
    again = c.FactSet(fact_id="arc:main-1:raid", value=True, source="gm:act-1")
    held = FactPass(_sim(document))
    held.note([again])
    assert facts_lead_on(held, _sim(document)) == ([], [])  # once: it held before


def test_a_waiver_with_days_is_free_each_time_for_those_days_and_charged_after() -> None:
    from app.apps.rpg.rules.consequences import waived

    document = _document()
    _sim(document)["world_model"]["fact_effects"].append(
        {"when": {"room_paid": True}, "waive": {"provider": BRINDLE, "offer": "lantern-bread", "days": 30}})
    paid = c.FactSet(fact_id="room_paid", value=True, source="quest:q")
    document = _apply(document, [paid])
    since, _ = _led(document, [paid])
    document = _apply(document, since)
    start = _sim(document)["environment"]["absolute_minutes"]
    assert waived(_sim(document), BRINDLE, "lantern-bread")
    assert waived(_sim(_clock(document, start + 29 * DAY)), BRINDLE, "lantern-bread")
    assert not waived(_sim(_clock(document, start + 30 * DAY)), BRINDLE, "lantern-bread")


def test_a_main_thread_begun_before_the_first_world_tick_starts_at_the_campaigns_start_minute() -> None:
    from app.apps.rpg.rules.routines import START_MINUTE

    document = _document()
    _sim(document).pop("environment", None)  # a new campaign, before its first world tick
    begun = begin_main_story(_sim(document), main_story=MAIN_STORY, premise="", revision=0)
    assert begun[0].thread["started_minute"] == START_MINUTE == 540


# -- review round 2: what the hero hears names nothing unlearned ---------------------------------------------------

def test_a_move_naming_the_unrevealed_force_is_a_move_that_did_not_come_and_an_ended_story_takes_no_move() -> None:
    from app.apps.rpg.narration.game_master.arc_call import thread_view
    from app.apps.rpg.rules.arc.clock import fold_move

    document = _begun()
    document, _ = _fold(document, 1, _act(1, "personal"))
    document = _apply(document, [c.ArcJobWanted(thread_id=MAIN_THREAD, job="move", act=3, revision=5, minute=0)])
    assert "Archon Malrec" in thread_view(_sim(document), _main(document))["unspoken"]
    payload = {"thread_id": MAIN_THREAD, "at": 3, "revision": 5}
    naming = fold_move(document, {**payload, "move": {"fact": "carts", "rumour": "Archon Malrec bought every cart.",
                                                      "effects": []}})
    assert [change.entry for change in naming.changes] == [{"kind": "move", "at": 3, "failed": True}]
    local = _apply(document, [c.ArcActLinked(thread_id=MAIN_THREAD, quest_id="q:local", act=2, scope="local")])
    place = {"place": {"location": VILLAGE, "line": "Banners hang over the square."}}
    plain = fold_move(local, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": [place]}})
    assert any(isinstance(change, c.WordMade) for change in plain.changes)  # at Local, a place's line folds
    named = {"place": {"location": VILLAGE, "line": "Archon Malrec's banners hang over the square."}}
    line = fold_move(local, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": [named]}})
    assert [change.entry for change in line.changes] == [{"kind": "move", "at": 3, "failed": True}]
    ended = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done.")])
    assert "move" not in _main(ended).get("wanted", {})  # a pending move ends with its story
    kept = dict(_main(document)["wanted"])
    _main(ended)["wanted"] = kept  # even one left waiting is refused once the story is over
    assert fold_move(ended, {**payload, "move": {"fact": "carts", "rumour": "No carts today.", "effects": []}}).refused
    lost = _apply(document, ground_changes({**_main(document), "scope": "national", "ground": 9}, 2, minute=0,
                                           reason="t", revision=6))
    assert _main(lost)["wanted"]["move"]["act"] == 10  # the loss still comes


def test_an_acts_truth_names_the_force_only_when_its_reveal_stage_reveals_it() -> None:
    document = _begun()
    naming = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    assert "truth names the story's force" in _refused(document, 1, naming)
    revealing = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    revealing["stages"][0]["ways"][0]["reveals"] = ["force"]
    revealing["stages"][0]["ways"][0]["told"] = "Orik says it: Archon Malrec paid the carter to drive south."
    _fold(document, 1, revealing)


def test_a_single_word_name_matches_only_as_written() -> None:
    assert threads.names_in("Ask Stone about it.", ["Stone"]) == "Stone"
    assert threads.names_in("the old stone bridge", ["Stone"]) == ""
    assert threads.names_in("the glass synod met", ["Glass Synod"]) == "Glass Synod"


def test_a_woven_story_given_by_the_force_itself_keeps_its_weave() -> None:
    from app.apps.rpg.rules.arc.growth import weave_free

    document = _begun()
    given = [c.QuestAdded(quest_id="gm:x", quest={"title": "Ledger", "premise": "A ledger is missing.",
                                                  "giver_name": "Archon Malrec", "place_names": {"x": "Malrec's Hall"}})]
    assert weave_free(_sim(document), MAIN_THREAD, given)
    told = [c.SecretAdded(npc_id=ORIK, secret="Archon Malrec keeps the ledger.")]
    assert not weave_free(_sim(document), MAIN_THREAD, told)


def test_a_sequel_offer_never_names_what_the_hero_missed_of_the_story_that_ended() -> None:
    from app.apps.rpg.rules.arc.choices import fold_sequel

    document = _apply(_begun(), [c.ArcEnded(thread_id=MAIN_THREAD, outcome="resolved", ending="Done."),
                                 c.ArcJobWanted(thread_id=MAIN_THREAD, job="sequel", act=0, revision=0, minute=0)])
    sequel = {"title": "After", "premise": "p", "question": "q?", "force": {"id": ORIK}}
    refused = fold_sequel(document, {"thread_id": MAIN_THREAD, "revision": 0, "throughline": sequel,
                                     "offer": "With the Long Tithe broken, the carters wait."})
    assert refused.refused and "does not know" in refused.refused


def test_seeds_held_for_a_main_story_let_go_are_released() -> None:
    document = _document()
    _sim(document)["world_model"]["quests"] = {"quest:seed": {"title": "Voices", "locations": [VILLAGE]}}
    document = _apply(document, begin_main_story(_sim(document), main_story=MAIN_STORY, premise="",
                                                 withheld=["quest:seed"], revision=0))
    _sim(document)["player_state"]["location_id"] = VILLAGE
    _sim(document)["location_id"] = _sim(document)["current_location_id"] = VILLAGE
    assert withheld_offers(_sim(document))[0] == []
    document = _apply(document, [c.ArcFaded(thread_id=MAIN_THREAD, reason="let_go")])
    assert [change.quest_id for change in withheld_offers(_sim(document))[0]] == ["quest:seed"]


# -- review round 3: a group's leader, every way of the reveal stage --------------------------------------------

def test_a_group_force_guards_its_leaders_names_and_a_launch_keeps_the_leader() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model

    document = _document()
    _sim(document)["world_model"]["groups"] = {"faction:tithe": {"name": "Tithe Court", "leader": MALREC}}
    story_of_court = {**MAIN_STORY, "force": {"id": "faction:tithe", "kind": "group"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_court, premise="", revision=0))
    assert threads.force_names(_sim(document), _main(document)) == ["Tithe Court", "Archon Malrec", "Malrec"]
    assert acts._leaders(_sim(document)) == {MALREC}
    told = _act(1, "personal")
    told["stages"][1]["ways"][0]["told"] = "Malrec's men watch the road."
    assert "force" in _refused(document, 1, told)
    from types import SimpleNamespace

    revision = SimpleNamespace(world_id="w", revision=1, canon={"factions": [
        {"id": "faction:tithe", "name": "Tithe Court", "leader": MALREC}, {"id": "faction:free", "name": "Free Carters"}]})
    groups = session_world_model(revision, SimpleNamespace(starting_location_id=""))["groups"]
    assert groups["faction:tithe"]["leader"] == MALREC and "leader" not in groups["faction:free"]


def test_a_person_forces_family_name_alone_is_guarded() -> None:
    document = _begun()
    assert "Malrec" in threads.force_names(_sim(document), _main(document))


def test_a_truth_naming_the_force_needs_every_way_of_its_reveal_stage_to_reveal_it() -> None:
    document = _begun()
    package = _act(1, "personal", truth="Archon Malrec paid the carter to drive south")
    first = package["stages"][0]["ways"][0]
    first.update(reveals=["force"], told="Orik says it: Archon Malrec paid the carter to drive south.")
    package["stages"][0]["ways"].append({"label": "Read the ledger", "conditions": [{"kind": "reach", "subject": GROVE}],
                                         "told": "The ledger shows the payment."})
    assert "not every way" in _refused(document, 1, package)


def test_an_interrupted_act_the_hero_never_saw_stays_unnamed_in_the_record() -> None:
    from app.apps.rpg.rules.arc.view import public_record

    held = {"record": [{"kind": "interruption", "quest_id": "q", "act": 1, "title": "The Tithe", "offered": False}]}
    offered = {"record": [{"kind": "interruption", "quest_id": "q", "act": 1, "title": "The Tithe", "offered": True}]}
    assert "title" not in public_record(held)[0] and public_record(offered)[0]["title"] == "The Tithe"


# -- round 4: growth competing for a slot, the reducer's limit, the force met again --------------------------------

def _story_done(document: dict, quest_id: str, title: str) -> dict:
    _sim(document)["quest_state"]["quests"].append({"quest_id": quest_id, "story": True, "status": "completed",
                                                    "title": title, "giver_id": LIORA, "steps": [], "endings": []})
    return document


def _grow(thread_id: str, title: str) -> dict:
    return {"thread_id": thread_id, "revision": 1, "scope": "local", "loose_ends": ["Who rang it?"],
            "throughline": {"title": title, "premise": "Something is owed.", "question": "Who is owed it?",
                            "force": {"id": ORIK}}}


def test_two_growths_with_one_slot_free_start_one_thread_keep_the_other_and_ask_it_again_when_a_slot_frees() -> None:
    from app.apps.rpg.foundation.state.reducer import ChangeRejected
    from app.apps.rpg.rules.arc import growth

    document = _side(_begun())  # one side slot taken, one free
    for quest_id, title in (("gm:c:story-a", "The Lost Bell"), ("gm:c:story-b", "The Mill Fire")):
        document = _story_done(document, quest_id, title)
    ended = [c.QuestStatusChanged(quest_id=quest_id, status="completed") for quest_id in ("gm:c:story-a", "gm:c:story-b")]
    asked = growth.stories_ended(_sim(document), ended, revision=1, now=600)
    assert [(type(change), change.job) for change in asked] == [(c.ArcJobWanted, "grow")] * 2
    first_id, second_id = (change.thread_id for change in asked)
    document = _apply(document, asked)

    first = growth.fold_grow(document, _grow(first_id, "The Bell's Debt"))
    assert not first.refused and isinstance(first.changes[0], c.ArcStarted)
    document = _apply(document, first.changes)
    second = growth.fold_grow(document, _grow(second_id, "Ash on the Wheel"))
    assert [type(change) for change in second.changes] == [c.ArcCandidateKept]
    document = _apply(document, second.changes)
    assert threads.side_slots_free(_sim(document)) == 0
    assert [row["quest_id"] for row in threads.candidates(_sim(document))] == ["gm:c:story-b"]
    assert growth.candidate_asked(_sim(document), revision=2, now=700) == []  # no slot yet

    with pytest.raises(ChangeRejected, match="beside the main one"):  # the reducer holds the limit too
        _apply(document, [c.ArcStarted(thread_id="side-3", source="grown", thread={"throughline": {"title": "X"}})])

    document = _apply(document, [c.ArcFaded(thread_id="side-1", reason="neglected")])
    again = growth.candidate_asked(_sim(document), revision=2, now=700)
    assert [type(change) for change in again] == [c.ArcCandidateDropped, c.ArcJobWanted]
    assert again[1].thread_id == second_id and again[1].quest_id == "gm:c:story-b"


def test_two_stories_whose_slugs_agree_grow_into_two_threads() -> None:
    from app.apps.rpg.rules.arc.growth import _threads_slug

    long = "gm:c:" + "the-bell-" * 10
    assert _threads_slug(long + "a") != _threads_slug(long + "b")
    assert _threads_slug("gm:c:the.bell") != _threads_slug("gm:c:the-bell")


def test_the_force_met_again_stays_off_the_card_until_the_force_is_revealed() -> None:
    document = _begun()
    document = _apply(document, [
        c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link"),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": MALREC,
                                                    "name": "Archon Malrec", "line": "He smiles at the hero."}),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": ORIK,
                                                    "name": "Orik Stonewake", "line": "Orik keeps the books."})])
    people = [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    assert people == [ORIK]
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    people = [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    assert people == [MALREC, ORIK]


def test_an_authors_force_keeps_its_hidden_aims_and_no_dead_hidden_flag() -> None:
    canon = {"npcs": [{"id": MALREC}], "quests": [], "fact_effects": []}
    checked = checked_main_story({**MAIN_STORY, "epic_facts": [],
                                  "force": {"id": MALREC, "aims": "Rule", "hidden_aims": "Open the Gate alone"}}, canon)
    assert checked["force"] == {"id": MALREC, "kind": "person", "aims": "Rule", "hidden_aims": "Open the Gate alone"}


def test_a_group_force_s_leader_met_again_stays_off_the_card_until_the_force_is_revealed() -> None:
    document = _document()
    _sim(document)["world_model"]["groups"] = {"faction:tithe": {"name": "Tithe Court", "leader": MALREC}}
    story_of_court = {**MAIN_STORY, "force": {"id": "faction:tithe", "kind": "group"}}
    document = _apply(document, begin_main_story(_sim(document), main_story=story_of_court, premise="", revision=0))
    document = _apply(document, [
        c.ArcRevealed(thread_id=MAIN_THREAD, part="link", link="A link"),
        c.ArcRecorded(thread_id=MAIN_THREAD, entry={"kind": "person", "act": 2, "person": MALREC,
                                                    "name": "Archon Malrec", "line": "He smiles at the hero."})])
    assert not [entry for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"]
    document = _apply(document, [c.ArcRevealed(thread_id=MAIN_THREAD, part="force")])
    assert [entry["person"] for entry in stories_view(_sim(document))[0]["record"] if entry["kind"] == "person"] == [MALREC]


def test_an_act_whose_way_talks_to_a_person_it_makes_folds_and_one_with_no_home_is_refused() -> None:
    document = _begun()
    clerk = {"key": "clerk", "name": "Tamsin Reed", "description": "The mill's night clerk.", "role": "clerk",
             "location_id": VILLAGE}
    package = _act(1, "personal", people=[clerk])
    package["stages"][1]["ways"] = [{"label": "Ask the clerk", "conditions": [{"kind": "talk", "subject": "clerk"}],
                                     "sets": [{"fact": "tracks", "value": True}]}]
    _fold(document, 1, package)
    homeless = _act(1, "personal", people=[{**clerk, "location_id": ""}])
    homeless["stages"][1]["ways"] = package["stages"][1]["ways"]
    assert "place" in _refused(document, 1, homeless)


def test_a_link_revealed_only_at_the_reveal_stage_may_tell_the_truth_and_one_revealed_earlier_may_not() -> None:
    document = _begun()
    at_reveal = _act(1, "personal", reveal_stage=1, link=TRUTHS[0])
    at_reveal["stages"][0]["ways"][0]["told"] = "Orik shrugs and pours."
    at_reveal["stages"][1]["ways"][0].update(told=TRUTHS[0], reveals=["link"])
    _fold(document, 1, at_reveal)
    early = _act(1, "personal", reveal_stage=1, link=TRUTHS[0])
    early["stages"][1]["ways"][0]["told"] = TRUTHS[0]
    early["stages"][0]["ways"][0].update(told="Orik shrugs and pours.", reveals=["link"])
    assert "before its reveal" in _refused(document, 1, early)


def test_both_act_writers_are_shown_whom_they_may_send_the_hero_to(monkeypatch) -> None:
    from app.apps.rpg.narration.game_master import arc_call

    asked: list[dict] = []
    monkeypatch.setattr(arc_call, "_ask", lambda template, document, data, **kwargs: asked.append(data) or {})
    monkeypatch.setattr(arc_call, "_record", lambda *args, **kwargs: 1)
    document = _begun()
    arc_call.write_act("s", document, MAIN_THREAD, _main(document)["wanted"]["act"]["revision"])
    begun = _apply(_document(), begin_main_story(_sim(_document()), main_story=None, premise="A thief's redemption",
                                                 revision=0))
    arc_call.write_start("s", begun, MAIN_THREAD, _main(begun)["wanted"]["start"]["revision"])
    assert len(asked) == 2
    for data in asked:
        assert data["GIVERS"][LIORA]["name"] and all(set(row) == {"name", "met"} for row in data["GIVERS"].values())


def test_a_refused_act_s_reason_is_told_to_the_next_try_until_an_act_is_written(monkeypatch) -> None:
    """The 2026-12-09 finale gate: a refused act was asked again blind, and the writer made the same mistake three
    times. The stall keeps the checks' reason; the next try's THREAD says it; a written act clears it."""
    from app.apps.rpg.narration.game_master import arc_call

    document = _begun()
    bad = _act(1, "personal")
    bad["endings"] = []  # a story has 1 to 4 endings
    revision = _main(document)["wanted"]["act"]["revision"]
    folded = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision, "package": bad})
    [stall] = folded.changes
    assert isinstance(stall, c.ArcStalled) and "endings" in stall.refused
    document = _apply(document, folded.changes)
    assert _main(document)["refused"] == stall.refused
    asked: list[dict] = []
    monkeypatch.setattr(arc_call, "_ask", lambda template, document, data, **kwargs: asked.append(data) or {})
    monkeypatch.setattr(arc_call, "_record", lambda *args, **kwargs: 1)
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert asked[0]["THREAD"]["last_refused"] == stall.refused
    again = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision,
                                     "package": {**_act(1, "personal"), "stages": []}})
    kept = _main(_apply(document, again.changes))["refused"].split(" | ")
    assert len(kept) == 2 and kept[0] == stall.refused  # the earlier reason stays, the latest last
    from app.apps.rpg.rules.arc import clock

    # A quoted title with the joiner in it stays one reason.
    [piped] = clock.stalled(_sim(document), {"id": MAIN_THREAD}, refused="'Salt | Ash' clashes with an entry")
    assert piped.refused == "'Salt / Ash' clashes with an entry"
    failed = acts.fold_act(document, {"thread_id": MAIN_THREAD, "act": 1, "revision": revision, "failed": True})
    assert _main(_apply(document, failed.changes))["refused"] == stall.refused  # a failed call keeps the reasons
    ended = _apply(document, [c.ArcEnded(thread_id=MAIN_THREAD, outcome="lost", ending="It came to nothing.")])
    assert "refused" not in _main(ended)  # an ended thread is written no more
    document, _ = _fold(document, 1, _act(1, "personal"))
    assert "refused" not in _main(document)
    asked.clear()
    arc_call.write_act("s", document, MAIN_THREAD, revision)
    assert all("last_refused" not in data.get("THREAD", {}) for data in asked)
