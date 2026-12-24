"""A hero who goes looking for fights, with the weapon their path is about: the player ``rpg_pacing_measure`` needs to
judge how fast a weapon skill grows (docs/rpg/improvements-after-vesper-9.md, section 4).

``rpg_balance_sim``'s reasonable player lands a blow in about one turn of ten to sixteen, and takes whatever weapon hits
hardest in hand; so nothing it plays says whether the skill a hero opened on keeps pace with their level. This one looks
after itself, sells, buys gear and spends its points as that player does, then

- keeps to weapons of the opening path's own weapon skill, and is given one, with shots for it, where the opening
  doesn't;
- goes to the wild and sets on a creature that lives there whenever nothing else is needed, taking quests only as they
  are offered;
- trains the path's other skill that its last ability asks for, where that isn't the weapon's, an hour now and then.
"""
from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import rpg_balance_sim as sim
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

ERRANDS = ("look around", "go to ", "I ask ", "I set on ", "I attack ")  # what it leaves for a fight
TRAINS_EVERY = 5  # one free turn in five
SHOTS = 6_000  # more than 2,500 turns use: the skill's growth is measured, not what its shots cost


def _words(session: Mapping[str, Any], skill: str) -> set[str]:
    from app.apps.rpg.rules.player import tree as growth_tree

    row = growth_tree.skills(_d(_d(session.get("state")).get("ability_tree"))).get(skill)
    return {_s(word).casefold() for word in _l(_d(row).get("words"))}


def _is_of(row: Mapping[str, Any], words: set[str]) -> bool:
    return bool(words & set(re.findall(r"[a-z]+", _s(row.get("name")).casefold())))


def armed(session: dict[str, Any], skill: str) -> dict[str, Any]:
    """The campaign with a weapon of ``skill`` in the pack, and shots for one that shoots."""
    from app.apps.rpg.genesis.worlds.gear_kit import starting_pack
    from app.apps.rpg.rules.interactions import ammunition

    simulation = _d(session.get("simulation_state"))
    player = sim._player(session)
    store = _d(player.get("inventory_state"))
    items, words = list(_l(store.get("items"))), _words(session, skill)
    world = _d(simulation.get("world_model"))
    if not any(_is_of(row, words) and _s(sim._equipment(row, simulation).get("slot")) == "main_hand" for row in items):
        from app.apps.rpg.rules.interactions.gear import KINDS

        name = next(word for kind in KINDS.values() for word in kind.words if word in words)
        world, pack = starting_pack(world, [{"id": f"pacing-{name}", "name": name.capitalize(), "type": "weapon"}])
        items += [{**row, "qty": row["quantity"]} for row in pack]
    holder = {**simulation, "world_model": world}
    takes = {kind.id for row in items if _is_of(row, words) and (kind := ammunition.taken_by(holder, row)) is not None}
    for kind in sorted(takes):
        world, pack = starting_pack(world, [{"id": ammunition.definition_id(kind), "quantity": SHOTS}])
        items = [row for row in items if ammunition.type_of(holder, row) is None
                 or ammunition.type_of(holder, row).id != kind] + [{**row, "qty": row["quantity"]} for row in pack]
    return {**session, "simulation_state": {**simulation, "world_model": world, "player_state": {
        **player, "inventory_state": {**store, "items": items}}}}


def _trained(session: Mapping[str, Any], main: str) -> str:
    """The skill the path's last ability asks for, by name, while practice still adds to it; "" for the weapon's own."""
    from app.apps.rpg.rules.player import progression
    from app.apps.rpg.rules.player import tree as growth_tree

    player = sim._player(session)
    own = progression.growth_of(player)["path_id"]
    path = [row for row in growth_tree.abilities(_d(_d(session.get("state")).get("ability_tree"))).values()
            if _s(row.get("path_id")) == own]
    last = max(path, key=lambda row: int(row.get("level_required") or 1), default={})
    skill = _s(_d(last.get("requires_skill")).get("skill_id"))
    row = _d(_d(player.get("skills")).get(skill))
    waits = progression.practiced_to(row) > int(row.get("level") or 0)
    return "" if not row or skill == main or waits else skill


def fights(main: str, kept: Any) -> Any:
    """The command such a hero gives, in place of ``rpg_balance_sim._command`` (``kept``)."""
    turns = {"free": 0}

    def command(session: Mapping[str, Any], turn: int) -> str:
        text = kept(session, 1)  # 1: neither the turn it wanders on nor the one it meets a creature on
        simulation = _d(session.get("simulation_state"))
        if _d(simulation.get("combat_state")).get("active") is True or not text.startswith(ERRANDS):
            return text
        hp, most = sim._hp(session)
        body = _d(simulation.get("survival"))
        if text.startswith("go to ") and (hp < most * 0.40 or max(
                int(body.get("thirst") or 0), int(body.get("hunger") or 0)) > 60):
            return text  # on the way to water, food or a bed
        spend = sim._point_to_spend(session)
        if spend:  # the ordinary player's journey for a healer or a buyer comes before its points
            return spend
        turns["free"] += 1
        trained = _trained(session, main) if turns["free"] % TRAINS_EVERY == 0 else ""
        if trained:
            return f"I practice {_s(_d(_d(sim._player(session).get('skills')).get(trained)).get('name')) or trained}."
        here, level = sim._here(session), int(sim._player(session).get("level") or 1)
        if sim._wild(session, here):
            creatures = sorted((row for row in sim._living_here(simulation, here)
                                if sim._lowest(row) <= level + 1 and _s(row.get("name"))),
                               key=lambda row: _s(row.get("name")))
            if creatures:
                return sim._set_on(simulation, creatures[turn % len(creatures)])
        step = sim._path_to(session, sim._wild_places(session) - {here})
        return f"go to {sim._name(session, step)}" if step else text

    return command


@contextmanager
def looking_for_fights(session: Mapping[str, Any], main: str) -> Iterator[None]:
    """The balance simulation played by such a hero."""
    kept, words = (sim._command, sim._score), _words(session, main)

    def score(row: Mapping[str, Any], slot: str, simulation: Mapping[str, Any]) -> int:
        """A weapon of another skill is no weapon to them."""
        return kept[1](row, slot, simulation) if slot != "main_hand" or _is_of(row, words) else -1

    sim._command, sim._score = fights(main, kept[0]), score
    try:
        yield
    finally:
        sim._command, sim._score = kept
