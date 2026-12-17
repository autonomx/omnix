"""Members speaking up (docs/rpg/design/party.md, section 8, build step 5): interjections from fixed triggers, one
speaker a turn chosen by code (a deed's reaction first, then by kind, then who joined earliest), each cause spoken of
once, and the narrator told only the chosen one."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import (
    LocationChanged,
    MemberNeedsChanged,
    PairRegardChanged,
    PartyReacted,
    PresenceChanged,
    PurseChanged,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.lore_links import member_reaction, quiet_members
from app.apps.rpg.rules.party.voice import interjection
from tests.unit.rpg.test_party_bond import DACE, INES, MARA, _document, _member, _profile, _simulation, _turn


def _party(**ines) -> dict:
    simulation = _simulation(members=[_member(DACE), _member(INES, **ines)], trust={DACE: 20, INES: 20},
                             profiles={DACE: _profile({"law": "for"}, shields=["loc:square-north"]),
                                       INES: _profile({"daring": "for"}, shields=[MARA])})
    simulation["world_model"]["locations"]["loc:square-north"] = {"name": "North Gate"}
    return simulation


def test_arriving_at_a_place_a_member_cares_for_gives_them_cause_once() -> None:
    simulation = _party()
    spoke = interjection(simulation, [LocationChanged(location_id="loc:square-north", location_name="North Gate")])
    assert spoke is not None
    reaction, told = spoke
    assert (reaction.npc_id, reaction.remarked) == (DACE, "place:loc:square-north")
    assert "North Gate" in reaction.about and told == "Dace has something to say about this place."
    document, _ = reduce(_document(simulation), [reaction])
    after = document["simulation_state"]
    assert member_reaction(after) == {"speaker_id": DACE, "about": reaction.about}
    assert quiet_members(after) == [INES]
    assert interjection(after, [LocationChanged(location_id="loc:square-north", location_name="North Gate")]) is None


def test_a_relationship_moment_comes_before_an_arrival_and_a_deeds_reaction_before_both() -> None:
    simulation = _party()
    sniped = PairRegardChanged(first=DACE, second=INES, regard=-22, delta=-4, deed="toll")
    reaction, _ = interjection(simulation, [LocationChanged(location_id="loc:square-north", location_name="North Gate"),
                                            sniped])
    assert reaction.about.startswith("Ines is getting on their nerves") and reaction.npc_id == DACE  # joined first
    # A deed's reaction is the turn's one speaker: no interjection beside it
    document, made, lines = _turn(_party(), [PurseChanged(delta_copper=-12, reason="toll"),
                                             PresenceChanged(location_id="loc:square", present_npc_ids=(MARA,))])
    spoken = [change for change in made if isinstance(change, PartyReacted)]
    assert len(spoken) == 1 and spoken[0].deed == "toll" and not spoken[0].about


def test_someone_they_shield_and_a_need_at_its_worst_are_causes_and_a_quiet_turn_has_none() -> None:
    simulation = _party()
    reaction, told = interjection(simulation, [PresenceChanged(location_id="loc:square", present_npc_ids=(MARA,))])
    assert reaction.npc_id == INES and "Mara Venn" in reaction.about and "Mara Venn" in told
    hungry = _party(needs={"hunger": 90, "thirst": 10, "fatigue": 10})
    reaction, told = interjection(hungry, [MemberNeedsChanged(npc_id=INES, hunger=10)])
    assert reaction.about == "being starved" and told == "Ines speaks up: they are starved."
    assert interjection(hungry, [MemberNeedsChanged(npc_id=INES, thirst=5)]) is None  # hunger was already at its worst
    assert interjection(simulation, []) is None
    document, made, _ = _turn(simulation, [PresenceChanged(location_id="loc:square", present_npc_ids=(MARA,))])
    assert [change.npc_id for change in made if isinstance(change, PartyReacted)] == [INES]
    row = next(row for row in document["simulation_state"]["player_state"]["party_state"]["companions"]
               if row["npc_id"] == INES)
    assert row["remarked"] == [made[-1].remarked]


def test_two_members_talk_among_themselves_only_at_a_rest_or_a_journeys_end() -> None:
    from app.apps.rpg.foundation.state.changes import RestTaken, TimeAdvanced
    from app.apps.rpg.rules.party import voice

    simulation = _party()
    simulation["player_state"]["party_state"].update(pair_regard={f"{DACE}|{INES}": -30},
                                                     pair_split={f"{DACE}|{INES}": "toll"})
    simulation["campaign_rules"] = {"settings": {"banter": "more"}}
    rest = [RestTaken(location_id="loc:square")]
    talk = next(found for key in range(20) if (found := voice.banter(simulation, rest, turn_key=str(key))))
    reaction, told = talk
    assert (reaction.npc_id, reaction.with_id) == (DACE, INES) and told == "Dace and Ines talk among themselves."
    assert "snipe" in reaction.about and "toll still sits between them" in reaction.about
    assert all(voice.banter(simulation, [], turn_key=str(key)) is None for key in range(20))  # no occasion
    journey = [LocationChanged(location_id="loc:square-north", location_name="North Gate"), TimeAdvanced(minutes=90)]
    assert any(voice.banter(simulation, journey, turn_key=str(key)) for key in range(20))
    simulation["campaign_rules"] = {"settings": {"banter": "off"}}
    assert all(voice.banter(simulation, rest, turn_key=str(key)) is None for key in range(20))
    document, _ = reduce(_document(_party()), [reaction])
    after = document["simulation_state"]
    # banter is a thread on the conversation channel (ambient-talk.md, 7): the narrator is told nothing of it, and
    # neither member is quoted in the scene
    assert quiet_members(after) == [DACE, INES] and member_reaction(after) == {}
