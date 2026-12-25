"""Whom each side strikes (combat.md, "Planned: combat depth", part 1): a foe's tactics, chosen at each of its turns
from the fight as it stands (no roll; ties by id); a party member's role, from their calling and weapon, with orders
first; and one guard rule for both sides. Pure: it reads and returns; the fight writes what it decides.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, living_party_ids, participant

TACTICS = ("nearest", "weakest", "caster", "protect", "pack", "avenge")
# what a creature's name and traits say of how it picks its prey, when its author named no tactics (first fit wins)
_TACTIC_WORDS = (
    ("pack", frozenset({"wolf", "wolves", "hound", "hounds", "jackal", "jackals", "hyena", "hyenas", "rat", "rats"})),
    ("caster", frozenset({"witch", "mage", "sorcerer", "shaman", "warlock", "wraith"})),
    ("protect", frozenset({"guardian", "sentinel", "warden", "bodyguard"})),
    ("weakest", frozenset({"assassin", "stalker", "lurker", "spider", "ambusher"})),
)
_FOR_THE_HERO = frozenset({"party", "ally"})  # ``fighters.ALLY``: a guard of the road, beside the hero for a turn
ROLES = ("front", "ranged", "support", "protector", "keeps_back")
_PROTECTOR_WORDS = frozenset({"guard", "bodyguard", "knight", "warden", "sentry", "watchman", "sentinel", "paladin"})
ALONE_WITHIN = 2  # how near one of their own side leaves nobody alone (fight-tactics.md, 6)
HURT_SHARE = 0.5  # below half health a member is the one a protector guards (combat.md, part 1)
GUARD_DEFENCE = 4  # a companion who steps in for another on the map is ready for that blow (fight-tactics.md, 7)
_BLOWS = frozenset({"attack", "power", "parting_blow", "early_blow"})  # not a reaction: no one chose whom it strikes


def tactics_of(row: Mapping[str, Any]) -> str:
    """A foe's tactics: its author's, else a person's by their calling (a fighter goes for the weakest), else what its
    name and traits say, else ``nearest``."""
    own = _s(row.get("tactics"))
    if own in TACTICS:
        return own
    if _s(row.get("kind")) == "person":
        return "weakest" if "fighter" in _l(row.get("tags")) else "nearest"
    lore = " ".join([_s(row.get("name")), *map(_s, _l(row.get("traits")))]).casefold()
    words = set(re.findall(r"[a-z]+", lore))
    return next((tactics for tactics, cues in _TACTIC_WORDS if words & cues), "nearest")


def _rows(combat: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(actor_id): _d(row) for actor_id, row in _d(combat.get("participants")).items()}


def _initiative(combat: Mapping[str, Any]) -> list[str]:
    order = [_s(_d(row).get("actor_id")) for row in _l(combat.get("initiative_order"))]
    return [*order, *sorted(actor for actor in _rows(combat) if actor not in order)]


def _out(row: Mapping[str, Any]) -> bool:
    return _s(row.get("status") or "active") != "active" or int(row.get("hp") or 0) <= 0


def _share(row: Mapping[str, Any]) -> float:
    return int(row.get("hp") or 0) / max(1, int(row.get("max_hp") or 1))


def leader(combat: Mapping[str, Any], side: str = "enemy") -> str:
    """A side's leader: the one its encounter marked ``leads``, else a definition marked ``leader``, else the side's
    highest level (ties by id); a side of one has none, and a creature somebody called leads nobody."""
    rows = sorted((actor, row) for actor, row in _rows(combat).items()
                  if _s(row.get("side")) == side and not row.get("summoned_by"))
    if len(rows) < 2:
        return ""
    for mark in ("leads", "leader"):
        marked = next((actor for actor, row in rows if row.get(mark) is True), "")
        if marked:
            return marked
    return min(rows, key=lambda pair: (-int(pair[1].get("level") or 1), pair[0]))[0]


def _blows(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(entry) for entry in _l(combat.get("combat_log")) if _s(_d(entry).get("kind")) in _BLOWS]


def last_striker(combat: Mapping[str, Any], *, at: set[str], side: str | frozenset[str]) -> str:
    """Who of ``side`` (or of several), still standing, last struck one of ``at``."""
    rows, sides = _rows(combat), {side} if isinstance(side, str) else side
    for blow in reversed(_blows(combat)):
        actor = _s(blow.get("actor_id"))
        if _s(blow.get("target_id")) in at and _s(rows.get(actor, {}).get("side")) in sides and not _out(rows[actor]):
            return actor
    return ""


def _caster(combat: Mapping[str, Any], actor_id: str, others: Sequence[str]) -> str:
    """The one of ``others`` who used an ability or a heal since ``actor_id``'s last turn, the latest of them."""
    log = [_d(entry) for entry in _l(combat.get("combat_log"))]
    since = max((index for index, entry in enumerate(log) if _s(entry.get("actor_id")) == actor_id), default=-1)
    return next((_s(entry.get("actor_id")) for entry in reversed(log[since + 1:])
                 if _s(entry.get("kind")) in {"ability", "heal"} and _s(entry.get("actor_id")) in others), "")


