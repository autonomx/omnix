"""Two members as each other sees them (docs/rpg/design/party.md, section 8, build step 5): pair regard from their
leanings, moved by deeds they judge alike or apart, and "Her or me": opened by a splitting deed below -40, answered by
a card, refused by resting."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import (
    CompanionLeft,
    PairRegardChanged,
    PurseChanged,
    RestTaken,
    UltimatumAnswered,
    UltimatumOpened,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.party import pairs
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.upgrades.party_voice import upgrade_party_voice

from tests.unit.rpg.test_party_bond import DACE, INES, REVISION, _document, _member, _profile, _simulation, _turn

LAW, DARING = _profile({"law": "for"}), _profile({"daring": "for", "law": "against"})


def _pair(**party) -> dict:
    simulation = _simulation(members=[_member(DACE), _member(INES, joined_at=2)], trust={DACE: 20, INES: 10},
                             profiles={DACE: LAW, INES: DARING})
    simulation["player_state"]["party_state"].update(party)
    return simulation


def test_a_pairs_regard_starts_from_their_leanings() -> None:
    simulation = _pair()
    assert pairs.baseline(simulation, DACE, INES) == pairs.OPPOSITE  # law held for and against
    simulation["world_model"]["npcs"][INES]["profile"] = _profile({"law": "for", "mercy": "for"})
    assert pairs.regard(simulation, DACE, INES) == pairs.SHARED
    assert pairs.key(INES, DACE) == pairs.key(DACE, INES) == f"{DACE}|{INES}"


def test_a_deed_one_approves_and_the_other_objects_to_moves_them_apart() -> None:
    document, made, lines = _turn(_pair(), [PurseChanged(delta_copper=-12, reason="toll")])
    moved = [change for change in made if isinstance(change, PairRegardChanged)]
    assert moved == [PairRegardChanged(first=DACE, second=INES, regard=pairs.OPPOSITE + pairs.SPLIT,
                                       delta=pairs.SPLIT, deed="toll")]
    party = document["simulation_state"]["player_state"]["party_state"]
    assert party["pair_regard"] == {f"{DACE}|{INES}": pairs.OPPOSITE + pairs.SPLIT}
    assert not any(isinstance(change, UltimatumOpened) for change in made)


def test_below_minus_forty_the_next_split_brings_her_or_me_from_the_lower_bond() -> None:
    simulation = _pair(pair_regard={f"{DACE}|{INES}": -42})
    document, made, lines = _turn(simulation, [PurseChanged(delta_copper=-12, reason="toll")])
    opened = next(change for change in made if isinstance(change, UltimatumOpened))
    assert (opened.npc_id, opened.rival_id, opened.deed) == (INES, DACE, "toll")  # Ines: the lower bond
    assert any("It's Dace or me" in line for line in lines)
    cards = [row for row in suggestions(document) if row.action.get("slots", {}).get("ultimatum")]
    assert [row.label for row in cards] == ["Keep Ines", "Keep Dace", "Refuse to choose"]
    # a second split while it is open opens no second one
    again, made, _ = _turn(document["simulation_state"], [PurseChanged(delta_copper=-12, reason="toll")])
    assert not any(isinstance(change, UltimatumOpened) for change in made)


def test_the_answer_decides_who_leaves() -> None:
    asked = _pair(ultimatum={"npc_id": INES, "rival_id": DACE, "deed": "toll", "opened_at": 3})
    kept = pairs.answer(asked, DACE)
    assert kept.changes == [UltimatumAnswered(kept=DACE, leaving=INES),
                            CompanionLeft(npc_id=INES, reason="rival", home_id=kept.changes[1].home_id)]
    assert pairs.answer(asked, INES).changes[0] == UltimatumAnswered(kept=INES, leaving=DACE)
    refused = pairs.answer(asked, INES, refuse=True)
    assert refused.changes[0] == UltimatumAnswered(kept="", leaving=INES)  # the one who asked goes
    assert pairs.answer(_pair(), DACE).refused
    document, _ = reduce(_document(asked), kept.changes)
    party = document["simulation_state"]["player_state"]["party_state"]
    assert "ultimatum" not in party and [row["npc_id"] for row in party["companions"]] == [DACE]


def test_resting_without_answering_is_refusing() -> None:
    asked = _pair(ultimatum={"npc_id": INES, "rival_id": DACE, "deed": "toll", "opened_at": 3})
    assert pairs.lapsed(asked, []) == ([], [])
    made, lines = pairs.lapsed(asked, [RestTaken(location_id="loc:square")])
    assert made[0] == UltimatumAnswered(kept="", leaving=INES) and lines[0].startswith("You rested without choosing.")
    gone = _pair(ultimatum={"npc_id": INES, "rival_id": "npc:gone", "opened_at": 3})
    assert pairs.lapsed(gone, []) == ([UltimatumAnswered()], [])
    for row in asked["player_state"]["party_state"]["companions"]:  # one told to wait is still in the party
        if row["npc_id"] == DACE:
            row["waiting_at"] = "loc:mill"
    assert pairs.lapsed(asked, []) == ([], [])
    assert pairs.lapsed(asked, [RestTaken(location_id="loc:square")])[0][0] == UltimatumAnswered(kept="", leaving=INES)


def test_the_upgrade_gives_each_pair_its_leanings_regard() -> None:
    document = upgrade_party_voice(_document(_pair()))
    assert document["simulation_state"]["player_state"]["party_state"]["pair_regard"] == {
        f"{DACE}|{INES}": pairs.OPPOSITE}
    kept = upgrade_party_voice(_document(_pair(pair_regard={f"{DACE}|{INES}": 9})))
    assert kept["simulation_state"]["player_state"]["party_state"]["pair_regard"][f"{DACE}|{INES}"] == 9
    assert REVISION
