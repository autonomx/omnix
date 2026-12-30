"""A member's companion path (docs/rpg/design/party.md, section 5): a pick at levels 3, 5, 7 and 9, and every third from
12 (+1 to hit, +2 most health, harder blows, +1 on the checks their calling helps with), made by the player on the grow path or by the member from their
leanings once the player lets them choose; a member joining late has every pick they have earned waiting."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.foundation.state.changes import CompanionPicked, StateChange
from app.apps.rpg.foundation.state.member_path import picks_waiting
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.dialogue import profiles
from app.apps.rpg.rules.party import paths
from app.apps.rpg.rules import callings
from app.apps.rpg.rules.party.growth import levelled
from app.apps.rpg.rules.player.progression import spend
from app.apps.rpg.session.turn.suggestions import suggestions
from tests.unit.rpg.test_party_growth import _dace, _with_dace
from tests.unit.rpg.test_wayside_encounters import _sim


def _apply(document: dict, changes: list[StateChange]) -> dict:
    return reduce(document, changes)[0]


def _leaning(monkeypatch, *leanings: tuple[str, str]) -> None:
    monkeypatch.setattr(profiles, "profile_of", lambda simulation, npc_id: SimpleNamespace(leanings=leanings))


def test_a_member_joining_late_has_every_pick_they_have_earned_waiting() -> None:
    assert picks_waiting({"level": 8}) == [3, 5, 7]
    assert picks_waiting({"level": 2}) == []
    assert picks_waiting({"level": 5, "picks": [{"level": 3, "pick": "hit"}]}) == [5]


def test_the_player_picks_on_the_grow_path_and_the_card_shows_it() -> None:
    document = _with_dace(level=5, hp=20, max_hp=26)
    grown = spend(document, "member:npc:dace:health")
    assert not grown.refused and grown.lines == ["Dace learns: +2 most health."]
    assert grown.changes == [CompanionPicked(npc_id="npc:dace", level=3, pick="health")]
    after = _apply(document, grown.changes)
    assert (_dace(after)["max_hp"], _dace(after)["hp"]) == (28, 22)
    card = after["state"]["party"][0]
    assert card["path"] == ["health"] and card["learn"] == 1  # level 5's pick still waits


def test_a_check_is_offered_only_to_a_calling_that_helps_on_one_and_nothing_waits_is_refused() -> None:
    assert paths.offered({"role": "guard"}) == ("hit", "health", "harder", "check")  # a guard helps to intimidate
    assert paths.offered({"role": "cook"}) == ("hit", "health", "harder")
    cook = _with_dace(level=3)
    _dace(cook)["role"] = "cook"
    refused = spend(cook, "member:npc:dace:check")
    assert refused.refused and refused.lines == ["Dace cannot learn that; they can take +1 to hit, +2 most health or to strike harder."]
    young = spend(_with_dace(level=2), "member:npc:dace:hit")
    assert young.refused and young.lines == ["Dace has nothing new to learn yet."]
    assert spend(_with_dace(level=3), "member:npc:nobody:hit").refused


def test_a_member_down_gains_the_health_but_does_not_come_round_by_it() -> None:
    document = _with_dace(level=3, hp=0, max_hp=22)
    after = _apply(document, spend(document, "member:npc:dace:health").changes)
    assert (_dace(after)["max_hp"], _dace(after)["hp"]) == (24, 0)


def test_the_reducer_refuses_a_pick_at_a_level_not_reached_or_taken() -> None:
    with pytest.raises(ChangeRejected):
        reduce(_with_dace(level=3), [CompanionPicked(npc_id="npc:dace", level=5, pick="hit")])
    once = _apply(_with_dace(level=3), [CompanionPicked(npc_id="npc:dace", level=3, pick="hit")])
    with pytest.raises(ChangeRejected):
        reduce(once, [CompanionPicked(npc_id="npc:dace", level=3, pick="health")])


def test_letting_them_choose_picks_by_their_leanings_now_and_at_each_pick_after(monkeypatch) -> None:
    _leaning(monkeypatch, ("mercy", "against"), ("daring", "for"))
    document = _with_dace(level=5)
    let = spend(document, "member:npc:dace:let")
    assert let.changes == [CompanionPicked(npc_id="npc:dace", level=3, pick="hit", by="them"),
                           CompanionPicked(npc_id="npc:dace", level=5, pick="hit", by="them")]
    assert let.lines == ["You let Dace choose. Dace learns: +1 to hit (2 times)."]
    after = _apply(document, let.changes)
    assert _dace(after)["choose_own"] is True and paths.hit_bonus(_dace(after)) == 2
    risen, lines = levelled(_sim(after), 8)  # the hero at 8: Dace to 7, a path level passed
    assert CompanionPicked(npc_id="npc:dace", level=7, pick="harder", by="them") in risen  # to hit is held twice
    assert lines[-1] == "Dace chooses what to learn: to strike harder."
    assert paths.hit_bonus(_dace(_apply(after, risen))) == 2


def test_with_no_leaning_that_fits_a_member_evens_things_out_and_the_player_is_told_a_pick_waits(monkeypatch) -> None:
    _leaning(monkeypatch)
    assert paths.their_picks({}, {"npc_id": "npc:dace", "role": "scout"}, [3, 5, 7, 9]) == ["hit", "health", "harder", "check"]
    assert paths.their_picks({}, {"npc_id": "npc:dace", "role": "cook"}, [3, 5, 7, 9]) == ["hit", "health", "harder", "hit"]
    _, lines = levelled(_sim(_with_dace(level=2)), 4)
    assert lines[-1] == "Dace has something new to learn (on their card)."


def test_check_picks_add_to_a_members_help(monkeypatch) -> None:
    monkeypatch.setattr("app.apps.rpg.rules.party.members.bond", lambda simulation, npc_id: 100)
    document = _apply(_with_dace(level=3), [CompanionPicked(npc_id="npc:dace", level=3, pick="check")])
    terms = callings.help_terms(_sim(document), "intimidate")
    assert [term["value"] for term in terms] == [2]


def test_a_waiting_pick_is_offered_as_cards_and_to_a_reading(monkeypatch) -> None:
    _leaning(monkeypatch)
    document = _with_dace(level=3)
    labels = [row.label for row in suggestions(document)]
    assert "Dace: +1 to hit" in labels and "Let Dace choose" in labels
    assert paths.choices(_sim(document), {}) == ["member:npc:dace:hit", "member:npc:dace:health", "member:npc:dace:harder",
                                             "member:npc:dace:check",
                                             "member:npc:dace:let"]
