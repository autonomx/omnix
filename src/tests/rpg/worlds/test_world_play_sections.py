"""A world's own economy, routines, knowledge, pressures, bestiary numbers and quest steps are validated and played
(RQ-2.0)."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
from app.apps.rpg.genesis.worlds.play_section_checks import aspiration_findings, tie_findings, trade_findings
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, session_world_model
from app.apps.rpg.genesis.worlds.published_world_setup import world_quest_row
from app.apps.rpg.genesis.worlds.world_play_sections import (
    PlaySectionsDraft,
    authorship,
    parse_play_sections,
    play_section_findings,
    play_sections_document,
    unknown_creatures,
    with_play_sections,
)


def _canon(**sections) -> dict:
    canon = {
        "regions": [{"id": "region:vale", "name": "The Vale", "capital": "loc:hearth"}],
        "characters": [
            {"id": "npc:brindle", "name": "Brindle Ash", "role": "shopkeeper"},
            {"id": "npc:liora", "name": "Liora Fen", "role": "guide and first companion"},
        ],
        "items": [
            {"id": "item:lantern-bread", "name": "Lantern Bread", "type": "food", "effect": "restores stamina"},
            {"id": "item:echo-fang", "name": "Echo Fang", "type": "material"},
        ],
        "bestiary": [{"id": "monster:echo-wolf", "name": "Echo Wolf", "threat": "medium", "weakness": "silence"}],
        "economy": {"currency": "silver", "typical_prices": {"meal": "1 silver"}},
    }
    for key, value in sections.items():
        if key == "providers":
            canon["economy"]["providers"] = value
        else:
            canon[key] = value
    return canon


def _revision(canon: dict) -> SimpleNamespace:
    return SimpleNamespace(
        world_id="world:vale",
        revision=3,
        canon=canon,
        topology={
            "locations": [
                {"id": "loc:hearth", "name": "Hearth Square", "region_id": "region:vale"},
                {"id": "loc:market", "name": "Lantern Market", "region_id": "region:vale"},
            ],
            "routes": [{"id": "route:1", "from": "loc:hearth", "to": "loc:market", "travel_time": "10 minutes"}],
        },
        entity_manifest={},
    )


_ECONOMY = [
    {
        "provider_id": "npc:brindle",
        "location_id": "loc:market",
        "sells": [
            {"offer_key": "bread", "service": "shop_goods", "name": "Lantern Bread", "item_id": "item:lantern-bread",
             "price": {"copper": 6}, "stock": 12, "restock_per_day": 4},
        ],
        "buys": {"item_types": ["material"], "price_fraction": 0.4},
    }
]
_ROUTINES = [
    {"npc_id": "npc:liora", "schedule": [{"from_hour": 6, "to_hour": 18, "location_id": "loc:hearth"},
                                          {"from_hour": 18, "to_hour": 24, "location_id": "loc:market"}],
     "goals": [{"goal_id": "goal:gate", "summary": "Find out who opened the Meridian Gate.", "priority": 3}]}
]
_KNOWLEDGE = [
    {"npc_id": "npc:liora", "facts": [{"fact_id": "fact:gate", "text": "The gate opens at moonrise.",
                                       "shares": "when_trusted", "trust_needed": 20}]}
]
_PRESSURES = [
    {"pressure_id": "pressure:wolves", "name": "Echo wolves on the road", "region_id": "region:vale",
     "dimension": "trade_access", "severity": 55, "trend": "escalating",
     "levers": [{"action": "defeat:monster:echo-wolf", "effect": "lower", "amount": 10}]}
]


def test_a_world_without_play_sections_is_played_from_its_lore() -> None:
    sections, findings = parse_play_sections(_canon())

    assert findings == ()
    assert authorship(sections) == {section: "derived" for section in
                                    ("economy", "routines", "knowledge", "pressures", "bestiary", "quests",
                                     "fact_effects", "deed_facts", "budgets", "group_members", "place_works")}
    model = session_world_model(_revision(_canon()), SimpleNamespace(starting_location_id="loc:hearth"))
    assert model["authorship"]["economy"] == "derived"
    assert model["routines"] == [] and model["pressures"] == []


def test_a_world_that_writes_its_economy_is_played_as_written() -> None:
    canon = _canon(providers=_ECONOMY, routines=_ROUTINES, knowledge=_KNOWLEDGE, pressures=_PRESSURES)

    model = session_world_model(_revision(canon), SimpleNamespace(starting_location_id="loc:hearth"))

    assert model["authorship"] == {"economy": "authored", "routines": "authored", "knowledge": "authored",
                                   "pressures": "authored", "bestiary": "derived", "quests": "derived",
                                   "fact_effects": "derived", "deed_facts": "derived", "budgets": "derived",
                                   "group_members": "derived", "place_works": "derived"}
    provider = model["providers"]["npc:brindle"]
    assert provider["location_id"] == "loc:market"  # where the world puts her, not where her role guesses
    assert provider["buys"] == {"item_types": ["material"], "price_fraction": 0.4}
    [offer] = model["offers"]["npc:brindle"]
    assert offer["price"] == {"gold": 0, "silver": 0, "copper": 6}
    assert offer["stock"] == 12 and offer["restock_per_day"] == 4
    assert offer["effects"]["items_added"][0]["item_id"] == "item:lantern-bread"
    assert model["locations"]["loc:market"]["services"] == ["shop_goods"]
    assert model["locations"]["loc:hearth"]["services"] == []
    assert model["routines"][0]["schedule"][1]["location_id"] == "loc:market"
    assert model["knowledge"][0]["facts"][0]["shares"] == "when_trusted"
    assert model["pressures"][0]["trend"] == "escalating"


def test_a_creature_fights_with_its_written_numbers_and_drops_its_loot() -> None:
    canon = _canon()
    canon["bestiary"][0].update({
        "stats": {"level": 4, "hp": 22, "defense": 13, "damage_min": 2, "damage_max": 7, "xp_value": 80},
        "behaviour": "flees_when_hurt",
        "loot": [{"item_id": "item:echo-fang", "chance": 0.5}],
    })

    wolf = bestiary_mechanics(_revision(canon))["creatures"]["monster:echo-wolf"]

    assert (wolf["hp"], wolf["defense"], wolf["xp_value"]) == (22, 13, 80)
    assert wolf["behaviour"] == "flees_when_hurt"
    assert wolf["loot"] == [{"item_id": "item:echo-fang", "chance": 0.5, "quantity": 1}]
    assert authorship(parse_play_sections(canon)[0])["bestiary"] == "authored"


def test_broken_or_dangling_sections_are_release_findings() -> None:
    canon = _canon(
        providers=[{"provider_id": "npc:nobody", "sells": [{"offer_key": "x", "service": "shop_goods", "name": "X",
                                                             "item_id": "item:missing", "price": {"silver": 1}}]}],
        routines=[{"npc_id": "npc:liora", "schedule": [{"from_hour": 20, "to_hour": 8, "location_id": "loc:hearth"}]}],
        knowledge=[{"npc_id": "npc:liora", "facts": [{"fact_id": "f", "text": "t", "shares": "for_price"}]}],
        pressures=[{"pressure_id": "p", "name": "P", "region_id": "region:atlantis"}],
    )

    findings = play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"})

    assert "play_section_unknown_person:economy:npc:nobody" in findings
    assert "play_section_unknown_item:economy:item:missing" in findings
    assert "play_section_unknown_place:pressures:region:atlantis" in findings
    assert any(item.startswith("play_section_invalid:routines[0]:") and "end_after_it_starts" in item for item in findings)
    assert any(item.startswith("play_section_invalid:knowledge[0]:") and "needs_price" in item for item in findings)


def test_a_release_with_a_broken_play_section_is_not_launch_ready() -> None:
    import importlib.util
    from pathlib import Path

    from app.apps.rpg.genesis.worlds.contracts import WorldReleaseDocument, WorldRevisionDocument
    from app.apps.rpg.genesis.worlds.semantic_validation import certify_world_release
    from app.apps.rpg.genesis.worlds.world_bundle import parse_world_bundle_archive
    from app.apps.rpg.world.map_grid_contracts import GridMapDefinition

    root = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate"
    spec = importlib.util.spec_from_file_location("aurelia_materialize_play", root / "materialize.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    payload = parse_world_bundle_archive(module._build_bundle(root)).payload
    revision = WorldRevisionDocument.model_validate(payload.world_revisions[0]["document"])
    release = WorldReleaseDocument.model_validate(payload.world_releases[0]["document"])
    definitions = {  # the revision's own map definitions (each world revision has its own)
        row["map_id"]: GridMapDefinition.model_validate(row["document"]) for row in payload.map_definitions
        if int(row["document"]["world_revision"]) == revision.revision
    }

    assert certify_world_release(revision, release, definitions).certification["launch_ready"] is True

    canon = dict(revision.canon)
    canon["routines"] = [{"npc_id": "npc:nobody", "schedule": []}]
    broken = revision.model_copy(update={"canon": canon})
    certified = certify_world_release(broken, release, definitions)

    assert certified.certification["launch_ready"] is False
    assert "play_section_unknown_person:routines:npc:nobody" in certified.certification["missing_requirements"]


def test_a_world_with_creatures_starts_with_a_ticking_clock_and_its_own_pressures_win() -> None:
    from app.apps.rpg.genesis.worlds.published_pressures import pressure_planning, published_causal_runtime
    from app.apps.rpg.world.causal_runtime import advance_causal_runtime

    derived, source = pressure_planning(_canon())
    assert source == "derived"
    [road] = derived["pressure_plan"]["pressures"]
    assert road["pressure_id"] == "pressure:roads:vale" and road["severity"] == 40.0
    assert road["levers"] == [{"action": "defeat:monster:echo-wolf", "effect": "lower", "amount": 8.0}]

    authored, source = pressure_planning(_canon(pressures=_PRESSURES))
    assert source == "authored"
    assert [row["pressure_id"] for row in authored["pressure_plan"]["pressures"]] == ["pressure:wolves"]

    runtime = published_causal_runtime(_canon(pressures=_PRESSURES))
    for tick in range(1, 11):
        runtime, _events = advance_causal_runtime(runtime, tick=tick)
    cells = runtime["state"]["cells"]
    assert cells["pressure:wolves"]["values"]["pressure_severity"] > 55  # escalating
    assert cells["region:vale"]["values"]["trade_access"] < 45  # and the roads suffer for it

    no_creatures = _canon()
    no_creatures["bestiary"] = []
    assert published_causal_runtime(no_creatures) == {}


_QUEST = {"id": "quest:gate", "title": "The Meridian Gate", "objective": "Learn who opened the gate",
          "locations": ["loc:market"]}
_QUEST_PLAY = {"id": "quest:gate", "giver_id": "npc:liora", "steps": [
    {"id": "hunt", "summary": "Drive the echo wolves off the road",
     "ways": [{"conditions": [{"kind": "defeat", "subject": "monster:echo-wolf", "count": 2}]}]},
    {"id": "choose", "summary": "Tell Liora whether the gate stays open",
     "ways": [{"conditions": [{"kind": "talk", "subject": "npc:liora", "about": ["open"]}]},
              {"conditions": [{"kind": "talk", "subject": "npc:liora", "about": ["close", "seal"]},
                              {"kind": "hold", "subject": "item:echo-fang"}]}]},
]}


def test_a_quest_s_written_steps_are_kept_beside_its_lore_and_played_by_the_quest_rules() -> None:
    """The playtest: every one of Aurelia's quests was places only, so the finale was done on arriving."""
    canon = with_play_sections(_canon(quests=[_QUEST]), PlaySectionsDraft.model_validate({"quests": [_QUEST_PLAY]}))
    [quest] = canon["quests"]
    assert (quest["title"], quest["locations"], quest["giver_id"]) == ("The Meridian Gate", ["loc:market"], "npc:liora")
    hunt, choose = quest["steps"]
    assert hunt == {"id": "hunt", "summary": "Drive the echo wolves off the road",
                    "all_of": [{"defeat": "monster:echo-wolf", "count": 2}]}
    assert choose["any_of"] == [{"talk": "npc:liora", "about": ["open"]},  # one way, one condition: as itself
                                [{"talk": "npc:liora", "about": ["close", "seal"]}, {"hold": "item:echo-fang"}]]
    sections, findings = parse_play_sections(canon)
    assert findings == () and authorship(sections)["quests"] == "authored"
    assert play_sections_document(canon)["quests"] == [PlaySectionsDraft.model_validate(
        {"quests": [_QUEST_PLAY]}).model_dump(mode="json", exclude_none=True)["quests"][0]]  # the editor reads it back
    row = world_quest_row(quest, "loc:hearth")
    assert row["objective"] == "Drive the echo wolves off the road" and row["giver_id"] == "npc:liora"
    # What it is about is kept for whoever gives it, unless a seed's hook says it (they asked for it without knowing what).
    told = {**quest, "summary": "The gate stands open."}
    assert world_quest_row(told, "")["premise"] == "The gate stands open."
    assert "premise" not in world_quest_row(told, "", hook="A door ajar.")
    emptied = with_play_sections(canon, PlaySectionsDraft(quests=()))  # a section left empty: played from the lore
    assert with_play_sections(canon, PlaySectionsDraft()) == canon  # a draft from before quests were a section
    assert emptied["quests"] == [_QUEST]


