"""A companion's power used with no fight on, when the hero asks (docs/rpg/design/powers.md, section 8): it mends one of
the party, finds or opens, by the rules the hero's do (section 6). Theirs once a day: it is back at dawn. A lock it opens
is a break-in on the hero's record, which says who did it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionHpChanged, HpChanged, MemberPowerUsed, StateChange
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat.fighters import companions, hero_hp
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.rules.party.members import member
from app.apps.rpg.rules.powers import contract, finding, things


def _health(simulation: Mapping[str, Any]) -> dict[str, tuple[int, int, str]]:
    """Everyone of the party who is with the hero: their health, the most of it, and what they are called."""
    found = {"player": (*hero_hp(simulation), "you")}
    for row in map(_d, companions(simulation)):
        most = int(row.get("max_hp") or 16)
        hp = most if row.get("hp") is None else int(row["hp"])
        found[_s(row.get("npc_id"))] = (hp, most, _s(row.get("name")) or _s(row.get("npc_id")))
    return found


def use(document: Mapping[str, Any], npc_id: str, ability_id: str, *, target: str = "", turn_key: str = "") -> ability_use.Outcome:
    """What comes of asking a companion to use one of their powers now. Without a ``target`` a power that mends is for
    whoever of the party has lost the most health, themselves too."""
    simulation = _d(_sections.simulation_state_of(document))
    name = _s((member(simulation, npc_id) or {}).get("name")) or npc_id
    ability = next((row for row in member_powers.held(simulation, npc_id) if _s(row.get("ability_id")) == ability_id), None)

    def refused(line: str) -> ability_use.Outcome:
        return ability_use.Outcome([], [line], refused=True)

    power = contract.power_of(ability) if ability else None
    if ability is None or power is None:
        return refused(f"{name} has no power like that.")
    called, effect = _s(ability.get("name")), ability_use.in_fight(ability)
    if member_powers.used_today(simulation, npc_id, ability_id):
        return refused(f"{name} has used {called} today: it comes back to them at dawn.")
    if _health(simulation).get(npc_id, (1, 1, ""))[0] <= 0:
        return refused(f"{name} is in no state to use {called}.")
    wanting = things.missing(simulation, ability, npc_id)
    if wanting:
        return refused(wanting)
    opens = contract.LOCKS in power.opens
    if not effect.heal and not power.finds and not opens:
        return refused(f"{called} is for a fight: there is nobody here for {name} to use it on.")

    lock, beyond = ability_use.lock_for(simulation, target, power) if opens else ("", "")
    alone = contract.only_finds_or_opens(ability)
    if beyond and (alone and not power.finds or target):
        return refused(beyond)
    found = finding.find(document, power.finds, target=target, turn_key=turn_key) if power.finds else finding.Found()
    if found.refused and alone and not lock:
        return refused(found.refused)

    changes: list[StateChange] = [MemberPowerUsed(npc_id=npc_id, ability_id=ability_id, back_at=things.dawn_after(simulation)),
                                  *things.payment(simulation, ability, npc_id), *found.changes]
    lines = [f"{name} uses {called}."]
    if effect.heal:
        party = _health(simulation)
        if target and target not in party and not power.finds and not opens:
            return refused(f"{called} mends only you and those who travel with you.")
        whom = target if target in party else max(party, key=lambda one: party[one][1] - party[one][0])
        hp, most, whose = party[whom]
        healed = min(effect.heal, max(0, most - hp))
        if not healed and _only_mends(power):
            return refused(f"There is nothing for {called} to mend.")
        if healed:
            changes.append(HpChanged(delta=healed) if whom == "player" else CompanionHpChanged(npc_id=whom, hp=hp + healed))
            lines[0] = f"{name} uses {called}, and {healed} health comes back to {'them' if whom == npc_id else whose}."
    lines += [found.refused] if found.refused else found.lines
    used = ability_use.as_used(simulation, npc_id, power, found=bool(power.finds) and not found.refused and not found.nothing,
                               lock=lock, turn_key=turn_key)
    if not lock:
        return ability_use.Outcome(changes, lines, used=used)
    from app.apps.rpg.rules.crime.locks import pick

    picked = pick(simulation, lock, turn_key=turn_key, by_power=called, doer=npc_id)
    return ability_use.Outcome([*changes, *picked.changes], [*lines, *picked.lines], arrest=picked.arrest, attacker=picked.attacker,
                               used=used)


def _only_mends(power: contract.Power) -> bool:
    """Whether mending is all a power could do outside a fight."""
    return not power.finds and contract.LOCKS not in power.opens


__all__ = ["use"]
