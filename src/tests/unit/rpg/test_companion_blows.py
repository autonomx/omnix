"""How hard a companion strikes and how well they are armed (docs/rpg/design/party.md, section 5): their calling's share
of a common blade at their level, the harder-blow pick, what their card says of what they hold, and the picks past
level 9."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.edge.api.payloads.party_view import with_arms, with_powers_to_learn
from app.apps.rpg.foundation.state.changes import CompanionPicked
from app.apps.rpg.foundation.state.member_path import HARDER_MOST, PATH_LEVELS, picks_waiting
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.combat.companion_arms import HANGS_BACK, arming, hero_told, under_armed
from app.apps.rpg.rules.combat.fighters import common_blade, numbers_of, worn_armor
from app.apps.rpg.rules.combat.others import member_role_of
from app.apps.rpg.rules.dialogue import profiles
from app.apps.rpg.rules.interactions.items import hand_to_member
from app.apps.rpg.rules.party import paths
from app.apps.rpg.rules.party.growth import levelled
from app.apps.rpg.rules.party.upkeep import party_upkeep
from app.apps.rpg.rules.player.progression import spend
from app.apps.rpg.rules.player.requests import status
from tests.unit.rpg.test_party_growth import _dace, _with_dace
from tests.unit.rpg.test_wayside_encounters import _sim

CALLINGS = {"fighter": "guard", "hardy": "farmer", "townsfolk": "merchant"}
IN_FIGHT = {"participants": {"npc:dace": {"actor_id": "npc:dace", "side": "party"}}}


def _member(role: str = "guard", *, level: int = 5, picks: tuple[str, ...] = (), **row) -> dict:
    document = _with_dace(level=level, hero_level=level + 1)
    _sim(document)["world_model"]["npcs"]["npc:dace"]["role"] = role
    _dace(document).update(role=role, **row)
    if picks:
        _dace(document)["picks"] = [{"level": mark, "pick": pick} for mark, pick in zip(PATH_LEVELS, picks, strict=False)]
    return document


def _thing(name: str, kind: str, slot: str, **more) -> dict:
    """A thing in the pack whose numbers are the same at every level."""
    stats = more.pop("stats")
    return {"item_id": f"item:{name}", "name": name, "qty": 1, **more, "gear": {
        "definition_id": f"def:{name}", "kind": kind, "slot": slot, "table": [{"from": 1, "to": 30, "stats": stats}]}}


def _weapon(name: str, low: int, high: int, kind: str = "blade", **more) -> dict:
    return _thing(name, kind, "main_hand", stats={"damage_min": low, "damage_max": high}, **more)


def _packed(document: dict, *items: dict, worn: dict | None = None) -> dict:
    _sim(document)["player_state"]["inventory_state"] = {"items": [dict(item) for item in items], "equipment": worn or {}}
    return document


def _blow(document: dict) -> tuple[int, int]:
    numbers = numbers_of(_sim(document), IN_FIGHT, "npc:dace")
    return numbers["damage_min"], numbers["damage_max"]


def _hold(document: dict, item: dict) -> dict:
    _dace(document)["inventory"] = {"items": [dict(item)], "equipment": {"weapon": item["item_id"]}}
    return document


@pytest.mark.parametrize(("level", "blade", "fighter", "hardy", "townsfolk"), [
    (1, (1, 3), (2, 6), (1, 4), (1, 3)),
    (5, (3, 8), (3, 8), (2, 6), (1, 4)),
    (10, (6, 14), (6, 14), (4, 10), (3, 7)),
    (13, (7, 18), (7, 18), (5, 13), (3, 9)),
    (16, (9, 22), (9, 22), (6, 16), (4, 11)),
])
def test_a_companion_strikes_with_their_callings_share_of_a_common_blade(level, blade, fighter, hardy, townsfolk) -> None:
    assert common_blade(_sim(_member(level=level)), level) == blade
    assert {rank: _blow(_member(role, level=level)) for rank, role in CALLINGS.items()} == {
        "fighter": fighter, "hardy": hardy, "townsfolk": townsfolk}


def test_a_poor_weapon_never_weakens_the_blow_and_a_good_one_counts() -> None:
    assert _blow(_hold(_member(level=10), _weapon("Nail", 1, 2))) == (6, 14)
    assert _blow(_hold(_member(level=10), _weapon("Pike", 2, 20))) == (6, 20)  # the better of the two at each end
    assert _blow(_hold(_member(level=10), _weapon("Pit Cleaver", 9, 21))) == (9, 21)


def test_harder_blows_add_a_tenth_of_a_common_blades_most_whatever_they_hold() -> None:
    for level, adds in ((5, 1), (10, 1), (16, 2)):
        low, high = _blow(_member(level=level))
        assert _blow(_member(level=level, picks=("harder",))) == (low + adds, high + adds)
        assert _blow(_member(level=level, picks=("harder",) * 3)) == (low + 3 * adds, high + 3 * adds)
    armed = _hold(_member(level=16, picks=("harder", "hit", "harder")), _weapon("Pit Cleaver", 12, 30))
    assert _blow(armed) == (16, 34)


def test_the_fourth_harder_pick_is_neither_offered_nor_taken() -> None:
    document = _member(level=12, picks=("harder",) * HARDER_MOST + ("hit",))
    assert paths.offered(_dace(document)) == ("hit", "health", "check")
    refused = spend(document, "member:npc:dace:harder")
    assert refused.refused and "strike harder" not in refused.lines[0]
    with pytest.raises(ChangeRejected):
        reduce(document, [CompanionPicked(npc_id="npc:dace", level=12, pick="harder")])
    young = _member(level=5, picks=("harder",))
    assert spend(young, "member:npc:dace:harder").lines == ["Dace learns: to strike harder."]


@pytest.mark.parametrize("level", range(1, 31))
def test_only_townsfolk_with_bare_hands_are_under_armed_and_from_level_two_on(level) -> None:
    for rank, role in CALLINGS.items():
        simulation = _sim(_member(role, level=level))
        weak = rank == "townsfolk" and level >= 2
        assert under_armed(simulation, "npc:dace") is weak
        assert arming(simulation, "npc:dace") == (
            {"line": f"Under-armed: their blows are weak for level {level}. {HANGS_BACK}"} if weak
            else {"line": HANGS_BACK} if rank == "townsfolk" else {})


def test_the_hero_is_told_of_a_weapon_that_has_fallen_behind_them() -> None:
    knife, hands = _weapon("Iron Dagger", 1, 3, kind="knife"), _packed(_member(level=5))
    held = _packed(_member(level=5), knife, worn={"main_hand": knife["item_id"]})
    level = _sim(held)["player_state"]["level"]
    said = f"The Iron Dagger strikes weakly for level {level}: a weapon nearer your level would do more."
    assert hero_told(_sim(held)) == [said] and said in " ".join(status(_sim(held), ("inventory",)).lines)
    assert hero_told(_sim(hands)) == []
    fit = _weapon("Good Dirk", *common_blade(_sim(held), level), kind="knife")
    assert hero_told(_sim(_packed(_member(level=5), fit, worn={"main_hand": fit["item_id"]}))) == []


def test_something_better_in_the_pack_is_named_instead_and_handing_it_over_betters_the_blow() -> None:
    document = _packed(_member("merchant", level=18), _weapon("Bread Knife", 2, 5), _weapon("Pit Cleaver", 11, 24),
                       _weapon("Old Sword", 8, 18))
    said = arming(_sim(document), "npc:dace")
    assert said == {"line": f"The Pit Cleaver would serve them better. {HANGS_BACK}", "item_id": "item:Pit Cleaver",
                    "item_name": "Pit Cleaver"}
    before = _blow(document)
    after = reduce(document, hand_to_member(_sim(document), said["item_id"], "npc:dace").changes)[0]
    assert _blow(after) == (11, 24) > before
    assert arming(_sim(after), "npc:dace") == {"line": HANGS_BACK}  # well armed now, and nothing in the pack is better


def test_one_who_keeps_back_is_better_served_by_what_shoots() -> None:
    """A merchant with a blade strikes only what reaches them; with a bow they strike every turn (combat.md, part 1)."""
    bow = _weapon("Ash Bow", 5, 11, kind="bow", tags=["ranged"])
    document = _packed(_member("merchant", level=18), _weapon("Pit Cleaver", 11, 24), bow)
    said = arming(_sim(document), "npc:dace")
    assert (said["line"], said["item_name"]) == ("The Ash Bow would serve them better.", "Ash Bow")
    after = reduce(document, hand_to_member(_sim(document), said["item_id"], "npc:dace").changes)[0]
    assert member_role_of(_sim(document), "npc:dace") == "keeps_back" and member_role_of(_sim(after), "npc:dace") == "ranged"
    assert "item_name" not in arming(_sim(after), "npc:dace")  # the cleaver strikes harder, and would keep them back
    guard = _packed(_member(level=18), _weapon("Pit Cleaver", 11, 24), bow)
    assert arming(_sim(guard), "npc:dace")["item_name"] == "Pit Cleaver"


def test_a_weapon_is_weighed_by_a_whole_turn_of_its_blows() -> None:
    """A rifle's shot costs five of eight points: one shot a turn, where a blade strikes twice."""
    guard = _member(level=10)
    assert arming(_sim(_packed(guard, _weapon("Long Rifle", 7, 15, kind="rifle"))), "npc:dace") == {}
    assert arming(_sim(_packed(guard, _weapon("Fine Sword", 7, 15))), "npc:dace")["item_name"] == "Fine Sword"