def test_a_quest_step_naming_what_the_world_lacks_is_a_finding() -> None:
    steps = [{"id": "go", "summary": "Go", "ways": [{"conditions": [
        {"kind": "reach", "subject": "loc:nowhere"}, {"kind": "talk", "subject": "npc:nobody"},
        {"kind": "hold", "subject": "item:none"}, {"kind": "defeat", "subject": "monster:none"},
        {"kind": "check", "subject": "persuade", "target": "npc:ghost"}, {"kind": "check", "subject": "juggle"},
        {"kind": "companion", "subject": "npc:stranger"}, {"kind": "companion", "subject": "anyone"}]}]}]
    draft = PlaySectionsDraft.model_validate({"quests": [{"id": "quest:gate", "giver_id": "npc:who", "steps": steps},
                                                         {"id": "quest:missing"}]})
    canon = with_play_sections(_canon(quests=[_QUEST]), draft)
    assert play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"}) == (
        "play_section_unknown_check:quests:juggle", "play_section_unknown_creature:quests:monster:none",
        "play_section_unknown_item:quests:item:none",
        "play_section_unknown_person:quests:npc:nobody", "play_section_unknown_person:quests:npc:stranger",
        "play_section_unknown_person:quests:npc:who", "play_section_unknown_place:quests:loc:nowhere",
        "play_section_unknown_target:quests:npc:ghost")
    assert unknown_creatures(_canon(quests=[_QUEST]), draft) == ("play_section_unknown_quest:quests:quest:missing",)


