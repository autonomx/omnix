"""A person's line is shown as the model writes it, and its prompt carries no secret (roadmap §7 Q-12)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.dialogue.offers import holdings
from app.apps.rpg.rules.dialogue.plan import DialoguePlan
from app.apps.rpg.session.turn import dialogue
from tests.support.rpg_reading import planned


def _plan() -> DialoguePlan:
    return DialoguePlan(speaker_id="npc:liora-fen", speaker_name="Liora Fen", secrets=("the shrine word is Heronglass",))


def test_the_line_streams_to_the_turns_draft_and_its_prompt_has_no_secret(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    prompts: list[str] = []
    drafts: list[str] = []

    class _Gateway:
        def generate_stream(self, prompt, **_kwargs):
            prompts.append(prompt)
            yield from ({"text": part} for part in ("Liora ", "smiles. ", '"Stay ', 'close, Earthborn."'))

        def generate(self, prompt, **_kwargs):  # pragma: no cover - the streamed path is the one taken
            raise AssertionError("a turn the play screen follows streams its line")

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(dialogue, "narration_draft_active", lambda: True)
    monkeypatch.setattr(dialogue, "publish_narration_draft", drafts.append)

    assert dialogue._write_line(_plan(), {}, "Liora, is it safe?") == 'Liora smiles. "Stay close, Earthborn."'
    # The draft is the small scene as it grows: what she does, then her words (storytelling.md, 1).
    assert drafts[0] == "Liora" and drafts[-1] == 'Liora smiles. "Stay close, Earthborn."'
    assert "Heronglass" not in prompts[0] and "must_never_reveal" not in prompts[0]


def test_a_turn_no_one_follows_writes_the_line_in_one_call(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            return "Stay close."

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(dialogue, "narration_draft_active", lambda: False)
    assert dialogue._write_line(_plan(), {}, "Liora?") == "Stay close."



def test_what_repeats_a_secret_is_left_out_of_what_the_writer_is_told() -> None:
    """Review 4: dropping ``must_never_reveal`` left an author's description or goal that repeats a secret in the
    prompt, now shown as it streams."""
    
    simulation = {"world_model": {"npcs": {"npc:liora": {
        "name": "Liora Fen", "role": "gatewarden",
        "description": "A foxkin gatewarden of the grove. She knows the shrine word is Heronglass. She laughs easily.",
        "goals": ["keep the shrine word Heronglass from the Synod", "find the lost Earthborn"],
        "secrets": ["the shrine word is Heronglass"]}}},
        "present_npc_state": {"present_npc_ids": ["npc:liora"]}}
    plan = planned(simulation, "npc:liora", "Liora, what do you guard?")
    told = str(plan.context())
    assert "Heronglass" not in told
    assert "A foxkin gatewarden of the grove." in plan.background and "She laughs easily." in plan.background
    assert plan.goals == ("find the lost Earthborn",)


@pytest.mark.parametrize(("style", "max_tokens", "length"), [
    (None, 300, "one to three sentences of speech (under 70 words), with what they do before"),  # no setting named: Vivid
    ("brief", 200, "one or two short sentences of speech (under 35 words) with a short gesture"),
    ("immersive", 500, "two to five sentences of speech (under 130 words), with what they do"),
])
def test_the_streamed_line_has_the_lines_own_limits(monkeypatch, style, max_tokens, length) -> None:
    """The line's budget and the length it is asked for follow the player's Narration setting (storytelling.md, 2)."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.narration.narration_style import narration_style_scope

    asked: list[dict] = []

    class _Gateway:
        def generate_stream(self, prompt, **kwargs):
            asked.append({**kwargs, "prompt": prompt})
            yield {"text": "Stay close."}

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(dialogue, "narration_draft_active", lambda: True)
    monkeypatch.setattr(dialogue, "publish_narration_draft", lambda text: None)
    with narration_style_scope(style):
        dialogue._write_line(_plan(), {}, "Liora?")
    assert asked[0]["timeout_s"] == dialogue.LINE_TIMEOUT_SECONDS
    # and the OFFERS, REMEMBERS and REPLIES lines
    assert asked[0]["provider_options"]["max_tokens"] == (max_tokens + dialogue.OFFERS_TOKENS + dialogue.REMEMBERS_TOKENS
                                                          + dialogue.REPLIES_TOKENS)
    assert f"LENGTH: {length}" in asked[0]["prompt"]
    assert asked[0]["provider_options"]["chat_template_kwargs"] == {"enable_thinking": False}


