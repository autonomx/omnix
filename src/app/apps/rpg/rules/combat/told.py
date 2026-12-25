"""What of a fight leaves the server for the player's screen (docs/rpg/design/fight-tactics.md, 15).

Everything that has a square goes with the map's own answer, cut to what the hero sees. The fight's state goes with
every turn and is cut to nothing, so it is sent without its squares, and without what would tell how somebody fights
before they have shown it: ``habit`` is what the hero has seen a foe do. Of a foe's row its phases, its powers and its
attacks stay here too: the turn's record tells each one as it is used."""

from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.combat.alike import which_one
from app.apps.rpg.rules.combat.distance import SQUARE_KEYS
from app.apps.rpg.rules.combat.habits import known
from app.apps.rpg.rules.combat.summoning import OVER

ROW_PRIVATE = frozenset({*SQUARE_KEYS, "moves", "tactics", "size", "reach", "pace", "shown", "archetype"})
FOE_PRIVATE = frozenset({"phases", "powers", "attacks"})
FIGHT_SQUARES = frozenset({"ground"})


def _row(row: Mapping[str, Any]) -> dict[str, Any]:
    foe = row.get("side") == "enemy"
    private = ROW_PRIVATE | FOE_PRIVATE if foe or row.get("side") == OVER else ROW_PRIVATE  # one a foe had called, too
    told = {key: value for key, value in row.items() if key not in private}
    if told.get("preparing"):
        told["preparing"] = {"name": _d(told["preparing"]).get("name") or ""}
    if foe and known(row):
        told["habit"] = known(row)
    return told


def _which(combat: Mapping[str, Any], actor: str) -> dict[str, str]:
    """``which``, of two foes of one name: "first" or "second", as the fight's lines call it."""
    which = which_one(combat, actor)
    return {"which": which} if which else {}


def fight_told(combat: Mapping[str, Any]) -> dict[str, Any]:
    """The fight with no square in it: not of its fighters, its ground, or the ways its record tells of."""
    told = {key: value for key, value in combat.items() if key not in FIGHT_SQUARES}
    if isinstance(told.get("participants"), Mapping):
        told["participants"] = {actor: _row(row) | _which(combat, actor) if isinstance(row, Mapping) else row
                                for actor, row in told["participants"].items()}
    if told.get("combat_log"):
        told["combat_log"] = [{key: value for key, value in entry.items() if key != "path"}
                              if isinstance(entry, Mapping) else entry for entry in _l(told["combat_log"])]
    return told


__all__ = ["ROW_PRIVATE", "fight_told"]