def test_a_world_whose_canon_already_has_steps_reads_them_as_its_quest_section() -> None:
    """The Market Road wrote its quests' steps in its canon, in the rules' own shape."""
    rumor = {"id": "quest:rumor", "title": "Tavern rumor", "giver_id": "npc:brindle", "steps": [
        {"id": "ask", "summary": "Ask which rumor is true", "any_of": [
            {"talk": "npc:brindle", "about": ["rumor"]}, {"talk": "npc:liora", "about": "story"}]}]}
    [play] = play_sections_document(_canon(quests=[rumor]))["quests"]
    assert [way["conditions"][0]["about"] for way in play["steps"][0]["ways"]] == [["rumor"], ["story"]]
    canon = with_play_sections(_canon(quests=[rumor]), PlaySectionsDraft.model_validate({"quests": [play]}))
    assert canon["quests"][0]["steps"][0]["any_of"] == [{"talk": "npc:brindle", "about": ["rumor"]},
                                                        {"talk": "npc:liora", "about": ["story"]}]


def test_a_ways_telling_is_kept_in_the_canon_and_read_back() -> None:
    play = {"id": "quest:gate", "steps": [
        {"id": "choose", "summary": "Choose", "ways": [
            {"conditions": [{"kind": "talk", "subject": "npc:liora", "about": ["close"]}], "told": "It is sealed."},
            {"conditions": [{"kind": "talk", "subject": "npc:liora", "about": ["open"]}]}]},
        {"id": "home", "summary": "Go home", "ways": [{"conditions": [{"kind": "reach", "subject": "loc:hearth"}],
                                                      "told": "You are home."}]}]}
    canon = with_play_sections(_canon(quests=[_QUEST]), PlaySectionsDraft.model_validate({"quests": [play]}))
    choose, home = canon["quests"][0]["steps"]
    assert choose["any_of"] == [{"all_of": [{"talk": "npc:liora", "about": ["close"]}], "told": "It is sealed."},
                                {"talk": "npc:liora", "about": ["open"]}]
    assert home == {"id": "home", "summary": "Go home", "all_of": [{"reach": "loc:hearth"}], "told": "You are home."}
    [read] = play_sections_document(canon)["quests"]
    assert read == PlaySectionsDraft.model_validate({"quests": [play]}).model_dump(mode="json", exclude_none=True)["quests"][0]