def test_the_plan_tells_where_the_heros_quest_goes_on() -> None:
    """The playtest: asked how to mend the phone, Brindle wanted "aether-coil wire"; the quest goes on at the
    Moonroot Ruins. The plan carries the hero's quests the speaker is part of (theirs, or a step naming them), and
    where each goes on; one who only stands where it goes on is not told it (real-people.md, 4: the errand leak)."""
    
    simulation = {
        "world_model": {"npcs": {"npc:brindle": {"name": "Brindle Gearwing", "role": "relic mechanic",
                                                 "location_id": "location:village"},
                                 "npc:tam": {"name": "Tam Reed", "role": "baker", "location_id": "location:village"},
                                 "npc:rhea": {"name": "Rhea Sunward", "role": "captain", "location_id": "location:pass"}},
                        "locations": {"location:village": {"name": "Starfall Village"},
                                      "location:ruins": {"name": "Moonroot Ruins"}}},
        "present_npc_state": {"present_npc_ids": ["npc:brindle", "npc:tam", "npc:rhea"]},
        "quest_state": {"quests": [{"quest_id": "quest:phone", "title": "Voices in the Phone", "status": "active",
                                    "giver_id": "npc:brindle",
                                    "objective": "Repair your phone", "visited_locations": ["location:village"],
                                    "locations": ["location:village", "location:ruins"]}]},
    }
    told = planned(simulation, "npc:brindle", "What would you need to fix it?").context()
    assert told["heros_quests"] == [{"title": "Voices in the Phone", "objective": "Repair your phone",
                                     "goes_on_at": ["Moonroot Ruins"], "asked_by_them": True}]
    assert "heros_quests" not in planned(simulation, "npc:rhea", "Any news?").context()  # it is not hers
    assert "heros_quests" not in planned(simulation, "npc:tam", "Any news?").context()  # here, but no part of it


def test_someone_who_hands_out_work_offers_a_quest_no_one_gave() -> None:
    """The playtest: the Wayfarers' Guild's registrar, asked for contracts, had none, though the roads' quest was open."""
    
    simulation = {
        "world_model": {"npcs": {"npc:miri": {"name": "Miri Kestrel", "role": "guild registrar",
                                              "location_id": "location:guild"},
                                 "npc:orik": {"name": "Orik", "role": "innkeeper", "location_id": "location:guild"}}},
        "present_npc_state": {"present_npc_ids": ["npc:miri", "npc:orik"]},
        "quest_state": {"quests": [
            {"quest_id": "quest:wolves", "title": "Echo beasts on the March roads", "status": "available",
             "objective": "Defeat 3 Echo Wolves", "locations": ["location:pass"]},
            {"quest_id": "quest:first", "title": "First Night", "status": "completed", "locations": ["location:guild"],
             "giver_id": "npc:miri"}]},
    }
    miri = planned(simulation, "npc:miri", "What contracts does the guild have for me?")
    assert miri.quest_offer["title"] == "Echo beasts on the March roads"
    assert {"title": "First Night", "done": True} in [dict(quest) for quest in miri.hero_quests]
    assert planned(simulation, "npc:orik", "Any work for me?").quest_offer == {}  # an innkeeper hands out none


