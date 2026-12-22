"""Members speaking up between deeds (party.md, 8): interjections, chosen by code. Pure.

On a turn with no reaction to a deed, a member may speak up when the turn gives them cause, found by fixed triggers
in its committed changes and the campaign as the turn leaves it:

- ``rival`` (kind 3, a relationship moment): their pair's regard with another member fell below ``pairs.SNIPING``;
- ``changed`` (kind 3): at a rest or a journey's end, the road with the hero has changed who they are
  (conduct-and-character.md, 7);
- ``place`` (kind 4): the party arrived at their home, or at a place they shield;
- ``shielded`` (kind 4): someone they shield is here, where they were not before this turn;
- ``need`` (kind 4): one of their needs reached its worst this turn.

One speaker a turn, reactions included: the deed's reaction first (the deeds rule), then by kind, then the member who
joined earliest. Each cause is spoken of once (``remarked`` on their row: a place once, a person or a need once a day,
a rival or a change once), so the same arrival or hunger is not told every turn. The narrator is told only the one chosen
speaker and their reason (``about``), never the candidates.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    LocationChanged,
    RestTaken,
    TimeAdvanced,
    MemberNeedsChanged,
    PairRegardChanged,
    PartyReacted,
    PresenceChanged,
    StateChange,
)
from app.apps.rpg.rules.party.members import active_members, person

REMEMBERED = 20  # the causes a member's row keeps as spoken of, the oldest dropped first
_KIND = {"rival": 3, "changed": 3, "place": 4, "shielded": 4, "need": 4}  # party.md, 8: the order kinds are chosen in


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules import routines

    return int(routines.clock(simulation)) // (24 * 60)


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(person(simulation, npc_id).get("name")) or npc_id


def _place_name(simulation: Mapping[str, Any], location_id: str) -> str:
    locations = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    return _s(_d(locations.get(location_id)).get("name")) or location_id


def _causes(simulation: Mapping[str, Any], row: Mapping[str, Any],
            changes: Sequence[StateChange]) -> list[tuple[str, str, str]]:
    """This member's causes to speak this turn: (kind, its remembered key, what the narrator is told)."""
    from app.apps.rpg.rules.character.company import told as changed_by_the_road
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.party.join import home
    from app.apps.rpg.rules.party.pairs import SNIPING
    from app.apps.rpg.rules.survival import NEED_CRITICAL_AT, NEEDS

    npc_id = _s(row.get("npc_id"))
    profile = profile_of(simulation, npc_id)
    shields = set(profile.shields)
    day = _day(simulation)
    found: list[tuple[str, str, str]] = []
    for change in changes:
        if isinstance(change, PairRegardChanged) and npc_id in {change.first, change.second} and change.regard < SNIPING <= change.regard - change.delta:
            other = change.second if change.first == npc_id else change.first
            found.append(("rival", f"rival:{other}", f"{_name(simulation, other)} is getting on their nerves"))
        elif isinstance(change, LocationChanged) and change.location_id and (
                change.location_id == home(simulation, npc_id) or change.location_id in shields):
            place = change.location_id
            found.append(("place", f"place:{place}", f"arriving at {_place_name(simulation, place)}, a place they know"
                          " well" if place == home(simulation, npc_id) else
                          f"arriving at {_place_name(simulation, place)}, a place they care for"))
        elif isinstance(change, PresenceChanged):
            for other in change.present_npc_ids:
                if other in shields and other != npc_id:
                    found.append(("shielded", f"shielded:{other}:{day}",
                                  f"seeing {_name(simulation, other)}, whom they look out for"))
        elif isinstance(change, MemberNeedsChanged) and change.npc_id == npc_id:
            needs = _d(row.get("needs"))
            for need in NEEDS:
                now = int(needs.get(need) or 0)
                if now >= NEED_CRITICAL_AT > now - int(getattr(change, need, 0) or 0):
                    found.append(("need", f"need:{need}:{day}", {"hunger": "being starved", "thirst": "being parched",
                                                                 "fatigue": "being worn out"}.get(need, f"their {need}")))
    changed = changed_by_the_road(simulation, npc_id, day) if occasion(changes) else ""
    if changed:
        found.append(("changed", "changed:example", f"seeing that the road has changed them: they are {changed} now"))
    remarked = set(map(_s, _l(row.get("remarked"))))
    return [cause for cause in dict.fromkeys(found) if cause[1] not in remarked]


