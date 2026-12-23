"""A companion's powers in a fight (docs/rpg/design/powers.md, section 8): which they use by themselves at the start of
their turn, or by the hero's order, on whom, and what comes of it. One a turn, each once in a fight (``powers_used`` on
their row), paid for in points; what an area catches goes by who stands beside whom, for they have no square.

What they may have is ``rules/party/member_powers``'; the blow is the fight's own (``blows``)."""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import MemberPowerUsed, StateChange
from app.apps.rpg.rules import ability_use, rolls
from app.apps.rpg.rules.combat import afflictions, areas, distance, foe_powers
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.fighters import blow_price, member_accuracy, member_power_dice
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, living_party_ids, participant
from app.apps.rpg.rules.combat.tactics import HURT_SHARE, guard_of, most_hurt
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.rules.powers import harm, risk, things
from app.apps.rpg.rules.powers.blow import PowerBlow

PAID = "companions_paid"  # on the fight, only while a command is worked out: the changes their powers made
BREAKS = ("silenced", "stunned")  # what stops a power being prepared (powers.md, 7)


@dataclass(frozen=True)
class Use:
    """One power of theirs that could be used now, what it does, and what it costs of their turn."""

    ability: Mapping[str, Any]
    effect: ability_use.FightEffect
    price: int

    @property
    def ability_id(self) -> str:
        return _s(self.ability.get("ability_id"))

    @property
    def aimed(self) -> bool:
        return self.effect.power is not None and (self.effect.strikes or self.effect.aimed)

    @property
    def mends(self) -> bool:
        return not self.aimed and bool(self.effect.heal or self.effect.clears)


def left_to_them(simulation: Mapping[str, Any], combat: Mapping[str, Any], actor_id: str, *, points: int | None = None) -> list[Use]:
    """The powers they haven't used in this fight and that do something in one, in the order they picked them; none for
    one who is silenced. ``points``: only those it pays for."""
    row = participant(dict(combat), actor_id)
    if afflictions.has(row, "silenced"):
        return []
    spent, weapon = set(map(_s, _l(row.get("powers_used")))), blow_price(simulation, actor_id)
    simulation = as_paid(simulation, combat)
    uses = [Use(ability, ability_use.in_fight(ability), ability_use.price(ability, weapon))
            for ability in member_powers.held(simulation, actor_id)
            if not member_powers.turned_on_them(simulation, actor_id, _s(ability.get("ability_id")))
            and not things.missing(simulation, ability, actor_id)]
    return [use for use in uses if use.ability_id not in spent and (use.aimed or use.mends)
            and (points is None or use.price <= points)]


