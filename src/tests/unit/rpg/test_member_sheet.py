"""A companion's tab in the Pack and Character panels (docs/rpg/design/after-hollowmere-plan.md, section 8): the numbers
are the fight's own, an item reads at the companion's level, what they keep to themselves is never sent, and one who is
away is shown as they were last seen."""
from __future__ import annotations

import copy
import json
import re

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state.changes import (
    CaptiveFreed, CaptiveTaken, CompanionHpChanged, CompanionOrdered, CompanionReturned, ConditionsChanged,
    LocationChanged, MemberNeedsChanged,
)
from app.apps.rpg.foundation.state.parting import LAST_SEEN
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.presentation.turn_outcome import build_turn_outcome
from app.apps.rpg.rules.callings import help_terms
from app.apps.rpg.rules.combat import opening
from app.apps.rpg.rules.combat.fighters import numbers_of
from app.apps.rpg.rules.interactions.items import hand_to_member
from app.apps.rpg.rules.combat.member_sheet import sheet
from app.apps.rpg.rules.party.growth import levelled
from app.apps.rpg.rules.party.upkeep import party_upkeep
from tests.unit.rpg.test_companion_blows import CALLINGS, _hold, _member, _packed, _thing, _weapon
from tests.unit.rpg.test_party_growth import _dace
from tests.unit.rpg.test_wayside_encounters import WOLF, _sim

DACE = "npc:dace"
LEVELLED = {"item_id": "item:sword", "name": "Grey Sword", "qty": 1, "gear": {
    "definition_id": "def:sword", "level": 6, "kind": "blade", "slot": "main_hand", "table": [
        {"from": 1, "to": 5, "stats": {"damage_min": 9, "damage_max": 12}},
        {"from": 6, "to": 30, "stats": {"damage_min": 20, "damage_max": 30}}]}}
MAIL = _thing("Mail", "medium_armour", "body", stats={"armor": 4})
LETTER = {"item_id": "item:letter", "name": "Sealed Letter", "qty": 1}


def _in(kind: str, found: dict) -> dict:
    return next(row for row in found["fights"] if row["label"] == kind)


def _companion(document: dict) -> dict:
    """What the browser is given of them, from a campaign whose party card is up to date."""
    if not document["state"].get("party"):
        document = reduce(document, [CompanionHpChanged(npc_id=DACE, hp=_dace(document)["hp"])])[0]
    return player_session_view(document)["state"]["party"][0]["companion"]


@pytest.mark.parametrize("role", CALLINGS.values())
@pytest.mark.parametrize("picks", [(), ("harder", "hit", "health", "harder")])
@pytest.mark.parametrize("worn", [(), (_weapon("Axe", 8, 14), MAIL), (_weapon("Twig", 1, 2),)])
def test_the_sheets_numbers_are_the_ones_a_fight_uses(role: str, picks: tuple, worn: tuple) -> None:
    document = _member(role, level=9, picks=picks)
    slots = ("weapon", "armour")
    _dace(document)["inventory"] = {"items": [dict(item) for item in worn],
                                    "equipment": {slot: item["item_id"] for slot, item in zip(slots, worn, strict=False)}}
    combat = opening.start(_sim(document), {**WOLF, "actor_id": "enemy:wolf"}, turn_key="1")
    fights, numbers = combat["participants"][DACE], numbers_of(_sim(document), combat, DACE)
    found = sheet(_sim(document), DACE)
    assert _in("damage", found)["total"] == f"{numbers['damage_min']}-{numbers['damage_max']}"
    assert _in("armour", found)["total"] == str(fights["armor"])
    assert _in("defence", found)["total"] == str(fights["defense"])
    assert _in("chance to hit", found)["total"] == f"{numbers['accuracy_bonus']:+d}"
    assert _in("most health", found)["total"] == str(fights["max_hp"])
    for row in found["fights"]:  # every total is the sum of where it says it comes from
        if row["label"] == "damage":
            low, high = map(int, row["from"][0]["amount"].split("-"))
            more = sum(int(part["amount"]) for part in row["from"][1:])
            assert row["total"] == f"{low + more}-{high + more}"
        else:
            assert int(row["total"]) == sum(int(part["amount"]) for part in row["from"])


