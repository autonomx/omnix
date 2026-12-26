"""Companions with powers (docs/rpg/design/powers.md, section 8): what each calling may pick, the sums of a companion's
power, when they use one by themselves, their two counts, and the hero's orders in a fight and out of one."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import access as _sections, changes as c, reduce
from app.apps.rpg.foundation.state.reducer import ChangeRejected
from app.apps.rpg.rules.combat import afflictions, blows, companion_powers, distance, foe_powers
from app.apps.rpg.rules.combat.fighters import blow_price, member_accuracy, member_power_dice
from app.apps.rpg.rules.crime import consequences
from app.apps.rpg.rules.party import member_powers, orders, paths, powers
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.rules.powers import contract, things
from tests.unit.rpg import test_crime_places as places
from tests.unit.rpg.test_foe_powers import BRAM, HAG, MIRA, ONE, STORM, Play, _met, _of
from tests.unit.rpg.test_party_growth import _dace, _with_dace
from tests.unit.rpg.test_powers import SURE, _ability, _tree
from tests.unit.rpg.test_wayside_encounters import _sim

TWO = "enemy:creature-troll:2"
DACE = "npc:dace"


def _op(op: str, **more: Any) -> dict[str, Any]:
    return {"op": op, **more}


def _heal(name: str = "Mend", amount: int = 6, **more: Any) -> dict[str, Any]:
    return _ability(name, **{"harm": None, "rolls_with": None, "carried_by": None,
                             "effect_ops": [_op("resource_delta", resource="hp", target="self", amount=amount)], **more})


def _status(name: str, kind: str, **more: Any) -> dict[str, Any]:
    return _ability(name, **{"harm": None, "carried_by": None, "effect_ops": [_op("apply_status", status=kind, target="enemy")], **more})


DART = _ability("Fire Dart")
BURST = _ability("Fireball", shape="burst")
HUSH = _status("Hush", "silenced")
DIM = _status("Dim", "dimmed")
BLADE = _ability("Burning Blade", carried_by="weapon", rolls_with=None)
FIND = _ability("Read Tracks", harm=None, rolls_with=None, carried_by=None,
                effect_ops=[_op("reveal_clue", clue_tag="local_tracks")])
OPEN = _ability("Unbind", harm=None, rolls_with=None, carried_by=None,
                opens=["locks"], effect_ops=[_op("unlock_scene_affordance")])
ALL = (DART, BURST, HUSH, _heal(), BLADE, FIND, OPEN)


# -- what they may pick --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("role", "names"), [
    ("guard", {"Fire Dart", "Fireball", "Hush"}), ("scout", {"Hush", "Read Tracks"}), ("guide", {"Read Tracks", "Mend"}),
    ("merchant", {"Unbind", "Read Tracks"}), ("scholar", {"Fire Dart", "Fireball", "Hush", "Mend", "Read Tracks", "Unbind"}),
    ("cook", {"Mend", "Hush"}),
])
def test_each_calling_picks_from_its_own_kinds_and_none_from_the_heros_weapon(role: str, names: set[str]) -> None:
    row = {"npc_id": DACE, "role": role, "level": 3}
    assert {power["name"] for power in member_powers.open_to({}, row, _tree(*ALL))} == names


def test_a_tier_waits_for_its_level_and_two_are_the_most() -> None:
    row, tree = {"npc_id": DACE, "role": "guard", "level": 3}, _tree(DART, {**BURST, "tier": 3}, HUSH)
    assert [power["name"] for power in member_powers.open_to({}, row, tree)] == ["Fire Dart", "Hush"]
    assert len(member_powers.open_to({}, {**row, "level": 9, "powers": [DART]}, tree)) == 2
    assert member_powers.open_to({}, {**row, "level": 9, "powers": [DART, HUSH]}, tree) == []


def test_one_an_author_marked_may_pick_any_of_their_source() -> None:
    simulation = {"world_model": {"npcs": {DACE: {"power_user": "magic"}}}}
    row = {"npc_id": DACE, "role": "cook", "level": 3}
    assert len(member_powers.open_to(simulation, row, _tree(*ALL))) == len(ALL) - 1  # never one the weapon carries
    simulation["world_model"]["npcs"][DACE]["power_user"] = "faith"
    assert {power["name"] for power in member_powers.open_to(simulation, row, _tree(*ALL))} == {"Mend", "Hush"}


def test_a_plain_power_a_held_one_and_one_worn_are_no_companions() -> None:
    held = _heal("Ward", effect_ops=[_op("modify_next_check", check="defense", amount=2, duration="3_turns")], sustained=True)
    row = {"npc_id": DACE, "role": "scholar", "level": 9}
    tree = _tree(_ability("Sting", plain=True), held, _ability("Jack", requires_augment="deck"), _ability("Skin", kind="passive"))
    assert member_powers.open_to({}, row, tree) == []


def test_a_power_picked_is_kept_as_written_shown_on_the_card_and_never_twice() -> None:
    document = _with_dace(level=5)
    tree = _tree(DART, HUSH)
    assert f"member:{DACE}:power:fire_dart" in paths.choices(_sim(document), tree)
    grown = paths.pick(_sim(document), f"{DACE}:power:fire_dart", tree)
    assert not grown.refused and "Fire Dart" in grown.lines[0]
    after = reduce(document, grown.changes)[0]
    assert [power["name"] for power in _dace(after)["powers"]] == ["Fire Dart"]
    assert after["state"]["party"][0]["powers"][0]["name"] == "Fire Dart"
    assert paths.pick(_sim(after), f"{DACE}:power:fire_dart", tree).refused
    seen = player_session_view({**after, "state": {**after["state"], "ability_tree": tree}})["state"]["party"][0]
    assert [power["name"] for power in seen["can_learn"]] == ["Hush"] and seen["can_learn"][0]["told"]["source"]
    assert "can_learn" not in after["state"]["party"][0]  # worked out for the screen, never stored
    with pytest.raises(ChangeRejected):
        reduce(after, [change.model_copy(update={"level": 5}) for change in grown.changes])


# -- the sums ------------------------------------------------------------------------------------------------------------
def _party(foe: dict[str, Any], *held: dict[str, Any], count: int = 1, others: tuple[str, ...] = (), level: int = 7,
           role: str = "guard") -> Play:
    """A fight the hero and Mira are in, Mira with these powers and with no foe upon her."""
    document = _met(foe, MIRA, *others, count=count)
    _sections.simulation_state_of(document)["world_model"].setdefault("npcs", {})[MIRA] = {"name": "Mira", "role": role}
    row = member(document["simulation_state"], MIRA)
    assert row is not None
    row.update(role=role, level=level, powers=[deepcopy(power) for power in held])
    document["simulation_state"]["player_state"]["party_state"]["companions"][0] = row
    order = document["simulation_state"]["combat_state"]["initiative_order"]
    order.sort(key=lambda one: one["actor_id"].startswith("enemy:"))  # the party first, the hero before them all
    return Play(document)


def _hurt(play: Play) -> Play:
    """The hero at a quarter of their health."""
    play.document["simulation_state"]["player_state"].update(hp=100, resources={"hp": {"current": 100, "max": 400}})
    play.who("player")["hp"] = 100
    return play


def _used(report: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in _of(report, MIRA) if row.get("power") or row.get("kind") == "ability"]


def _dealt(monkeypatch: pytest.MonkeyPatch, rolled: int) -> list[tuple[int, int]]:
    """Every blow's damage rolls this; returns the (least, most) each was asked for."""
    asked: list[tuple[int, int]] = []
    monkeypatch.setattr(blows, "deterministic_roll", lambda seed, low, high: asked.append((low, high)) or rolled)
    return asked