def as_paid(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> Mapping[str, Any]:
    """The campaign with what the companions' powers have taken in the command under way already gone (``PAID``)."""
    from app.apps.rpg.rules.combat.shots import tried

    return tried(simulation, combat[PAID]) if combat.get(PAID) else simulation


def settled(combat: dict[str, Any]) -> list[StateChange]:
    """What the companions' powers took of what is carried, and left them without: the command's own changes, handed
    over once, so that the fight's section never keeps them."""
    return combat.pop(PAID, [])


def can_strike(combat: Mapping[str, Any], actor_id: str, target_id: str, use: Use) -> bool:
    """Whether a power reaches a foe and can do something to it: one by hand only a foe their hand gets to, one all
    around only a foe beside them; a longer one any that the field has a square for."""
    power, foe = use.effect.power, participant(dict(combat), target_id)
    if power is None or not distance.in_the_fight(foe) or distance.waiting(combat, target_id):
        return False
    if power.shape == "around" and not distance.engaged(combat, actor_id, target_id):
        return False
    if power.by_hand and not distance.gets_to(combat, actor_id, target_id):
        return False
    return not power.harm or harm.stance(foe, power.harm) != "untouched"


def weakens(combat: Mapping[str, Any], target_id: str, use: Use) -> bool:
    """Whether what it leaves would land on a foe that hasn't it yet."""
    row, power = participant(dict(combat), target_id), use.effect.power
    if power is not None and power.condition:
        return not afflictions.has(row, power.condition) and not afflictions.why_not(row, power.condition)
    return bool(use.effect.hinder) and not row.get("hindered")


def _looks_at(combat: Mapping[str, Any], actor_id: str, role: str, target_id: str) -> list[str]:
    """The foes one looks at for a power, the one they would go for first, then the fight's order; one ordered at a foe
    looks at no other, and one who keeps back only at those who came for them."""
    standing = [foe for foe in living_enemy_ids(dict(combat)) if not distance.waiting(combat, foe)]
    ordered = _s(participant(dict(combat), actor_id).get("strike_at"))
    if ordered in standing:
        return [ordered]
    if role == "keeps_back":
        standing = [foe for foe in distance.engaged_with(combat, actor_id) if foe in standing]
    return sorted(standing, key=lambda foe: foe != target_id)


def _by_themselves(combat: Mapping[str, Any], actor_id: str, role: str, target_id: str, uses: list[Use]) -> Iterator[tuple[Use, str]]:
    """What the table of section 8 would have them use, and on whom, its rows in order."""
    foes = _looks_at(combat, actor_id, role, target_id)
    preparing = [foe for foe in foes if foe_powers.preparing(participant(dict(combat), foe))]
    hurt = most_hurt(combat, below=HURT_SHARE)
    strikes = [use for use in uses if use.aimed and use.effect.strikes]
    others = [use for use in uses if use.aimed and not use.effect.strikes]
    for use in uses:
        if hurt and use.mends and (use.effect.heal or _clears(combat, hurt, use)):
            yield use, hurt
    for use in strikes:
        power = use.effect.power
        if power and power.area and target_id in foes and can_strike(combat, actor_id, target_id, use):
            if len(areas.caught(combat, None, power, target_id, user=actor_id).struck) >= 2:
                yield use, target_id
    for use in strikes:
        if use.effect.power and not use.effect.power.area:
            yield from ((use, foe) for foe in preparing if can_strike(combat, actor_id, foe, use))
    for use in others:
        if use.effect.power and use.effect.power.condition in BREAKS:
            yield from ((use, foe) for foe in preparing if can_strike(combat, actor_id, foe, use) and weakens(combat, foe, use))
    for use in others:
        most = sorted((foe for foe in foes if can_strike(combat, actor_id, foe, use) and weakens(combat, foe, use)),
                      key=lambda foe: -int(participant(dict(combat), foe).get("hp") or 0))
        yield from ((use, foe) for foe in most[:1])


def _clears(combat: Mapping[str, Any], actor_id: str, use: Use) -> list[str]:
    row = participant(dict(combat), actor_id)
    return [kind for kind in use.effect.clears if afflictions.has(row, kind)]


def on_whom(combat: Mapping[str, Any], actor_id: str, use: Use, named: str, target_id: str) -> str:
    """Whom a power the hero ordered goes to: the one named, else the one of the party worst hurt, or the first foe it
    reaches, the one they would go for before the others; "" when there is nobody it could do anything for or to."""
    if use.mends:
        party = living_party_ids(dict(combat))
        if named:
            return named if named in party else ""
        ill = next((one for one in party if _clears(combat, one, use)), "")
        return most_hurt(combat) or ill if use.effect.heal else ill
    foes = [foe for foe in _looks_at(combat, actor_id, "", named or target_id) if not named or foe == named]
    return next((foe for foe in foes if can_strike(combat, actor_id, foe, use)), "")


def chosen(simulation: Mapping[str, Any], combat: Mapping[str, Any], actor_id: str, role: str, target_id: str,
           left: int) -> tuple[Use, str] | None:
    """What they use this turn, and on whom: what the hero ordered, when it can be done, else the first row that applies."""
    uses = left_to_them(simulation, combat, actor_id, points=left)
    order = _d(participant(dict(combat), actor_id).get("power_order"))
    ordered = next((use for use in uses if order and use.ability_id == _s(order.get("power"))), None)
    if ordered:
        whom = on_whom(combat, actor_id, ordered, _s(order.get("target")), target_id)
        if whom:
            return ordered, whom
    return next(_by_themselves(combat, actor_id, role, target_id, _unhesitating(simulation, combat, uses)), None)


def _unhesitating(simulation: Mapping[str, Any], combat: Mapping[str, Any], uses: list[Use]) -> list[Use]:
    """Those they would use unasked: none that the law here forbids while somebody watches, and none that takes the
    party's last of a supply. An order sets both aside (section 8)."""
    from app.apps.rpg.rules.crime import forbidden
    from app.apps.rpg.rules.routines import hero_location

    here, paid = hero_location(simulation), as_paid(simulation, combat)
    unlawful = forbidden.forbidden_at(simulation, here)
    return [use for use in uses if not things.last_of_it(paid, use.ability)
            and not (use.effect.power is not None and use.effect.power.source in unlawful
                     and forbidden.watched(simulation, use.effect.power, here))]


def act(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], actor_id: str,
        role: str, target_id: str, left: int, blows: list[dict[str, Any]], after: Callable[[], str]) -> tuple[int, bool, str]:
    """The start of a companion's turn: a power used, if one applies. The points left, whether they used one, and how the
    fight ended."""
    choice = chosen(simulation, combat, actor_id, role, target_id, left)
    if choice is None:
        return left, False, ""
    use, whom = choice
    row, power = participant(combat, actor_id), use.effect.power
    row["powers_used"] = [*_l(row.get("powers_used")), use.ability_id]
    taken = things.payment(as_paid(simulation, combat), use.ability, actor_id)
    if taken:
        combat[PAID] = [*combat.get(PAID, ()), *taken]
    log: dict[str, Any] = {"kind": "ability", "round": int(combat.get("round") or 1), "actor_id": actor_id,
                           "ability": _s(use.ability.get("name")), "ability_id": use.ability_id}
    # Whom its heal is for: the one it mends, and its user when it goes at a foe.
    mended = participant(combat, whom if use.mends else actor_id)
    before = int(mended.get("hp") or 0)
    if use.effect.heal:
        mended["hp"] = min(int(mended.get("max_hp") or before), before + use.effect.heal)
        log["healed"] = int(mended["hp"]) - before
    if use.effect.clears:
        log["cleared"] = afflictions.end(combat, whom if use.mends else actor_id, use.effect.clears)
    log["target_id"] = whom
    combat.setdefault("combat_log", []).append(log)
    if use.mends or log.get("healed") or log.get("cleared"):
        blows.append(log if use.mends else {**log, "target_id": actor_id})
    if use.mends or power is None:
        return left - use.price, True, ""
    return left - use.price, True, _let_off(simulation, combat, conditions, actor_id, whom, use, blows, after)