def test_steps_the_editor_cannot_show_are_kept_never_dropped() -> None:
    """The review: a quest whose steps the section could not read lost them on the next save."""
    odd = {**_QUEST, "giver_id": "npc:liora", "steps": [{"summary": "Go", "all_of": [{"reach": "loc:market"}]}] * 31}
    canon = with_play_sections(_canon(quests=[odd]), PlaySectionsDraft(quests=()))
    assert canon["quests"] == [odd]


def test_an_authored_profile_naming_anyones_secret_is_a_finding_and_is_left_out() -> None:
    canon = _canon()
    canon["characters"][0]["secrets"] = ["Brindle waters the wine."]
    canon["characters"][1]["profile"] = {"bio": "Grew up on the river. She knows Brindle waters the wine.",
                                         "temperament": {"warmth": 4, "caution": 2, "greed": 2, "candour": 4,
                                                         "temper": 2}}
    findings = play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"})
    assert "play_section_bad_profile:characters:npc:liora:it names a secret" in findings
    world = session_world_model(_revision(canon), SimpleNamespace(starting_location_id="loc:hearth"))
    assert "profile" not in world["npcs"]["npc:liora"]  # a profile that cannot stand is left out of play


def test_a_characters_party_fields_reach_play_and_are_checked() -> None:
    """party.md, 1 and 7: whether they may be asked to join, and the world's quest that is their own."""
    canon = _canon(quests=[_QUEST])
    canon["characters"][1].update(recruitable="story", personal_story="quest:gate")
    canon["characters"][0].update(recruitable="sometimes", personal_story="quest:nowhere")
    findings = play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"})
    assert "play_section_bad_recruitable:characters:npc:brindle:sometimes" in findings
    assert "play_section_unknown_quest:characters:npc:brindle:quest:nowhere" in findings
    assert not any(":npc:liora:" in row for row in findings if "recruitable" in row or "unknown_quest" in row)
    world = session_world_model(_revision(canon), SimpleNamespace(starting_location_id="loc:hearth"))
    liora, brindle = world["npcs"]["npc:liora"], world["npcs"]["npc:brindle"]
    assert (liora["recruitable"], liora["personal_story"]) == ("story", "quest:gate")
    assert "recruitable" not in brindle  # a value the rules do not know is left out