def test_the_job_in_hand_is_told_before_the_ones_already_done() -> None:
    """The playtest: asked what the job just taken was, the fixer knew only three finished ones, and told of another."""
    def job(number: int, title: str, status: str) -> dict[str, object]:
        return {"quest_id": f"quest:{number}", "title": title, "status": status, "giver_id": "npc:orik",
                "objective": "Go to the bridge"}

    simulation = {
        "world_model": {"npcs": {"npc:orik": {"name": "Orik", "role": "innkeeper", "location_id": "location:inn"}},
                        "locations": {"location:inn": {"name": "Inn"}}},
        "present_npc_state": {"present_npc_ids": ["npc:orik"]},
        "quest_state": {"quests": [job(1, "The Bridge", "completed"), job(2, "The Drop", "completed"),
                                   job(3, "The Pipe", "completed"), job(4, "The Bridge", "active")]},
    }
    told = [(row["title"], bool(row.get("done"))) for row in planned(simulation, "npc:orik", "What is the job?").hero_quests]
    assert told == [("The Bridge", False), ("The Pipe", True), ("The Drop", True)]
    simulation["quest_state"]["quests"][3] |= {"hook": "A sign was painted over.", "accepted_at_minute": 0}
    job_now = planned(simulation, "npc:orik", "What is the job?").hero_quests[0]
    assert job_now["what_they_asked"] == "A sign was painted over." and job_now["taken_on"] == "just now"


