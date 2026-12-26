"""Politics, build step 1 (docs/rpg/design/politics.md, sections 4 and 8): five authorities over a place with
today's readers as their baselines, the watch rows through one resolver, and ``effective_laws`` over the derived
economy profile. A world without politics reads exactly as before."""
from __future__ import annotations

from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.economy import laws, market_trade, markets
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics.effective import effective_laws, effective_model
from app.apps.rpg.foundation.state.authorities import (
    chain, law_authority_of, market_authority_of, market_authority_set, occupier_of, sovereign_of,
)
from app.apps.rpg.foundation.state.politics_book import watch_rows


def _place(name: str, kind: str = "town", size: str = "town", region: str = "vale", settlement: str = "") -> dict:
    land = {"kind": kind, "size": size, "settlement": settlement or (name if kind == "town" else "")}
    return {"name": name.title(), "region_id": region, "land": land}


def _world() -> dict:
    world = {"locations": {"market": _place("market"), "east": _place("east", size="village"),
                           "west": _place("west", size="village", region="wilds"),
                           "gate": _place("gate", kind="building", size="", settlement="market")},
             "routes": [{"id": "road:east", "from": "market", "to": "east", "travel_time": "1 day"},
                        {"id": "road:west", "from": "market", "to": "west", "travel_time": "1 day"}],
             "watch": [{"location_id": "market", "group_id": "faction:council", "npc_ids": ["npc:bryn"],
                        "jail_id": "gate"},
                       {"location_id": "east", "group_id": "faction:council", "npc_ids": ["npc:ada"]}],
             "economy_laws": [{"kind": "market_tax", "place": "market", "rate": 0.1},
                              {"kind": "customs", "region": "wilds", "faction": "faction:wardens", "rate": 0.05}]}
    founded, _book = markets.founded(world, {}, day=0, purse=0)
    return founded


def _sim(politics: dict | None = None) -> dict:
    sim = {"world_model": _world()}
    if politics is not None:
        sim["politics"] = politics
    return sim


def test_without_politics_every_reading_is_todays() -> None:
    sim = _sim()
    world = sim["world_model"]
    assert L.world_of(sim) is world
    assert watch_rows(sim) == world["watch"]
    assert market_trade.model_of(sim) is world["economy"] or market_trade.model_of(sim) == world["economy"]
    assert law_authority_of(sim, "gate") == "faction:council"  # the settlement's row, as authorities.watch_group
    assert sovereign_of(sim, "market") == "" and occupier_of(sim, "market") == ""
    assert A.customs_authority_of(sim, "wilds") == "faction:wardens"
    model = world["economy"]
    assert effective_model(sim, model) is model


def test_the_chain_inherits_from_the_region_and_a_lower_scope_overrides_one_authority() -> None:
    sim = _sim({"polities": {"polity:duchy": {"ground": ["vale"]}, "polity:city": {"ground": ["market"]}},
                "authority": {"market": {"law": "polity:city"}}})
    assert chain(sim, "gate") == ["gate", "market", "vale"]
    assert sovereign_of(sim, "east") == "polity:duchy"  # the region's
    assert sovereign_of(sim, "gate") == "polity:city"  # the settlement's own ground, nearer
    assert law_authority_of(sim, "gate") == "polity:city"
    assert law_authority_of(sim, "east") == "faction:council"  # the override is the market's only
    assert market_authority_of(sim, "east") == "polity:duchy" and market_authority_set(sim, "east") == ""


