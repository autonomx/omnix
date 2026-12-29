"""The hero's progression (RQ-5.3; docs/rpg/design/progression.md and ability-trees.md): one experience curve, and
the points each level gives, spent on the hero's own tree.

Experience comes from fights won, quests finished, checks passed and first visits to the world's places. Rising from
level n takes 100 x n more (level 2 at 100 in all, 3 at 300, 4 at 600, 5 at 1,000), and each level grows the hero's
pools from their attributes (``level_growth``) and gives two points that wait until they are spent, never blocking
play. A point buys a skill's next rank, two an ability (three a capstone), one +1 to an attribute (at most one a
level for each attribute). Using a skill fills its practice; a full bar earns its next rank, which waits there until
a point buys it (Q-44): practice never raises a rank by itself. Practice goes on into the next bar, up to two ranks
beyond the one bought (Q-1049; perks-and-styles.md, 3.2). Pure: it returns the changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ExperienceGained,
    LevelReached,
    PointsSpent,
    SkillProgressed,
    StateChange,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import perks
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.player import perk_check, styles
from app.apps.rpg.rules.player import tree as _tree
from app.apps.rpg.rules.powers.bond import needs as lending
from app.apps.rpg.rules.rolls import modifier as _modifier

XP_PER_LEVEL = 100
HP_PER_LEVEL = 5
STAMINA_PER_LEVEL = 5
MANA_PER_LEVEL = 5
SKILL_RANK_MAX = _tree.RANK_MAX
RANKS_WAITING = 2  # ranks practice may earn beyond the one bought; then the next bar stops one short of full (Q-1049)
DISCOVERY_XP = 15  # the first visit to a named place
QUEST_STEP_XP = 50  # a quest that names no experience pays this for each of its places (tuned, RQ-5.3)
CHECK_XP = ((22, 35), (16, 20), (13, 10), (0, 5))  # a check passed: by difficulty, heroic to easy
ATTRIBUTES = _tree.ATTRIBUTES


@dataclass(frozen=True)
class Growth(RuleOutcome):
    detail: dict[str, Any] = field(default_factory=dict)


def growth_hint(player: Mapping[str, Any]) -> str:
    """How points are spent, in the words that spend them, with a skill of the hero's own as the example (the
    playtest: "put a point in stealth" was offered to a hero whose world has no such skill, and refused)."""
    skills = [(_tree.hero_rank(_d(row)), _s(_d(row).get("name")) or _s(skill_id).replace("_", " "))
              for skill_id, row in _d(player.get("skills")).items()]
    example = f' ("put a point in {max(skills, key=lambda row: row[0])[1]}")' if skills else ""
    return (f'Points are spent on a skill\'s rank{example}, an ability ("learn" and its name), or an attribute '
            '("raise strength"). The growth tree shows them all.')


def xp_to_next(level: int) -> int:
    return XP_PER_LEVEL * max(1, int(level))


def check_xp(difficulty: int) -> int:
    return next((amount for floor, amount in CHECK_XP if difficulty >= floor), CHECK_XP[-1][1])  # below all: the least


def _player(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.player_state_of(simulation))


def modifier(score: Any) -> int:
    """An attribute's modifier, from the hero's own score (spending points and level growth read the hero's own;
    rolls read the effective score, ``survival.attribute_modifier``). One formula: ``rules/rolls.modifier``."""
    return _modifier(score)


def level_growth(player: Mapping[str, Any], stats: Mapping[str, Any] | None = None) -> dict[str, int]:
    """What one level adds to the hero's pools, from their attributes (``stats``, else their own): health and stamina
    5 + the constitution modifier, mana 5 + the better of the intelligence and wisdom modifiers, each at least 1.
    Stamina and mana grow only for a hero who has that pool."""
    stats = _d(stats if stats is not None else player.get("stats"))
    pools = _d(player.get("resources"))
    constitution = modifier(stats.get("constitution"))
    mind = max(modifier(stats.get("intelligence")), modifier(stats.get("wisdom")))
    has = {name: int(_d(pools.get(name)).get("max") or 0) > 0 for name in ("stamina", "mana")}
    return {"hp": max(1, HP_PER_LEVEL + constitution),
            "stamina": max(1, STAMINA_PER_LEVEL + constitution) if has["stamina"] else 0,
            "mana": max(1, MANA_PER_LEVEL + mind) if has["mana"] else 0}


def gain(simulation: Mapping[str, Any], amount: int) -> tuple[list[StateChange], list[str]]:
    """``amount`` experience for the hero, at the campaign's experience setting (settings.md), and the levels (and
    points) it brings."""
    from app.apps.rpg.rules.settings import percent_of

    amount = percent_of(simulation, "experience", amount)
    if amount <= 0:
        return [], []
    player = _player(simulation)
    level = max(1, int(player.get("level") or 1))
    xp = int(player.get("xp") or 0) + amount
    risen = 0
    while xp >= xp_to_next(level):
        xp, level, risen = xp - xp_to_next(level), level + 1, risen + 1
    changes: list[StateChange] = [ExperienceGained(amount=amount)]
    lines = [f"You gain {amount} experience."]
    if risen:
        growth = level_growth(player)
        points = _tree.POINTS_PER_LEVEL * risen
        waiting = int(player.get("unspent_points") or 0) + points
        changes.append(LevelReached(
            level=level, xp=xp, xp_to_next=xp_to_next(level), unspent_points=waiting,
            unspent_skill_points=int(player.get("unspent_skill_points") or 0), points_gained=points,
            max_hp_gain=risen * growth["hp"], max_stamina_gain=risen * growth["stamina"],
            max_mana_gain=risen * growth["mana"]))
        lines += [f"You reach level {level}, and gain {points} points to spend ({waiting} waiting).", growth_hint(player)]
        from app.apps.rpg.rules.party.growth import levelled

        grown, said = levelled(simulation, level)  # the members follow, one level behind (party.md, 5)
        changes += grown
        lines += said
    return changes, lines


# -- practice (Q-44) ----------------------------------------------------------------------------------------------------
def practice(simulation: Mapping[str, Any], skill: str, amount: int) -> tuple[list[StateChange], list[str]]:
    """``amount`` practice in one of the hero's skills: it fills as many bars as it reaches while fewer than two earned
    ranks wait for a point, and holds the next one short of full while two do (what is over is lost). Nothing for a
    skill the hero does not have, with rank 5 earned, or where it could add nothing."""
    skills = _d(_player(simulation).get("skills"))
    if skill not in skills or amount <= 0:
        return [], []
    row = _d(skills.get(skill))
    rank, before, had = _tree.hero_rank(row), practiced_to(row), int(row.get("xp") or 0)
    earned, xp = _practised(rank, before, had, amount)
    if (earned, xp) == (before, had) or before >= SKILL_RANK_MAX:
        return [], []
    name, needed = _s(row.get("name")) or skill.replace("_", " "), _tree.practice_needed(earned)
    change = SkillProgressed(skill_id=skill, level=rank, xp=xp, xp_to_next=needed, practiced=earned)
    if earned == before:
        return [change], [f"Your {name} practice grows ({xp}/{needed})."]
    return [change], [f"Your {name} practice is full: " + (
        f"a point now buys rank {earned}." if earned == rank + 1 else
        f"points now buy {ranks_waiting(rank, earned)}.")]


def _practised(rank: int, earned: int, xp: int, amount: int) -> tuple[int, int]:
    """The rank earned and the bar toward the next after ``amount`` practice."""
    xp += amount
    while earned < SKILL_RANK_MAX:
        needed = _tree.practice_needed(earned)
        if earned - rank >= RANKS_WAITING:
            return earned, min(xp, needed - 1)
        if xp < needed:
            return earned, xp
        xp, earned = xp - needed, earned + 1
    return earned, 0


def ranks_waiting(rank: int, earned: int) -> str:
    """The ranks earned and not bought, in words: "rank 3", "ranks 3 and 4"."""
    numbers = [str(number) for number in range(rank + 1, earned + 1)]
    return f"rank {numbers[0]}" if len(numbers) == 1 else f"ranks {', '.join(numbers[:-1])} and {numbers[-1]}"


def practiced_to(row: Mapping[str, Any]) -> int:
    """The highest rank of a hero's skill whose practice is earned."""
    rank = _tree.hero_rank(row)
    return max(rank, int(row.get("practiced") if row.get("practiced") is not None else rank))