def interjection(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[PartyReacted, str] | None:
    """The one member who speaks up this turn, by kind then the earliest joined, with the line the game tells; None
    when the turn gives no one cause."""
    best: tuple[int, int, PartyReacted, str] | None = None
    for order, row in enumerate(active_members(simulation)):
        causes = _causes(simulation, row, changes)
        if not causes:
            continue
        kind, key, about = min(causes, key=lambda cause: _KIND[cause[0]])
        npc_id = _s(row.get("npc_id"))
        name = _s(row.get("name")) or npc_id
        told = {"rival": f"{name} has had about enough of {about.split(' is getting')[0]}.",
                "changed": f"{name} speaks of how the road has changed them.",
                "place": f"{name} has something to say about this place.",
                "shielded": f"{name} has something to say about {about.removeprefix('seeing ').split(',')[0]}.",
                "need": f"{name} speaks up: they are {about.removeprefix('being ')}."}[kind]
        candidate = (_KIND[kind], order, PartyReacted(npc_id=npc_id, about=about, remarked=key), told)
        if best is None or candidate[:2] < best[:2]:
            best = candidate
    return (best[2], best[3]) if best else None


BANTER_CHANCE = 50  # percent, at the "normal" setting, of a rest or a journey's end bringing talk
JOURNEY_MINUTES = 60  # a move that took this long is a journey; its end is an occasion for talk
WARM = 20  # a pair above this is easy together; below pairs.SNIPING they snipe


def occasion(changes: Sequence[StateChange]) -> str:
    """A rest, or the end of a journey: the only times members talk among themselves; "" otherwise."""
    if any(isinstance(change, RestTaken) for change in changes):
        return "as you rest"
    moved = any(isinstance(change, LocationChanged) for change in changes)
    if moved and sum(change.minutes for change in changes if isinstance(change, TimeAdvanced)) >= JOURNEY_MINUTES:
        return "at the end of the journey"
    return ""


def banter(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
           turn_key: str) -> tuple[PartyReacted, str] | None:
    """Two members talking among themselves (party.md, 8): at a rest or a journey's end, at the ``banter`` setting's
    chance (seeded), the pair whose regard is furthest from even (ties by their key); the narrator is told their
    tone and the deed that last split them. None when there is no occasion, no pair, or the roll says no."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.party.pairs import SNIPING, key, regard
    from app.apps.rpg.rules.settings import amount

    when = occasion(changes)
    members = sorted(_s(row.get("npc_id")) for row in active_members(simulation))
    if not when or len(members) < 2:
        return None
    chance = BANTER_CHANCE * amount(simulation, "banter") // 100
    if deterministic_roll(f"banter|{turn_key}", 1, 100) > chance:
        return None
    pairs = [(first, second) for index, first in enumerate(members) for second in members[index + 1:]]
    first, second = min(pairs, key=lambda pair: (-abs(regard(simulation, *pair)), key(*pair)))
    held = regard(simulation, first, second)
    split = _s(_d(_d(_sections.party_state_of(_d(_sections.player_state_of(simulation)))).get("pair_split")).get(
        key(first, second)))
    tone = ("they snipe at each other" if held < SNIPING else "they are easy together" if held > WARM
            else "they talk as travellers do")
    about = f"talking among themselves {when}: {tone}" + (f", and the {split.replace('_', ' ')} still sits "
                                                               "between them" if split and held < 0 else "")
    names = [_name(simulation, first), _name(simulation, second)]
    return (PartyReacted(npc_id=first, with_id=second, about=about),
            f"{names[0]} and {names[1]} talk among themselves.")


__all__ = ["BANTER_CHANCE", "JOURNEY_MINUTES", "REMEMBERED", "WARM", "banter", "interjection", "occasion"]
