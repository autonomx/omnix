"""Morale (docs/rpg/design/combat.md, combat depth part 2): one-time nerve triggers, one test for each foe an event
fires, people surrender, a broken creature flees or is cornered, the fearless never test, and the fight ends the
moment no foe is still fighting."""
from __future__ import annotations

from app.apps.rpg.rules.combat import others
from app.apps.rpg.rules.combat import nerve


def _band(**extra: dict) -> dict:
    rows = {
        "player": {"actor_id": "player", "side": "party", "hp": 30, "max_hp": 30, "status": "active"},
        "enemy:boss": {"actor_id": "enemy:boss", "side": "enemy", "kind": "person", "tags": ["fighter"], "level": 3,
                       "hp": 20, "max_hp": 20, "status": "active", "name": "Rask"},
        "enemy:a": {"actor_id": "enemy:a", "side": "enemy", "kind": "person", "tags": ["fighter"], "level": 1,
                    "hp": 10, "max_hp": 10, "status": "active", "name": "Pell"},
        "enemy:b": {"actor_id": "enemy:b", "side": "enemy", "kind": "person", "tags": ["townsfolk"], "level": 1,
                    "hp": 10, "max_hp": 10, "status": "active", "name": "Wim"},
    }
    for actor, row in extra.items():
        rows[actor] = {**rows.get(actor, {}), **row}
    return {"encounter_id": "enc:test", "active": True, "round": 1, "participants": rows, "combat_log": [],
            "initiative_order": [{"actor_id": actor} for actor in rows]}


def _rolling(monkeypatch, value: int) -> None:
    monkeypatch.setattr("app.apps.rpg.foundation.core.d20.deterministic_roll", lambda seed, low, high: value)


def test_a_bandit_holds_when_hurt_then_breaks_when_its_leader_falls_and_surrenders(monkeypatch) -> None:
    combat = _band()
    combat["participants"]["enemy:a"]["hp"] = 2  # below a fighter's 25%
    _rolling(monkeypatch, 15)
    held = nerve.tested(combat)
    assert [(row["actor_id"], row["triggers"], row["held"]) for row in held] == [("enemy:a", ["hurt"], True)]
    assert held[0]["needed"] == 12 - 2  # no one out yet; their leader stands
    assert nerve.tested(combat) == []  # each trigger once
    combat["participants"]["enemy:boss"]["hp"] = 0
    _rolling(monkeypatch, 2)
    broke = nerve.tested(combat)
    # in initiative order: Pell yields first, so Wim's one test counts half the band out as well
    assert [(row["actor_id"], row["triggers"]) for row in broke] == [("enemy:a", ["leader"]),
                                                                     ("enemy:b", ["leader", "half"])]
    assert broke[0]["needed"] == 12 + 2  # one out, and the leader no longer steadies them
    assert combat["participants"]["enemy:a"]["status"] == "yielded"


def test_one_blow_that_drops_the_leader_and_half_the_band_gives_each_one_test(monkeypatch) -> None:
    combat = _band(**{"enemy:c": {"actor_id": "enemy:c", "side": "enemy", "kind": "person", "tags": ["fighter"],
                                  "level": 1, "hp": 0, "max_hp": 10, "status": "defeated"}})
    combat["participants"]["enemy:boss"]["hp"] = 0
    _rolling(monkeypatch, 20)
    tests = nerve.tested(combat)
    assert [(row["actor_id"], row["triggers"]) for row in tests] == [("enemy:a", ["leader", "half"]),
                                                                    ("enemy:b", ["leader", "half"])]


def test_the_last_bandit_to_surrender_ends_the_fight_a_victory_without_experience(monkeypatch) -> None:
    combat = _band()
    for actor in ("enemy:boss", "enemy:a"):
        combat["participants"][actor]["status"] = "yielded"
    combat["participants"]["enemy:b"]["status"] = "yielded"
    assert others.settle(combat) == "victory"
    fled = _band()
    for actor in ("enemy:boss", "enemy:a", "enemy:b"):
        fled["participants"][actor]["status"] = "fled"
    assert others.settle(fled) == "foe_fled"