def test_each_policy_has_one_policy_authority_and_a_revenue_recipient() -> None:
    sim = _sim({"polities": {"polity:city": {"ground": ["market"]}},
                "authority": {"market": {"market": "corp:arc", "law": "corp:arc"}}})
    assert A.policy_authority_of(sim, "tax", "market") == "corp:arc"
    assert A.policy_authority_of(sim, "guards", "market") == "polity:city"  # the town pays its watch
    assert A.policy_authority_of(sim, "strictness", "market") == "corp:arc"
    assert A.may_set(sim, "corp:arc", "tax", "market") and not A.may_set(sim, "polity:city", "tax", "market")
    assert A.revenue_recipient(sim, "market_tax", "gate") == "treasury:market"
    assert A.revenue_recipient(sim, "fines", "market") == "treasury:corp:arc"
    assert A.revenue_recipient(sim, "dues", "market") == "treasury:polity:city"
    assert A.revenue_recipient(sim, "customs", "west") == "treasury:faction:wardens"


def test_an_overlay_row_stands_in_place_and_a_suppressed_law_keeps_no_guards() -> None:
    occupier = {"location_id": "market", "group_id": "polity:aric", "npc_ids": ["npc:captain"], "jail_id": "gate",
                "strictness": "strict", "corrupt": True}
    sim = _sim({"watch_overlay": {"market": occupier, "east": None}})
    rows = watch_rows(sim)
    assert [row["location_id"] for row in rows] == ["market"]
    assert rows[0]["group_id"] == "polity:aric"
    world = L.world_of(sim)
    assert L.row_for(world, "gate")["group_id"] == "polity:aric"
    assert L.law_of_guard(world, "npc:bryn") == "" and L.law_of_guard(world, "npc:ada") == ""
    assert L.law_of_guard(world, "npc:captain") == "faction:polity:aric"
    assert "guards" not in rows[0]  # the economy's paid watch is never written


def test_effective_laws_step_the_tax_by_scope_and_keep_the_derived_guards() -> None:
    sim = _sim({"policies": {"vale": {"tax": "heavy"}, "east": {"tax": "none"}}})
    model = sim["world_model"]["economy"]
    derived = model["settlements"]["market"]
    got = effective_laws(sim, model).settlements
    assert got["market"]["tax_k"] == derived["tax_k"] * 3 // 2
    assert got["east"]["tax_k"] == 0
    assert got["east"]["guards"] == model["settlements"]["east"]["guards"]
    assert got["market"]["faction"] == derived["faction"]  # no market authority set: the derived value


def test_guards_move_only_by_the_watch_policy_and_faction_only_by_an_explicit_market_authority() -> None:
    sim = _sim({"policies": {"market": {"guards": "up"}}, "authority": {"market": {"market": "corp:arc"}}})
    model = sim["world_model"]["economy"]
    got = effective_model(sim, model)["settlements"]["market"]
    base = model["settlements"]["market"]["guards"]
    assert got["guards"] == base + (base + 1) // 2
    assert got["faction"] == "corp:arc"


def test_runtime_bans_and_export_bans_act_at_the_checks_and_leave_the_derived_goods() -> None:
    sim = _sim({"policies": {"market": {"ban": [{"group": "food"}], "export_ban": [{"group": "grain"}],
                                        "embargo": ["faction:wardens"]}}})
    model = market_trade.model_of(sim)
    assert laws.is_banned(model, "market", "food", "bread")
    assert laws.carried_off(model, "east", "market", "food", "bread")  # banned where it goes
    assert laws.export_banned(model, "market", "east", "grain", "wheat")
    assert not laws.export_banned(model, "market", "market", "grain", "wheat")
    assert model["settlements"]["market"]["accept"] == sim["world_model"]["economy"]["settlements"]["market"]["accept"]


def test_customs_steps_follow_the_region_and_an_export_ban_is_an_authored_kind() -> None:
    sim = _sim({"policies": {"wilds": {"customs": "crushing"}}})
    model = market_trade.model_of(sim)
    rate = next(row["rate_k"] for row in model["laws"] if row["kind"] == "customs")
    assert rate == 100
    row, why = laws.checked({"kind": "export_ban", "place": "market", "group": "grain"},
                            sim["world_model"]["economy"]["settlements"])
    assert not why and row["kind"] == "export_ban"
