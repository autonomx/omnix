"""World Forge's games (docs/rpg/design/leisure.md, section 6): the ``cultures`` stage may name, on a culture, the games
its people play, and on each of its festivals the game that is held there; publication gathers them into the world's
``games`` and gives every festival its contest.

What the stage writes is a proposal. ``games_contract`` is what it is told it may write. ``forged_games`` keeps a game
the release's own check passes (``worlds/play_sections_leisure.WorldGame``), five in all: those a festival names first,
then each culture's in turn. A festival whose word names no game that can be held takes its people's own first one, then
the world's; where the world has none of skill or of the body, no festival has a contest. The author's thing for a
winner is left to the author: this stage comes before the world's things are written.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from itertools import zip_longest
from typing import Any

from pydantic import ValidationError

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

GAMES_LEAST, GAMES_MOST = 3, 5  # what a forged world is asked for, and what it keeps
CONTEST = "contest"


def games_contract() -> dict[str, Any]:
    """What the ordinary-life architect may write on a culture: the games its people play."""
    from app.apps.rpg.rules.leisure import KINDS
    from app.apps.rpg.rules.player.tree import ATTRIBUTES

    return {
        "field": "games",
        "rules": (f"Name {GAMES_LEAST} to {GAMES_MOST} games for the whole world, in the world's own words, shared out "
                  "among its cultures: something people play at a table or a fair, with one winner. At least one must be "
                  "of skill or of the body. No rules, stakes or figures."),
        "shape": [{"name": "as people say it, without an article (\"six stones\")",
                   "kind": f"one of {list(KINDS)}: chance is decided by dice alone, skill by wit, body by the body",
                   "attribute": f"for skill and body, what wins it: one of {list(ATTRIBUTES)}",
                   "weapon": "only for a game played with one, the plain word for it, as bow for archery"}],
        "festivals": "each festival of the culture block names one of these games of skill or of the body as its contest",
    }


def game_id(name: str) -> str:
    """A game's id: its name's own letters."""
    return "_".join(re.findall(r"[a-z0-9]+", name.casefold()))[:60].strip("_")


def contest_word(festival: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """What a festival's block says of its contest, as the belief block carries it: the game by its id, else nothing."""
    raw = festival.get(CONTEST)
    named = game_id(raw if isinstance(raw, str) else _s(_d(raw).get("game")))
    return {CONTEST: {"game": named}} if named else {}


def _game(raw: Any) -> dict[str, Any] | None:
    from app.apps.rpg.genesis.worlds.play_sections_leisure import WorldGame
    from app.apps.rpg.rules.leisure import CHANCE

    row = _d(raw)
    name, kind = " ".join(_s(row.get("name")).split()), _s(row.get("kind"))
    try:
        return WorldGame.model_validate({"id": game_id(name), "name": name, "kind": kind, **(
            {} if kind == CHANCE else {"attribute": _s(row.get("attribute")), "weapon": _s(row.get("weapon")).casefold()}
        )}).kept()
    except ValidationError:
        return None


def forged_games(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The canon with the ``games`` its cultures named and a contest at every festival of its belief block. Games the
    canon already lists stand as they are, and nothing is added to them. Reads what ``forged_belief`` gathered."""
    from app.apps.rpg.rules.leisure import CHANCE

    entities = canon.get("entities")
    rows = [_d(row) for row in (entities.values() if isinstance(entities, Mapping) else entities or ())]
    by_name: dict[str, list[dict[str, Any]]] = {}  # a culture's own games, by its name: the belief block's ids differ
    for row in sorted((row for row in rows if _l(row.get("games"))), key=lambda row: _s(row.get("id"))):
        by_name.setdefault(_s(row.get("name")), []).extend(game for one in _l(row["games"]) if (game := _game(one)))
    belief = _d(canon.get("belief"))
    cultures = [_d(row) for row in _l(belief.get("cultures"))]
    wanted = [_s(_d(_d(day).get(CONTEST)).get("game")) for row in cultures for day in _l(row.get("festivals"))]
    games = [_d(row) for row in _l(canon.get("games"))]
    if not games:
        named = [game for turn in zip_longest(*by_name.values()) for game in turn if game]
        kept: dict[str, dict[str, Any]] = {}
        for game in sorted(named, key=lambda one: one["id"] not in wanted or one["kind"] == CHANCE):  # stable
            if len(kept) < GAMES_MOST:
                kept.setdefault(game["id"], game)
        games = list(kept.values())
    held = [_s(game.get("id")) for game in games if game.get("kind") != CHANCE]

    def contest(own: list[str], day: Mapping[str, Any]) -> dict[str, Any]:
        said = _s(_d(day.get(CONTEST)).get("game"))
        game = next((one for one in (said, *own, *held) if one in held), "")
        rest = {key: value for key, value in day.items() if key != CONTEST}
        return {**rest, CONTEST: {**_d(day.get(CONTEST)), "game": game}} if game else rest

    out = dict(canon)
    if games:
        out["games"] = games
    if any(_l(row.get("festivals")) for row in cultures):
        out["belief"] = {**belief, "cultures": [
            {**row, "festivals": [contest([game["id"] for game in by_name.get(_s(row.get("name")), ())], _d(day))
                                  for day in _l(row.get("festivals"))]} if _l(row.get("festivals")) else row
            for row in cultures]}
    return out


__all__ = ["GAMES_LEAST", "GAMES_MOST", "contest_word", "forged_games", "game_id", "games_contract"]