def _most_alone(combat: Mapping[str, Any], ground: Any, party: Sequence[str]) -> str:
    """Whom a pack goes for on the map: the one with the fewest of their own side within two squares, then the lowest
    share of health, then the party's order (fight-tactics.md, 6). Each of the pack finds the same one, as the first of
    them would."""
    rows, bodies = _rows(combat), ground.bodies(combat)

    def order(member: str) -> tuple[int, float, int]:
        near = sum(1 for other in party if other != member and other in bodies and member in bodies
                   and ground.gap(bodies[member], bodies[other]) <= ALONE_WITHIN)
        return near, _share(rows[member]), party.index(member)

    return min(party, key=order)


def _goes_for(combat: Mapping[str, Any], ground: Any, actor_id: str, chosen: str, *, pack: bool) -> bool:
    """Whether a foe on the map goes for the one its tactics name (fight-tactics.md, 6). One of a pack does if it gets
    at them by its next turn; any other leaves those beside it only to strike this very turn; and neither draws more
    than one free blow on the way."""
    from app.apps.rpg.rules.combat import distance

    shoots = distance.shoots_now(combat, actor_id)
    if chosen in distance.in_hand(combat, actor_id) or not pack and not distance.engaged_with(combat, actor_id):
        return True
    time = ground.in_time(combat, actor_id, chosen, shoots=shoots)
    return time.blows <= 1 and (time.next if pack else time.now)


def _nearest(combat: Mapping[str, Any], ground: Any, actor_id: str, party: Sequence[str], *, foe: bool) -> str:
    """``nearest`` on the map (fight-tactics.md, 6): somebody in its reach; else, for a foe, the hero if it gets at them
    by its next turn past no more than one free blow; else whoever it gets to for the fewest points. A foe is held off
    the hero by those who stand beside it, and not by being a square nearer to it when it sets out."""
    from app.apps.rpg.rules.combat import distance

    held = set(distance.in_hand(combat, actor_id)) & set(party)
    if foe and not held and "player" in party and _goes_for(combat, ground, actor_id, "player", pack=True):
        return "player"
    return ground.nearest(combat, actor_id, party)


def _provoked(combat: Mapping[str, Any], foe_id: str, animal: str) -> bool:
    """What turns a foe on the hero's animal (living-nature.md, 5.5): it was told to guard, or it struck this foe since
    the foe's last turn. What the foe has done on a turn under way isn't its last one."""
    if participant(dict(combat), animal).get("guards_hero"):
        return True
    log, now = [_d(entry) for entry in _l(combat.get("combat_log"))], int(combat.get("round") or 1)
    since = max((index for index, entry in enumerate(log) if _s(entry.get("actor_id")) == foe_id
                 and int(entry.get("round") or 1) < now), default=-1)
    return any(_s(entry.get("actor_id")) == animal and _s(entry.get("target_id")) == foe_id and entry.get("hit")
               for entry in log[since + 1:])


def prey(combat: Mapping[str, Any], actor_id: str) -> list[str]:
    """Everyone of the other side whom somebody may choose to strike: whoever stands in the field, the hero's animal
    for a foe only with a reason."""
    from app.apps.rpg.rules.combat import distance

    rows, foe = _rows(combat), distance.is_foe(combat, actor_id)
    return [one for one in distance.against(combat, actor_id) if not distance.waiting(combat, one)
            and not (foe and rows[one].get("animal") and not _provoked(combat, actor_id, one))]


