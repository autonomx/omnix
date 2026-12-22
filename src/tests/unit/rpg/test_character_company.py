"""What the road with the hero makes of a companion (docs/rpg/design/conduct-and-character.md, section 7): what each of
them saw, whom it has changed and when, and what they say of it."""
from __future__ import annotations

from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import conduct_book as C
from app.apps.rpg.foundation.state.changes import (
    CharacterChanged,
    CompanionSaw,
    MemoryNoted,
    RestTaken,
    YieldedSettled,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.character import company, day as D, now, table as T
from app.apps.rpg.rules.party.deeds import DEEDS
from app.apps.rpg.rules.party.voice import interjection
from app.apps.rpg.rules.people_memory import witnessed
from tests.unit.rpg.test_party_bond import DACE, INES, KIN, REVISION, _document, _member, _profile, _simulation

JOINED = 5
DAY = JOINED + T.EXAMPLE_DAYS


def _party(*, day: int = DAY, setting: str = "usual", trust: int = 45, dace: dict | None = None, **state) -> dict:
    simulation = _simulation(members=[_member(DACE, joined_at=JOINED * 1440), _member(INES, joined_at=JOINED * 1440)],
                             trust={DACE: trust, INES: trust},
                             profiles={DACE: _profile(dace or {}), INES: _profile({"mercy": "against"})})
    simulation["environment"]["absolute_minutes"] = day * 1440
    simulation["campaign_rules"] = {"settings": {"people_change": setting}}
    simulation["combat_state"] = {"active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "c:1",
                                  "participants": {KIN: {"actor_id": KIN, "npc_id": KIN, "side": "enemy", "hp": 0,
                                                         "max_hp": 12}}}
    return {**simulation, **state}


def _saw(simulation: dict, *changes, seen: tuple[str, ...] | None = None) -> list:
    """The company's own step, after the witnesses: ``seen`` leaves only those who saw it."""
    known = [change for change in witnessed(simulation, list(changes), revision=REVISION)
             if seen is None or not isinstance(change, MemoryNoted) or change.npc_id in seen]
    made, lines = company.company(simulation, [*changes, *known], before=simulation, player=True)
    assert lines == []
    return made


def _tally(*rows: tuple[str, int, int]) -> dict:
    return {scale: {"for": good, "against": bad} for scale, good, bad in rows}


def _seen(simulation: dict, npc_id: str, *rows: tuple[str, int, int]) -> dict:
    return {**simulation, "characters": {B.SEEN: {npc_id: _tally(*rows)}}}


def _ready(simulation: dict, day: int = DAY) -> list[tuple[str, str, str]]:
    return [(one.person, one.moves[0].what, one.moves[0].stance) for one in company.ready(simulation, day)]


def test_every_kind_a_member_may_see_is_one_the_party_and_the_conduct_table_know() -> None:
    assert set(company.SEEN_AS) <= set(C.WEIGHTS)
    assert {kind for kinds in company.SEEN_AS.values() for kind in kinds} <= set(DEEDS)


def test_a_deed_goes_on_the_tally_of_whoever_saw_it_and_of_nobody_else() -> None:
    simulation = _party()
    [saw] = _saw(simulation, YieldedSettled(npc_id=KIN))
    assert [(row.npc_id, row.scale, row.good, row.bad) for row in saw.tallies] == [
        (DACE, "mercy", 1, 0), (INES, "mercy", 1, 0)]
    [saw] = _saw(simulation, YieldedSettled(npc_id=KIN), seen=(INES,))
    assert [row.npc_id for row in saw.tallies] == [INES]
    assert _saw(simulation, YieldedSettled(npc_id=KIN), seen=()) == []
    held = reduce(_document(simulation), [saw, saw])[0]["simulation_state"]["characters"]
    assert held == {B.SEEN: {INES: {"mercy": {"for": 2, "against": 0}}}}


def test_a_tally_goes_with_the_member_with_their_change_and_with_the_setting() -> None:
    simulation = _seen(_party(), KIN, ("mercy", 3, 0))  # no member, or one no more
    assert _saw(simulation) == [CompanionSaw(left=[KIN])]
    assert _saw(_seen(_party(), DACE, ("mercy", 3, 0))) == []
    off = _seen(_party(setting="off"), DACE, ("mercy", 3, 0))
    assert _saw(off, YieldedSettled(npc_id=KIN)) == [CompanionSaw(left=[DACE])]
    swayed = _seen(_party(), DACE, ("mercy", 3, 0))
    swayed["characters"][B.SWAYED] = [DACE]
    [saw] = _saw(swayed, YieldedSettled(npc_id=KIN))
    assert saw.left == [DACE] and [row.npc_id for row in saw.tallies] == [INES]


def test_it_takes_sixty_days_a_friend_and_eight_deeds_three_in_four_the_same_way() -> None:
    assert _ready(_seen(_party(), DACE, ("mercy", 8, 0))) == [(DACE, "mercy", "for")]
    assert _ready(_seen(_party(), DACE, ("mercy", 2, 6))) == [(DACE, "mercy", "against")]
    assert _ready(_seen(_party(), DACE, ("mercy", 7, 0))) == []
    assert _ready(_seen(_party(), DACE, ("mercy", 3, 6))) == []
    assert _ready(_seen(_party(), DACE, ("mercy", 8, 0)), DAY - 1) == []
    assert _ready(_seen(_party(trust=39), DACE, ("mercy", 8, 0))) == []


def test_who_leans_as_the_hero_acts_has_nothing_to_learn_and_the_next_scale_speaks() -> None:
    simulation = _seen(_party(dace={"mercy": "for"}), DACE, ("mercy", 9, 0), ("honesty", 0, 8))
    assert _ready(simulation) == [(DACE, "honesty", "against")]
    assert _ready(_seen(_party(dace={"mercy": "for"}), DACE, ("mercy", 9, 0))) == []


def test_the_day_changes_them_once_and_it_costs_the_settlement_nothing(monkeypatch) -> None:
    monkeypatch.setattr(D, "_leaves_a_mark", lambda *_: True)
    simulation = _seen(_party(), DACE, ("mercy", 8, 0))
    changes = [change for change in D.character_day(simulation, DAY) if isinstance(change, CharacterChanged)]
    [change] = changes
    assert (change.npc_id, change.leaning, change.now, change.swayed) == (DACE, "mercy", "for", True)
    after = reduce(_document(simulation), changes)[0]["simulation_state"]
    assert now.person(after, DACE).leanings == (("mercy", "for"),)
    assert _ready(after, DAY + 400) == []


def test_they_say_so_once_at_the_next_rest_and_only_about_themselves() -> None:
    simulation = reduce(_document(_party()), [CharacterChanged(
        npc_id=DACE, leaning="mercy", was="", now="against", because={"event": T.EXAMPLE}, day=DAY - 1,
        spoken=True, swayed=True)])[0]["simulation_state"]
    assert interjection(simulation, []) is None  # a word at camp, not in the road
    rested = [RestTaken(location_id="loc:square")]
    reaction, line = interjection(simulation, rested)
    assert (reaction.npc_id, reaction.remarked) == (DACE, "changed:example")
    assert "road has changed them" in reaction.about and "mercy" not in reaction.about
    assert line == "Dace speaks of how the road has changed them."
    after = reduce(_document(simulation), [reaction])[0]["simulation_state"]
    assert interjection(after, rested) is None
    assert company.told(simulation, DACE, DAY + 90) == ""  # so long after, it isn't news