def test_the_sheet_says_whose_a_blows_numbers_are() -> None:
    def drawn(item: dict | None) -> str:
        document = _member(level=5)
        return _in("damage", sheet(_sim(_hold(document, item) if item else document), DACE))["from"][0]["name"]

    assert drawn(None) == "their training" == drawn(_weapon("Twig", 1, 2))
    assert drawn(_weapon("Axe", 8, 14)) == "Axe" and drawn(_weapon("Maul", 1, 14)) == "Maul, with their training"


def test_the_checks_they_help_with_are_what_a_check_adds() -> None:
    document = _member("scout", level=5, picks=("check",))
    _sim(document)["relationship_state"] = {DACE: {"trust": 60}}
    found = sheet(_sim(document), DACE)
    assert found["checks"] and "checks_note" not in found
    for row in found["checks"]:
        kind = row["label"].removesuffix(" checks").replace(" ", "_")
        assert int(row["total"]) == sum(term["value"] for term in help_terms(_sim(document), kind)), kind
    _sim(document)["relationship_state"] = {}
    assert sheet(_sim(document), DACE)["checks"] == []
    assert sheet(_sim(document), DACE)["checks_note"].startswith("Once at ease with you they help with ")


def test_a_thing_reads_at_the_companions_level_and_not_the_heros() -> None:
    document = _packed(_member(level=5), LEVELLED)  # the hero is level 6, for whom it does 20-30
    offered = _companion(document)["from_pack"][0]
    assert offered["card"]["now"] == ["damage 9-12"] and offered["card"]["full"] == ["damage 20-30"]
    assert offered["better"] and offered["change"] == "damage 3-8 → 9-12" and "compare" not in offered["card"]
    after = reduce(document, hand_to_member(_sim(document), "item:sword", DACE).changes)[0]
    held = _companion(after)
    assert held["places"][0]["name"] == "Grey Sword" and held["places"][0]["lent"] and held["places"][0]["card"]["now"] == ["damage 9-12"]
    assert _in("damage", held)["total"] == "9-12" and held["from_pack"] == []


def test_the_pack_offers_what_fits_the_better_first_and_nothing_a_quest_needs() -> None:
    ring = _thing("Ring", "ring", "ring", stats={"accuracy_bonus": 1})
    document = _packed(_member(level=5), _weapon("Twig", 1, 2), ring, MAIL, _weapon("Axe", 8, 14),
                       _weapon("Oathblade", 20, 30, quest_item=True), LETTER)
    found = [(row["slot"], row["name"], row["better"], row["change"]) for row in _companion(document)["from_pack"]]
    assert found == [("weapon", "Axe", True, "damage 3-8 → 8-14"), ("armour", "Mail", True, "armour 1 → 4"),
                     ("trinket", "Ring", True, "chance to hit +1"), ("weapon", "Twig", False, "no change to their numbers")]


def test_what_is_their_own_is_told_from_what_is_lent_and_what_they_keep_quiet_is_never_sent() -> None:
    document = _member(level=5)
    own, lent = _weapon("Old Knife", 2, 4), {**MAIL, "owner": "hero"}
    secret = {**_weapon("Murder Knife", 3, 5), "clue": "clue:who"}
    _dace(document)["inventory"] = {"items": [own, lent, _weapon("Spare Axe", 2, 5), secret, LETTER],
                                    "equipment": {"weapon": own["item_id"], "armour": lent["item_id"]}}
    found = _companion(document)
    assert [(row["slot"], row.get("name"), row.get("lent")) for row in found["places"]] == [
        ("weapon", "Old Knife", False), ("armour", "Mail", True), ("trinket", None, None)]
    assert [row["name"] for row in found["spare"]] == ["Spare Axe"]
    sent = json.dumps(player_session_view(reduce(document, [CompanionHpChanged(npc_id=DACE, hp=9)])[0]))
    assert "Spare Axe" in sent and "Murder Knife" not in sent and "Sealed Letter" not in sent