def test_her_sums_are_her_callings_and_her_levels_with_nothing_of_her_weapon() -> None:
    play = _party(SURE, DART)
    simulation = play.document["simulation_state"]
    assert member_accuracy(simulation, MIRA) == 3 + 2  # a guard is a fighter; six levels past the first, by three
    row = member(simulation, MIRA) or {}
    row["picks"] = [{"level": 3, "pick": "hit"}]
    simulation["player_state"]["party_state"]["companions"][0] = row
    assert member_accuracy(simulation, MIRA) == 6
    simulation["world_model"]["npcs"][MIRA]["role"] = row["role"] = "baker"
    assert member_accuracy(simulation, MIRA) == 3
    lower = member_power_dice(simulation, MIRA)
    row["level"] = 9
    assert member_power_dice(simulation, MIRA) > lower


def test_her_blow_adds_up_term_by_term(monkeypatch: pytest.MonkeyPatch) -> None:
    dealt = _dealt(monkeypatch, 7)
    play = _party({**SURE, "armor": 0}, DART)
    play.who()["preparing"] = {"power": 0, "name": "x", "target_id": "player", "names": ["player"], "lost": 0, "told": True}
    play.who()["powers"] = [deepcopy(STORM)]
    simulation = play.document["simulation_state"]
    sums, dice = member_accuracy(simulation, MIRA), member_power_dice(simulation, MIRA)
    blow = _used(play.turn("end_turn"))[0]
    assert blow["power_name"] == "Fire Dart" and blow["hit"]
    assert blow["attack_total"] - blow["attack_roll"] == sums == 5
    # the whole of the blade's roll, at four points of a blow that costs four, and the power's own part, doubled against a foe
    power = contract.power_of(DART)
    assert power and dice in dealt and blow["damage_applied"] == 7 + 2 * power.bonus == 17