def test_better_armour_is_named_when_no_weapon_is() -> None:
    document = _packed(_member(level=8), _thing("Coat", "light_armour", "body", stats={"armor": 1}),
                       _thing("Ring Mail", "medium_armour", "body", stats={"armor": 3}))
    said = arming(_sim(document), "npc:dace")
    assert said["item_name"] == "Ring Mail"
    after = reduce(document, hand_to_member(_sim(document), said["item_id"], "npc:dace").changes)[0]
    assert worn_armor(_dace(after)) == 3 and arming(_sim(after), "npc:dace") == {}


def test_what_the_hero_wears_or_a_quest_needs_is_not_offered() -> None:
    great = _weapon("Pit Cleaver", 11, 24)
    assert arming(_sim(_packed(_member(level=5), great, worn={"main_hand": great["item_id"]})), "npc:dace") == {}
    assert arming(_sim(_packed(_member(level=5), {**great, "quest_item": True})), "npc:dace") == {}
    assert arming(_sim(_packed(_member(level=5), {**great, "clue": "clue:1"})), "npc:dace") == {}
    asked = _packed(_member(level=5), great)
    _sim(asked)["quest_state"] = {"quests": [{"quest_id": "q", "status": "active", "stages": [{"hold": "def:Pit Cleaver"}]}]}
    assert arming(_sim(asked), "npc:dace") == {}
    _sim(asked)["quest_state"]["quests"][0]["status"] = "completed"
    assert arming(_sim(asked), "npc:dace")["item_name"] == "Pit Cleaver"