# -- away from the hero ------------------------------------------------------------------------------------------------

def _told_to_wait(document: dict) -> dict:
    return reduce(document, [CompanionOrdered(npc_id=DACE, order="stay here", stance="stay", waiting_at="loc:ash", since=480)])[0]


def _left(document: dict, *, to: str = "loc:wood") -> dict:
    return reduce(document, [LocationChanged(location_id=to, location_name="")])[0]


def _later(document: dict, minutes: int) -> dict:
    after = copy.deepcopy(document)
    around = _sim(after).setdefault("environment", {})
    around["absolute_minutes"] = int(around.get("absolute_minutes") or 0) + minutes
    return after


def test_one_left_waiting_is_shown_as_they_were_when_the_hero_went_and_not_when_told_to_wait() -> None:
    document = _told_to_wait(_member(level=5, hp=3, max_hp=30))
    assert LAST_SEEN not in _dace(document) and _companion(document)["can_change"] is False
    assert _companion(document)["closed"] == "Dace is waiting here: nothing changes hands until you go on together."
    healed = reduce(_later(document, 60), [CompanionHpChanged(npc_id=DACE, hp=30)])[0]  # an hour later, before they part
    assert "away" not in _companion(healed)
    gone = _later(reduce(_left(healed), [CompanionHpChanged(npc_id=DACE, hp=1)])[0], 2 * 24 * 60)
    found = _companion(gone)
    assert found["level"] == 5 and set(found) == {"level", "picks", "away"}
    assert found["away"]["where"] == "Waiting at Ashford." and found["away"]["now"].startswith("You don't know how ")
    assert found["away"]["seen"]["when"].endswith("two days ago:") and found["away"]["seen"]["lines"][0] == "Dace looked unhurt"
    back = _left(gone, to="loc:ash")
    assert "away" not in _companion(back) and _in("most health", _companion(back))["total"] == "30"
    joined = reduce(back, [CompanionReturned(npc_id=DACE, limit=3)])[0]
    assert LAST_SEEN not in _dace(joined) and _companion(joined)["can_change"] is True
    assert "closed" not in _companion(joined)