def test_her_area_does_the_whole_to_the_one_aimed_at_and_half_to_the_other(monkeypatch: pytest.MonkeyPatch) -> None:
    dealt = _dealt(monkeypatch, 8)
    play = _party({**SURE, "armor": 0}, BURST, count=2)
    dice = member_power_dice(play.document["simulation_state"], MIRA)
    aimed, other = _used(play.turn("end_turn"))
    assert (aimed["power_name"], bool(aimed.get("aside")), bool(other.get("aside"))) == ("Fireball", False, True)
    assert aimed["hit"] and other["hit"] and dealt.count(dice) == 2
    assert other["damage_applied"] == aimed["damage_applied"] // 2 > 0


def test_a_foe_on_guard_takes_her_power_for_the_one_it_guards() -> None:
    play = _party({**SURE, "armor": 0}, DART, count=2)
    play.who(TWO)["tactics"], play.who(ONE)["leads"] = "protect", True
    play.who(ONE)["preparing"] = {"power": 0, "name": "x", "target_id": "player", "names": ["player"], "lost": 0, "told": True}
    play.who(ONE)["powers"] = [deepcopy(STORM)]
    blow = _used(play.turn("end_turn"))[0]
    assert (blow["target_id"], blow["guarded_by"]) == (TWO, TWO)


# -- by themselves -------------------------------------------------------------------------------------------------------
def _choice(play: Play, role: str = "stands", target: str = ONE, left: int = 8) -> tuple[str, str] | None:
    found = companion_powers.chosen(play.document["simulation_state"], play.combat, MIRA, role, target, left)
    return found and (found[0].ability["name"], found[1])


def _prepares(play: Play, foe: str = ONE) -> None:
    play.who(foe)["powers"] = [deepcopy(STORM)]
    foe_powers.begin(play.combat, None, foe, "player", 0)


def test_each_row_of_the_table_alone_and_before_the_later_ones() -> None:
    every = (DIM, HUSH, DART, BURST, _heal())
    play = _party(HAG, *every, count=2)
    play.combat["participants"][BRAM] = {"actor_id": BRAM, "side": "party", "hp": 10, "max_hp": 90, "status": "active"}
    _prepares(play)
    for foe in (ONE, TWO):
        play.who(foe)["engaged"] = ["player"]
    assert _choice(play) == ("Mend", BRAM)  # 1: the one worst hurt
    play.who(BRAM)["hp"] = 90
    assert _choice(play) == ("Fireball", ONE)  # 2: two foes together
    play.who(TWO)["engaged"] = [BRAM]
    play.who(ONE)["engaged"] = ["player"]
    assert _choice(play) == ("Fire Dart", ONE)  # 3: one who prepares
    play.who(MIRA)["powers_used"] = ["fire_dart"]
    assert _choice(play) == ("Hush", ONE)  # 4: what breaks it
    play.who(MIRA)["powers_used"] = ["fire_dart", "hush"]
    play.who(TWO)["hp"] = play.who(ONE)["hp"] + 50
    assert _choice(play) == ("Dim", TWO)  # 5: the one with the most health left
    afflictions.land(play.combat, TWO, "dimmed", source_id="player")
    assert _choice(play) == ("Dim", ONE)
    play.who(MIRA)["powers_used"] = [ability["ability_id"] for ability in every]
    assert _choice(play) is None