def test_one_waiting_elsewhere_is_told_nothing() -> None:
    assert arming(_sim(_member("merchant", level=9, status="waiting", waiting_at="loc:mill")), "npc:dace") == {}
    assert arming(_sim(_member("merchant", level=9)), "npc:nobody") == {}


def test_the_card_carries_the_line_and_the_picks_open_now() -> None:
    document = _member("merchant", level=9)
    party = [{"npc_id": "npc:dace", "learn": 1}, {"npc_id": "npc:gone"}]
    armed = with_arms({"party": party}, _sim(document))["party"]
    assert armed[0]["arming"] == {"line": f"Under-armed: their blows are weak for level 9. {HANGS_BACK}"} and "arming" not in armed[1]
    learned = _sim(_member("merchant", level=9, picks=("harder",) * 3))
    assert with_arms({"party": party}, learned)["party"][0]["arming"] == {"line": HANGS_BACK}  # what they learned makes up for bare hands
    assert with_powers_to_learn({"party": party}, learned)["party"][0]["can_pick"] == ["hit", "health", "check"]


# -- the picks past level 9 -------------------------------------------------------------------------------------------------


def _leaning(monkeypatch, *leanings: tuple[str, str]) -> None:
    monkeypatch.setattr(profiles, "profile_of", lambda simulation, npc_id: SimpleNamespace(leanings=leanings))


