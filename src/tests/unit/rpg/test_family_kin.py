"""Family, build step 1 (docs/rpg/design/family.md): the tie graph, the partner invariant, ages and bands, children's
safety in the reducer and the owners, lineage for politics, population's ties and ages, and the upgrade."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.family import ages, safety
from app.apps.rpg.foundation.state import kin
from app.apps.rpg.rules.family.outcomes import family_consequences


def _person(name: str, **extra) -> dict:
    return {"id": name, "name": name.split(":")[-1].title(), "location_id": "loc:square", **extra}


def _simulation(people: dict, *, family: dict | None = None, day: int = 10) -> dict:
    return {"world_model": {"npcs": people, "locations": {}}, "environment": {"absolute_minutes": day * 1440},
            "family": family or {}}


def _doc(simulation: dict) -> dict:
    return {"manifest": {}, "state": {}, "simulation_state": simulation, "runtime_state": {}}


HOUSE = {
    "npc:ada": _person("npc:ada", kin=[{"id": "kin:ada-bryn", "tie": "partner", "with": "npc:bryn", "state": "wed"},
                                       {"id": "kin:ada-cal", "tie": "child", "with": "npc:cal"}]),
    "npc:bryn": _person("npc:bryn", kin=[{"id": "kin:bryn-cal", "tie": "child", "with": "npc:cal"}]),
    "npc:cal": _person("npc:cal", born={"day": -9 * 360, "exact": True},
                       kin=[{"id": "kin:cal-dee", "tie": "sibling", "with": "npc:dee"}]),
    "npc:dee": _person("npc:dee", age_band="youth"),
    "npc:eve": _person("npc:eve", kin=[{"id": "kin:eve-ada", "tie": "child", "with": "npc:ada"}]),  # Ada's mother
}


def test_ties_merge_world_rows_and_read_both_ways():
    sim = _simulation(copy.deepcopy(HOUSE))
    tie = K.ties(sim)["kin:ada-bryn"]
    assert (tie["kind"], tie["a"], tie["b"], tie["state"], tie["source"]) == ("partner", "npc:ada", "npc:bryn", "wed",
                                                                             "authored")
    assert K.ties(sim)["kin:ada-cal"]["a"] == "npc:ada"  # Ada is Cal's parent
    assert K.current_partner(sim, "npc:bryn") == "npc:ada"
    assert K.close_kin(sim, "npc:cal") == {"npc:ada": "parent", "npc:bryn": "parent", "npc:dee": "sibling"}


def test_kin_of_reads_wider_kin_and_never_stores_them():
    sim = _simulation(copy.deepcopy(HOUSE))
    found = kin.kin_of(sim, "npc:cal")
    assert found["npc:eve"]["word"] == "grandparent"
    assert found["npc:ada"]["close"] is True and found["npc:eve"]["close"] is False
    assert kin.kin_of(sim, "npc:bryn")["npc:eve"]["word"] == "parent_in_law"


def test_a_tie_with_a_missing_end_is_ignored():
    people = copy.deepcopy(HOUSE)
    people["npc:ada"]["kin"].append({"id": "kin:ada-ghost", "tie": "sibling", "with": "pop:x:ghost"})
    assert "kin:ada-ghost" not in K.ties(_simulation(people))


def test_partner_invariant_holds_at_the_reducer():
    sim = _simulation(copy.deepcopy(HOUSE))
    assert K.partner_free(sim, "npc:ada", "couple") == "npc:ada already has a partner"
    tie = {"id": "kin:committed:npc:ada:10", "kind": "partner", "a": "hero", "b": "npc:ada", "state": "couple"}
    with pytest.raises(ChangeRejected):
        reduce(_doc(sim), [c.KinTied(tie=tie)])
    ok = {**tie, "id": "kin:committed:npc:dee:10", "b": "npc:eve"}
    document, _ = reduce(_doc(sim), [c.KinTied(tie=ok)])
    with pytest.raises(ChangeRejected):  # an id is never reused
        reduce(document, [c.KinTied(tie=ok)])


def test_a_separated_partner_may_not_wed_again():
    people = copy.deepcopy(HOUSE)
    people["npc:ada"]["kin"][0]["state"] = "separated"
    sim = _simulation(people)
    assert K.current_partner(sim, "npc:ada") == ""
    assert K.partner_free(sim, "npc:ada", "couple") == ""
    assert "separated" in K.partner_free(sim, "npc:ada", "wed")
    sim["world_model"]["family_customs"] = {"separated_may_partner": False}
    assert K.partner_free(sim, "npc:ada", "couple")


def test_kin_untied_ends_a_world_tie_through_tie_changes():
    document, _ = reduce(_doc(_simulation(copy.deepcopy(HOUSE))), [c.KinUntied(tie_id="kin:ada-bryn", day=10,
                                                                               why="parted")])
    family = document["simulation_state"]["family"]
    assert family["tie_changes"]["kin:ada-bryn"] == {"ended": 10, "why": "parted"}
    assert "kin" in document["simulation_state"]["world_model"]["npcs"]["npc:ada"]  # the world's row is untouched
    assert K.current_partner(document["simulation_state"], "npc:ada") == ""
    assert kin.kin_history_of(document["simulation_state"], "npc:ada")[0]["word"] == "former partner"


def test_bands_from_birth_dates_and_stored_bands():
    sim = _simulation(copy.deepcopy(HOUSE))
    assert K.band_and_stage(sim, "npc:cal") == ("child", "young_child")
    assert K.band_of(sim, "npc:dee") == "youth"
    assert K.band_of(sim, "npc:ada") == "adult"
    assert K.minors(sim) == {"npc:cal", "npc:dee"}
    assert K.years_may_be_said(sim, "npc:cal") and not K.years_may_be_said(sim, "npc:dee")
    assert K.band_of(sim, "npc:cal", day=10 + 4 * 360) == "youth"  # everyone with a birth date ages


def test_shields_resolve_close_kin_with_the_authored():
    sim = _simulation(copy.deepcopy(HOUSE))
    assert K.shields_of(sim, "npc:ada", ["group:smiths"]) == ["group:smiths", "npc:bryn", "npc:cal", "npc:eve"]


def test_the_reducer_refuses_every_harm_to_a_minor():
    sim = _simulation(copy.deepcopy(HOUSE))
    fight = {"active": True, "participants": {"npc:cal": {"actor_id": "npc:cal", "npc_id": "npc:cal", "kind": "person",
                                                          "side": "enemy"}}}
    for change in (c.CombatAdvanced(combat_state=fight), c.PersonFinished(npc_id="npc:dee", name="Dee")):
        assert change.harms and set(change.harmed()) & {"npc:cal", "npc:dee"}
        with pytest.raises(ChangeRejected, match="no rule harms a child"):
            reduce(_doc(sim), [change])
    adult = {"active": True, "participants": {"npc:ada": {"actor_id": "npc:ada", "npc_id": "npc:ada",
                                                          "kind": "person", "side": "enemy"}}}
    reduce(_doc(sim), [c.CombatAdvanced(combat_state=adult)])


def test_fold_ins_and_the_narrator_never_make_a_minor_a_victim():
    sim = _simulation(copy.deepcopy(HOUSE))
    quest = {"steps": [{"conditions": [{"defeat": "npc:cal"}]}]}
    assert safety.refused_proposal(sim, "gm_quest_offer", quest)
    assert not safety.refused_proposal(sim, "gm_quest_offer", {"giver_id": "npc:cal", "steps": []})
    assert safety.refused_proposal(sim, "gm_complication", {"target": "npc:dee"})
    assert safety.harm_claimed("The blade cuts Cal down. Ada weeps.", safety.minor_names(sim)) == ["Cal"]
    assert safety.harm_claimed("Cal laughs at the dog.", safety.minor_names(sim)) == []


def test_lineage_walks_through_the_dead_in_birth_order():
    people = {
        "npc:lord": _person("npc:lord", kin=[
            {"id": "kin:l-a", "tie": "child", "with": "npc:elder"},
            {"id": "kin:l-b", "tie": "child", "with": "npc:younger"},
            {"id": "kin:l-c", "tie": "child", "with": "npc:adopted", "by": "adoption"}]),
        "npc:elder": _person("npc:elder", dead=True, born={"day": -40 * 360},
                             kin=[{"id": "kin:e-g", "tie": "child", "with": "npc:grandchild"}]),
        "npc:younger": _person("npc:younger", born={"day": -30 * 360}),
        "npc:grandchild": _person("npc:grandchild", born={"day": -20 * 360}),
        "npc:adopted": _person("npc:adopted", born={"day": -35 * 360}),
    }
    sim = _simulation(people)
    assert kin.lineage_of(sim, "npc:lord") == ["npc:elder", "npc:grandchild", "npc:younger"]
    assert kin.lineage_of(sim, "npc:lord", "blood_and_adoption") == [
        "npc:elder", "npc:grandchild", "npc:adopted", "npc:younger"]


def test_politics_kin_eligibility_reads_the_line():
    from app.apps.rpg.rules.politics import succession

    people = {"npc:lord": _person("npc:lord", dead=True, kin=[{"id": "kin:l-h", "tie": "child", "with": "npc:heir"}]),
              "npc:heir": _person("npc:heir")}
    sim = _simulation(people)
    sim["politics"] = {"polities": {"p": {"offices": {"o": {"kind": "ruler", "holder": "", "last_holder": "npc:lord",
                                                             "eligibility": "kin"}}}}}
    office = sim["politics"]["polities"]["p"]["offices"]["o"]
    assert succession.eligible(sim, "p", office) == ["npc:heir"]


def test_an_heir_is_the_first_of_the_line_not_the_first_by_id():
    from app.apps.rpg.rules.politics import succession

    people = {"npc:lord": _person("npc:lord", dead=True, kin=[{"id": "kin:l-a", "tie": "child", "with": "npc:aa"},
                                                            {"id": "kin:l-z", "tie": "child", "with": "npc:zz"}]),
              "npc:aa": _person("npc:aa", born={"day": -20 * 360}), "npc:zz": _person("npc:zz", born={"day": -30 * 360})}
    office = {"kind": "ruler", "holder": "", "last_holder": "npc:lord", "eligibility": "kin", "succession": "heir"}
    sim = _simulation(people)
    assert succession._line_first(sim, office, ["npc:aa", "npc:zz"]) == "npc:zz"  # the eldest, though "zz" by id


def test_vows_make_a_couple_and_endings_part_it():
    sim = _simulation(copy.deepcopy(HOUSE))
    made, _ = family_consequences(sim, [c.RomanceStageChanged(npc_id="npc:eve", stage="committed", day=10)])
    assert [change.tie["id"] for change in made] == ["kin:committed:npc:eve:10"]
    document, _ = reduce(_doc(sim), made)
    sim = document["simulation_state"]
    assert K.current_partner(sim, "hero") == "npc:eve"
    again, _ = family_consequences(sim, [c.RomanceStageChanged(npc_id="npc:eve", stage="committed", day=12)])
    assert again == []  # an existing partner tie stands as it is
    ended, _ = family_consequences(sim, [c.RomanceEnded(npc_id="npc:eve", by="hero", reason="parted", day=14,
                                                        until=44)])
    assert ended == [c.KinUntied(tie_id="kin:committed:npc:eve:10", day=14, why="parted")]


def test_child_words_are_narrow():
    sim = _simulation({})
    assert ages.band_by_words(sim, "stable boy") == ("child", "young_child")
    assert ages.band_by_words(sim, "page") == ("youth", "adolescent")
    assert ages.band_by_words(sim, "page", member=True) == ("", "")
    for word in ages.NEVER:
        assert ages.band_by_words(sim, word) == ("", "")
    assert ages.band_by_words(sim, "the miller's son") == ("", "")
    assert ages.band_by_words(sim, "the miller's son", workplace="home") == ("child", "young_child")


def test_population_ties_resolve_to_ids_before_the_sort():
    from app.apps.rpg.rules.population import _tie_kept

    kept = [{"id": "pop:u:a", "name": "A", "household": "Mills", "age": 40},
            {"id": "pop:u:b", "name": "B", "household": "Mills", "age": 8},
            {"id": "pop:u:c", "name": "C", "household": "Fords", "age": 30}]
    dropped: list[str] = []
    _tie_kept(kept, {1: "pop:u:a", 2: "pop:u:b", 3: "pop:u:c"},
              {"pop:u:b": ("child", 1), "pop:u:c": ("partner", 1)}, "u", dropped)
    assert kept[1]["kin"] == [{"id": "kin:u:pop:u:a:pop:u:b:parent", "tie": "parent", "with": "pop:u:a"}]
    assert "kin" not in kept[2] and "another household" in dropped[0]


def test_the_upgrade_ties_the_first_vow_and_grandfathers_the_second():
    from app.apps.rpg.session.upgrades.family import upgrade_family

    sim = _simulation(copy.deepcopy(HOUSE))
    del sim["family"]
    sim["relationship_state"] = {"npc:eve": {"romance": {"stage": "committed", "since": 3}},
                                 "npc:ada": {"romance": {"stage": "committed", "since": 5}}}
    sim["world_model"]["npcs"]["npc:urchin"] = _person("npc:urchin", role="street urchin")
    document = upgrade_family(_doc(sim))
    family = document["simulation_state"]["family"]
    assert list(family["ties"]) == ["kin:upgrade:npc:eve"]
    assert family["conflicts"] == {"npc:ada": {"day": 5, "told": False}}
    assert family["rebanded"]["npc:urchin"]["told"] is False
    assert upgrade_family(document) == document  # idempotent
    made, lines = family_consequences(document["simulation_state"], [])
    assert {change.type for change in made} == {"conflict_told", "rebanded_told"} and len(lines) == 2


def test_the_bundle_checks_refuse_a_breach_of_kin():
    from app.apps.rpg.rules.family.checks import kin_findings

    people = [
        {"id": "npc:a", "kin": ["npc:b"]},  # the flat form
        {"id": "npc:b", "born": {"day": 100}, "kin": [{"tie": "child", "with": "npc:c"},
                                                      {"id": "kin:b-c", "tie": "child", "with": "npc:c"}]},
        {"id": "npc:c", "born": {"day": 50}, "kin": [{"id": "kin:c-d", "tie": "partner", "with": "npc:d"},
                                                     {"id": "kin:c-e", "tie": "partner", "with": "npc:e",
                                                      "state": "wed"}]},
        {"id": "npc:d"}, {"id": "npc:e", "kin": [{"id": "kin:e-x", "tie": "sibling", "with": "npc:nobody"}]},
    ]
    assert kin_findings(people) == ["kin:kin:b-c:parent_younger_than_child", "kin:kin:e-x:no_person:npc:nobody",
                                    "kin:npc:a:flat_form", "kin:npc:b:tie_without_id",
                                    "kin:npc:c:more_than_one_partner"]
    assert kin_findings([{"id": "npc:a", "kin": [{"id": "kin:a-b", "tie": "partner", "with": "npc:b"}]},
                         {"id": "npc:b"}]) == []


def test_profiles_keep_marriage_and_children_wishes():
    from app.apps.rpg.rules.dialogue.profiles import _profile_from, as_record, children_wish, marriage_wish

    profile = _profile_from({"bio": "x", "marriage": "for_house", "children": "nonsense"})
    assert (marriage_wish(profile), children_wish(profile)) == ("for_house", "willing")
    assert as_record(profile)["marriage"] == "for_house" and "children" not in as_record(profile)


def test_word_passes_from_kin_once():
    from app.apps.rpg.rules.family.news import word_passing

    sim = _simulation(copy.deepcopy(HOUSE))
    sim["relationship_state"] = {"npc:bryn": {"trust": -37}, "npc:cal": {"trust": 12}}
    made = word_passing(sim, [c.PresenceChanged(location_id="loc:square", present_npc_ids=("npc:ada",))])
    assert made[0] == c.WordPassed(npc_ids=("npc:ada",))
    assert (made[1].npc_id, made[1].delta, made[1].reason, made[1].deed) == ("npc:ada", -7, "kin_word", "npc:bryn")
    document, _ = reduce(_doc(sim), made)
    assert word_passing(document["simulation_state"], [c.DialogueExchanged(npc_id="npc:ada")]) == []


def test_a_death_sends_news_before_its_ties_end_and_it_lands_on_its_day():
    from app.apps.rpg.rules.family.news import family_day, news_of

    sim = _simulation(copy.deepcopy(HOUSE))
    sim["player_state"] = {"location_id": "loc:square"}
    sim["present_npc_state"] = {"location_id": "loc:square", "present_npc_ids": ["npc:ada"]}
    killed, _ = reduce(_doc(sim), [c.PersonFinished(npc_id="npc:ada", name="Ada")])
    sim = killed["simulation_state"]
    made = news_of(sim, [c.PersonFinished(npc_id="npc:ada", name="Ada")])
    sent, untied = made[0], made[1:]
    assert [row["to"] for row in sent.records] == ["npc:bryn", "npc:eve", "npc:cal"]  # partner, parent, child
    assert {row["tie"] for row in sent.records} == {"partner", "parent", "child"}
    assert all(row["due"] == 11 and row["blamed"] is False for row in sent.records)  # no one else saw it
    assert {change.tie_id for change in untied} == {"kin:ada-bryn", "kin:ada-cal", "kin:eve-ada"}
    document, _ = reduce(killed, made)
    assert K.close_kin(document["simulation_state"], "npc:bryn") == {"npc:cal": "child"}
    assert family_day(document["simulation_state"], before=9 * 1440, after=10 * 1440) == ([], [])
    landed, _ = family_day(document["simulation_state"], before=10 * 1440, after=11 * 1440)
    assert {change.type for change in landed} == {"kin_learned"}
    document, _ = reduce(document, landed)
    from app.apps.rpg.rules.dialogue.disposition import state_of_mind

    document["simulation_state"]["environment"]["absolute_minutes"] = 11 * 1440
    assert state_of_mind(document["simulation_state"], "npc:bryn") == "grieving"


@pytest.mark.parametrize(("state", "blamed"), [("awake", True), ("asleep", False)])
def test_kin_are_told_whose_doing_a_killing_was_only_by_someone_awake_to_see_it(state, blamed):
    from app.apps.rpg.rules.family.news import news_of

    people = {**copy.deepcopy(HOUSE), "npc:orl": _person("npc:orl")}
    sim = _simulation(people)
    sim["world_model"]["locations"] = {"loc:square": {"name": "Square"}}
    sim["world_model"]["routines"] = [{"npc_id": "npc:orl", "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": "loc:square", "state": state}]}]
    sim["player_state"] = {"location_id": "loc:square"}
    sim["present_npc_state"] = {"location_id": "loc:square", "present_npc_ids": ["npc:orl"]}
    sent = news_of(sim, [c.PersonFinished(npc_id="npc:ada", name="Ada")])[0]
    assert sent.records and {row["blamed"] for row in sent.records} == {blamed}


def test_news_of_a_killing_blames_the_hero_and_may_swear_a_feud():
    from app.apps.rpg.rules.family.news import FeudEnded, _landing

    sim = _simulation(copy.deepcopy(HOUSE))
    sim["npc_profiles"] = {"npc:bryn": {"bio": "x", "temperament": {"temper": 5}}}
    row = {"to": "npc:bryn", "about": "npc:ada", "event": "killed", "tie": "partner", "blamed": True}
    found = {}
    for seed in range(40):
        sim["rng_seed"] = seed
        made, _ = _landing(sim, "news:x", row, 12, set())
        found[seed] = [change.type for change in made]
    assert all(types[:2] == ["kin_learned", "regard_changed"] for types in found.values())
    assert any("feud_sworn" in types for types in found.values())
    assert not all("feud_sworn" in types for types in found.values())
    del FeudEnded


def test_news_to_someone_dead_first_is_undelivered():
    from app.apps.rpg.rules.family.news import _landing

    people = copy.deepcopy(HOUSE)
    people["npc:bryn"]["dead"] = True
    made, _ = _landing(_simulation(people), "news:x", {"to": "npc:bryn", "event": "died"}, 12, set())
    assert made == [c.KinLearned(record_id="news:x", delivered=False, day=12)]


def test_estate_heirs_go_partner_line_parents_siblings():
    from app.apps.rpg.rules.family.news import estate_heirs_of

    sim = _simulation(copy.deepcopy(HOUSE))
    assert estate_heirs_of(sim, "npc:ada") == ["npc:bryn", "npc:cal", "npc:eve"]
    assert estate_heirs_of(sim, "npc:cal")[:3] == ["npc:ada", "npc:bryn", "npc:dee"]


def test_news_sent_once_an_event_a_day_and_two_deaths_end_a_shared_tie_once():
    from app.apps.rpg.rules.family.news import news_of

    sim = _simulation(copy.deepcopy(HOUSE))
    deaths = [c.PersonFinished(npc_id="npc:ada", name="Ada"), c.PersonFinished(npc_id="npc:bryn", name="Bryn")]
    made = news_of(sim, deaths)
    untied = [change.tie_id for change in made if isinstance(change, c.KinUntied)]
    assert len(untied) == len(set(untied)) and "kin:ada-bryn" in untied
    document, _ = reduce(_doc(sim), made)  # no tie ended twice
    records = made[0].records
    sent_twice = news_of({**sim, "family": {"news": {row["id"]: row for row in records}}}, deaths[:1])
    assert not any(isinstance(change, c.KinNewsSent) for change in sent_twice)


def test_a_minor_of_the_line_is_passed_for_a_kin_office():
    from app.apps.rpg.rules.politics import succession

    people = {"npc:lord": _person("npc:lord", dead=True, kin=[{"id": "kin:l-a", "tie": "child", "with": "npc:kid"},
                                                            {"id": "kin:l-b", "tie": "child", "with": "npc:grown"}]),
              "npc:kid": _person("npc:kid", born={"day": -10 * 360}), "npc:grown": _person("npc:grown", born={
                  "day": -5 * 360 - 30 * 360})}
    sim = _simulation(people)
    office = {"kind": "ruler", "holder": "", "last_holder": "npc:lord", "eligibility": "kin"}
    sim["politics"] = {"polities": {"p": {"offices": {"o": office}}}}
    assert succession.eligible(sim, "p", office) == ["npc:grown"]


def test_the_upgrade_takes_a_child_out_of_fight_romance_and_vows():
    from app.apps.rpg.session.upgrades.family import upgrade_family

    sim = _simulation(copy.deepcopy(HOUSE))
    del sim["family"]
    sim["world_model"]["npcs"]["npc:urchin"] = _person("npc:urchin", role="street urchin")
    sim["relationship_state"] = {"npc:urchin": {"romance": {"stage": "committed", "since": 2}}}
    sim["combat_state"] = {"active": True, "participants": {
        "ally:1": {"actor_id": "npc:urchin", "side": "ally"}, "foe:1": {"npc_id": "npc:eve", "side": "enemy"}},
        "initiative_order": [{"actor_id": "ally:1"}, {"actor_id": "foe:1"}], "current_actor_id": "ally:1"}
    document = upgrade_family(_doc(sim))
    after = document["simulation_state"]
    assert "ties" not in after["family"]  # a vow to someone now a child makes no tie
    assert after["relationship_state"]["npc:urchin"]["romance"]["stage"] == "none"
    assert set(after["combat_state"]["participants"]) == {"foe:1"}
    assert after["family"]["rebanded"]["npc:urchin"]["out_of"] == ["romance", "fight"]


def test_a_minor_heir_holds_the_office_under_a_regent_until_grown():
    from app.apps.rpg.foundation.state import politics_book as S
    from app.apps.rpg.rules.politics import succession

    people = {"npc:lord": _person("npc:lord", dead=True, kin=[{"id": "kin:l-k", "tie": "child", "with": "npc:kid"},
                                                            {"id": "kin:l-w", "tie": "partner", "with": "npc:lady",
                                                             "state": "wed"}]),
              "npc:lady": _person("npc:lady", kin=[{"id": "kin:w-k", "tie": "child", "with": "npc:kid"}]),
              "npc:kid": _person("npc:kid", born={"day": -10 * 360, "exact": True})}
    sim = _simulation(people)
    office = {"kind": "ruler", "holder": "npc:lord", "eligibility": "kin", "succession": "heir"}
    sim["politics"] = {"polities": {"p": {"offices": {"o": office},
                                          "blocs": {"b": {"influence": 3, "members": ["npc:lady"]}}}}}
    filled = succession.fill(sim, "p", 10)
    assert [(change.holder, change.regent) for change in filled] == [("npc:kid", "npc:lady")]
    document, _ = reduce(_doc(sim), filled)
    held = document["simulation_state"]["politics"]["polities"]["p"]["offices"]["o"]
    assert (held["holder"], held["regent"], S.acting(held)) == ("npc:kid", "npc:lady", "npc:lady")
    grown = copy.deepcopy(document["simulation_state"])
    grown["environment"]["absolute_minutes"] = 20 * 360 * 1440  # ten years on: the heir is grown
    came = succession.fill(grown, "p", 20 * 360)
    assert [(change.how, change.holder, change.regent) for change in came] == [("came_of_age", "npc:kid", "")]
    after, _ = reduce(_doc(grown), came)
    held = after["simulation_state"]["politics"]["polities"]["p"]["offices"]["o"]
    assert "regent" not in held and held["holder"] == "npc:kid" and held["last_holder"] == "npc:lord"


def test_a_relation_keeps_its_causes_and_reads_the_strongest():
    sim = _simulation({})
    sim["politics"] = {"polities": {"a": {}, "b": {}}}
    married, _ = reduce(_doc(sim), [c.RelationCaused(key="a|b", cause_id="kin:match:x", cause={
        "state": "ally", "kind": "marriage", "since": 3})])
    rival, _ = reduce(married, [c.DiplomacyMoved(polity_id="a", day=4, relations={"a|b": {
        "state": "rival", "since": 4, "why": "lifted"}})])
    row = rival["simulation_state"]["politics"]["relations"]["a|b"]
    assert (row["state"], row["standing"]["state"]) == ("ally", "rival")  # the marriage holds them allied
    ended, _ = reduce(rival, [c.RelationCaused(key="a|b", cause_id="kin:match:x", cause=None)])
    row = ended["simulation_state"]["politics"]["relations"]["a|b"]
    assert row == {"state": "rival", "since": 4, "why": "lifted"}  # read again from what is left
    gone, _ = reduce(married, [c.RelationCaused(key="a|b", cause_id="kin:match:x", cause=None)])
    assert "a|b" not in gone["simulation_state"]["politics"].get("relations", {})
    with pytest.raises(ChangeRejected):
        reduce(_doc(sim), [c.RelationCaused(key="b|a", cause_id="x", cause={"state": "ally"})])


def test_a_minor_heir_with_no_one_to_act_for_them_leaves_a_regency_never_a_child_alone():
    from app.apps.rpg.rules.politics import succession

    people = {"npc:lord": _person("npc:lord", dead=True, kin=[{"id": "kin:l-k", "tie": "child", "with": "npc:kid"}]),
              "npc:kid": _person("npc:kid", born={"day": -10 * 360, "exact": True}),
              "npc:reeve": _person("npc:reeve")}
    sim = _simulation(people)
    office = {"kind": "ruler", "holder": "npc:lord", "eligibility": "kin", "succession": "heir"}
    sim["politics"] = {"polities": {"p": {"offices": {"o": office}}}}
    filled = succession.fill(sim, "p", 10)
    assert [(change.holder, change.how) for change in filled] == [("", "regency")]
    document, _ = reduce(_doc(sim), filled)
    assert succession.fill(document["simulation_state"], "p", 11) == []  # it stays a regency, quietly
    # one of the polity's own grown people acts for the child where no bloc names one
    sim["politics"]["polities"]["p"]["offices"]["r"] = {"kind": "officer", "holder": "npc:reeve"}
    filled = succession.fill(sim, "p", 10)
    assert [(change.holder, change.regent) for change in filled] == [("npc:kid", "npc:reeve")]
    ruled, _ = reduce(_doc(sim), filled)
    ruled["simulation_state"]["world_model"]["npcs"]["npc:reeve"]["dead"] = True  # the regent dies, no one else
    lost = succession.fill(ruled["simulation_state"], "p", 12)
    assert [(change.holder, change.how) for change in lost if change.office_id == "o"] == [("", "heir_waits")]
    waiting, _ = reduce(ruled, lost)
    held = waiting["simulation_state"]["politics"]["polities"]["p"]["offices"]["o"]
    assert (held["holder"], held["last_holder"]) == ("", "npc:lord")  # the line stays the lord's, not the child's
    sim = waiting["simulation_state"]
    sim["world_model"]["npcs"]["npc:aunt"] = _person("npc:aunt")
    sim["politics"]["polities"]["p"]["offices"]["r"] = {"kind": "officer", "holder": "npc:aunt"}
    back = succession.fill(sim, "p", 13)
    assert [(change.holder, change.regent) for change in back if change.office_id == "o"] == [("npc:kid", "npc:aunt")]


def test_a_feud_cause_leaves_its_relation_wherever_it_was_set():
    from app.apps.rpg.rules.politics.matches import feud_rival

    sim = _simulation({})
    sim["politics"] = {"polities": {"a": {}, "b": {}}}
    caused, _ = reduce(_doc(sim), [c.RelationCaused(key="a|b", cause_id="feud:x", cause={"state": "rival"})])
    ended = feud_rival(caused["simulation_state"], {"id": "feud:x", "avenger": "npc:gone"}, open_=False)
    assert [(change.key, change.cause) for change in ended] == [("a|b", None)]  # the avenger holds no office now


def test_two_kin_killed_the_same_day_swear_one_feud_and_post_one_price(monkeypatch: pytest.MonkeyPatch) -> None:
    """Review 2026-12-17: two deaths reaching one avenger the same day swore two feuds and posted a price twice,
    which the law refused, failing every turn across that midnight."""
    from app.apps.rpg.rules.crime import bounties
    from app.apps.rpg.rules.family.news import family_day

    monkeypatch.setattr(bounties, "private_posted", lambda sim, avenger: [c.BountyPosted(
        law_id=f"private:{avenger}", bounty_id="b1", amount=1, from_account="acct", day=12)])
    news = {"news:a": {"to": "npc:bryn", "about": "npc:ada", "event": "killed", "tie": "partner", "blamed": True,
                       "status": "due", "due": 12},
            "news:b": {"to": "npc:bryn", "about": "npc:cal", "event": "killed", "tie": "child", "blamed": True,
                       "status": "due", "due": 12}}
    swore = 0
    for seed in range(40):
        sim = _simulation(copy.deepcopy(HOUSE), family={"news": copy.deepcopy(news)})
        sim["npc_profiles"] = {"npc:bryn": {"bio": "x", "temperament": {"temper": 5}}}
        sim["rng_seed"] = seed
        made, _ = family_day(sim, before=11 * 1440, after=12 * 1440)
        sworn = [change for change in made if change.type == "feud_sworn"]
        assert len(sworn) <= 1 and len([change for change in made if change.type == "bounty_posted"]) == len(sworn)
        swore += len(sworn)
    assert swore  # a hot temper still swears one