def test_a_power_for_one_is_kept_for_a_foe_who_prepares() -> None:
    play = _party(HAG, DART)
    assert _choice(play) is None
    _prepares(play)
    assert _choice(play) == ("Fire Dart", ONE)
    play.who()["harm"] = {"untouched": ["heat"]}
    assert _choice(play) is None  # it can do nothing to that one


def test_one_by_hand_needs_the_foe_beside_her_and_a_foe_with_no_square_is_never_struck() -> None:
    play = _party(HAG, _status("Numb", "dimmed", range=1))
    assert _choice(play) is None
    play.who()["engaged"] = [MIRA]
    assert _choice(play) == ("Numb", ONE)
    far = _party(HAG, DIM, count=2)
    assert _choice(far) == ("Dim", ONE)
    far.who(TWO)["cell"] = [3, 3]
    far.combat["on_grid"] = True
    assert distance.waiting(far.combat, ONE) and _choice(far) == ("Dim", TWO)


def test_an_order_at_a_foe_and_a_role_hold_whom_she_looks_at() -> None:
    play = _party(HAG, DIM, count=2)
    play.who(TWO)["hp"] = play.who(ONE)["hp"] + 50
    play.who(MIRA)["strike_at"] = ONE
    assert _choice(play) == ("Dim", ONE)
    play.who(MIRA).pop("strike_at")
    assert _choice(play, "keeps_back") is None  # none came for her
    play.who(ONE)["engaged"] = [MIRA]
    assert _choice(play, "keeps_back") == ("Dim", ONE)


def test_she_uses_one_a_turn_each_once_in_a_fight_and_strikes_with_what_is_left() -> None:
    play = _party(HAG, DIM, HUSH)
    play.who()["engaged"] = [MIRA]
    seen = [[row["power_name"] for row in _used(play.turn("end_turn"))] for _ in range(4)]
    assert seen[0] == ["Dim"] and [name for turn in seen for name in turn].count("Dim") == 1
    assert sorted(play.who(MIRA)["powers_used"]) in (["dim"], ["dim", "hush"])
    price = companion_powers.left_to_them(play.document["simulation_state"], {"participants": {MIRA: {}}}, MIRA)[0].price
    assert price == 4 and blow_price(play.document["simulation_state"], MIRA) in range(2, 7)


def test_silence_leaves_her_none_and_a_mending_comes_back_as_health() -> None:
    play = _hurt(_party(HAG, _heal()))
    healed = [row for row in _used(play.turn("end_turn")) if row.get("healed")]
    assert [(row["healed"], row["target_id"]) for row in healed] == [(6, "player")]
    quiet = _hurt(_party(HAG, _heal()))
    afflictions.land(quiet.combat, MIRA, "silenced", source_id=ONE)
    assert _choice(quiet) is None


# -- by order, in a fight ------------------------------------------------------------------------------------------------
def _told(play: Play, ability_id: str, target: str = "") -> Any:
    return orders.order(play.document["simulation_state"], MIRA, f"power:{ability_id}", target=target)


def test_an_order_has_her_use_it_on_her_next_turn_and_is_then_done() -> None:
    play = _party(HAG, DART, DIM, count=2)
    told = _told(play, "fire_dart", TWO)
    assert not told.refused and told.lines[0].startswith("Mira will use Fire Dart on ")
    play.document, _ = reduce(play.document, told.changes)
    assert [(row["power_name"], row["target_id"]) for row in _used(play.turn("end_turn"))] == [("Fire Dart", TWO)]
    assert "power_order" not in (member(play.document["simulation_state"], MIRA) or {})
    again = _told(play, "fire_dart")
    assert again.refused and "already in this fight" in again.lines[0]


def test_companions_and_the_hero_go_by_their_own_names() -> None:
    from app.apps.rpg.rules.combat.hero_acts import called

    play = _party(HAG, _heal(), others=(BRAM,))
    play.who(BRAM).update(hp=2)
    told = _told(play, "mend", BRAM)
    assert not told.refused and told.lines == [f"Mira will use Mend on {play.who(BRAM)['name']}."]
    assert called(play.combat, "player") == "you" and called(play.combat, ONE).startswith("the ")


