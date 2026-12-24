"""The hero's growth as the tree view shows it (docs/rpg/design/ability-trees.md, Q-45): every node of the tree,
owned, buyable now or locked with what it needs, in the rules' own words.

A read: it decides nothing and changes nothing. The view asks the same functions the turn asks
(``progression.skill_needs``/``ability_needs``/``attribute_needs``, ``services``), so the screen and the rules can
never disagree about what a point buys.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.powers import contract, learning, trail

from . import perk_check, progression, services, styles
from . import tree as _tree


def _needs(rows: list[tuple[str, str]]) -> list[dict[str, str]]:
    return [{"need": code, "words": words} for code, words in rows]


def _state_of(needs: list[tuple[str, str]], owned: bool) -> str:
    return "owned" if owned else "buy" if not needs else "locked"


def _way(document: Mapping[str, Any], ability: Mapping[str, Any], known: set[str]) -> dict[str, Any]:
    """The whole way to an ability from where the hero is (perks-and-styles.md, 6): the abilities still to learn, it
    among them, the ranks they ask for, and the points of both."""
    tree = _d(_d(document.get("state")).get("ability_tree"))
    player = _d(_sections.player_state_of(_d(_sections.simulation_state_of(document))))
    rows, wanted = _tree.abilities(tree), _s(ability.get("ability_id"))
    steps = sorted(({wanted, *perk_check.before(rows, ability)} - known),
                   key=lambda ability_id: (int(rows[ability_id].get("tier") or 1), ability_id))
    asked: dict[str, int] = {}
    for step in steps:
        needs = _d(rows[step].get("requires_skill"))
        if needs:
            skill_id = _s(needs.get("skill_id"))
            asked[skill_id] = max(asked.get(skill_id, 0), int(needs.get("rank") or 1))
    ranks = []
    for skill_id, rank in asked.items():
        row = _d(_d(player.get("skills")).get(skill_id))
        held = _tree.hero_rank(row)
        if rank > held:
            ranks.append(_rank_asked(row, skill_id, rank))
    return {"steps": [_s(rows[step].get("name")) or step for step in steps], "ranks": ranks,
            "level": max([1, *(int(rows[step].get("level_required") or 1) for step in steps), *(row["rank"] - 1 for row in ranks)]),
            "points": sum(_tree.ability_cost(rows[step]) for step in steps)
            + _tree.POINT_COST["skill"] * sum(row["more"] for row in ranks)}


def _rank_asked(row: Mapping[str, Any], skill_id: str, rank: int) -> dict[str, Any]:
    """A rank on the way to something: how many ranks still to buy (``more``), and the practice still to earn for them."""
    earned = progression.practiced_to(row)
    practice = sum(_tree.practice_needed(number) for number in range(earned, rank)) - int(row.get("xp") or 0) if rank > earned else 0
    return {"skill_id": skill_id, "name": _s(row.get("name")) or skill_id, "rank": rank, "more": rank - _tree.hero_rank(row),
            "practice": max(0, practice)}


def _skill(tree: Mapping[str, Any], player: Mapping[str, Any], skill_id: str, skill: Mapping[str, Any]) -> dict[str, Any]:
    row = _d(_d(player.get("skills")).get(skill_id))
    rank = _tree.hero_rank(row)
    practiced = progression.practiced_to(row)
    needs = progression.skill_needs(player, skill_id) if rank < _tree.RANK_MAX else []
    ranks = []
    for number in range(1, _tree.RANK_MAX + 1):
        if number <= rank:
            state, wanting = "owned", []
        elif number == rank + 1:
            state, wanting = _state_of(needs, False), needs
        else:  # beyond the next rank: what it will need, besides the ranks before it
            state, wanting = "locked", [("rank", f"rank {number - 1} first")]
        ranks.append({"rank": number, "state": state, "effects": _tree.rank_summary(skill, number, tree),
                      "needs": _needs(wanting),
                      # The whole way to a rank beyond the next, as an ability's (perks-and-styles.md, 6).
                      "way": ({"steps": [], "ranks": [{**_rank_asked(row, skill_id, number), "name": _s(skill.get("name")) or skill_id}],
                               "level": number - 1, "points": _tree.POINT_COST["skill"] * (number - rank)}
                              if number > rank + 1 else None)})
    return {
        "skill_id": skill_id, "name": _s(skill.get("name")) or skill_id, "role": _s(skill.get("role")),
        "description": _s(skill.get("description")), "rank": rank,
        # The ranks earned and waiting for a point, and the bar toward the next to earn (perks-and-styles.md, 3.2).
        "practice": {"waiting": practiced - rank, "toward": min(practiced + 1, _tree.RANK_MAX),
                     "earned": int(row.get("xp") or 0), "needed": _tree.practice_needed(practiced),
                     "maxed": practiced >= _tree.RANK_MAX, "can_practise": bool(row) and progression.can_practise(row)},
        "ranks": ranks,
        "styles": [{"style_id": style.style_id, "name": style.name, "summary": style.summary}
                   for style in styles.of_skill(tree, skill_id)],
    }


def _ability(document: Mapping[str, Any], tree: Mapping[str, Any], ability: Mapping[str, Any], known: set[str],
             hotbar: Mapping[str, Any]) -> dict[str, Any]:
    ability_id = _s(ability.get("ability_id"))
    owned = ability_id in known
    master = "" if owned else progression.closed_by(document, ability_id)
    needs = ([("closed", styles.closed_words(master))] if master
             else [] if owned else progression.ability_needs(document, ability_id))
    wanted = _d(ability.get("requires_skill"))
    augment = _s(ability.get("requires_augment"))
    from app.apps.rpg.rules import ability_use, held_abilities
    from app.apps.rpg.rules.powers import card as power_card

    what = held_abilities.uses(ability)
    simulation = _d(_sections.simulation_state_of(document))
    holding = held_abilities.sustained(simulation)
    perk = perks.of(ability) if perk_check.works(tree, ability) else None
    held = _s(holding.get("ability_id")) == ability_id
    # What play charges: the hero's ranks in its skill take off cost and cooldown (``ability_use``).
    cost = {_tree.pool_label(tree, pool): amount for pool, amount in ability_use.costs(ability, document).items()}
    return {
        "ability_id": ability_id, "name": _s(ability.get("name")) or ability_id, "icon": _s(ability.get("icon")),
        "description": _s(ability.get("description")), "kind": _s(ability.get("kind")) or "active",
        "tier": int(ability.get("tier") or 1), "capstone": _tree.is_capstone(ability),
        "level_required": int(ability.get("level_required") or 1), "points": _tree.ability_cost(ability),
        "skill": {"skill_id": _s(wanted.get("skill_id")), "rank": int(wanted.get("rank") or 1)} if wanted else None,
        "parents": [_s(item) for item in _l(ability.get("prerequisites"))],
        "augment": augment or None,
        "augment_name": _s(_d(_tree.augments(tree).get(augment)).get("name")) or augment or None,
        "cost": cost, "cooldown": ability_use.cooldown(ability, document),
        "state": "closed" if master else _state_of(needs, owned), "needs": _needs(needs),
        "style": _s(ability.get("style")) or None, "mastery": ability.get("mastery") is True,
        "way": None if owned or master else _way(document, ability, known),
        # How it helps (edge-reactions-and-sustain.md, 4.6): held for a while, ready for the next check, at once, or for
        # the story alone; an effect no rule keeps is the story's; and what using it ends.
        "lasting": ("story" if held_abilities.story_only(ability) or (ability.get("keeps") and not perk)
                    else "sustained" if what.sustained
                    else "readied" if what.readied else ""),
        "lasting_help": held_abilities.helps_words(what.sustained or what.readied),
        # What works by itself, and whether it does with what is in the hero's hand now (perks-and-styles.md, 4.1).
        "perk": ({"keeps": perk.keeps, "words": perks.words(perk), "stronger": perk.stronger,
                  "idle": owned and not perks.at_hand(simulation, perk)} if perk else None),
        "story_effects": [_s(_d(op).get("op")) for index, op in enumerate(_l(ability.get("effect_ops"))) if index in what.story],
        "power": {**contract.told(tree, ability), **power_card.card(document, ability)},  # what a power is, in the world's words (powers.md, 4), and how far any ability pushes; {} for neither
        "mends": contract.mends_told(ability),  # and whom any ability mends, and of what (section 6)
        "held": held, "ends": _s(holding.get("name")) if what.sustained and holding and not held else "",
        "hotbar_slot": next((slot for slot, held in sorted(hotbar.items()) if _s(held) == ability_id), None),
    }


def _services(document: Mapping[str, Any], tree: Mapping[str, Any], simulation: Mapping[str, Any],
              player: Mapping[str, Any]) -> dict[str, Any]:
    offered = set(services.service_choices(document))
    installer = services.provider_here(simulation, _l(_d(tree.get("augment_rules")).get("installer")))
    trainer = services.provider_here(simulation, _l(_d(tree.get("respec")).get("service")))
    refunded = services.refund(document)
    points = refunded.points if refunded is not None else 0
    installed = progression.growth_of(player)["augments"]
    return {
        "installer": installer[1] or None,
        "installer_words": [_s(item) for item in _l(_d(tree.get("augment_rules")).get("installer"))],
        "trainer": trainer[1] or None,
        "trainer_words": [_s(item) for item in _l(_d(tree.get("respec")).get("service"))],
        "capacity": services.capacity(tree, player),
        "augments": [{"augment_id": augment_id, "name": _s(row.get("name")) or augment_id,
                      "description": " ".join(part for part in (_s(row.get("description")), (
                          "It gives you a point more in every turn of a fight; no two give more than one." if row.get("points") else ""))
                                              if part), "installed": augment_id in installed,
                      "price": coins(services.price_to_install(tree, row), simulation),
                      "can_install": f"install:{augment_id}" in offered,
                      "can_remove": f"remove:{augment_id}" in offered}
                     for augment_id, row in _tree.augments(tree).items()],
        "respec": {"points": points, "price": coins(services.respec_price(tree, player, points), simulation) if points else "",
                   "offered": "respec" in offered and points > 0},
        # What someone here would teach now (powers.md, section 9): it is found then, and points make it the hero's.
        "teaches": learning.lessons_here(simulation),
    }


def growth_view(document: Mapping[str, Any]) -> dict[str, Any] | None:
    """The tree view's model of a campaign: None for a campaign without a growth tree."""
    state = _d(document.get("state"))
    tree = _d(state.get("ability_tree"))
    if not _tree.is_growth_tree(tree):
        return None
    simulation = _d(_sections.simulation_state_of(document))
    player = _d(_sections.player_state_of(simulation))
    ability_state = _d(state.get("ability_state"))
    known = {_s(item) for item in _l(ability_state.get("unlocked"))}
    hotbar = _d(state.get("hotbar")) or _d(ability_state.get("hotbar"))
    skills = _tree.skills(tree)
    growth = progression.growth_of(player)
    abilities = [_ability(document, tree, row, known, hotbar) for row in _tree.abilities(tree).values()]
    paths = []
    for path in _tree.paths(tree):
        path_id = _s(path.get("path_id"))
        paths.append({
            "path_id": path_id, "name": _s(path.get("name")) or path_id, "summary": _s(path.get("summary")),
            "capability": _s(path.get("capability")), "chosen": path_id == growth["path_id"],
            "skills": [_skill(tree, player, _s(skill_id), skills[_s(skill_id)])
                       for skill_id in _l(path.get("skills")) if _s(skill_id) in skills],
            "abilities": [row for row in abilities
                          if _s(_d(_tree.abilities(tree).get(row["ability_id"])).get("path_id")) == path_id],
        })
    paths.sort(key=lambda row: not row["chosen"])  # the hero's own path first
    stats = _d(player.get("stats"))
    return {
        "tree_id": _s(tree.get("tree_id")), "source": _s(tree.get("source")),
        "level": max(1, int(player.get("level") or 1)), "points": int(player.get("unspent_points") or 0),
        "path_id": growth["path_id"],
        "pools": {"stamina": _tree.pool_label(tree, "stamina"), "power": _tree.pool_label(tree, "power")},
        "point_costs": dict(_tree.POINT_COST),
        "paths": paths,
        "attributes": [{"attribute": name, "score": int(stats.get(name) or 10),
                        "raised": growth["bought"]["attributes"].get(name, 0),
                        "state": _state_of(progression.attribute_needs(player, name), False),
                        "needs": _needs(progression.attribute_needs(player, name))}
                       for name in progression.ATTRIBUTES],
        "services": _services(document, tree, simulation, player),
        "trail": trail.shown(simulation),  # what the party's uses left with the owners of places, and when each is gone (powers.md, 9)
    }


__all__ = ["growth_view"]