def test_a_place_with_only_someone_who_roams_there_is_still_wild() -> None:
    """encounters.md: a world's own person who keeps to a wild place lives nowhere, and takes nothing from it."""
    from app.apps.rpg.rules import routines

    canon = _canon()
    canon["characters"][1].update(roams=True)
    canon["characters"][0].update(roams="often")
    findings = play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"})
    assert [row for row in findings if "roams" in row] == ["play_section_bad_roams:characters:npc:brindle"]
    world = session_world_model(_revision(canon), SimpleNamespace(starting_location_id="loc:hearth"))
    liora = {**world["npcs"]["npc:liora"], "location_id": "loc:market"}
    assert liora["roams"] is True and "roams" not in world["npcs"]["npc:brindle"]
    alone = {"world_model": {**world, "npcs": {"npc:liora": liora}}}
    assert routines.is_wild(alone, "loc:market")
    liora.pop("roams")
    assert not routines.is_wild(alone, "loc:market")


def test_whom_a_person_knows_and_what_they_can_do_reach_play_and_are_checked() -> None:
    """social-life.md, 3, and npc-lives.md, 4: a world's own ``ties`` and ``trades``, from its lore or its canon."""
    ties = [{"with": "npc:brindle", "how": ["regular", "business"], "warmth": 2}]
    trades = [{"trade": "healing", "level": "master"}]
    canon = _canon()
    canon["characters"][1].update(ties=ties, trades=trades)
    places = {"location_ids": {"loc:hearth", "loc:market"}, "region_ids": {"region:vale"}}
    assert play_section_findings(canon, **places) == ()
    world = session_world_model(_revision(canon), SimpleNamespace(starting_location_id="loc:hearth"))
    assert (world["npcs"]["npc:liora"]["ties"], world["npcs"]["npc:liora"]["trades"]) == (ties, trades)
    assert "ties" not in world["npcs"]["npc:brindle"]  # nothing written, nothing kept
    [lore] = lore_rows({"entities": [{"id": "npc:liora", "kind": "actor", "name": "Liora", "ties": ties,
                                      "trades": trades}]}, "characters")
    assert (lore["ties"], lore["trades"]) == (ties, trades)

    bad = [{"with": "npc:nobody", "warmth": 1}, {"with": "npc:liora", "warmth": 1},
           {"with": "npc:brindle", "how": ["sworn"]}, {"with": "npc:brindle", "warmth": 4},
           {"with": "npc:brindle"}, {"with": "npc:brindle", "how": ["work"], "note": "x"}]
    for row in bad:  # not of the world, themselves, no such word, too warm, saying nothing, a field it hasn't
        canon["characters"][1]["ties"] = [row]
        assert f"play_section_bad_tie:characters:npc:liora:{row['with']}" in play_section_findings(canon, **places)
    canon["characters"][1]["ties"] = ties * 2
    assert "play_section_bad_tie:characters:npc:liora:npc:brindle" in play_section_findings(canon, **places)
    canon["characters"][1]["ties"] = ties * 9
    assert "play_section_too_many_ties:characters:npc:liora" in play_section_findings(canon, **places)
    canon["characters"][1]["ties"] = ties
    for row in ({"trade": "juggling"}, {"trade": "healing", "level": "genius"}):
        canon["characters"][1]["trades"] = [row]
        assert "play_section_bad_trades:characters:npc:liora" in play_section_findings(canon, **places)