def can_practise(row: Mapping[str, Any]) -> bool:
    """Whether practice could add anything to a hero's skill: not with rank 5 earned, nor with two ranks waiting for
    points and the next bar one short of full."""
    earned, xp = practiced_to(row), int(row.get("xp") or 0)
    return earned < SKILL_RANK_MAX and _practised(_tree.hero_rank(row), earned, xp, 1) != (earned, xp)


def practice_hours(row: Mapping[str, Any], hours: int, amount: int) -> int:
    """How many of ``hours`` of practice, ``amount`` each, add anything to a hero's skill: none is spent on a full one."""
    rank, earned, xp = _tree.hero_rank(row), practiced_to(row), int(row.get("xp") or 0)
    for hour in range(hours):
        after = _practised(rank, earned, xp, amount)
        if earned >= SKILL_RANK_MAX or after == (earned, xp):
            return hour
        earned, xp = after
    return hours


def practice_words(row: Mapping[str, Any]) -> str:
    """Where a skill's practice stands: the ranks waiting for a point, and the bar toward the next to earn."""
    rank, earned = _tree.hero_rank(row), practiced_to(row)
    ready = f"{ranks_waiting(rank, earned)} ready for {'a point' if earned == rank + 1 else 'points'}" if (
        earned > rank) else ""
    bar = "" if earned >= SKILL_RANK_MAX else (f"{int(row.get('xp') or 0)} of {_tree.practice_needed(earned)}")
    if not bar:
        return ready or "mastered"
    return f"{ready}, practice {bar} toward rank {earned + 1}" if ready else f"practice {bar}"


