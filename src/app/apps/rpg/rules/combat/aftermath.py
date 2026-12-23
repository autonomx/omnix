"""What a fight leaves (docs/rpg/design/stakes.md, party.md 4, crime-and-law.md 9): members who come round or die, the
setback of a lost fight, and being taken in by the watch."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CompanionDied,
    CompanionOrdered,
    StateChange,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.runtime_core import (
    combat_seed,
    deterministic_roll,
    participant,
)
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat.stakes import (
    BATTERED,
    DEFEAT_HP_SHARE,
    WOUND_RESTS,
    WOUNDED,
    WOUNDED_PENALTY,
    battered,
    setback,
)
from app.apps.rpg.rules.combat.fighters import companions


MINUTES_PER_TURN = 1
MORTAL_DIE = 10
SURVIVES_ON = {"win": 3, "flee": 6, "loss": 6}  # on a d10: a win kills 1 in 5, a flight or a loss 1 in 2 (Q-183)


def come_round(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
                ended: str, rolls: list[dict[str, Any]]) -> tuple[list[str], list[StateChange]]:
    """The hero and the members down when a fight ends (party.md, 4). A hero whose party fought on without them comes
    round as a member does, at 1 health and ``wounded`` (a lost fight is the setback's, ``defeat``). Where companions can die (Q-183), each first gets the seeded
    ``mortal_wound`` roll, shown as a die: one who fails it dies (``CompanionDied``), and one who lives through a
    flight was left behind: held by the people the party fled from, else waiting at the fight's place. The rest come round at 1 health, ``wounded`` after a win or
    a flight (carried off with the party) and battered after a loss (the defeat's own condition). None after a
    hardcore loss, which ends the campaign. Returns what is told and the deaths and waits, which go after the
    fight's own changes."""
    from app.apps.rpg.rules.intrigue.captives_taken import taken
    from app.apps.rpg.rules.party.orders import ORDERS
    from app.apps.rpg.rules.settings import companions_can_die

    if _d(combat.get("defeat")).get("hardcore"):
        return [], []
    lines: list[str] = []
    after: list[StateChange] = []

    def wounded(actor_id: str) -> None:
        rows = conditions.setdefault(actor_id, [])
        if not any(held.get("kind") == WOUNDED for held in rows):
            rows.append({"kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5,
                         "rests_left": WOUND_RESTS, "until": "healed", "source": "down", "actor_id": actor_id})

    hero = participant(combat, "player")
    if hero and ended != "defeat" and int(hero.get("hp") or 0) <= 0:
        hero.update(hp=1, status="active")
        wounded("player")
        lines.append("You come round, wounded.")
    mortal = companions_can_die(simulation)
    outcome = "loss" if ended == "defeat" else "flee" if ended == "fled" else "win"
    for companion in companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if not row or int(row.get("hp") or 0) > 0:
            continue
        name = _s(companion.get("name")) or npc_id
        if mortal:
            roll = deterministic_roll(combat_seed(combat, "mortal_wound", npc_id), 1, MORTAL_DIE)
            lives = roll >= SURVIVES_ON[outcome]
            rolls.append(die(f"Mortal wound · {name}", roll, against=SURVIVES_ON[outcome], against_label="Lives on",
                             result="success" if lives else "failure", high=MORTAL_DIE))
            if not lives:
                after.append(CompanionDied(npc_id=npc_id, name=name))
                lines.append(f"{name} does not get up again.")
                continue
            if outcome == "flee":
                caught, told = taken(simulation, combat, companion)  # by people (stealth-and-intrigue.md, 15)
                after += caught or [CompanionOrdered(npc_id=npc_id, order=ORDERS["stay"], stance="stay",
                                                     waiting_at=routines.hero_location(simulation),
                                                     since=routines.clock(simulation))]
                lines.append(told or f"{name} was left behind, alive, and waits here to be found.")
        row.update(hp=1)
        if ended != "defeat":
            wounded(npc_id)
        lines.append(f"{name} comes round, {'battered' if ended == 'defeat' else 'wounded'}.")
    return lines, after


def defeat(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
            ) -> tuple[list[StateChange], int]:
    """A lost fight (stakes.md): the shared setback (``stakes.setback``) the hero wakes to, or in hardcore the end.
    The hero's health and the party's battered state go through the fight's own record, as its blows do."""
    foes = tuple(_s(_d(row).get("name")) for row in _d(combat.get("participants")).values()
                 if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("name")))
    fell = setback(simulation, now=routines.clock(simulation), reason="defeated", defeated_by=foes)
    if fell.record.get("hardcore"):
        combat["defeat"] = {"hardcore": True, "ended": True, "defeated_by": list(foes[:1])}
        return fell.changes, 0
    hero = participant(combat, "player")
    max_hp = max(1, int(hero.get("max_hp") or 20))
    hp = max(1, int(max_hp * DEFEAT_HP_SHARE))
    hero.update(hp=hp, status="active")
    battered_ids: list[str] = []
    for actor_id, rows in conditions.items():
        if not any(row.get("kind") == BATTERED for row in rows):
            rows.append(battered(actor_id))
        battered_ids.append(actor_id)
    combat["defeat"] = {**{key: fell.record[key] for key in ("defeated_by", "coin_lost_copper", "item_lost", "woke_at",
                                                              "woke_at_name", "hours")},
                        "hardcore": False, "hp": hp, "max_hp": max_hp, "battered": battered_ids}
    combat["revived"] = {"actor_id": "player", "hp": hp, "max_hp": max_hp}
    return fell.changes, fell.minutes


def taken_in(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]],
              pending: Sequence[StateChange] = ()) -> tuple[list[StateChange], int, list[str]]:
    """Beaten by the watch (crime-and-law.md, 9, Q-252): never the usual defeat, never dead, in hardcore too. The
    hero comes round battered in the cells, sentenced on what the fight's own ``pending`` charges add."""
    from app.apps.rpg.rules.crime.cells import jail

    hero = participant(combat, "player")
    max_hp = max(1, int(hero.get("max_hp") or 20))
    hp = max(1, int(max_hp * DEFEAT_HP_SHARE))
    hero.update(hp=hp, status="active")
    rows = conditions.setdefault("player", [])
    if not any(row.get("kind") == BATTERED for row in rows):
        rows.append(battered("player"))
    combat["defeat"] = {"hardcore": False, "taken_in": True, "hp": hp, "max_hp": max_hp, "battered": ["player"]}
    combat["revived"] = {"actor_id": "player", "hp": hp, "max_hp": max_hp}
    hunters = bool(combat.get("hunters"))
    from app.apps.rpg.rules.intrigue.arrests import named
    from app.apps.rpg.rules.intrigue.tie import rest

    law = _s(combat.get("law"))
    name = named(simulation, law, pending=pending)  # who the look was is written down before the sentence is worked out
    changes, lines = jail(name.simulation if name else simulation, law, went_quietly=False,
                          pending=tuple(rest(pending) if name else pending), hunters=hunters)
    if name:
        changes = [*name.changes, *changes]
        combat.pop("guise", None)
    return changes, MINUTES_PER_TURN, [f"The {'hunters beat' if hunters else 'watch beats'} you down.", *lines]


__all__ = ["MINUTES_PER_TURN", "MORTAL_DIE", "SURVIVES_ON", "come_round", "defeat", "taken_in"]
