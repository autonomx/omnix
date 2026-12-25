"""Scouting ahead (party.md, 3): what a member scouting ahead spotted waiting on the road before it started, and the
hero's choice about it. Pure: it reads the campaign and returns changes and the lines to tell.

Spotted (``spot``), it waits where it was seen: the hero may go on and meet it (``meet``: any journey on from there
does too), go around it by a longer way (``go_around``: a quarter more of the road's time, and it never sees them),
or wait for it to move on (``moved_on``, a consequence step: after ``SPOTTED_LEAVES`` minutes there it is gone).
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import EncounterSpotted, StateChange
from app.apps.rpg.rules import routines

SPOTTED_LEAVES = 60  # minutes waited where it was spotted, after which it has moved on
AROUND_SHARE = 25  # percent of the road's time that going around it adds
AROUND_LEAST = 10  # minutes: going around takes at least this


def _row(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.party_state_of(_d(_sections.player_state_of(simulation)))).get("spotted"))


def spotted(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What a scout spotted waiting where the hero is, or {}."""
    row = _row(simulation)
    return row if row and _s(row.get("place")) == routines.hero_location(simulation) else {}


def spot(simulation: Mapping[str, Any], *, foe: str = "", card: Mapping[str, Any] | None = None, minutes: int,
         turn_key: str, came_from: str = "") -> tuple[list[StateChange], list[str]] | None:
    """A road's creature (``foe``) or a wayside card about to open where the hero has come from ``came_from``, seen
    first by the member scouting ahead (``callings.scout_spots``); ``None`` when no one scouts, or they miss it (it
    opens as ever)."""
    from app.apps.rpg.rules.party.callings import scout_spots

    who = scout_spots(simulation, turn_key=turn_key)
    if not who or not (foe or card):
        return None
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    what = (_s(_d(creatures.get(foe)).get("name")) or "a creature") if foe else (_s(_d(card).get("title")) or "trouble")
    seen = EncounterSpotted(place=routines.hero_location(simulation), foe=foe, card_id=_s(_d(card).get("card_id")),
                            what=what, minutes=max(0, minutes), at=routines.clock(simulation), came_from=came_from)
    return [seen], [f"{who}, scouting ahead, spots {what} waiting on the road here before it sees you. You can go on "
                    "and meet it, go around it by a longer way, or wait for it to move on."]


def go_around(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str], int]:
    """Around what was spotted, by a longer way: a quarter of the road's time more, and it never sees the party."""
    row = spotted(simulation)
    minutes = max(AROUND_LEAST, int(row.get("minutes") or 0) * AROUND_SHARE // 100)
    return [EncounterSpotted()], [f"You go around {_s(row.get('what')) or 'it'} by a longer way; it never sees you."], minutes


def meet(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """Going on into what was spotted: it starts as it would have (a road creature confronts the hero; a wayside
    card opens), the hero choosing first, and no foe beside the party (combat.md, part 3)."""
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.rules.combat.fight import Opening, open_fight

    row = spotted(simulation)
    cleared: list[StateChange] = [EncounterSpotted()]
    if _s(row.get("foe")):
        met = open_fight(simulation, Opening(foe=_s(row["foe"]), seen_first=True), turn_key=turn_key)
        if met is not None and not met.refused:
            return [*cleared, *met.changes], met.lines, met.minutes
    card_id = _s(row.get("card_id"))
    region = wayside.region_of(simulation, routines.hero_location(simulation))
    card = next((card for card in wayside.usable(simulation, region) if _s(card.get("card_id")) == card_id), None)
    if card is None:
        return cleared, [f"{_s(row.get('what')) or 'What waited here'} is gone from the road."], 0
    left, left_lines = wayside.passed(simulation)
    opened, said, minutes = wayside.open_encounter(simulation, card, turn_key=turn_key, seen_first=True)
    return [*cleared, *left, *opened], [*left_lines, *said], minutes


def moved_on(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """A consequence step: what was spotted moves on once the hero has waited ``SPOTTED_LEAVES`` minutes where it
    was seen, and is forgotten when the hero is no longer there; never on the turn it was spotted or met."""
    row = _row(simulation)
    if not row or any(isinstance(change, EncounterSpotted) for change in applied):
        return [], []
    if _s(row.get("place")) != routines.hero_location(simulation):
        return [EncounterSpotted()], []
    if routines.clock(simulation) - int(row.get("at") or 0) >= SPOTTED_LEAVES:
        return [EncounterSpotted()], [f"{_s(row.get('what')) or 'What waited here'} moves on; the road here is clear."]
    return [], []


__all__ = ["AROUND_LEAST", "AROUND_SHARE", "SPOTTED_LEAVES", "go_around", "meet", "moved_on", "spot", "spotted"]