def foe_target(combat: Mapping[str, Any], actor_id: str, *, ground: Any = None, among: Sequence[str] | None = None,
               _seen: frozenset[str] = frozenset()) -> str:
    """Whom a foe strikes this turn, by its tactics (combat.md, part 1). On the hero's map (``ground``) it chooses among
    everyone who fights for the hero and has a square, and a guard of the road, whose leader is the hero, among the foes
    (fight-tactics.md, 3), and goes for the one it chose only where that is worth the way (6). ``among``: only these."""
    from app.apps.rpg.rules.combat import distance

    grid = distance.on_the_grid(combat)
    rows, actor = _rows(combat), participant(dict(combat), actor_id)
    foe = _s(actor.get("side")) == "enemy"
    party = prey(combat, actor_id) if grid or not foe else living_party_ids(dict(combat))
    party = [other for other in party if among is None or other in among]
    if not party:
        return ""
    ours = frozenset({"enemy"}) if foe else _FOR_THE_HERO
    theirs = frozenset({"enemy"}) if not foe else _FOR_THE_HERO if grid else frozenset({"party"})
    tactics = tactics_of(actor)
    chosen = ""
    if tactics == "weakest":
        chosen = min(party, key=lambda member: (_share(rows[member]), member))
    elif tactics == "caster":
        chosen = _caster(combat, actor_id, party)
    elif tactics == "protect":
        ward = leader(combat, "enemy") if foe else "player"
        chosen = last_striker(combat, at={ward}, side=theirs) if ward and ward != actor_id else ""
    elif tactics == "avenge":
        chosen = last_striker(combat, at={one for one, row in rows.items() if _s(row.get("side")) in ours}, side=theirs)
    elif tactics == "pack" and grid and ground is not None:
        # The most alone of them all: one that can't get at that one takes the nearest, and not the next most alone.
        chosen = _most_alone(combat, ground, prey(combat, actor_id))
    elif tactics == "pack":
        kind = _s(actor.get("definition_id"))
        side = living_enemy_ids(dict(combat)) if foe else distance.for_the_hero(combat)
        first = next((one for one in side if _s(rows[one].get("definition_id")) == kind), "")
        if first and first != actor_id and first not in _seen:
            chosen = foe_target(combat, first, ground=ground, among=among, _seen=_seen | {actor_id})
    if chosen in party and (not grid or ground is None or _goes_for(combat, ground, actor_id, chosen, pack=tactics == "pack")):
        return chosen
    if grid and ground is not None:
        return _nearest(combat, ground, actor_id, party, foe=foe)
    # nearest: one beside it (combat.md, part 3); else the first standing
    beside = [member for member in distance.engaged_with(combat, actor_id) if member in party]
    return beside[0] if beside else party[0]


def guard_of(combat: Mapping[str, Any], target_id: str) -> str:
    """The one guard rule (combat.md, part 1): someone on the target's own side who guards it takes the blow, the
    first in initiative order; a companion by their ``guards``, a foe whose tactics are ``protect`` for its leader.
    No one down, fled or yielded guards; the caller redirects at most once. On the map a companion does it once a round
    (fight-tactics.md, 7)."""
    from app.apps.rpg.rules.combat.distance import beside_own, on_the_grid

    rows, grid = _rows(combat), on_the_grid(combat)
    side = _s(rows.get(target_id, {}).get("side"))
    ward_of_foes = leader(combat, "enemy") if side == "enemy" else ""
    for actor in _initiative(combat):
        row = rows.get(actor, {})
        if actor == target_id or not row or _s(row.get("side")) != side or _out(row):
            continue
        if grid and target_id not in beside_own(combat, actor):  # only one who stands beside them (fight-tactics.md, 7)
            continue
        if side == "party" and _s(row.get("guards")) == target_id:
            if grid and row.get("stood_in") == _round(combat):
                continue
            return actor
        if side == "enemy" and target_id == ward_of_foes and tactics_of(row) == "protect":
            return actor
    return ""


def _round(combat: Mapping[str, Any]) -> int:
    return int(combat.get("round") or 1)


def steps_in(combat: Mapping[str, Any], guard_id: str) -> int:
    """A guard steps in for the one they guard. For a companion on the map that is their one time this round, and they
    are ready for the blow: what that adds to their defence against it."""
    from app.apps.rpg.rules.combat.distance import on_the_grid

    row = _rows(combat).get(guard_id)
    if row is None or guard_id == "player" or _s(row.get("side")) != "party" or not on_the_grid(combat):
        return 0
    row["stood_in"] = _round(combat)
    return GUARD_DEFENCE


