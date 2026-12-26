"""Talk around the hero (docs/rpg/design/ambient-talk.md, build step 1): conversations planned by code and committed in
the turn, within the hero's earshot, with what the hero learns heard there and then."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import HEARD_KEPT, RECENT_KEPT, reduce
from app.apps.rpg.rules import ambient_talk as talk, ambient_talk_topics as topics
from app.apps.rpg.rules.party import voice
from app.apps.rpg.rules.settings import DEFAULTS, preset, settings
from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION, upcast_campaign_document

from tests.unit.rpg.test_story_quests import LIORA, ORIK, _apply, _document, _sim

HERE = "location:aurelia:arrival-grove"
GUILD = "location:aurelia:wayfarer-guild"
REVISION = 7


@pytest.fixture(autouse=True)
def _always(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every turn's roll passes, unless a test asks for the setting's own chance."""
    monkeypatch.setattr(talk, "_chance", lambda simulation: 100)


def _room(*, ambient: str = "normal", talk_value: str = "room", people: tuple[str, ...] = (LIORA, ORIK)) -> dict:
    document = _document()
    simulation = _sim(document)
    simulation["world_model"]["locations"][HERE]["talk"] = talk_value
    for npc in people:
        simulation["world_model"]["npcs"][npc]["location_id"] = HERE
        simulation["npc_index"].setdefault(npc, {})["location_id"] = HERE
    simulation.setdefault("campaign_rules", {})["settings"] = {"ambient_talk": ambient}
    return document


def _step(document: dict, changes: list | None = None, *, revision: int = REVISION, player: bool = True) -> list:
    made, said = talk.conversations(_sim(document), changes or [], revision=revision, player=player)
    assert said == []  # the scene is the hero's: a conversation says nothing to it
    return made


def _heard(made: list) -> c.ConversationHeard:
    return next(change for change in made if isinstance(change, c.ConversationHeard))


def _at(document: dict, minute: int) -> dict:
    _sim(document)["environment"]["absolute_minutes"] = minute
    return document


# -- earshot -------------------------------------------------------------------------------------------------------

def test_earshot_is_read_from_the_place_and_its_author_can_set_it() -> None:
    simulation = _sim(_document())
    assert talk.earshot(simulation, GUILD) == "room"  # a building is one drawn room
    assert talk.earshot(simulation, "location:aurelia:starfall-village") == "party"  # a town's open ground
    assert talk.earshot(simulation, HERE) == "party"  # a grove: a site, not a camp
    simulation["world_model"]["locations"][HERE]["land"]["site"] = "camp"
    assert talk.earshot(simulation, HERE) == "room"
    # A city's venue is kept as a site in its district: a building all the same.
    simulation["world_model"]["locations"][HERE]["land"].update(site="landmark", settlement="region:sump-levels")
    assert talk.earshot(simulation, HERE) == "room"
    simulation["world_model"]["locations"][HERE]["talk"] = "none"
    assert talk.earshot(simulation, HERE) == "none"
    simulation["world_model"]["locations"][HERE].pop("land")
    simulation["world_model"]["locations"][HERE].pop("talk")
    assert talk.earshot(simulation, HERE) == "party"  # a place with no kind


def test_at_a_party_place_only_companions_talk_and_at_none_no_one() -> None:
    assert _step(_room(talk_value="party")) == []  # two locals, out of the hero's earshot
    assert _step(_room(talk_value="none")) == []


# -- a conversation and what the hero hears ------------------------------------------------------------------------