def test_the_fearless_and_the_kinds_that_never_break_are_never_tested(monkeypatch) -> None:
    assert nerve.never_breaks({"behaviour": "fearless"}) and nerve.never_breaks({"tags": ["undead"]})
    assert nerve.never_breaks({"rank": "champion"}) and not nerve.never_breaks({"rank": "young"})
    combat = _band(**{"enemy:a": {"behaviour": "fearless", "hp": 1}})
    _rolling(monkeypatch, 1)
    assert "enemy:a" not in [row["actor_id"] for row in nerve.tested(combat)]


def test_a_creature_that_breaks_and_fails_to_flee_is_cornered_and_never_tested_again(monkeypatch) -> None:
    combat = _band(**{"enemy:wolf": {"actor_id": "enemy:wolf", "side": "enemy", "kind": "creature", "level": 1,
                                     "hp": 2, "max_hp": 20, "status": "active", "morale_threshold": 35,
                                     "initiative_bonus": 0, "definition_id": "creature:wolf"}})
    _rolling(monkeypatch, 1)
    nerve.tested(combat)
    assert combat["participants"]["enemy:wolf"]["breaking"] is True
    entry = nerve.flee(combat, "enemy:wolf")
    assert entry["cornered"] and combat["participants"]["enemy:wolf"]["status"] == "active"
    combat["participants"]["enemy:boss"]["hp"] = 0
    assert "enemy:wolf" not in [row["actor_id"] for row in nerve.tested(combat)]


def test_a_young_creature_tests_when_one_of_its_kind_falls_and_a_rank_sets_when_it_flees() -> None:
    combat = _band(**{"enemy:cub": {"actor_id": "enemy:cub", "side": "enemy", "kind": "creature", "rank": "young",
                                    "hp": 10, "max_hp": 10, "status": "active", "definition_id": "creature:wolf"},
                      "enemy:dam": {"actor_id": "enemy:dam", "side": "enemy", "kind": "creature", "hp": 0,
                                    "max_hp": 10, "status": "defeated", "definition_id": "creature:wolf"}})
    assert "kin" in nerve._fired(combat, "enemy:cub")
    assert nerve.flee_share({"rank": "young"}, 0.3) == 0.5 and nerve.flee_share({"rank": "alpha"}, 0.3) == 0.0
    assert nerve.flee_share({}, 0.3) == 0.3
    assert nerve.threshold({"kind": "person", "tags": ["hardy"]}) == 35
    assert nerve.threshold({"morale_threshold": 40}) == 40


def test_a_campaigns_creature_brings_what_it_is_to_the_fight() -> None:
    """Its definition says ``kind``; the fight's rules read ``creature_kind``. Without it a construct lost its nerve
    and was poisoned as a living thing."""
    from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
    from app.apps.rpg.rules.powers.harm import nature_of

    simulation = {"campaign_mechanics": {"creatures": {
        "thr:sentinel": {"definition_id": "thr:sentinel", "name": "Gate Sentinel", "kind": "construct", "hp": 18},
        "thr:hound": {"definition_id": "thr:hound", "name": "Marsh Hound", "kind": "beast", "hp": 18}}}}
    sentinel = instantiate_campaign_creature(simulation, "thr:sentinel")
    hound = instantiate_campaign_creature(simulation, "thr:hound")
    assert sentinel["creature_kind"] == "construct" and nerve.never_breaks(sentinel)
    assert nature_of(sentinel).machine and not nature_of(sentinel).alive
    assert hound["creature_kind"] == "beast" and not nerve.never_breaks(hound) and nature_of(hound).alive


def test_a_power_a_foe_resists_is_told_as_half_taken() -> None:
    from app.apps.rpg.rules.combat.exchange_lines import _power

    combat = {"participants": {"player": {"side": "party"},
                               "enemy:x": {"side": "enemy", "name": "Gate Sentinel", "max_hp": 64}}}
    blow = {"actor_id": "player", "target_id": "enemy:x", "power_name": "Hush", "hit": True, "carried_by": "itself",
            "damage_applied": 9, "target_hp_after": 49, "harm_resisted": True}
    assert _power(combat, blow) == (
        "Your Hush hits the Gate Sentinel for 9 (49 of 64 left); it resisted, and took only half.")