def _let_off(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], actor_id: str,
             target_id: str, use: Use, blows: list[dict[str, Any]], after: Callable[[], str]) -> str:
    power = use.effect.power
    assert power is not None
    caught = areas.caught(combat, None, power, target_id, user=actor_id) if power.area else areas.Caught(aimed=target_id)
    low, high = member_power_dice(simulation, actor_id)
    terms = [rolls.term("Accuracy", member_accuracy(simulation, actor_id))]
    first = True
    for foe in caught.struck:
        if not distance.in_the_fight(participant(combat, foe)):  # its nerve broke at what the power did to another
            continue
        guard = "" if power.area else guard_of(combat, foe)
        taker = guard or foe
        blow = strike(simulation, combat, conditions, actor_id, taker, kind="power", ranged=power.ranged, price=use.price,
                      sharper=use.effect.accuracy_bonus,
                      power=PowerBlow(power, low, high, terms=terms, aside=foe != caught.aimed))
        struck = participant(combat, taker)
        if use.effect.hinder and blow["hit"] and not blow.get("harm_untouched") and distance.in_the_fight(struck):
            struck["hindered"] = {"accuracy": use.effect.hinder, "turns": use.effect.hinder_turns}
            blow["hindered"] = True
        blows.append({**blow, **({"guarded_by": guard} if guard else {})})
        turned = risk.backlash(simulation, combat, actor_id, power, blow, low=low, high=high, price=use.price) if first else None
        first = False
        if turned:
            blows.append(turned)
        if turned and turned.get("drained"):  # nothing of theirs pays twice: it is gone until dawn (powers.md, 9)
            combat[PAID] = [*combat.get(PAID, ()), MemberPowerUsed(npc_id=actor_id, ability_id=use.ability_id, turned=True,
                                                                  back_at=things.dawn_after(simulation))]
        ended = after()
        if ended:
            return ended
    return ""


__all__ = ["PAID", "Use", "act", "as_paid", "can_strike", "chosen", "left_to_them", "on_whom", "settled", "weakens"]