def test_a_hook_overheard_is_shared_notes_a_lead_and_its_thread_states_what_was_learned() -> None:
    made = _step(_room())
    heard = _heard(made)
    plan = heard.plan
    assert heard.conversation_id == f"talk:{REVISION}:{HERE}" and heard.place_id == HERE
    assert plan["kind"] == "hook" and plan["lead_speaker"] == LIORA and plan["speakers"] == [LIORA, ORIK]
    assert plan["must_say"] == {"speaker": LIORA, "text": "The ferry stopped running last spring.", "purpose": "learn"}
    assert "The ferry stopped running last spring." in plan["gist"] and plan["gist"].startswith("Liora Fen tells")
    assert set(plan["may_say"]) == {LIORA, ORIK}  # each speaker's own list
    assert [change.type for change in made] == ["conversation_heard", "knowledge_shared", "lead_noted"]
    assert plan["lead"] == made[2].lead_id and plan["gave"] is True
    after = _apply(_document(), [])  # an unrelated document is untouched
    assert "ambient_talk" not in after["simulation_state"] or not after["simulation_state"]["ambient_talk"].get("open")


def test_a_hook_whose_lead_is_refused_is_still_known_and_shows_no_lead() -> None:
    document = _apply(_room(), [c.LeadNoted(lead_id="lead:1:x", npc_id=ORIK, topic="goal:x", minute=500)])
    made = _step(document)  # a lead already pending: none other is noted
    assert [change.type for change in made] == ["conversation_heard", "knowledge_shared"]
    assert _heard(made).plan["lead"] == ""


def test_the_record_is_kept_in_heard_and_the_thread_in_open() -> None:
    document = _room()
    after = _apply(document, _step(document))
    section = talk.section(_sim(after))
    record = section["heard"][-1]
    assert record["id"] == f"talk:{REVISION}:{HERE}" and record["about"] == "ferry" and record["lead"]
    assert "may_say" not in record and "must_say" not in record  # the lists stay with the open thread
    assert f"talk:{REVISION}:{HERE}" in section["open"] and section["last"][HERE] == 540
    assert talk.listed(_sim(after), record["id"])


def test_nothing_is_overheard_again_once_known_and_small_talk_teaches_nothing() -> None:
    document = _room()
    first = _apply(document, _step(document))
    _at(first, 540 + talk.CONVERSATION_MINUTES)
    made = _step(first, revision=REVISION + 1)
    plan = _heard(made).plan
    assert plan["kind"] != "hook"  # the ferry is known now
    assert plan["must_say"]["purpose"] == "topic" and plan["learns"] == []
    assert not [change for change in made if isinstance(change, (c.KnowledgeShared, c.WordHeard, c.FactLearned))]


def test_news_needs_a_local_and_is_heard_as_overheard() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    from app.apps.rpg.rules.word import records as R

    # word told in the settlement the grove shares, the nearest (news-and-reputation.md, 6 and 10)
    word, _ = R.told(simulation, "toll", "The toll doubled.", ["location:aurelia:starfall-village"], source="rumour",
                     hero_hears=False)
    document = _apply(document, word)
    made = _step(document)
    plan = _heard(made).plan
    assert plan["kind"] == "news" and plan["learns"][0]["id"] == "toll"
    assert "toll" in plan["learns"][0]["text"].lower()
    assert [(change.word_id, change.how) for change in made if isinstance(change, c.WordHeard)] == [
        ("toll", "overheard")]


def test_news_is_not_told_to_the_one_it_is_about() -> None:
    from app.apps.rpg.rules.word import records as R

    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    speakers = list(_heard(_step(document)).plan["speakers"])
    for about in speakers:
        told = _room()
        _sim(told)["world_model"]["knowledge"] = []
        word, _ = R.told(_sim(told), "plan", "A plan is under way.", ["location:aurelia:starfall-village"],
                         source="rumour", hero_hears=False)
        told = _apply(told, word)
        _sim(told)["word"]["words"]["plan"]["subjects"] = [about]
        assert not [row for row in _step(told) if isinstance(row, c.WordHeard)]