def test_a_marked_goal_names_a_real_trade_and_person_and_nothing_a_keeper_has_already() -> None:
    """npc-lives.md, 2 and 3: what the world's checks refuse in an author's mark."""
    def found(npc: str, **mark) -> list[str]:
        goal = {"goal_id": "goal:wish", "summary": "Something of their own", **mark}
        canon = _canon(providers=_ECONOMY, routines=[{"npc_id": npc, "goals": [goal]}])
        return [row for row in play_section_findings(canon, location_ids={"loc:hearth", "loc:market"},
                                                     region_ids={"region:vale"}) if ":routines:" in row]

    assert found("npc:liora", aspires="make_peace", of={"with": "npc:brindle"}) == []
    assert found("npc:liora", aspires="own_place") == []
    assert found("npc:liora", aspires="learn_trade", of={"trade": "juggling"}) == [
        "play_section_bad_aspiration:routines:npc:liora:learn_trade"]
    assert found("npc:liora", aspires="make_peace") == ["play_section_bad_aspiration:routines:npc:liora:make_peace"]
    assert found("npc:liora", aspires="make_peace", of={"with": "npc:nobody"}) == [
        "play_section_unknown_person:routines:npc:nobody"]
    for wants in ("own_place", "better_work"):  # Brindle trades from the market already
        assert found("npc:brindle", aspires=wants) == [f"play_section_bad_aspiration:routines:npc:brindle:{wants}"]
    assert found("npc:brindle", aspires="pass_it_on", of={"trade": "shopkeeping"}) == []


def test_vesper_9s_people_know_each_other_and_want_things_the_world_allows() -> None:
    """The one shipped world whose people are written so far: its ties, trades and wishes pass the world's own checks,
    each tie is written from both sides, and none leans on a hidden truth (Dr. Kade and Mara, Tamsin and Ilya)."""
    import json

    from tests.rpg.worlds.test_world_polities import BUNDLES, _vesper

    canon, _ = _vesper()
    draft = json.loads((BUNDLES / "vesper-9-city-of-borrowed-minds" / "play-sections.json").read_text(encoding="utf-8"))
    sections, broken = parse_play_sections({**canon, **{key: draft[key] for key in ("routines", "knowledge")},
                                            "economy": draft["economy"]})
    assert broken == ()
    people = lore_rows(canon, "characters")
    ids = {row["id"] for row in people}
    assert tie_findings(people, ids) == [] and trade_findings(people) == []
    assert [row for routine in sections.routines for goal in routine.goals
            for row in aspiration_findings(sections, routine.npc_id, goal, ids)] == []
    assert {routine.npc_id: goal.aspires for routine in sections.routines for goal in routine.goals if goal.aspires} == {
        "ent:actors:brother-static": "pass_it_on", "ent:actors:ines-okoro": "learn_trade",
        "ent:actors:pell-sato": "pass_it_on", "ent:actors:sefa-hask": "learn_trade",
        "ent:actors:wil-tarrow": "learn_trade"}
    written = {(row["id"], tie["with"]): tie for row in people for tie in row.get("ties", ())}
    assert len(written) == 26 and all(written[two, one]["how"] == written[one, two]["how"] for one, two in written)
    assert ("ent:actors:selene-kade", "ent:actors:mara-vey") not in written
    assert written["ent:actors:tamsin-rho", "ent:actors:ilya-sorn"]["warmth"] == 0