def test_what_an_order_is_refused_for() -> None:
    play = _party({**HAG, "harm": {"untouched": ["heat"]}}, DART, FIND)
    assert "no power like that" in _told(play, "nothing").lines[0]
    assert "nothing in the middle of a fight" in _told(play, "read_tracks").lines[0]
    assert "can do nothing" in _told(play, "fire_dart", ONE).lines[0]
    afflictions.land(play.combat, MIRA, "silenced", source_id=ONE)
    assert "silenced" in _told(play, "fire_dart").lines[0]
    play.who(MIRA)["hp"] = 0
    assert _told(play, "fire_dart").lines == ["Mira is down."]


def test_a_foe_named_by_its_kind_is_the_one_in_the_fight() -> None:
    play = _party(HAG, DART)
    struck = orders.order(play.document["simulation_state"], MIRA, "strike", target="creature:troll")
    assert struck is not None and not struck.refused and struck.changes[0].target == ONE  # type: ignore[union-attr]


# -- out of a fight ------------------------------------------------------------------------------------------------------
def _with_power(*held: dict[str, Any], **row: Any) -> dict[str, Any]:
    document = _with_dace(level=5, hp=10, max_hp=22)
    _dace(document).update(powers=[deepcopy(power) for power in held], **row)
    _sim(document)["player_state"].update(hp=30, max_hp=40, resources={"hp": {"current": 30, "max": 40}})
    return document


def test_a_mending_is_theirs_once_a_day_and_is_back_at_dawn() -> None:
    document = _with_power(_heal())
    used = powers.use(document, DACE, "mend")
    assert not used.refused and used.lines == ["Dace uses Mend, and 6 health comes back to them."]  # the worst hurt
    after = reduce(document, used.changes)[0]
    assert _dace(after)["hp"] == 16
    assert after["state"]["party"][0]["powers"][0]["used_today"] is True
    assert "dawn" in powers.use(after, DACE, "mend").lines[0]
    back = things.dawn_after(_sim(document))
    assert back % things.DAY == things.DAWN
    from app.apps.rpg.rules.routines import clock

    assert 0 < back - clock(_sim(document)) <= things.DAY


def test_the_day_and_the_fight_are_counted_apart() -> None:
    play = _party(HAG, _heal())
    row = member(play.document["simulation_state"], MIRA) or {}
    row["power_uses"] = {"mend": {"back_at": 10**9}}
    play.document["simulation_state"]["player_state"]["party_state"]["companions"][0] = row
    play.who("player")["hp"] = 100
    assert _choice(play) == ("Mend", "player")


def test_what_is_refused_out_of_a_fight_costs_nothing() -> None:
    whole = _with_power(_heal(), DART, hp=22)
    _sim(whole)["player_state"].update(hp=40, resources={"hp": {"current": 40, "max": 40}})
    for refused in (powers.use(whole, DACE, "mend"), powers.use(whole, DACE, "fire_dart"), powers.use(whole, DACE, "none"),
                    powers.use(whole, DACE, "mend", target="npc:stranger"), powers.use(_with_power(_heal(), hp=0), DACE, "mend")):
        assert refused.refused and not refused.changes


def test_a_lock_a_companion_opens_is_on_the_heros_record_with_who_did_it() -> None:
    document = places._at(places.SQUARE)
    simulation = document["simulation_state"]
    simulation["world_model"]["npcs"][DACE] = {"name": "Dace", "role": "merchant"}
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": DACE, "name": "Dace", "role": "merchant", "hp": 20, "max_hp": 20, "status": "active", "level": 5,
         "powers": [deepcopy({**OPEN, "tier": 5})]}]}
    used = powers.use(document, DACE, "unbind", target=places.HOME, turn_key="k")
    assert not used.refused, used.lines
    act = next(change for change in used.changes if isinstance(change, c.ActCommitted))
    assert act.kind == "break_in" and act.doer == DACE and act.outcome == "done"
    after = reduce(document, used.changes)[0]
    assert [row["doer"] for row in after["simulation_state"]["law"]["acts"].values() if row.get("doer")] == [DACE]
    seen = act.model_copy(update={"decisions": [{"npc_id": "npc:elara", "decision": "tell"}]})
    noted, _ = consequences.crime_consequences(after["simulation_state"], [seen], revision=3)
    told = [change.text for change in noted if isinstance(change, c.MemoryNoted)]
    assert told and "Dace, who travels with the hero," in told[0]
