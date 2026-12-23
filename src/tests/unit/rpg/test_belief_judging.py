"""Judging (docs/rpg/design/belief-and-culture.md, sections 5.1, 7 and 16): taboos broken by committed acts, the
witnesses moved by their creed and culture, the members' ``profaned`` deed, word's two kinds and the standing."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.belief import judging as J
from app.apps.rpg.rules.belief import standing as St
from app.apps.rpg.rules.belief import taboos as T
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.belief.creeds import merged_leanings
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.rules.word import reputation as Rep
from app.apps.rpg.rules.word import state as WS
from app.apps.rpg.rules.word import travel as WT

DAY = 1440
NOW = 10


def _creed(creed_id: str, **more) -> dict:
    return {"id": creed_id, "name": creed_id.title(), "kind": "faith", **more}


def _block() -> dict:
    return {
        "creeds": [_creed("hill", tenets={"mercy": "for"},
                          taboos=["kill_in_sacred_place", "violence_in_sacred_place", "eat:meat"],
                          rites=["offering", "service"], observance_places=[{"location": "shrine"}]),
                   _creed("sun", tenets={"law": "for"})],
        "cultures": [{"id": "valley", "name": "Valley folk", "taboos": ["theft_from_sacred_place"]}],
        "places": {"town": {"creeds": {"hill": 700, "sun": 300}, "culture": "valley"}},
    }


def _locations() -> dict:
    return {place: {"location_id": place, "name": place.title(), "kind": "town", "region_id": "r",
                    "land": {"settlement": "town"}} for place in ("town", "shrine", "inn")}


PEOPLE = {
    "zeal": {"name": "Zeal", "creed": "hill", "devotion": "zealous"},
    "obs": {"name": "Obs", "creed": "hill", "devotion": "observant"},
    "lax": {"name": "Lax", "creed": "hill", "devotion": "lax"},
    "sunny": {"name": "Sunny", "creed": "sun", "devotion": "devout"},
    "none": {"name": "Nobody", "creed": "none"},
}


def _document(mode: str = "usual", *, hero_creed: str = "hill", at: str = "shrine") -> dict:
    belief, findings = W.checked(_block(), calendar={}, locations=_locations(), regions=["r"])
    assert findings == []
    npcs = {npc: {"id": npc, "location_id": "town", **row} for npc, row in PEOPLE.items()}
    return {"manifest": {"id": "c", "schema_version": 56},
            "state": {"player": {"name": "Asha"}, "word_heard": []},
            "simulation_state": {
                "rng_seed": 7, "environment": {"absolute_minutes": NOW * DAY},
                "world_model": {"locations": _locations(), "belief": belief, "npcs": npcs},
                "player_state": {"location_id": at}, "word": WS.empty(),
                "campaign_rules": {"settings": {"customs_faith": mode}},
                "belief": {"creed": {"held": hero_creed, "since": None, "past": []}} if hero_creed else {}}}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


# --- taboos -----------------------------------------------------------------------------------------------------


def test_a_killing_at_an_observance_place_breaks_its_creeds_taboos_once_an_act() -> None:
    sim = _sim(_document())
    act = c.ActCommitted(kind="killing", place_id="shrine", victim_id="obs", act_id="a1", minute=NOW * DAY)
    made, _lines = T.taboos_broken(sim, [act, c.PersonFinished(npc_id="obs")])
    assert len(made) == 1
    broken = made[0]
    assert (broken.act, broken.place, broken.sacred) == ("person:obs", "shrine", True)
    assert T.violations(broken) == [("creed", "hill", "kill_in_sacred_place"),
                                    ("creed", "hill", "violence_in_sacred_place")]


def test_a_theft_at_a_sacred_place_breaks_the_local_cultures_taboo_whatever_the_creed() -> None:
    sim = _sim(_document())
    made, _lines = T.taboos_broken(sim, [c.ActCommitted(kind="theft", place_id="shrine", act_id="t1", minute=0)])
    assert [T.violations(change) for change in made] == [[("culture", "valley", "theft_from_sacred_place")]]


def test_nothing_is_broken_away_from_a_sacred_place_or_in_a_world_without_belief() -> None:
    sim = _sim(_document())
    assert T.taboos_broken(sim, [c.ActCommitted(kind="killing", place_id="inn", victim_id="obs", act_id="a",
                                                minute=0)]) == ([], [])
    sim["world_model"].pop("belief")
    assert T.taboos_broken(sim, [c.PersonFinished(npc_id="obs")]) == ([], [])


def test_eating_what_the_heros_creed_forbids_breaks_it_once_a_day() -> None:
    document = _document(at="inn")
    meal = c.NeedsChanged(hunger=-30, by="act", goods="meat")
    made, _lines = T.taboos_broken(_sim(document), [meal])
    assert [(change.act, change.everyday) for change in made] == [(f"eat:meat:{NOW}", ["creed:hill|eat:meat"])]
    document = reduce(document, made)[0]
    assert T.taboos_broken(_sim(document), [meal]) == ([], [])  # the same day: broken already
    assert T.taboos_broken(_sim(_document(at="inn", hero_creed="")), [meal]) == ([], [])  # another's creed binds not


# --- the witness table ------------------------------------------------------------------------------------------


def _seen(npc_id: str, event: str, subject: str) -> c.MemoryNoted:
    return c.MemoryNoted(npc_id=npc_id, memory_id=f"m:{npc_id}:{event}", kind="saw", subject=subject, event=event,
                         text="seen")


def _killing() -> c.TabooBroken:
    return c.TabooBroken(act="person:x", place="shrine", day=NOW, sacred=True,
                         holders=[{"kind": "creed", "id": "hill", "taboos": ["kill_in_sacred_place"]},
                                  {"kind": "culture", "id": "valley", "taboos": ["violence_in_sacred_place"]}])


@pytest.mark.parametrize("mode, npc_id, move", [
    ("usual", "zeal", -10), ("usual", "obs", -5), ("usual", "lax", -3),  # lax: the culture's taboo, observant
    ("usual", "sunny", -3),  # another creed: their culture's alone
    ("strict", "obs", -8), ("strict", "lax", -5), ("strict", "zeal", -10),
])
def test_each_witness_is_moved_once_by_the_strongest_of_what_they_saw(mode, npc_id, move) -> None:
    sim = _sim(_document(mode))
    changes = [_killing(), _seen(npc_id, "profaned", "person:x")]
    made, _lines = J.judging(sim, changes)
    assert [(change.npc_id, change.delta, change.reason) for change in made] == [(npc_id, move, "creed")]


def test_light_moves_nobody_and_members_are_partys() -> None:
    changes = [_killing(), _seen("zeal", "profaned", "person:x")]
    assert J.judging(_sim(_document("light")), changes) == ([], [])
    sim = _sim(_document())
    sim["player_state"]["party_state"] = {"companions": [{"npc_id": "zeal", "name": "Zeal"}]}
    assert J.judging(sim, changes) == ([], [])


def test_a_deed_the_tenets_favour_moves_a_stranger_by_their_devotion() -> None:
    from app.apps.rpg.rules.party.deeds import deed_subject

    sim = _sim(_document())
    made, _lines = J.judging(sim, [_seen("zeal", "saw_deed", deed_subject(3, "spared")),
                                   _seen("obs", "saw_deed", deed_subject(3, "spared")),
                                   _seen("lax", "saw_deed", deed_subject(3, "spared"))])
    assert [(change.npc_id, change.delta) for change in made] == [("obs", 1), ("zeal", 3)]


def test_judging_leanings_follow_devotion() -> None:
    own, tenets = (("mercy", "against"), ("gain", "for")), (("mercy", "for"), ("law", "for"))
    assert merged_leanings(own, tenets, "lax") == own
    assert merged_leanings(own, tenets, "observant") == (*own, ("law", "for"))
    assert merged_leanings(own, tenets, "zealous") == (*tenets, ("gain", "for"))


# --- word and standing ------------------------------------------------------------------------------------------


def _word(sim: dict, word_id: str, act: str, *, belief: dict, minute: int = NOW * DAY) -> c.WordMade:
    row = R.word_row(word_id=word_id, act=act, day=NOW, minute=minute, source="seen", actor=WS.HERO,
                     place="town", settlement="town", witnesses=["obs"])
    row["belief"] = belief
    return R.made(row, [WT.transmission(sim, kind="release", origin="town", day=NOW, weight=2, named=True,
                                        start_band="here")])


def _profaned(sim: dict, word_id: str, *holders: tuple[str, str]) -> c.WordMade:
    return _word(sim, word_id, "profaned", belief={"violations": [{"kind": kind, "id": holder, "taboo": "t"}
                                                                  for kind, holder in holders], "sacred": False})


def test_profanation_heard_lowers_a_creeds_standing_to_its_cap_and_light_leaves_it_out() -> None:
    document = _document(at="town")
    sim = _sim(document)
    words = [_profaned(sim, f"p{n}", ("creed", "hill")) for n in range(4)]
    sim = _sim(reduce(document, words)[0])
    assert St.points(sim, "hill", "town", NOW) == -3
    assert St.standing(sim, "hill", "town", NOW) == "doubted"
    sim["campaign_rules"]["settings"]["customs_faith"] = "strict"
    assert (St.points(sim, "hill", "town", NOW), St.standing(sim, "hill", "town", NOW)) == (-4, "shunned")
    sim["campaign_rules"]["settings"]["customs_faith"] = "light"
    assert St.points(sim, "hill", "town", NOW) == 0
    assert "profane" not in Rep.reputation(sim, "town", NOW)["traits"]


def test_forgiveness_leaves_earlier_records_out_and_renouncing_counts_once() -> None:
    document = _document(at="town")
    sim = _sim(document)
    words = [_profaned(sim, "early", ("creed", "hill")),
             _word(sim, "r1", "renounced", belief={"creed": "hill"}),
             _word(sim, "r2", "renounced", belief={"creed": "hill"}, minute=NOW * DAY + 5)]
    document = reduce(document, words)[0]
    sim = _sim(document)
    sim["belief"]["forgiven_through"] = {"hill": NOW * DAY}
    assert St.points(sim, "hill", "town", NOW) == -1  # the renouncing alone, once


def test_rites_in_the_last_thirty_days_raise_standing() -> None:
    sim = _sim(_document(at="town"))
    sim["belief"]["rites"] = {"hill": {"service": NOW - 3, "pilgrimage": NOW - 10, "offering": NOW - 29}}
    assert St.points(sim, "hill", "town", NOW) == 3  # min(2, 1 + 2) + 1
    assert St.standing(sim, "hill", "town", NOW) == "welcome"
    sim["belief"]["rites"] = {"hill": {"service": NOW - 30}}
    assert St.points(sim, "hill", "town", NOW) == 0


def test_a_culture_leaves_out_records_that_also_offend_the_persons_creed() -> None:
    document = _document(at="town")
    sim = _sim(document)
    words = [_profaned(sim, "both", ("creed", "hill"), ("culture", "valley")),
             _profaned(sim, "culture_only", ("culture", "valley"))]
    sim = _sim(reduce(document, words)[0])
    assert St.culture_points(sim, "valley", "obs", NOW) == -1
    assert St.culture_points(sim, "valley", "sunny", NOW) == -2
    assert St.culture_term(sim, "sunny", NOW) == -1


def test_the_creed_term_is_held_by_devotion_and_light_keeps_only_a_gain() -> None:
    document = _document(at="town")
    sim = _sim(document)
    sim = _sim(reduce(document, [_profaned(sim, f"p{n}", ("creed", "hill")) for n in range(3)])[0])
    assert (St.creed_term(sim, "zeal", NOW), St.creed_term(sim, "obs", NOW), St.creed_term(sim, "lax", NOW)) == (
        -1, -1, 0)
    sim["campaign_rules"]["settings"]["customs_faith"] = "light"
    assert St.creed_term(sim, "zeal", NOW) == 0


def test_word_makes_one_profaned_word_an_act_carrying_its_holders() -> None:
    from app.apps.rpg.rules.word.deeds import deeds

    sim = _sim(_document())
    changes = [_killing(), _seen("obs", "profaned", "person:x")]
    made, _lines = deeds(sim, changes, seen={"place": "shrine", "day": NOW, "minute": NOW * DAY, "awake": ["obs"]})
    rows = [change.word for change in made if isinstance(change, c.WordMade) and change.word["act"] == "profaned"]
    assert len(rows) == 1
    assert rows[0]["witnesses"] == ["obs"]
    assert {(row["kind"], row["id"]) for row in rows[0]["belief"]["violations"]} == {("creed", "hill"),
                                                                                    ("culture", "valley")}
    assert R.TRAITS["profaned"] == ("profane",) and Rep.DEFAULT_SIGN["profane"] == -1
    # the same subject profaned again later that day is a word of its own (review round 2)
    first = reduce(_document(), made)[0]
    again, _lines = deeds(_sim(first), changes,
                          seen={"place": "shrine", "day": NOW, "minute": NOW * DAY + 90, "awake": ["obs"]})
    assert [change.word["act"] for change in again if isinstance(change, c.WordMade)].count("profaned") == 1


# --- people's memory and party ----------------------------------------------------------------------------------


def _at_shrine(document: dict) -> dict:
    sim = _sim(document)
    for npc in sim["world_model"]["npcs"].values():
        npc["location_id"] = "shrine"
    sim["present_npc_state"] = {"location_id": "shrine", "present_npc_ids": sorted(PEOPLE)}
    return sim


def test_those_who_saw_a_taboo_broken_remember_it_and_strangers_note_deeds_their_creed_judges() -> None:
    from app.apps.rpg.rules.people_memory import witnessed

    sim = _at_shrine(_document())
    noted = witnessed(sim, [_killing()], revision=4)
    assert sorted(change.npc_id for change in noted if change.event == "profaned") == sorted(PEOPLE)
    assert all(change.subject == "person:x" for change in noted if change.event == "profaned")
    spared = [c.YieldedSettled(npc_id="obs", finished=False)]
    saw = sorted(change.npc_id for change in witnessed(sim, spared, revision=4) if change.event == "saw_deed")
    assert saw == ["lax", "zeal"]  # the one spared, and a creed silent on mercy, note nothing
    sim["campaign_rules"]["settings"]["customs_faith"] = "light"
    assert not [change for change in witnessed(sim, spared, revision=4) if change.event == "saw_deed"]


def test_a_member_who_saw_it_is_moved_by_the_table_inside_the_cap() -> None:
    from app.apps.rpg.rules.party import deeds as P

    sim = _sim(_document())
    sim["player_state"]["party_state"] = {"companions": [{"npc_id": "zeal", "name": "Zeal"}]}
    assert P._profaned(sim, [_killing(), _seen("zeal", "profaned", "person:x")], "zeal") == -10
    assert P._profaned(sim, [_killing(), _seen("obs", "profaned", "person:x")], "zeal") == 0
    sim["campaign_rules"]["settings"]["customs_faith"] = "light"
    assert not P._believing(sim)


def test_belief_runs_in_its_slots_of_the_turns_consequences() -> None:
    """Section 15: ``taboos`` between crime's consequences and witnessing; ``judging`` after it, before the party."""
    from pathlib import Path

    from app.apps.rpg.session.turn import consequences

    text = Path(consequences.__file__).read_text(encoding="utf-8")
    steps = ["crime_consequences(simulation", "taboos_broken(simulation", "(witnessed(simulation",
             "belief_judging(simulation", "belief_course(simulation", "party_deeds(simulation"]
    at = [text.index(step) for step in steps]
    assert at == sorted(at)