def test_overheard_word_keeps_where_it_happened() -> None:
    """The line the hero keeps is the telling the speakers were given: the word's own place, not the talk's."""
    from app.apps.rpg.rules.word import records as R

    village = "location:aurelia:starfall-village"
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    row = R.word_row(word_id="death:gate", act="died", day=0, minute=500, source="seen", subjects=["a ferryman"],
                     place=village, settlement=village, base_weight=2)
    sent, due = R.releases(simulation, row, [village], day=0, weight=2, named=True, minute=500)
    document = _apply(document, [R.made(row, sent, due=due)])
    made = _step(document)
    plan = _heard(made).plan
    assert plan["kind"] == "news"
    heard = [change for change in made if isinstance(change, c.WordHeard)]
    assert [change.word_id for change in heard] == ["death:gate"]
    assert heard[0].line == plan["learns"][0]["text"]
    assert "grove" not in heard[0].line.lower()


# -- when ----------------------------------------------------------------------------------------------------------

def test_one_conversation_an_hour_at_a_place_by_game_minutes_and_three_open_at_most() -> None:
    document = _room()
    document = _apply(document, _step(document))
    assert _step(_at(document, 540 + talk.CONVERSATION_MINUTES - 1), revision=8) == []
    for revision, hour in ((8, 1), (9, 2)):
        _at(document, 540 + hour * talk.CONVERSATION_MINUTES)
        document = _apply(document, _step(document, revision=revision))
    assert len(talk.open_threads(_sim(document))) == 3
    _at(document, 540 + 3 * talk.CONVERSATION_MINUTES - 1)
    assert not [change for change in _step(document, revision=10) if isinstance(change, c.ConversationHeard)]


def test_threads_close_when_the_hero_leaves_or_they_lapse() -> None:
    document = _apply(_room(), _step(_room()))
    lapsed = _step(_at(copy.deepcopy(document), 540 + talk.OPEN_MINUTES), revision=9)
    assert c.ConversationClosed(conversation_id=f"talk:{REVISION}:{HERE}", reason="lapsed") in lapsed
    _sim(document)["player_state"]["location_id"] = GUILD
    left = _step(document, revision=9)
    assert left[0] == c.ConversationClosed(conversation_id=f"talk:{REVISION}:{HERE}", reason="left")
    closed = _apply(document, left[:1])
    assert talk.open_threads(_sim(closed)) == {}
    assert talk.listed(_sim(closed), f"talk:{REVISION}:{HERE}")  # still in heard: it gave the hero something


def test_no_conversation_in_a_world_tick_a_fight_on_banters_occasion_or_with_the_setting_off(
        monkeypatch: pytest.MonkeyPatch) -> None:
    assert _step(_room(), player=False) == []
    fighting = _room()
    _sim(fighting)["combat_state"] = {"active": True}
    assert _step(fighting) == []
    assert _step(_room(), [c.RestTaken(location_id=HERE)]) == []
    assert voice.occasion([c.RestTaken(location_id=HERE)])
    monkeypatch.setattr(talk, "_chance", lambda simulation: 0)
    assert _step(_room()) == []


def test_the_setting_chance_is_rolled_seeded_by_place_and_minute() -> None:
    document = _room(ambient="normal")
    simulation = _sim(document)
    assert settings(simulation)["ambient_talk"] == "normal"
    from app.apps.rpg.rules.settings import amount

    assert amount(simulation, "ambient_talk") == 50
    rolls = [talk.roll_for(simulation, minute, f"talk:{HERE}", HERE).randrange(100) for minute in range(540, 600)]
    assert rolls == [talk.roll_for(simulation, minute, f"talk:{HERE}", HERE).randrange(100)
                     for minute in range(540, 600)]


# -- who -----------------------------------------------------------------------------------------------------------

def test_the_heros_addressee_the_hidden_and_a_foe_never_talk() -> None:
    assert _step(_room(), [c.DialogueExchanged(npc_id=ORIK, name="Orik")]) == []
    hidden = _room()
    _sim(hidden)["world_model"]["npcs"][ORIK]["hidden"] = True
    assert _step(hidden) == []
    foe = _room()
    _sim(foe).setdefault("people_memory", {})[ORIK] = [{"memory_id": "m", "kind": "saw", "event": "attacked",
                                                         "subject": "hero", "text": "The hero attacked me."}]
    assert _step(foe) == []