def test_a_fact_may_move_a_pressure_the_worlds_lore_plays_and_no_other() -> None:
    def findings(pressure: str, **sections) -> list[str]:
        canon = _canon(fact_effects=[{"when": {"mill": "burned"}, "pressure": {"id": pressure, "delta": 10}, "told": "x"}],
                       **sections)
        found = play_section_findings(canon, location_ids={"loc:hearth", "loc:market"}, region_ids={"region:vale"})
        assert not [row for row in found if "invalid" in row], found
        return [row for row in found if "unknown_pressure" in row]

    unknown = "play_section_unknown_pressure:fact_effects:pressure:"
    assert not findings("pressure:roads:vale")
    assert findings("pressure:nothing") == [f"{unknown}nothing"]
    assert not findings("pressure:wolves", pressures=_PRESSURES)
    assert findings("pressure:roads:vale", pressures=_PRESSURES) == [f"{unknown}roads:vale"]


def test_a_regions_roads_are_as_dangerous_as_what_roams_them() -> None:
    """The playtest: the world's worst creature, kept to its lair, set the danger of every district's roads."""
    from app.apps.rpg.genesis.worlds.published_pressures import derived_pressures

    canon = _canon(
        regions=[{"id": "region:vale", "name": "The Vale"}, {"id": "region:deep", "name": "The Deep"},
                 {"id": "region:court", "name": "The Court"}],
        bestiary=[{"id": "monster:rat", "name": "Rat", "threat": "low", "regions": ["region:vale"]},
                  {"id": "monster:troll", "name": "Troll", "threat": "high", "region_ids": ["region:deep"]},
                  {"id": "monster:dragon", "name": "Dragon", "threat": "legendary", "unique": True}])
    roads = {row.pressure_id: row for row in derived_pressures(canon)}
    assert set(roads) == {"pressure:roads:vale", "pressure:roads:deep"}  # nothing roams the court
    assert roads["pressure:roads:vale"].severity < roads["pressure:roads:deep"].severity
    assert [lever.action for lever in roads["pressure:roads:vale"].levers] == ["defeat:monster:rat"]
    # The Hollowmere playtest: the names ran together ("Borrowed-Life Drowned, Graft-Hollowed Salvager prey on ...").
    canon["bestiary"] = [{"id": "monster:rat", "name": "Rat", "threat": "low", "regions": ["region:vale"]},
                         {"id": "monster:wolf", "name": "Wolf", "threat": "low", "regions": ["region:vale"]}]
    assert derived_pressures(canon)[0].description.startswith("Travellers fall prey to Rat and Wolf; trade suffers")


def test_a_quest_with_written_steps_still_eases_the_pressure_its_lore_names_and_a_fact_may_press_on_it() -> None:
    """The playtest: once a lore world wrote its quests' steps, no quest eased any of its crises any more."""
    from app.apps.rpg.genesis.worlds.published_pressures import world_pressures

    canon = _canon(quests=[{"id": "quest:gate", "title": "The Meridian Gate"}],
                   fact_effects=[{"when": {"fact": "fact:gate", "value": "shut"}, "told": "The gate is shut.",
                                  "pressure": {"id": "pressure:fog", "delta": -10}}])
    canon["entities"] = {
        "pressure:fog": {"id": "pressure:fog", "kind": "pressure", "name": "The Fog", "region_id": "region:vale",
                         "intensity": 3},
        "quest:gate": {"id": "quest:gate", "kind": "quest", "name": "The Meridian Gate", "pressure_ids": ["pressure:fog"]}}
    fog = next(row for row in world_pressures(canon) if row.pressure_id == "pressure:fog")
    assert "quest:quest:gate" in [lever.action for lever in fog.levers]
    known = {"location_ids": {"loc:hearth"}, "region_ids": {"region:vale"}}
    assert not [finding for finding in play_section_findings(canon, **known) if "fact_effects" in finding]
    canon["fact_effects"][0]["pressure"]["id"] = "pressure:nowhere"
    assert "play_section_unknown_pressure:fact_effects:pressure:nowhere" in play_section_findings(canon, **known)