def guards_by_calling(person: Mapping[str, Any]) -> bool:
    """Whether guarding is what somebody does: a watchman, a knight, a sentry."""
    return bool(set(re.findall(r"[a-z]+", _s(person.get("role")).casefold())) & _PROTECTOR_WORDS)


def ordered_back(combat: Mapping[str, Any], actor_id: str) -> bool:
    """Whether a member keeps out of the fight because the hero told them to, and wasn't sent at a foe for this turn
    (fight-tactics.md, 8)."""
    row = _rows(combat).get(actor_id, {})
    return bool(row.get("holds_back")) and _s(row.get("strike_at")) not in living_enemy_ids(dict(combat))


def member_role(person: Mapping[str, Any], *, ranged: bool, heals: bool, numbers_rank: str) -> str:
    """A member's role (combat.md, part 1), derived each turn: one holding a heal supports, a ranged weapon shoots,
    a guarding calling protects, a fighting or hardy one fronts, anyone else keeps back."""
    if heals:
        return "support"
    if ranged:
        return "ranged"
    if guards_by_calling(person):
        return "protector"
    return "front" if numbers_rank in {"fighter", "hardy"} else "keeps_back"


def most_hurt(combat: Mapping[str, Any], *, below: float = 1.0, but: str = "") -> str:
    """The party member standing with the lowest share of health (below ``below``), ties by id."""
    rows = _rows(combat)
    hurt = [member for member in living_party_ids(dict(combat)) if member != but and _share(rows[member]) < below]
    return min(hurt, key=lambda member: (_share(rows[member]), member)) if hurt else ""


def heros_target(combat: Mapping[str, Any]) -> str:
    """The foe the hero last struck, still standing."""
    standing = set(living_enemy_ids(dict(combat)))
    return next((_s(blow.get("target_id")) for blow in reversed(_blows(combat))
                 if _s(blow.get("actor_id")) == "player" and _s(blow.get("target_id")) in standing), "")


def member_target(combat: dict[str, Any], actor_id: str, role: str, *, among: Sequence[str] | None = None) -> str:
    """Whom a member strikes this turn by their role, after their orders; "" when they hold back and defend. A
    protector's ward is set on them here (``guards``), as an order's is. ``among``: only these."""
    actor = participant(combat, actor_id)
    from app.apps.rpg.rules.combat.distance import waiting

    foes = [foe for foe in living_enemy_ids(combat) if not waiting(combat, foe) and (among is None or foe in among)]
    if not foes:
        return ""
    aimed = _s(actor.get("strike_at"))
    if aimed in foes:  # a foe named for this one's blow (party.md, 3)
        return aimed
    rows = _rows(combat)
    if actor.get("ordered_guard") is not True and role == "protector":
        actor["guards"] = most_hurt(combat, below=HURT_SHARE, but=actor_id) or (
            "player" if actor_id != "player" else "")
    ward = _s(actor.get("guards"))
    if ward:  # a guard strikes whoever attacks the one they guard
        attacker = last_striker(combat, at={ward}, side="enemy")
        if attacker and (among is None or attacker in foes):
            return attacker
    if role == "ranged":
        return min(foes, key=lambda foe: (int(rows[foe].get("hp") or 0), foe))
    if role == "keeps_back":
        # they hold their points back, and strike only a foe that came for them
        return last_striker(combat, at={actor_id}, side="enemy")
    if role == "front":
        hurt = most_hurt(combat)
        attacker = last_striker(combat, at={hurt}, side="enemy") if hurt else ""
        if attacker:
            return attacker
    struck = heros_target(combat)
    return struck if struck in foes else foes[0]


def front_targets(combat: dict[str, Any]) -> list[str]:
    """Whom one in front goes for, the first of them first (fight-tactics.md, 8): whoever goes for the one of the party
    worst hurt, the hero's own target, and the first in the fight's order."""
    from app.apps.rpg.rules.combat.distance import waiting

    foes = [foe for foe in living_enemy_ids(combat) if not waiting(combat, foe)]
    hurt = most_hurt(combat)
    named = [last_striker(combat, at={hurt}, side="enemy") if hurt else "", heros_target(combat), *foes[:1]]
    return [foe for foe in dict.fromkeys(named) if foe in foes]


__all__ = ["GUARD_DEFENCE", "HURT_SHARE", "ROLES", "TACTICS", "foe_target", "front_targets", "guard_of", "guards_by_calling",
           "heros_target", "last_striker", "leader", "member_role", "member_target", "most_hurt", "ordered_back", "prey",
           "steps_in", "tactics_of"]