def test_a_topic_about_another_person_present_who_isnt_speaking_is_not_chosen() -> None:
    document = _room(people=(LIORA, ORIK, "npc:brindle-gearwing"))
    simulation = _sim(document)
    simulation["world_model"]["knowledge"][0]["facts"][0]["concerns"] = ["npc:brindle-gearwing"]
    made = _step(document)
    plan = _heard(made).plan
    assert plan["kind"] != "hook" or "npc:brindle-gearwing" in plan["speakers"]


def test_the_same_turn_makes_the_same_conversation() -> None:
    assert _step(_room()) == _step(_room())


# -- what about ----------------------------------------------------------------------------------------------------

def test_a_kind_passed_over_three_times_goes_first_and_a_kind_with_no_topic_is_not_counted() -> None:
    assert talk._ordered_kinds(["hook", "worry", "small_talk"], {"worry": 3}) == ["worry", "hook", "small_talk"]
    assert talk._ordered_kinds(["hook", "small_talk"], {"worry": 9}) == ["hook", "small_talk"]
    heard = _heard(_step(_room()))
    assert heard.passed["hook"] == 0 and heard.passed["small_talk"] == 1
    assert "news" not in heard.passed  # it had no topic: neither counted nor reset


def test_a_quest_is_a_pointer_never_an_offer_and_an_offered_one_is_no_topic() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    simulation["world_model"]["quests"] = {"q:ledger": {"quest_id": "q:ledger", "title": "The toll-keeper's ledger",
                                                        "objective": "Bring the ledger to the reeve.",
                                                        "giver_id": ORIK, "status": "available", "locations": [HERE]}}
    plan = _heard(_step(document)).plan
    assert plan["kind"] == "quest" and plan["pointer"] == "q:ledger" and plan["lead_speaker"] == ORIK
    assert not [change for change in _step(document) if isinstance(change, c.QuestOffered)]
    simulation["quest_state"]["quests"] = [{"quest_id": "q:ledger", "title": "The toll-keeper's ledger",
                                            "status": "available", "giver_id": ORIK, "offered_by": ORIK}]
    assert not talk.pointer_live(simulation, ORIK, "q:ledger")
    simulation["world_model"]["quests"]["q:ledger"]["title"] = "Twenty silver for the ledger"
    simulation["quest_state"]["quests"] = []
    assert _heard(_step(document)).plan["kind"] != "quest"  # a title that names an amount is not talked of


def test_a_worry_points_at_work_only_through_a_recorded_link() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    plan = _heard(_step(document)).plan
    assert plan["kind"] == "worry" and plan["about"] == "goal:find-brother" and plan["pointer"] == ""
    simulation["world_model"]["quests"] = {"gm:brother": {"quest_id": "gm:brother", "title": "Find the brother",
                                                          "giver_id": LIORA, "status": "available"}}
    simulation["quest_state"]["quests"] = [{"quest_id": "gm:brother", "title": "Find the brother", "status": "available",
                                            "giver_id": LIORA, "lead_topic": "goal:find-brother"}]
    plans = [_heard(_step(document)).plan]
    worry = next(plan for plan in plans if plan["kind"] in {"worry", "quest"})
    assert worry["pointer"] == "gm:brother"


def test_no_topic_of_any_kind_says_a_secret_someone_keeps() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    worry = _heard(_step(document)).plan
    assert worry["kind"] == "worry"
    simulation["world_model"]["npcs"][ORIK]["secret"] = worry["must_say"]["text"]  # what the worry says is a secret
    made = _step(document)
    assert all(change.plan.get("about") != worry["about"] for change in made if isinstance(change, c.ConversationHeard))


def test_a_turns_report_carries_who_talked_of_what_never_the_lists() -> None:
    from app.apps.rpg.rules.quest.story import public_change

    heard = _heard(_step(_room()))
    shown = public_change(heard).plan
    assert {"speakers", "lead_speaker", "kind", "gist"} <= set(shown)
    assert not {"must_say", "may_say", "learns", "about", "pointer"} & set(shown)
    assert heard.plan["may_say"]  # the committed change keeps them


