"""Political kits and polities (docs/rpg/design/politics.md, sections 1, 5 to 7; build step 4)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.apps.rpg.rules.politics import kits as K
from app.apps.rpg.rules.politics import polities as P
from app.apps.rpg.rules.politics import succession

RPG = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg"


def test_every_kit_is_valid_and_names_no_world() -> None:
    assert len(K.KITS) == 11
    for kit in K.KITS.values():
        assert kit.forms and set(kit.forms) <= set(K.FORMS)
        assert set(kit.moves) <= set(K.MOVES) and {"appoint", "ransom"} <= set(kit.moves)
        assert set(kit.challenges) <= set(K.CHALLENGES) and "secession" in kit.challenges
        assert kit.nearest in ("feudal", "corporate", "civic", "warlord", "theocratic")
        assert 0 <= kit.aggression_k <= 1000 and kit.tier(0) == kit.tiers[0] and kit.tier(100) == kit.tiers[-1]
    text = (RPG / "rules" / "politics" / "kits.py").read_text(encoding="utf-8")
    assert not re.search(r"Aurelia|Vesper|Market Road|Valecourt|Synod|Frost Haven", text)  # AL021


def test_the_kit_comes_from_the_polity_else_the_era() -> None:
    assert K.kit_of({"kit": "clan"}, "future").id == "clan"
    assert K.kit_of({}, "future").id == "corporate" and K.kit_of({}, "post_collapse").id == "warlord"
    assert K.kit_of({"kit": "nonsense"}, "").id == "feudal"
    assert K.weighted(K.KITS["corporate"], "surplus") == 3 and K.weighted(K.KITS["warlord"], "unrest") == 0
    assert not K.KITS["syndicate"].sovereign and not K.KITS["corporate"].besieges


def test_an_authored_polity_from_its_faction_row() -> None:
    row = {"id": "faction:x:council", "name": "the Council", "leader": "npc:mayor",
           "polity": {"kit": "civic", "form": "ruler_and_council", "ground": ["location:x:town"],
                      "seat": "location:x:hall",
                      "offices": {"office:mayor": {"kind": "ruler"}, "office:seat-1": {"kind": "seat", "bloc": "bloc:a"}},
                      "blocs": {"bloc:a": {"influence": 60, "stances": {"crime": 2, "trade": 9}},
                                "bloc:b": {"influence": 40}}}}
    made = P.authored(row)
    assert made["kit"] == "civic" and made["form"] == "ruler_and_council" and made["ground"] == ["location:x:town"]
    assert made["offices"]["office:mayor"] == {"title": "mayor", "kind": "ruler", "holder": "npc:mayor",
                                               "succession": "elected", "eligibility": "member"}
    assert made["blocs"]["bloc:a"]["stances"] == {"crime": 2, "trade": 2}  # clamped to -2..+2
    assert made["legitimacy"] == P.STARTING_LEGITIMACY and made["sits"] == 7
    assert P.authored({"id": "faction:y", "name": "Y"}) == {}  # no polity block: no polity
    bare = P.authored({"id": "faction:z", "polity": {"kit": "feudal"}})
    assert bare["form"] == "ruler" and "office:ruler" in bare["offices"]
    assert sum(bloc["influence"] for bloc in bare["blocs"].values()) == 100  # the kit's archetypes
    assert P.from_factions([row, {"id": "faction:y"}]) == {"faction:x:council": made}


def test_checks_find_what_an_authored_world_breaks() -> None:
    good = P.authored({"id": "a", "polity": {"kit": "feudal", "ground": ["r1"]}})
    vassal = P.authored({"id": "b", "polity": {"kit": "feudal", "ground": ["r1"], "liege": "a"}})
    rival = P.authored({"id": "c", "polity": {"kit": "feudal", "ground": ["r1"]}})
    places, people = {"r1"}, {"npc:a"}
    assert P.checks({"a": good, "b": vassal}, P.vassalages_from([{"id": "b", "polity": {"liege": "a"}}]),
                    places=places, people=people) == []
    found = P.checks({"a": good, "c": rival}, {}, places=places, people=people)
    assert found == ["r1: sovereign to both a and c"]
    broken = {**good, "blocs": {"x": {"influence": 30}}, "ground": ["nowhere"],
              "offices": {"o": {"kind": "ruler", "holder": "npc:ghost"}}}
    assert set(P.checks({"a": broken}, {}, places=places, people=people)) == {
        "a: its blocs' influence does not sum to 100", "a: no place or region nowhere",
        "a: o is held by no one the world knows (npc:ghost)"}
    cycle = {"a>b": {"liege": "a", "vassal": "b"}, "b>a": {"liege": "b", "vassal": "a"}}
    assert any("cycle" in line for line in P.checks({}, cycle, places=places, people=people))
    syndicate = P.authored({"id": "s", "polity": {"kit": "syndicate", "ground": ["r1"]}})
    assert "s: a syndicate polity holds no sovereign ground" in P.checks({"s": syndicate}, {}, places=places,
                                                                         people=people)


def test_runtime_polities_have_stable_ids_names_a_cap_and_dissolve_only_empty() -> None:
    assert P.runtime_id("founded", "location:ford", 212) == "polity:founded:ford:212"
    assert P.runtime_name(K.KITS["civic"], "the Ford") == "the Free Town of the Ford"
    assert P.runtime_name(K.KITS["corporate"], "the Ford", "Ardyn") == "Ardyn Holdings"
    assert P.runtime_name(K.KITS["feudal"], "Ford", templates={"feudal": "the March of {place}"}) == "the March of Ford"
    runtime = {"origin": {"kind": "runtime"}, "offices": {}, "empty_since": 10}
    sim = {"politics": {"polities": {f"polity:r:{i}:0": runtime for i in range(12)}}}
    assert P.runtime_count(sim) == 12 and not P.may_make(sim)
    pid = "polity:r:0:0"
    assert P.dissolving(sim, pid, cash=0, day=40) and not P.dissolving(sim, pid, cash=0, day=39)
    assert not P.dissolving(sim, pid, cash=1, day=40)  # coin left
    held = json.loads(json.dumps(sim))
    held["politics"]["relations"] = {f"{pid}|polity:r:1:0": "war"}
    assert not P.dissolving(held, pid, cash=0, day=40)  # a war
    authored = {"politics": {"polities": {"faction:a": {"origin": {"kind": "authored"}, "empty_since": 0}}}}
    assert not P.dissolving(authored, "faction:a", cash=0, day=999)


def _founded(polity_id: str, kind: str = "runtime") -> dict:
    return {"kit": "warlord", "form": "ruler", "name": polity_id, "origin": {"kind": kind}, "ground": [],
            "offices": {}, "blocs": {}, "legitimacy": 60}


def test_the_reducer_founds_refuses_and_dissolves_runtime_polities() -> None:
    import pytest

    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce

    doc = {"simulation_state": {}, "runtime_state": {}}
    doc, _ = reduce(doc, [c.PolityFounded(polity_id="polity:seized:ford:3", polity=_founded("polity:seized:ford:3"))])
    assert list(doc["simulation_state"]["politics"]["polities"]) == ["polity:seized:ford:3"]
    with pytest.raises(ChangeRejected):  # one id once
        reduce(doc, [c.PolityFounded(polity_id="polity:seized:ford:3", polity=_founded("polity:seized:ford:3"))])
    many = [c.PolityFounded(polity_id=f"polity:seized:p{n}:1", polity=_founded(f"p{n}")) for n in range(P.RUNTIME_MOST - 1)]
    full, _ = reduce(doc, many)
    with pytest.raises(ChangeRejected):  # the cap (Q-365)
        reduce(full, [c.PolityFounded(polity_id="polity:seized:one-more:1", polity=_founded("one-more"))])
    authored, _ = reduce(full, [c.PolityFounded(polity_id="faction:crown", polity=_founded("crown", "authored"))])
    with pytest.raises(ChangeRejected):  # an authored polity never dissolves
        reduce(authored, [c.PolityDissolved(polity_id="faction:crown")])
    gone, _ = reduce(doc, [c.PolityDissolved(polity_id="polity:seized:ford:3")])
    assert gone["simulation_state"]["politics"]["polities"] == {}


def test_the_card_names_the_sovereign_what_differs_and_only_met_holders() -> None:
    from app.apps.rpg.rules.politics.card import polity_card

    council = P.authored({"id": "faction:council", "name": "the Council", "polity": {
        "kit": "civic", "form": "council", "ground": ["region:town"],
        "offices": {"office:speaker": {"kind": "chair", "holder": "npc:bran"},
                    "office:seat": {"kind": "seat", "holder": "npc:elara"},
                    "office:empty": {"kind": "seat"}}}})
    simulation = {"world_model": {"locations": {"location:square": {"region_id": "region:town"}},
                                  "watch": [{"location_id": "location:square", "group_id": "faction:watch"}]},
                  "politics": {"polities": {"faction:council": council}}}
    card = polity_card(simulation, "location:square", met={"npc:bran": "Bran"}, names={"faction:watch": "the Watch"})
    assert card["sovereign"] == "the Council"
    assert card["differs"] == [{"authority": "law", "holder": "the Watch"}]
    assert (card["kit"], card["form"], card["legitimacy"]["tier"]) == ("civic", "a council", "held")
    assert {"office": "speaker", "name": "Bran"} in card["holders"]
    assert {"office": "councillor"} in card["holders"]  # Elara's seat, named by its office alone
    assert any(row.get("vacant") for row in card["holders"])
    assert "Elara" not in json.dumps(card)  # not met
    assert polity_card({"world_model": {}}, "location:square", met={}) is None


def test_an_author_leaves_an_office_open_and_names_a_blocs_people() -> None:
    row = {"id": "a", "polity": {"kit": "syndicate", "offices": {
        "office:ruler": {"kind": "ruler", "holder": "npc:a", "vacant": True},  # a held office is not open
        "office:steward": {"kind": "officer", "vacant": True}},
        "blocs": {"bloc:x": {"influence": 100, "members": ["npc:b", "npc:a"]}}}}
    made = P.authored(row)
    assert made["offices"]["office:steward"]["vacant"] is True and "vacant" not in made["offices"]["office:ruler"]
    assert made["blocs"]["bloc:x"]["members"] == ["npc:a", "npc:b"]
    simulation = {"politics": {"polities": {"a": made}}, "world_model": {"npcs": {"npc:a": {}, "npc:b": {}}}}
    assert succession.vacancies(simulation, "a") == ["office:steward"]
    made["shares"] = {"bloc:x": 60, "npc:a": 30, "npc:ghost": 10}
    assert P.checks({"a": made}, {}, places=set(), people={"npc:a"}) == [
        "a: bloc:x has a member no one in the world knows (npc:b)", "a: shares are held by no one the world knows (npc:ghost)"]