def test_a_worlds_quest_not_in_the_log_is_offered_and_joins_it_and_a_finale_comes_last() -> None:
    """The playtest: three of Aurelia's six quests could never be offered (only the opening's were in the log), and a
    newcomer asking for work was offered the finale."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.dialogue.plan import plan_changes

    engine = {"id": "quest:engine", "quest_id": "quest:engine", "title": "The Princess and the Engine",
              "objective": "Help restore the royal engine", "locations": ["location:guild"], "tier": "political"}
    simulation = {
        "world_model": {"npcs": {"npc:seraphine": {"name": "Seraphine", "role": "princess and engineer",
                                                   "location_id": "location:guild"}},
                        "quests": {"quest:engine": engine}},
        "present_npc_state": {"present_npc_ids": ["npc:seraphine"]},
        "quest_state": {"quests": [{"quest_id": "quest:finale", "title": "The Hollow Meridian", "status": "available",
                                    "tier": "finale", "locations": ["location:guild"]}]},
    }
    plan = planned(simulation, "npc:seraphine", "Is there any work I could help you with?")
    assert plan.quest_offer["title"] == "The Princess and the Engine"
    document, _ = reduce({"manifest": {}, "state": {}, "simulation_state": simulation}, plan_changes(plan))
    rows = {row["quest_id"]: row for row in document["simulation_state"]["quest_state"]["quests"]}
    assert rows["quest:engine"]["status"] == "available" and rows["quest:engine"]["offered_by"] == "npc:seraphine"


def test_a_seller_asked_what_is_for_sale_names_their_wares_and_a_hunt_goes_on_in_the_wild() -> None:
    """The playtest: Brindle, asked "what do you have for sale?", had nothing priced; the captain, asked where the
    echo wolves are, could only say "the March roads"."""
    
    simulation = {
        "world_model": {
            "npcs": {"npc:brindle": {"name": "Brindle", "role": "relic mechanic", "location_id": "location:village"}},
            "locations": {"location:village": {"name": "Starfall Village"}, "location:far": {"name": "Cinderhold"},
                          "location:pass": {"name": "Skybridge Pass"}},
            "routes": [{"from": "location:village", "to": "location:pass"}, {"from": "location:pass", "to": "location:far"}],
            "offers": {"npc:brindle": [{"label": "Healing Potion", "price": {"silver": 3}}]}},
        "present_npc_state": {"present_npc_ids": ["npc:brindle"]},
        "quest_state": {"quests": [{"quest_id": "quest:wolves", "title": "Echo beasts", "status": "active",
                                    "objective": "Defeat 3 Echo Wolves", "offered_by": "npc:brindle"}]},
        "party_state": {},
    }
    simulation["player_state"] = {"location_id": "location:village",
                                  "party_state": {"companions": [{"npc_id": "npc:brindle"}]}}
    plan = planned(simulation, "npc:brindle", "What do you have for sale?")
    assert plan.wares == ("Healing Potion for 3 silver",)
    # No one lives there, so creatures are met there; the nearest by road first (not Cinderhold, two roads off).
    assert plan.hero_quests[0]["goes_on_at"] == ["Skybridge Pass", "Cinderhold"]
    # A step that names its creature goes on where that creature lives, nearest first.
    world = simulation["world_model"]
    world["locations"]["location:far"]["land"] = {"terrain": "volcanic"}
    simulation["campaign_mechanics"] = {"creatures": {"creature:hound": {"definition_id": "creature:hound", "name": "Ash Hound",
                                                                    "habitats": {"terrains": ["volcanic"]}}}}
    simulation["quest_state"]["quests"][0]["steps"] = [{"id": "do", "all_of": [{"defeat": "creature:hound", "count": 2}]}]
    assert planned(simulation, "npc:brindle", "Where are they?").hero_quests[0]["goes_on_at"] == ["Cinderhold"]


def test_a_place_or_person_asked_of_is_told_as_anyone_here_knows_them() -> None:
    """The playtest: Liora, asked about the Moonroot Ruins, knew "not much beyond the name"."""
    
    simulation = {
        "world_model": {
            "npcs": {"npc:liora": {"name": "Liora Fen", "role": "guide", "location_id": "location:grove"},
                     "npc:elyra": {"name": "Elyra Moonroot", "role": "dryad archivist", "location_id": "location:ruins"}},
            "locations": {"location:ruins": {"name": "Moonroot Ruins", "description": "Forests over memory vaults."},
                          "location:grove": {"name": "Starfall Grove", "description": "Where the gate fell."}}},
        "present_npc_state": {"present_npc_ids": ["npc:liora"]},
    }
    told = planned(simulation, "npc:liora", "What do you know about the Moonroot Ruins?").context()
    assert told["common_knowledge"] == [{"place": "Moonroot Ruins", "is": "Forests over memory vaults.",
                                         "who_is_there": ["Elyra Moonroot, dryad archivist"]}]
    told = planned(simulation, "npc:liora", "Who is Elyra?").context()
    assert told["common_knowledge"] == [{"person": "Elyra Moonroot", "is": "dryad archivist", "found_at": "Moonroot Ruins",
                                         "pronouns": "not stated"}]
    simulation["world_model"]["routines"] = [{"npc_id": "npc:elyra", "schedule": [
        {"kind": "work", "from_hour": 0, "to_hour": 24, "location_id": "location:mill", "activity": "at the mill"}]}]
    simulation["world_model"]["locations"]["location:mill"] = {"name": "The Mill"}
    told = planned(simulation, "npc:liora", "Who is Elyra?").context()
    assert told["common_knowledge"][0]["now_gone_to"] == "The Mill"


def test_words_that_do_a_quest_step_are_answered_as_done_and_a_step_goes_on_where_it_is() -> None:
    """The playtest: told in Valecourt what should become of the engine, the princess asked to be told it at the
    engine ("come to Valecourt"): the plan said the quest went on at a place it had not visited."""
    
    engine = {"quest_id": "quest:engine", "title": "The Princess and the Engine", "status": "active",
              "giver_id": "npc:seraphine", "locations": ["location:valecourt"], "visited_locations": [],
              "objective": "Tell Seraphine what should become of the engine", "progress": {"stage": 1},
              "steps": [{"id": "engine", "summary": "See the engine", "all_of": [{"reach": "location:valecourt"}]},
                        {"id": "decide", "summary": "Tell Seraphine what should become of the engine", "any_of": [
                            {"talk": "npc:seraphine", "about": ["repair"]}, {"talk": "npc:seraphine", "about": ["share"]}]}]}
    simulation = {
        "world_model": {"npcs": {"npc:seraphine": {"name": "Seraphine", "role": "princess", "location_id": "location:guild"}},
                        "locations": {"location:valecourt": {"name": "Valecourt"}, "location:guild": {"name": "The Guild"}}},
        "player_state": {"location_id": "location:valecourt"},
        "present_npc_state": {"location_id": "location:valecourt", "present_npc_ids": ["npc:seraphine"]},
        "quest_state": {"quests": [engine]},
    }
    told = planned(simulation, "npc:seraphine", "It should be shared with the people.").context()
    assert told["heros_quests"][0]["goes_on_at"] == ["here"]  # she is with the hero: it goes on here, not "Valecourt"
    assert told["what_these_words_do"] == [{"quest": "The Princess and the Engine",
                                            "done": "Tell Seraphine what should become of the engine",
                                            "quest_complete": True, "asked_by_them": True,
                                            "the_hero_has_done": ["See the engine"]}]
    assert "what_these_words_do" not in planned(simulation, "npc:seraphine", "Nice towers.").context()
    # What the way taken brings about reaches the speaker (Vesper 9: a priest wondered whether to open the speakers
    # his answer opened).
    ways = engine["steps"][1]["any_of"]
    engine["steps"][1]["any_of"] = [ways[0], {"all_of": [ways[1]], "told": "Seraphine opens the engine to the guild."}]
    [step] = planned(simulation, "npc:seraphine", "It should be shared with the people.").context()["what_these_words_do"]
    assert step["what_follows"] == "Seraphine opens the engine to the guild."


def test_what_a_step_gives_away_has_no_price_and_what_it_hands_over_is_the_speakers_to_give() -> None:
    """The Hollowmere playthrough: a wake-broker asked two gold for what the step told on the same line, and then said
    his book stayed at the table on the turn he handed it over."""
    ask = {"talk": "npc:hollis", "about": ["wake-book"]}
    quest = {"quest_id": "q:fork", "title": "The Fork", "status": "active", "giver_id": "npc:odd", "progress": {"stage": 0},
             "steps": [{"id": "s1", "summary": "Get the wake-book", "any_of": [
                 {"all_of": [ask], "gives": ["item:book"], "told": "Hollis turns the back pages toward you."},
                 {"all_of": [{"reach": "location:stacks"}], "told": "The stacks are cold."}]}]}
    second = {"fact_id": "story:q:fork:1", "text": "His book holds a second standing order.", "shares": "for_price",
              "price": {"gold": 2}, "topics": ["second order"]}
    simulation = {
        "world_model": {"npcs": {"npc:hollis": {"name": "Hollis", "location_id": "location:sump",
                                                "profile": {"temperament": {"greed": 5, "candour": 1, "warmth": 1}}}},
                        "knowledge": [{"npc_id": "npc:hollis", "facts": [second]}],
                        "items": [{"id": "item:book", "name": "Hollis's wake-book"}],
                        "locations": {"location:sump": {"name": "The Sump"}, "location:stacks": {"name": "The Stacks"}}},
        "player_state": {"location_id": "location:sump"},
        "present_npc_state": {"location_id": "location:sump", "present_npc_ids": ["npc:hollis"]},
        "quest_state": {"quests": [quest]}}
    from app.apps.rpg.rules.dialogue.plan import build_plan

    asked = ("story:q:fork:1",)
    priced = build_plan(simulation, "npc:hollis", "What of the second order?", topics=asked)
    assert priced.asking and not priced.revealed_ids  # asked of it alone, it has its price
    plan = build_plan(simulation, "npc:hollis", "May I take your wake-book?", topics=asked, step="q:fork|s1|0")
    assert not plan.asking and plan.revealed_ids == asked
    [step] = plan.context()["what_these_words_do"]
    assert step["they_hand_over"] == ["Hollis's wake-book"]


def test_who_gave_a_quest_knows_it_is_done_and_what_they_pay_for_it() -> None:
    """The Hollowmere playthrough: told what came of the cart she had asked to have watched, Odalys paid a gold piece
    and answered as if she had been brought a rumour."""
    carts = {"quest_id": "quest:carts", "title": "Bread Before the Carts", "status": "active",
             "giver_id": "npc:odalys", "rewards": ["5 silver"], "progress": {"stage": 1}, "steps": [
                 {"id": "watch", "summary": "Watch the cart's seal", "all_of": [{"reach": "location:gate"}]},
                 {"id": "tell", "summary": "Tell Odalys what came of it", "all_of": [{"talk": "npc:odalys"}]}]}
    people = {"npc:odalys": {"name": "Odalys", "location_id": "location:market"},
              "npc:renna": {"name": "Renna", "location_id": "location:market"}}
    simulation = {
        "world_model": {"npcs": people, "locations": {"location:market": {"name": "Market"}}},
        "player_state": {"location_id": "location:market"},
        "present_npc_state": {"location_id": "location:market", "present_npc_ids": list(people)},
        "quest_state": {"quests": [carts]}}
    plan = planned(simulation, "npc:odalys", "The seal was good and the load rode light.")
    [step] = plan.context()["what_these_words_do"]
    assert step["asked_by_them"] and step["the_hero_has_done"] == ["Watch the cart's seal"]
    assert step["quest_complete"] and step["they_pay_now"] == "5 silver"
    assert "their pay for what the hero did: 5 silver" in holdings(plan)  # handing it over is no offer made up
    carts["steps"][1] = {"id": "tell", "summary": "Tell Odalys", "any_of": [
        {"all_of": [{"talk": "npc:odalys"}], "told": "Odalys pours you a cup from her own jug."}]}
    plan = planned(simulation, "npc:odalys", "The seal was good and the load rode light.")
    assert "what they do as the quest moves on: Odalys pours you a cup from her own jug." in holdings(plan)
    carts["giver_id"] = "npc:renna"  # another's asking: Odalys pays nothing for it
    [step] = planned(simulation, "npc:odalys", "The seal was good.").context()["what_these_words_do"]
    assert "asked_by_them" not in step and "they_pay_now" not in step


def test_the_line_writer_is_told_who_the_hero_is() -> None:
    """The playtest: Orik called Wren (they/them) "lass"."""
    
    simulation = {"world_model": {"npcs": {"npc:orik": {"name": "Orik", "role": "innkeeper"}}}}
    told = planned(simulation, "npc:orik", "Hello.", hero={"name": "Wren", "pronouns": "they/them"}).context()
    assert told["hero"] == {"pronouns": "they/them"}  # a stranger: Orik has not heard the hero's name (Q-128)
    simulation["dialogue"] = {"knows_hero_name": ["npc:orik"]}
    told = planned(simulation, "npc:orik", "Hello.", hero={"name": "Wren", "pronouns": "they/them"}).context()
    assert told["hero"] == {"name": "Wren", "pronouns": "they/them"}
    # The player's own backstory goes with them (Q-61), as the sheet holds it (``access.hero_of``).
    from app.apps.rpg.foundation.state.access import hero_of
    from app.apps.rpg.session.turn.dialogue import _LINE_PROMPT

    hero = hero_of({"state": {"player": {"name": "Wren", "pronouns": "they/them", "backstory": "Once a ferry pilot."}}})
    told = planned(simulation, "npc:orik", "Hello.", hero=hero).context()
    assert told["hero"]["backstory"] == "Once a ferry pilot."
    assert "hero's backstory" in _LINE_PROMPT.format(v0="", v1="", v2="")


def test_asked_about_their_own_quest_a_giver_offers_it_and_their_name_alone_is_not_asking() -> None:
    """The playtest: asked what vow he would have witnessed, Vael never offered the quest of his vow."""
    
    simulation = {"world_model": {
        "npcs": {"npc:vael": {"name": "Vael Ardyn", "role": "exiled general", "location_id": "location:ruins"}},
        "quests": {"quest:bridge": {"id": "quest:bridge", "title": "Bridge of Promises", "giver_id": "npc:vael",
                                    "objective": "Hear the vow Vael Ardyn would have you witness"}}}}
    offered = planned(simulation, "npc:vael", "Vael, what vow would you have me witness?").context()
    assert offered["offers_quest"]["quest_id"] == "quest:bridge"
    assert planned(simulation, "npc:vael", "Is there anything you need of me?").context()["offers_quest"]
    assert "offers_quest" not in planned(simulation, "npc:vael", "Vael, nice weather.").context()


def test_a_word_in_common_with_a_quest_offers_no_quest_and_the_finale_never_so() -> None:
    """The review: "Liora, should we head to the village now?" touched the finale's "should" and offered it."""
    
    simulation = {"world_model": {
        "npcs": {"npc:liora": {"name": "Liora Fen", "role": "guide"},
                 "npc:will": {"name": "Will Marsh", "role": "ferryman", "location_id": "loc:quay"}},
        "locations": {"loc:quay": {"name": "The Quay"}},
        "quests": {"quest:finale": {"id": "quest:finale", "title": "The Hollow Meridian", "giver_id": "npc:liora",
                                    "tier": "finale", "objective": "Choose whether the gate should close or open"}}}}
    for line in ("Liora, should we head to the village now?", "Can you open the door?", "Liora, can you help me?"):
        assert "offers_quest" not in planned(simulation, "npc:liora", line).context(), line
    assert "common_knowledge" not in planned(simulation, "npc:liora", "Will you help me?").context()
    assert planned(simulation, "npc:liora", "Where is Will?").context()["common_knowledge"][0]["person"] == "Will Marsh"