def test_nothing_the_server_sends_says_how_one_who_is_away_is_today() -> None:
    lent = {**_weapon("Axe", 8, 14), "owner": "hero"}
    parted = _left(_told_to_wait(_hold(_member(level=5, hp=22, max_hp=22), lent)))
    hurt = reduce(parted, [CompanionHpChanged(npc_id=DACE, hp=13)])[0]
    row = player_session_view(hurt)["state"]["party"][0]
    assert not {"hp", "max_hp", "gear", "conditions", "arming", "level"} & set(row)
    assert row["companion"]["away"]["seen"]["gear"] == [{"name": "Axe", "lent": True}]
    kept = player_session_view(hurt)["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert not {"hp", "max_hp", "inventory", LAST_SEEN} & set(kept)
    assert not re.search(r'"hp": 13\b', json.dumps(player_session_view(hurt)))


def test_nor_does_a_turns_own_report_until_they_are_together_again() -> None:
    document = _left(_told_to_wait(_member(level=5, hp=9, max_hp=30, choose_own=True, needs={"hunger": 20})))
    changes, lines = levelled(_sim(document), 10)
    changes += [CompanionHpChanged(npc_id=DACE, hp=24), MemberNeedsChanged(npc_id=DACE, hunger=-20),
                ConditionsChanged(actor_id=DACE, conditions=({"kind": "wounded", "until": 9_999_999},))]
    assert {"companion_levelled", "companion_picked"} <= {change.type for change in changes} and lines == []
    rows = {"turn_pipeline": {"kind": "world_tick", "changes": [change.model_dump(mode="json") for change in changes]}}
    after = reduce(document, changes)[0]
    sent = build_turn_outcome(rows, before=document, after=after, kind="world_tick")
    assert not sent.applied_changes and not sent.presentation.facts
    beside = _told_to_wait(_member(level=5, hp=9, max_hp=30))
    told = build_turn_outcome(rows, before=beside, after=reduce(beside, changes)[0], kind="world_tick")
    assert len(told.applied_changes) == len(changes) and told.presentation.facts
    assert levelled(_sim(beside), 10)[1][0] == "Dace grows with you, to level 9."
    assert _companion(after)["away"]["seen"]["lines"][0] != "Dace looked unhurt"


def test_a_pick_made_out_of_sight_is_taken_at_the_days_start_and_not_told() -> None:
    def day(document: dict) -> tuple[list[str], list[str]]:
        changes, lines = party_upkeep(_sim(document), before=1440, after=2 * 1440)
        return [change.type for change in changes], [line for line in lines if "learn" in line]
    waiting = _told_to_wait(_member(level=5, choose_own=True))
    kinds, lines = day(waiting)
    assert "companion_picked" in kinds and len(lines) == 1
    kinds, lines = day(_left(waiting))
    assert "companion_picked" in kinds and lines == []


def _taken(document: dict) -> dict:
    return reduce(document, [CaptiveTaken(npc_id=DACE, place_id="loc:far", since=900, by="npc:mara", why="fled")])[0]


def test_one_carried_off_from_beside_the_hero_is_seen_as_it_happens_and_never_where_they_are() -> None:
    document = reduce(_taken(_member(level=5, hp=22, max_hp=22)), [CompanionHpChanged(npc_id=DACE, hp=2)])[0]
    found = _companion(document)["away"]
    assert found["where"] == "Held, and you don't know where." and found["seen"]["lines"] == ["Dace looked unhurt"]
    assert "loc:far" not in json.dumps(player_session_view(document)["state"]["party"])
    freed = reduce(document, [CaptiveFreed(npc_id=DACE, how="paid", place_id="loc:ash", since=1000, rejoin=True, limit=3)])[0]
    assert LAST_SEEN not in _dace(freed) and "away" not in _companion(freed)


def test_one_taken_from_somewhere_else_keeps_what_the_hero_saw_last() -> None:
    waiting = reduce(_left(_told_to_wait(_member(level=5, hp=22, max_hp=22))), [CompanionHpChanged(npc_id=DACE, hp=2)])[0]
    seen = _dace(waiting)[LAST_SEEN]
    assert _dace(_taken(waiting))[LAST_SEEN] == seen and seen["hp"] == 22


def test_a_parting_from_before_the_note_and_one_who_lies_unconscious() -> None:
    old = _left(_told_to_wait(_member(level=5)))
    del _dace(old)[LAST_SEEN]
    assert set(_companion(old)["away"]) == {"where", "now"}
    down = _companion(_member(level=5, hp=0, max_hp=30))
    left = _left(_told_to_wait(_member(level=5, hp=0, max_hp=30)))
    assert _companion(left)["away"]["seen"]["lines"] == ["Dace lay unconscious"]
    assert "away" not in down and _in("damage", down)["total"] == "3-8"


def test_no_companions_and_the_stored_campaign_is_left_as_it_is() -> None:
    document = _packed(_member(level=5), LEVELLED)
    document["state"]["party"] = []
    assert player_session_view(document)["state"]["party"] == []
    before = json.dumps(document, sort_keys=True)
    _companion(reduce(document, [CompanionHpChanged(npc_id=DACE, hp=9)])[0])
    assert json.dumps(document, sort_keys=True) == before