def test_tellable_memories_exclude_an_assault_crime_charged_and_what_was_said_in_talk() -> None:
    won = {"kind": "saw", "event": "won_a_fight", "text": "I saw the hero win a fight against the Red Hand."}
    assert talk.tellable(won) and not talk.tellable({**won, "assault": True})
    assert not talk.tellable({"kind": "confided", "event": "", "text": "x"})
    assert not talk.tellable({"kind": "saw", "event": "forced_a_lock", "text": "x"})


def test_peoples_memory_marks_the_win_of_a_fight_crime_charged_with_no_law_as_an_assault() -> None:
    from app.apps.rpg.rules.people_memory import _assault

    fight = {"active": False, "ended_reason": "enemy_side_defeated", "charged": True}
    assert _assault([c.CombatAdvanced(combat_state=fight)])
    assert not _assault([c.CombatAdvanced(combat_state={**fight, "law": "law:watch"})])  # resisting the watch
    assert not _assault([c.CombatAdvanced(combat_state={**fight, "charged": False})])
    noted = c.MemoryNoted(npc_id=ORIK, memory_id="m:1", kind="saw", subject="hero", event="won_a_fight",
                          text="I saw the hero win a fight against Bren.", assault=True)
    row = reduce(_document(), [noted])[0]["simulation_state"]["people_memory"][ORIK][-1]
    assert row["assault"] is True
    plain = reduce(_document(), [noted.model_copy(update={"assault": False})])[0]
    assert "assault" not in plain["simulation_state"]["people_memory"][ORIK][-1]  # no stored memory reshaped


def test_the_hero_talked_of_from_a_tellable_memory() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    simulation["world_model"]["routines"] = []
    simulation.setdefault("people_memory", {})[ORIK] = [
        {"memory_id": "m:1", "kind": "saw", "event": "won_a_fight", "subject": "hero", "day": 0,
         "text": "I saw the hero win a fight against the Red Hand."}]
    plan = _heard(_step(document)).plan
    assert plan["kind"] == "the_hero" and plan["lead_speaker"] == ORIK
    assert "the hero won a fight against the Red Hand" in plan["must_say"]["text"] and plan["learns"] == []


def test_the_one_the_hero_beat_is_not_talked_of_in_their_hearing() -> None:
    document = _room()
    simulation = _sim(document)
    simulation["world_model"]["knowledge"] = []
    simulation["world_model"]["routines"] = []
    foe = next(npc for npc in simulation["world_model"]["npcs"] if npc not in {LIORA, ORIK})
    name = simulation["world_model"]["npcs"][foe]["name"]
    simulation.setdefault("people_memory", {})[ORIK] = [
        {"memory_id": "m:1", "kind": "saw", "event": "won_a_fight", "subject": "hero", "day": 0,
         "text": f"I saw the hero win a fight against {name}."}]
    assert talk.named_in(simulation["world_model"], f"the hero won a fight against {name}") == {foe}
    simulation["world_model"]["npcs"][foe]["location_id"] = HERE
    simulation["npc_index"].setdefault(foe, {})["location_id"] = HERE
    for change in _step(document):
        if isinstance(change, c.ConversationHeard) and change.plan.get("kind") == "the_hero":
            assert foe in change.plan["speakers"]  # only where the one beaten has a say


# -- banter --------------------------------------------------------------------------------------------------------

def test_banter_becomes_a_pair_thread_outside_the_hours_cap() -> None:
    document = _room()
    banter = c.PartyReacted(npc_id=LIORA, with_id=ORIK, about="talking among themselves as you rest")
    made = _step(document, [banter, c.RestTaken(location_id=HERE)])
    heard = _heard(made)
    assert heard.banter and heard.plan["kind"] == "pair" and set(heard.plan["speakers"]) == {LIORA, ORIK}
    after = _apply(document, made)
    section = talk.section(_sim(after))
    assert HERE not in section.get("last", {}) and HERE not in section.get("passed", {})