def test_a_finale_asked_about_in_its_own_words_is_offered_and_a_quest_by_its_steps_words() -> None:
    """The second review: asking Liora about the Hollow Meridian offered nothing, and in two of Aurelia's openings
    that is the only way to it; Vael's quest is about his vow in its first step, not its objective."""
    
    simulation = {"world_model": {
        "npcs": {"npc:liora": {"name": "Liora Fen", "role": "guide"}, "npc:vael": {"name": "Vael Ardyn", "role": "general"}},
        "quests": {
            "quest:finale": {"id": "quest:finale", "title": "The Hollow Meridian", "giver_id": "npc:liora",
                             "tier": "finale", "objective": "Confront Malrec and choose the gate's fate"},
            "quest:bridge": {"id": "quest:bridge", "title": "Bridge of One Thousand Promises", "giver_id": "npc:vael",
                             "objective": "Cross Skybridge Pass while a gale spirit tests the party's vows",
                             "steps": [{"id": "vow", "summary": "Hear the vow Vael Ardyn would have you witness",
                                        "all_of": [{"talk": "npc:vael"}]}]}}}}
    told = planned(simulation, "npc:liora", "Liora, tell me about the Hollow Meridian.").context()
    assert told["offers_quest"]["quest_id"] == "quest:finale"
    told = planned(simulation, "npc:vael", "Vael, what vow would you have me witness?").context()
    assert told["offers_quest"]["quest_id"] == "quest:bridge"


def test_a_newcomers_first_questions_are_not_asked_after_the_finale() -> None:
    """The third review: "Is it Earth or Aurelia?" touched the finale's steps' words and offered it."""
    
    simulation = {"world_model": {
        "npcs": {"npc:liora": {"name": "Liora Fen", "role": "guide"}},
        "quests": {"quest:finale": {"id": "quest:finale", "title": "The Hollow Meridian", "giver_id": "npc:liora",
                                    "tier": "finale", "objective": "Find a way to the gate between Earth and Aurelia",
                                    "steps": [{"summary": "Find a way home to Earth through the gate"}]}}}}
    for line in ("Can you help me find the way to the village?", "What is this place? Is it Earth or Aurelia?",
                 "Liora, how do I get back to Earth? Is there a gate?"):
        assert "offers_quest" not in planned(simulation, "npc:liora", line).context(), line