def test_a_pick_waits_at_every_third_level_from_twelve_to_twenty_seven() -> None:
    taken = [{"level": mark, "pick": "health"} for mark in (3, 5, 7, 9)]
    assert picks_waiting({"level": 11, "picks": taken}) == []
    assert picks_waiting({"level": 18, "picks": taken}) == [12, 15, 18]
    assert picks_waiting({"level": 29, "picks": taken}) == [12, 15, 18, 21, 24, 27]
    with pytest.raises(ChangeRejected):
        reduce(_member(level=18), [CompanionPicked(npc_id="npc:dace", level=11, pick="hit")])


def test_an_old_campaigns_companion_catches_up_by_hand() -> None:
    document = _member("merchant", level=18, picks=("health",) * 4)
    for pick in ("harder", "hit", "harder"):
        grown = spend(document, f"member:npc:dace:{pick}")
        assert not grown.refused
        document = reduce(document, grown.changes)[0]
    assert [row["level"] for row in _dace(document)["picks"]] == list(PATH_LEVELS[:7])
    assert spend(document, "member:npc:dace:hit").refused


def test_one_who_chooses_for_themselves_catches_up_at_the_days_start_and_not_all_alike(monkeypatch) -> None:
    _leaning(monkeypatch, ("caution", "for"))
    document = _member("merchant", level=18, picks=("health",) * 4, choose_own=True)
    days = {"before": 12 * 1440, "after": 13 * 1440}
    changes, lines = party_upkeep(_sim(document), **days)
    picked = [change for change in changes if isinstance(change, CompanionPicked)]
    assert [(change.level, change.pick, change.by) for change in picked] == [
        (12, "hit", "them"), (15, "harder", "them"), (18, "check", "them")]
    assert ("Dace chooses what to learn: +1 to hit, to strike harder and "
            "+1 on the checks they help with.") in lines
    after = reduce(document, changes)[0]
    assert not [change for change in party_upkeep(_sim(after), **days)[0] if isinstance(change, CompanionPicked)]


def test_they_take_every_pick_waiting_as_they_next_rise(monkeypatch) -> None:
    _leaning(monkeypatch)
    document = _member("merchant", level=16, picks=("health",) * 4, choose_own=True)
    changes, _ = levelled(_sim(document), 18)
    assert [change.level for change in changes if isinstance(change, CompanionPicked)] == [12, 15]


def test_a_daring_one_or_a_guard_takes_harder_blows_after_the_true_ones(monkeypatch) -> None:
    _leaning(monkeypatch, ("daring", "for"))
    marks = list(PATH_LEVELS)
    cook = {"npc_id": "npc:dace", "role": "cook"}
    assert paths.their_picks({}, cook, marks)[:5] == ["hit", "hit", "harder", "harder", "health"]
    assert max(paths.their_picks({}, cook, marks).count(pick) for pick in ("hit", "health")) <= 4
    assert paths.their_picks({}, cook, marks).count("harder") == HARDER_MOST
    assert "check" not in paths.their_picks({}, cook, marks)  # a cook helps on no check
    _leaning(monkeypatch)
    assert paths.their_picks({}, {"npc_id": "npc:dace", "role": "guard"}, marks[:4]) == ["hit", "hit", "harder", "harder"]