def test_banter_pushes_out_the_earliest_of_three_open_threads() -> None:
    document = _room()
    for revision, hour in ((7, 0), (8, 1), (9, 2)):
        _at(document, 540 + hour * talk.CONVERSATION_MINUTES)
        document = _apply(document, _step(document, revision=revision))
    banter = c.PartyReacted(npc_id=LIORA, with_id=ORIK, about="at the end of the journey")
    made = _step(document, [banter], revision=10)
    assert made[0] == c.ConversationClosed(conversation_id=f"talk:7:{HERE}", reason="pushed")


# -- records, the setting and the upgrade --------------------------------------------------------------------------

def test_heard_and_recent_are_bounded_lists_oldest_dropped() -> None:
    document = _document()
    for index in range(HEARD_KEPT + 1):
        heard = c.ConversationHeard(conversation_id=f"talk:{index}:p", place_id="p", minute=index,
                                    plan={"kind": "hook", "gave": True})
        document = _apply(document, [heard, c.ConversationClosed(conversation_id=f"talk:{index}:p")])
    for index in range(RECENT_KEPT + 1):
        heard = c.ConversationHeard(conversation_id=f"talk:x{index}:p", place_id="p", minute=1000 + index,
                                    plan={"kind": "small_talk", "gave": False})
        document = _apply(document, [heard, c.ConversationClosed(conversation_id=f"talk:x{index}:p")])
    section = talk.section(_sim(document))
    assert len(section["heard"]) == HEARD_KEPT and section["heard"][0]["id"] == "talk:1:p"
    assert len(section["recent"]) == RECENT_KEPT and section["recent"][0]["id"] == "talk:x1:p"
    assert [row["id"] for row in section["heard"][:2]] == ["talk:1:p", "talk:2:p"]  # list order, not key order


def test_the_setting_is_off_by_default_and_normal_for_a_new_game() -> None:
    assert DEFAULTS["ambient_talk"] == "off"
    assert preset(new_game=True)["ambient_talk"] == "normal" and preset()["ambient_talk"] == "off"


def test_the_upgrade_adds_an_empty_section_and_writes_no_setting() -> None:
    document = _document()
    simulation = _sim(document)
    simulation.pop("ambient_talk", None)
    simulation["campaign_rules"] = {"settings": {"weather": "off"}}
    document["manifest"]["schema_version"] = 50
    upgraded = upcast_campaign_document(document)
    assert upgraded["manifest"]["schema_version"] == CURRENT_SCHEMA_VERSION == 82
    assert upgraded["simulation_state"]["ambient_talk"] == {"open": {}, "heard": [], "recent": [], "said": {},
                                                            "passed": {}, "last": {}}
    assert upgraded["simulation_state"]["campaign_rules"]["settings"] == {"weather": "off"}
    assert settings(upgraded["simulation_state"])["ambient_talk"] == "off"


# -- what the rail and the journal show (sections 4 and 5) ---------------------------------------------------------

def test_the_strip_shows_the_open_threads_here_with_their_marks_and_never_the_lists() -> None:
    document = _room()
    made = _step(document)
    after = _apply(document, made)
    simulation = _sim(after)
    threads = talk.threads_here(simulation)
    assert [thread["id"] for thread in threads] == [f"talk:{REVISION}:{HERE}"]
    thread = threads[0]
    assert thread["speakers"] == [{"id": LIORA, "name": "Liora Fen"}, {"id": ORIK, "name": thread["speakers"][1]["name"]}]
    assert thread["lead"] == "pending" and thread["work"] is False and thread["learns"] is True
    assert "may_say" not in thread and "must_say" not in thread
    assert talk.shown(simulation) is True
    simulation["campaign_rules"]["settings"] = {"ambient_talk": "off", "banter": "off"}
    assert talk.shown(simulation) is False
    simulation["campaign_rules"]["settings"] = {"ambient_talk": "off", "banter": "normal"}
    assert talk.shown(simulation) is True  # either setting shows it (section 7)