# -- what the hero may buy, and what stands in the way -------------------------------------------------------------------
def _sheet(document: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The hero's tree, simulation record and ability state."""
    state = _d(document.get("state"))
    return (_d(state.get("ability_tree")), _player(_d(_sections.simulation_state_of(document))),
            _d(state.get("ability_state")))


def growth_of(player: Mapping[str, Any]) -> dict[str, Any]:
    growth = _d(player.get("growth"))
    bought = _d(growth.get("bought"))
    return {"path_id": _s(growth.get("path_id")),
            "free": {"skills": {_s(key): int(value or 0) for key, value in _d(_d(growth.get("free")).get("skills")).items()},
                     "abilities": [_s(item) for item in _l(_d(growth.get("free")).get("abilities"))]},
            "bought": {"skills": {_s(key): int(value or 0) for key, value in _d(bought.get("skills")).items()},
                       "abilities": [_s(item) for item in _l(bought.get("abilities"))],
                       "attributes": {_s(key): int(value or 0) for key, value in _d(bought.get("attributes")).items()}},
            "augments": [_s(item) for item in _l(growth.get("augments"))]}


def skill_needs(player: Mapping[str, Any], skill_id: str) -> list[tuple[str, str]]:
    """What stands between the hero and the skill's next rank, as (need, words); empty when a point buys it now."""
    row = _d(_d(player.get("skills")).get(skill_id))
    if not row:
        return [("missing", "That is not one of your skills.")]
    rank = _tree.hero_rank(row)
    if rank >= SKILL_RANK_MAX:
        return [("max", f"{_s(row.get('name')) or skill_id} is at its highest rank.")]
    needs: list[tuple[str, str]] = []
    level = max(1, int(player.get("level") or 1))
    if level < rank:
        needs.append(("level", f"level {rank}"))
    if practiced_to(row) <= rank:
        needs.append(("practice", f"practice ({int(row.get('xp') or 0)}/{_tree.practice_needed(rank)})"))
    if int(player.get("unspent_points") or 0) < _tree.POINT_COST["skill"]:
        needs.append(("point", "a point"))
    return needs


def ability_needs(document: Mapping[str, Any], ability_id: str) -> list[tuple[str, str]]:
    """What stands between the hero and an ability, as (need, words); empty when their points buy it now."""
    tree, player, state = _sheet(document)
    ability = _tree.abilities(tree).get(ability_id)
    if ability is None:
        return [("missing", "There is no such ability in your tree.")]
    if ability_id in {_s(item) for item in _l(state.get("unlocked"))}:
        return [("owned", f"You already know {_s(ability.get('name'))}.")]
    needs: list[tuple[str, str]] = []
    level = max(1, int(player.get("level") or 1))
    if level < int(ability.get("level_required") or 1):
        needs.append(("level", f"level {int(ability.get('level_required') or 1)}"))
    wanted = _d(ability.get("requires_skill"))
    if wanted:
        skill_id = _s(wanted.get("skill_id"))
        row = _d(_d(player.get("skills")).get(skill_id))
        if _tree.hero_rank(row) < int(wanted.get("rank") or 1):
            needs.append(("rank", f"{_s(row.get('name')) or skill_id} {int(wanted.get('rank') or 1)}"))
    known = {_s(item) for item in _l(state.get("unlocked"))}
    names = {key: _s(row.get("name")) for key, row in _tree.abilities(tree).items()}
    for parent in _l(ability.get("prerequisites")):
        if _s(parent) not in known:
            needs.append(("parent", names.get(_s(parent)) or _s(parent)))
    augment = _s(ability.get("requires_augment"))
    if augment and augment not in growth_of(player)["augments"]:
        needs.append(("augment", f"{_s(_d(_tree.augments(tree).get(augment)).get('name')) or augment} installed"))
    from app.apps.rpg.rules.powers.learning import needs as finding

    unfound = finding(_d(_sections.simulation_state_of(document)), ability_id)
    if unfound:  # a power its world has to be searched for (powers.md, section 9)
        needs.append(("found", unfound))
    unlent = lending(_d(_sections.simulation_state_of(document)), ability)
    if unlent:  # one lent by a faith or a person: good standing, beside the points
        needs.append(("bond", unlent))
    cost = _tree.ability_cost(ability)
    if int(player.get("unspent_points") or 0) < cost:
        needs.append(("point", f"{cost} points"))
    return needs


def closed_by(document: Mapping[str, Any], ability_id: str) -> str:
    """The style whose mastery closes this ability to the hero, or "". It is no need (``ability_needs``): nothing the
    hero does would meet it but retraining (perks-and-styles.md, 5.2)."""
    tree, _player, state = _sheet(document)
    return styles.closed(tree, _tree.abilities(tree).get(ability_id, {}), map(_s, _l(state.get("unlocked"))))


def attribute_needs(player: Mapping[str, Any], attribute: str) -> list[tuple[str, str]]:
    """What stands between the hero and +1 to an attribute: a point, and no more than +1 for each level gained."""
    if attribute not in ATTRIBUTES:
        return [("missing", "That is not an attribute.")]
    needs: list[tuple[str, str]] = []
    raised = growth_of(player)["bought"]["attributes"].get(attribute, 0)
    if raised >= max(1, int(player.get("level") or 1)) - 1:
        needs.append(("level", f"a new level (at most +1 {attribute} a level)"))
    if int(player.get("unspent_points") or 0) < _tree.POINT_COST["attribute"]:
        needs.append(("point", "a point"))
    return needs


def _needs_line(name: str, needs: list[tuple[str, str]]) -> str:
    if needs and needs[0][0] in {"missing", "owned", "max"}:
        return needs[0][1]
    return f"{name} needs " + ", ".join(words for _, words in needs) + "."


def _pool_gain(row: Mapping[str, Any], before: int, after: int) -> dict[str, int]:
    """The pool a skill's ranks widen, between two ranks: {"stamina": n} or {"mana": n}."""
    amount = _tree.rank_effects(row, after).get("pool", 0) - _tree.rank_effects(row, before).get("pool", 0)
    if not amount:
        return {}
    return {"mana" if _s(row.get("pool")) == "power" else "stamina": amount}


def attribute_pools(player: Mapping[str, Any], stats_after: Mapping[str, Any]) -> dict[str, int]:
    """What a change of attributes adds to the pools for the levels already gained (``level_growth`` for each)."""
    gained = max(1, int(player.get("level") or 1)) - 1
    before, after = level_growth(player), level_growth(player, stats_after)
    return {pool: gained * (after[pool] - before[pool]) for pool in before}


def spend_times(document: Mapping[str, Any], choice: str, times: int | None) -> Growth:
    """The same buy as many times as the line says ("I put 2 points into strength"), each on what the last left, up to
    the first the hero cannot have, which says what it still needs. Several choices joined by "+" are bought in turn:
    one that can't be had says so, and the others are bought."""
    if "+" in _s(choice):
        each = _s(choice).split("+")
        every: list[Growth] = []
        for one in each:
            every.append(spend_times(document, one, times))
            if every[-1].changes:
                document, _applied = reduce(document, every[-1].changes)
        had = [row for row in every if not row.refused]
        return Growth([change for row in every for change in row.changes], [line for row in every for line in row.lines],
                      refused=not had, detail=(had or every)[-1].detail)

    grown = spend(document, choice)
    if grown.refused or _s(choice).partition(":")[0] not in {"skill", "attribute"}:
        return grown
    changes, lines, detail = list(grown.changes), list(grown.lines), grown.detail
    after = document
    for _ in range(min(int(times or 1), 20) - 1):
        after, _applied = reduce(after, grown.changes)
        grown = spend(after, choice)
        lines += grown.lines
        if grown.refused:
            break
        changes += grown.changes
        detail = grown.detail
    return Growth(changes, lines, detail=detail)


def spend(document: Mapping[str, Any], choice: str) -> Growth:
    """Points spent as the reading (or the tree view) names it: "skill:<id>" its next rank, "ability:<id>",
    "attribute:<name>" +1. Refused, with what it still needs, when it cannot be bought now."""
    tree, player, _state = _sheet(document)
    kind, _, value = _s(choice).partition(":")
    value = value.strip()
    if kind == "member":  # a member's pick on their companion path (party.md, 5)
        from app.apps.rpg.rules.party.paths import pick

        return pick(_d(_sections.simulation_state_of(document)), value, tree)
    if not _tree.is_growth_tree(tree):
        return Growth([], ["Your growth tree is not ready yet."], refused=True)
    if kind == "skill":
        row = _d(_d(player.get("skills")).get(value))
        name = _s(row.get("name")) or value.replace("_", " ")
        needs = skill_needs(player, value)
        if needs:
            return Growth([], [_needs_line(f"{name} rank {_tree.hero_rank(row) + 1}", needs)], refused=True,
                          detail={"choice": "skill", "skill_id": value, "needs": [need for need, _ in needs]})
        rank = _tree.hero_rank(row) + 1
        pools = _pool_gain(row, rank - 1, rank)
        summary = _tree.rank_summary(row, rank, tree)
        return Growth([PointsSpent(kind="skill", points=_tree.POINT_COST["skill"], skill_id=value, rank=rank,
                                   max_stamina_gain=pools.get("stamina", 0), max_mana_gain=pools.get("mana", 0))],
                      [f"You spend a point: {name} rises to rank {rank}" + (f" ({summary})." if summary else ".")],
                      detail={"choice": "skill", "skill_id": value, "rank": rank})
    if kind == "ability":
        ability = _tree.abilities(tree).get(value) or next(
            (row for row in _tree.abilities(tree).values() if _s(row.get("name")).casefold() == value.casefold()), None)
        ability_id = _s(_d(ability).get("ability_id")) or value
        name = _s(_d(ability).get("name")) or value
        master = closed_by(document, ability_id)
        if master:
            return Growth([], [f"{name} is closed to you. {styles.closed_words(master)}"], refused=True,
                          detail={"choice": "ability", "ability_id": ability_id, "needs": ["closed"]})
        needs = ability_needs(document, ability_id)
        if needs:
            return Growth([], [_needs_line(name, needs)], refused=True,
                          detail={"choice": "ability", "ability_id": ability_id, "needs": [need for need, _ in needs]})
        cost = _tree.ability_cost(_d(ability))
        kept = perks.row_of(_d(ability)) if perk_check.works(tree, _d(ability)) else None
        return Growth([PointsSpent(kind="ability", points=cost, ability_id=ability_id, perk=kept)],
                      [f"You spend {cost} points: you learn {name}."],
                      detail={"choice": "ability", "ability_id": ability_id})
    if kind == "attribute":
        needs = attribute_needs(player, value)
        if needs:
            return Growth([], [_needs_line(f"+1 {value}", needs)], refused=True,
                          detail={"choice": "attribute", "attribute": value, "needs": [need for need, _ in needs]})
        stats = _d(player.get("stats"))
        raised = int(stats.get(value) or 10) + 1
        extra = attribute_pools(player, {**stats, value: raised})
        grew = ", ".join(f"{label} +{extra[pool]}" for pool, label in (("hp", "health"), ("stamina", "stamina"),
                                                                       ("mana", "power")) if extra[pool] > 0)
        return Growth([PointsSpent(kind="attribute", points=_tree.POINT_COST["attribute"], attribute=value,
                                   value=raised, max_hp_gain=max(0, extra["hp"]),
                                   max_stamina_gain=max(0, extra["stamina"]), max_mana_gain=max(0, extra["mana"]))],
                      [f"You spend a point: your {value} rises to {raised}."
                       + (f" For the levels you have gained: {grew}." if grew else "")],
                      detail={"choice": "attribute", "attribute": value})
    return Growth([], [growth_hint(player)], refused=True)


def growth_choices(document: Mapping[str, Any]) -> list[str]:
    """What the hero's points can buy now, as a reading names it ("skill:<id>", "ability:<id>", "attribute:<name>")."""
    tree, player, _state = _sheet(document)
    if not _tree.is_growth_tree(tree) or int(player.get("unspent_points") or 0) <= 0:
        return []
    return [*(f"skill:{skill_id}" for skill_id in sorted(_d(player.get("skills"))) if not skill_needs(player, skill_id)),
            *(f"ability:{ability_id}" for ability_id in _tree.abilities(tree)
              if not closed_by(document, ability_id) and not ability_needs(document, ability_id)),
            *(f"attribute:{name}" for name in ATTRIBUTES if not attribute_needs(player, name))]


def points_buy(document: Mapping[str, Any]) -> str:
    """What the hero's points buy now, by name, for the answer to "what can I learn?"; "" when nothing."""
    tree, player, _state = _sheet(document)
    skills, abilities = _d(player.get("skills")), _tree.abilities(tree)
    said: dict[str, list[str]] = {"skill": [], "ability": [], "attribute": []}
    for choice in growth_choices(document):
        kind, _, value = choice.partition(":")
        if kind == "skill":
            row = _d(skills.get(value))
            said[kind].append(f"{_s(row.get('name')) or value} rank {_tree.hero_rank(row) + 1}")
        elif kind == "ability":
            row = _d(abilities.get(value))
            cost = _tree.ability_cost(row)
            said[kind].append(f"{_s(row.get('name')) or value} ({cost} point{'' if cost == 1 else 's'})")
        else:
            said["attribute"].append(value)
    parts = [", ".join(said["skill"]), "the abilit" + ("ies " if len(said["ability"]) > 1 else "y ")
             + ", ".join(said["ability"]) if said["ability"] else "",
             "+1 to " + ", ".join(said["attribute"]) if said["attribute"] else ""]
    if not any(parts):
        return ""
    waiting = "" if said["skill"] or not skills else " No skill has the practice for its next rank yet: use one to earn it."
    return f"Your points buy now: {'; '.join(part for part in parts if part)}.{waiting}"


__all__ = ["ATTRIBUTES", "DISCOVERY_XP", "QUEST_STEP_XP", "SKILL_RANK_MAX", "Growth", "ability_needs",
           "attribute_pools",
           "attribute_needs", "check_xp", "closed_by", "gain", "growth_choices", "growth_hint", "growth_of", "points_buy", "level_growth", "modifier", "practice",
           "practiced_to", "skill_needs", "spend", "spend_times", "xp_to_next"]
