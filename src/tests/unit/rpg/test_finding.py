"""What a power finds, opens and mends out of a fight (docs/rpg/design/powers.md, section 6): each through the rule that
owns the thing, refused before anything is paid, and nothing found costs only the cooldown."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.rules import ability_use, exploration
from app.apps.rpg.rules.checks import check
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.powers import contract, finding
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as S
from tests.unit.rpg.test_areas_and_exploration import SITE, _document as _wild, _folded
from tests.unit.rpg.test_aspirations_wanting import ORIK as KEEPER, _with_goal
from tests.unit.rpg.test_crime_places import HOME, _at
from tests.unit.rpg.test_enemy_habitats import BAT, WOLF, _document as _habitat
from tests.unit.rpg.test_undertakings_law import _document as _village
from tests.unit.rpg.test_word import _deed, _document as _worded


def _power(*ops: dict[str, Any], tier: int = 1, **more: Any) -> dict[str, Any]:
    return {"ability_id": "a:sight", "name": "Sight", "power": "magic", "tier": tier, "cooldown_turns": 2,
            "resource_cost": {"mana": 5}, "effect_ops": list(ops), **more}


def _clue(tag: str) -> dict[str, Any]:
    return {"op": "reveal_clue", "target": "scene", "clue_tag": tag}


OPENS = {"op": "unlock_scene_affordance", "target": "scene", "affordance": "secured_door"}


def _full(document: dict[str, Any]) -> dict[str, Any]:
    pool = {"current": 40, "max": 40}
    player = document["simulation_state"].setdefault("player_state", {})
    player["resources"] = {**player.get("resources", {}), "mana": dict(pool), "stamina": dict(pool)}
    document["state"].setdefault("player", {})["resources"] = {**document["state"]["player"].get("resources", {}),
                                                              "mana": dict(pool), "stamina": dict(pool)}
    return document


def _use(document: dict[str, Any], ability: dict[str, Any], target: str = "") -> tuple[dict[str, Any], ability_use.Outcome]:
    used = ability_use.out_of_fight(document, ability, target=target, turn_key="7")
    return (document if used.refused else reduce(document, used.changes)[0]), used


def _paid(used: ability_use.Outcome) -> int:
    return -sum(change.mana for change in used.changes if isinstance(change, c.ResourcesChanged))


def test_what_is_hidden_is_found_without_a_roll_and_once_a_day_here() -> None:
    document, made = _folded(_full(_wild()), {**SITE, "difficulty": 30})
    after, used = _use(document, _power(_clue("hidden_route"), _clue("hidden_context")))
    assert [change.location_id for change in used.changes if isinstance(change, c.SiteFound)] == [made[0].entry_id]
    assert used.lines == ["You use Sight.", "You find the way to Rootfall Hollow."] and _paid(used) == 5
    assert not exploration.hidden_here(after["simulation_state"])
    # Something else hidden here the same day: the place was read, and nothing is paid.
    after["simulation_state"]["world_model"]["locations"][made[0].entry_id]["hidden"] = True
    assert ability_use.out_of_fight(after, {**_power(_clue("hidden_route")), "ability_id": "a:other"}).lines == [
        "You have read this place for hidden things already today."]


def test_nothing_to_find_says_so_and_costs_only_the_cooldown() -> None:
    document = _full(_wild())
    for found in exploration.hidden_here(document["simulation_state"]):
        document, _ = reduce(document, [c.SiteFound(location_id=found["id"])])
    after, used = _use(document, _power(_clue("hidden_context")))
    assert not used.refused and "Nothing is hidden here." in used.lines and _paid(used) == 0
    assert [change.type for change in used.changes] == ["ability_used"]
    assert ability_use.not_ready(after, _power(_clue("hidden_context")))  # its cooldown has begun


def test_a_danger_read_is_named_and_surprises_no_one() -> None:
    document, made = _folded(_full(_wild()), SITE)
    rooms = made[0].play["site"]["rooms"]
    kept = document["simulation_state"]["lore_layer"]["entries"][made[0].entry_id]["play"]["site"]["rooms"]
    kept[1].pop("encounter", None)
    kept[1]["hazard"] = {"check": "climb", "difficulty": 40, "told": "A ledge.", "passed": "You climb.",
                         "failed": "You slip", "damage": 4}
    document, _ = reduce(document, [c.RoomCleared(site_id=made[0].entry_id, room_id=rooms[0]["id"], how="beaten"),
                                    c.LocationChanged(location_id=rooms[0]["id"], location_name="the root gate")])
    after, used = _use(document, _power(_clue("hidden_threat")))
    assert "The next danger is in the bone pit: A ledge. It will not surprise you now." in used.lines
    assert finding.find(after, ["hidden_threat"]).refused  # known already
    inside, _ = reduce(after, [c.LocationChanged(location_id=rooms[1]["id"], location_name="the bone pit")])
    changes, lines = exploration.room_hazard(inside["simulation_state"], turn_key="1")
    assert [change.type for change in changes] == ["room_cleared"] and lines == ["A ledge.", "You climb."]
    assert exploration.hazard_dice(inside["simulation_state"], turn_key="1") == ()


def test_a_hunter_whose_room_was_read_does_not_strike_first() -> None:
    document, made = _folded(_full(_wild()), SITE)
    room = made[0].play["site"]["rooms"][0]
    inside, _ = reduce(document, [c.LocationChanged(location_id=room["id"], location_name="the root gate")])
    creatures = inside["simulation_state"]["campaign_mechanics"]["creatures"]
    for member in room["encounter"]["members"]:
        creatures[member["definition_id"]]["behaviour"] = "ambushes"

    def first(state: dict[str, Any]) -> str:
        met = fight(state["simulation_state"], action="confront",
                    encounter=exploration.room_encounter(state["simulation_state"]), turn_key="3")
        return met.report["combat_state"]["initiative_order"][0]["actor_id"]

    assert first(inside) != "player"
    read, _ = _use(inside, _power(_clue("hidden_threat")))
    assert first(read) == "player"


def test_tracks_name_what_lives_here_and_help_one_hunt() -> None:
    document = _full(_habitat(WOLF, BAT, here="loc:wood"))
    after, used = _use(document, _power(_clue("local_tracks")))
    assert any(line.startswith("What lives here: Wolf.") for line in used.lines)
    simulation = after["simulation_state"]
    assert finding.tracks_here(simulation) == "creature:wolf"
    hunted = exploration.hunt(simulation, turn=1)
    assert {"label": "Tracks a power read", "value": 2} in [
        {"label": term.get("label"), "value": term.get("value")} for term in hunted.rolls[0]["terms"]]
    followed, _ = reduce(after, finding.followed(simulation))
    assert not finding.tracks_here(followed["simulation_state"])
    town, used = _use(_full(_habitat(WOLF, here="loc:town")), _power(_clue("local_tracks")))
    assert _paid(used) == 0 and "Nothing to hunt has left its tracks here." in used.lines


def test_word_brought_is_true_unheard_and_not_of_the_hero() -> None:
    document = _full(_worded())
    sim = document["simulation_state"]
    of_hero = _deed(sim, "deed:1", "saved", 3)
    other = _deed(sim, "deed:2", "murder", 3)
    lie = _deed(sim, "lie:3", "murder", 3)
    row = {**other.word, "actor": "npc:red"}
    document, _ = reduce(document, [of_hero, c.WordMade(word=row), c.WordMade(word={**lie.word, "actor": "npc:red"})])
    after, used = _use(document, _power(_clue("local_rumor")))
    heard = [change for change in used.changes if isinstance(change, c.WordHeard)]
    assert [(change.word_id, change.how) for change in heard] == [("deed:2", "power")]
    assert S.heard(after["simulation_state"], "deed:2") and R.day_of(after["simulation_state"])
    assert finding.find(after, ["local_rumor"]).nothing  # heard now, and nothing else is told


def _with_someone() -> dict[str, Any]:
    document = _full(_with_goal(_village(), KEEPER, {"goal_id": "inn", "summary": "Keep the inn full of travellers"}))
    here = document["simulation_state"]["player_state"]["location_id"]
    document, _ = reduce(document, [c.PresenceChanged(location_id=here, present_npc_ids=(KEEPER,))])
    return document


def test_what_someone_openly_wants_helps_the_next_try_with_them_alone() -> None:
    document = _with_someone()
    document["simulation_state"]["world_model"]["npcs"][KEEPER]["secrets"] = ["They burned the old inn."]
    after, used = _use(document, _power(_clue("social_leverage")), KEEPER)
    line = next(line for line in used.lines if "openly wants" in line)
    assert "Keep the inn full of travellers" in line and "burned" not in " ".join(used.lines) and _paid(used) == 5
    assert finding.find(after, ["social_leverage"], target=KEEPER).refused
    simulation = after["simulation_state"]
    assert finding.wants_terms(simulation, "persuade", KEEPER) and not finding.wants_terms(simulation, "sneak", KEEPER)
    before = check(document["simulation_state"], "persuade", KEEPER, turn_key="1")
    tried = check(simulation, "persuade", KEEPER, turn_key="1")
    assert tried.record["bonus"] == before.record["bonus"] + 2
    spent, _ = reduce(after, tried.changes)
    assert not finding.wants_read(spent["simulation_state"], KEEPER)
    # Nobody comes to like the hero for being read.
    assert not any(change.type in {"regard_changed", "closeness_changed"} for change in used.changes)


def test_what_was_read_of_someone_ends_with_the_talk() -> None:
    after, _ = _use(_with_someone(), _power(_clue("social_leverage")), KEEPER)
    ended, _ = reduce(after, [c.ConversationEnded(npc_id=KEEPER, until=1440)])
    assert finding.wants_read(after["simulation_state"], KEEPER) and not finding.wants_read(ended["simulation_state"], KEEPER)


def test_a_lock_opens_to_a_power_of_its_tier_and_is_a_break_in() -> None:
    document = _full(_at(hour=10))
    knock = _power(OPENS, opens=["locks"])
    after, used = _use(document, knock, HOME)
    act = next(change for change in used.changes if isinstance(change, c.ActCommitted))
    assert (act.kind, act.place_id) == ("break_in", HOME) and _paid(used) == 5
    assert not P.locked(after["simulation_state"], HOME)
    assert "The lock of Orik's House gives to Sight." in used.lines
    assert not any(isinstance(change, c.CheckResolved) for change in used.changes)
    document["simulation_state"]["world_model"]["locations"][HOME]["check_difficulty"] = {"pick_lock": 19}
    assert ability_use.out_of_fight(document, knock, target=HOME).lines == ["This is beyond Sight."]
    assert not ability_use.out_of_fight(document, _power(OPENS, opens=["locks"], tier=3), target=HOME).refused


def test_an_opening_power_asks_which_lock_and_refuses_one_out_of_reach() -> None:
    document = _full(_at(hour=2))
    knock = _power(OPENS, opens=["locks"])
    asked = ability_use.out_of_fight(document, knock)
    assert asked.refused and asked.lines[0].startswith("Which lock do you mean?") and "Orik's House" in asked.lines[0]
    assert ability_use.out_of_fight(document, knock, target="nowhere").refused


def test_mending_reaches_a_companion_and_no_stranger() -> None:
    document = _with_someone()
    document["simulation_state"]["player_state"]["party_state"] = {
        "companions": [{"npc_id": "npc:dace", "name": "Dace", "hp": 3, "max_hp": 16, "status": "active"}], "max_size": 3}
    mend = _power({"op": "resource_delta", "target": "self", "resource": "hp", "amount": 10})
    _, used = _use(document, mend, "npc:dace")
    assert [(change.npc_id, change.hp) for change in used.changes if isinstance(change, c.CompanionHpChanged)] == [("npc:dace", 13)]
    assert used.lines[0] == "You use Sight, and 10 health comes back to Dace."
    assert ability_use.out_of_fight(document, mend, target=KEEPER).lines == [
        "Sight mends only you and those who travel with you."]


def test_an_ordinary_ability_finds_nothing_and_a_fight_leaves_no_time_to_look() -> None:
    document, _ = _folded(_full(_wild()), SITE)
    plain = {key: value for key, value in _power(_clue("hidden_route")).items() if key != "power"}
    used = ability_use.out_of_fight(document, plain)
    assert not any(isinstance(change, (c.SiteFound, c.PlaceRead)) for change in used.changes)
    document["simulation_state"]["combat_state"] = {"active": True}
    assert ability_use.gives_nothing(document, _power(_clue("hidden_route"))) == "There is no time for Sight in a fight."
    assert not contract.aimed_at_a_foe(_power({"op": "reveal_clue", "target": "target", "clue_tag": "social_leverage"}))