def test_the_journal_lists_what_gave_the_hero_something_first_newest_first() -> None:
    document = _room()
    after = _apply(document, _step(document))
    simulation = _sim(after)
    section = simulation["ambient_talk"]
    section["recent"] = [{"id": "talk:3:x", "place": HERE, "minute": 5, "speakers": [LIORA, ORIK], "lead_speaker": LIORA,
                          "kind": "small_talk", "gist": "Weather."}]
    listed = talk.overheard(simulation)
    assert [(row["id"], row["gave"]) for row in listed] == [(f"talk:{REVISION}:{HERE}", True), ("talk:3:x", False)]
    assert talk.threads_here(simulation)[0]["id"] == f"talk:{REVISION}:{HERE}"
    section["open"] = {}
    assert talk.threads_here(simulation) == []  # a closed thread leaves the strip; the journal keeps it
    assert [row["id"] for row in talk.overheard(simulation)][0] == f"talk:{REVISION}:{HERE}"


def test_a_pointer_marks_work_only_while_its_quest_is_still_offerable(monkeypatch: pytest.MonkeyPatch) -> None:
    simulation = _sim(_room())
    record = {"id": "talk:1:x", "speakers": [LIORA, ORIK], "lead_speaker": LIORA, "pointer": "quest:a"}
    monkeypatch.setattr(topics, "offerable_ids", lambda _simulation, npc: ["quest:a"] if npc == LIORA else [])
    assert talk.marks(simulation, record) == {"work": True, "lead": ""}
    monkeypatch.setattr(topics, "offerable_ids", lambda _simulation, npc: [])
    assert talk.marks(simulation, record) == {"work": False, "lead": ""}  # offered, taken or gone: the mark is gone


# -- joining in (section 6) ----------------------------------------------------------------------------------------

def _joined_room() -> tuple[dict, str]:
    document = _room()
    after = _apply(document, _step(document))
    return after, f"talk:{REVISION}:{HERE}"


def test_joining_is_checked_when_the_turn_runs() -> None:
    document, thread = _joined_room()
    simulation = _sim(document)
    assert talk.joinable(simulation, thread, LIORA) == ""
    assert talk.joinable(simulation, thread, ORIK) == ""
    assert talk.joinable(simulation, "talk:1:nowhere", LIORA) == "That conversation is over."
    assert "not part of" in talk.joinable(simulation, thread, "npc:someone-else")
    simulation["combat_state"] = {"active": True}
    assert "fight" in talk.joinable(simulation, thread, LIORA)
    simulation["combat_state"] = {}
    simulation["world_model"]["npcs"][ORIK]["location_id"] = GUILD
    simulation["npc_index"][ORIK]["location_id"] = GUILD
    assert "no longer there" in talk.joinable(simulation, thread, LIORA)  # a speaker left


def test_each_speaker_is_told_their_own_and_what_was_heard_apart() -> None:
    document, thread = _joined_room()
    simulation = _sim(document)
    must = "The ferry stopped running last spring."
    to_lead = talk.joining(simulation, thread, LIORA)
    assert to_lead["their_own"][0] == must and to_lead["heard_here"] == []  # the lead's own topic
    assert to_lead["also"]["speaker_id"] == ORIK and must not in to_lead["also"]["their_own"]
    assert to_lead["also"]["heard_here"] == [{"said_by": "Liora Fen", "text": must}]  # the fact stays the lead's
    to_other = talk.joining(simulation, thread, ORIK,
                            lines=[{"speaker": LIORA, "text": "Not since spring."}, {"speaker": ORIK, "text": "Aye."}])
    assert must not in to_other["their_own"]
    assert to_other["heard_here"] == [{"said_by": "Liora Fen", "text": must},
                                      {"said_by": "Liora Fen", "text": "Not since spring."}]
    assert to_other["about"] and to_other["conversation_id"] == thread


def test_what_is_said_of_the_hero_is_talked_of_as_hearsay() -> None:
    """The hero's reputation where the locals live (ambient-talk.md, 3, the_hero; news-and-reputation.md, 7): one topic
    a settlement, its key moving with the reading, told as what is said, never as seen."""
    from app.apps.rpg.rules.word import records as R
    from app.apps.rpg.foundation.state import word_book as S

    village = "location:aurelia:starfall-village"
    document = _room()
    simulation = _sim(document)
    here = talk.PeopleHere(place=HERE, minute=540, pool=[LIORA, ORIK], present={LIORA, ORIK}, locals=[LIORA, ORIK],
                      companions=[])
    assert talk.reputation_topics(simulation, here) == []  # no one has heard of them yet
    row = R.word_row(word_id="fight:rep", act="defeated", day=0, minute=500, source="seen", actor=S.HERO,
                     subjects=["wolf"], place=village, settlement=village, base_weight=3, witnesses=[ORIK])
    sent, due = R.releases(simulation, row, [village], day=0, weight=3, named=True, minute=500)
    document = _apply(document, [R.made(row, sent, due=due)])
    topics = talk.reputation_topics(_sim(document), here)
    assert len(topics) == 1 and topics[0].kind == "the_hero" and topics[0].holder == LIORA
    assert topics[0].key.startswith(f"reputation:{village}:") and "the hero" in topics[0].must_say.lower()
    gist = talk._gist(topics[0], {LIORA: "Liora", ORIK: "Orik"}, LIORA, ORIK)
    assert gist.startswith("Liora tells Orik what people say of the hero: ")
    assert "wolf" in topics[0].subjects  # whom its words are about: never talked of in their hearing
    assert topics[0].row["standing"] in talk._lists(_sim(document), topics[0], LIORA, ORIK)[ORIK]


# -- the merged-features review (2026-12-17) -------------------------------------------------------------------------

def test_a_child_speaks_only_in_small_talk_and_no_topic_is_about_one() -> None:
    """Q-434: once family makes children, a child is a speaker only in small talk, and never the subject of talk."""
    from app.apps.rpg.foundation.state import kinship as K

    document = _room()
    _sim(document)["world_model"]["npcs"][ORIK]["age_band"] = "child"
    assert K.is_minor(_sim(document), ORIK)
    assert _heard(_step(document)).plan["kind"] == "small_talk"


def test_a_fresh_topic_of_any_kind_comes_before_one_spoken_of_this_week() -> None:
    """Q-435: not repeated at a place within 7 days while anything fresh is there to talk of."""
    document = _room()
    start = int(_sim(document)["environment"]["absolute_minutes"])
    keys = []
    for hour in range(5):
        document = _at(document, start + hour * 60)
        made = _step(document, revision=REVISION + hour)  # one turn each, its own thread
        keys.append(_heard(made).topic_key)
        document = _apply(document, made)
    assert len(set(keys)) == len(keys), keys


def test_a_lapsed_thread_is_over_though_no_turn_closed_it() -> None:
    """Section 6: time passed in world ticks closes nothing; a thread past its hours is neither shown nor joined."""
    document, thread = _joined_room()
    minute = int(_sim(document)["environment"]["absolute_minutes"])
    document = _at(document, minute + talk.OPEN_MINUTES)
    assert talk.joinable(_sim(document), thread, LIORA) == "That conversation is over."
    assert talk.threads_here(_sim(document)) == []


def test_no_one_taken_in_and_no_new_talk_while_the_hero_joins_one() -> None:
    escorted = _room()
    _sim(escorted).setdefault("law", {})["escort"] = {"npc_id": ORIK}
    assert _step(escorted) == []  # Orik walks with the hero under escort: held, not a speaker
    assert _step(_room(), [c.ConversationJoined(conversation_id="talk:1:x")]) == []
