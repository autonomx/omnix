"""What a campaign's world calls its powers (docs/rpg/design/powers.md, section 3): the row its launch keeps of them in
the world model, for what is worked out in play with no ability tree at hand (a foe's own power, section 7; a power to be found, section 9)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.powers import contract

KEY = "powers"  # in the world model


def with_powers(world_model: Mapping[str, Any], tree: Mapping[str, Any]) -> dict[str, Any]:
    """The world model with its sources and kinds of harm, as the campaign's tree names them; as it was without any."""
    sources = [{"source": source, "name": _s(row.get("name")) or source,
                **({"harm_kinds": [_s(kind) for kind in _l(row.get("harm_kinds"))]} if _l(row.get("harm_kinds")) else {}),
               **{key: row[key] for key in contract.SOURCE_FIELDS if row.get(key) not in (None, "", [])}}
               for source, row in contract.sources(tree).items()]
    kinds = [{"kind": kind, "name": name} for kind, name in contract.harm_names(tree).items()]
    from app.apps.rpg.rules.powers.learning import TO_FIND, rows_of  # it reads this world's people and wares

    wanted = rows_of(tree)
    return {**world_model, KEY: {"sources": sources, "harm_kinds": kinds, **({TO_FIND: wanted} if wanted else {})}} \
        if sources else dict(world_model)


def _row(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get(KEY))


def source(simulation: Mapping[str, Any], name: str) -> dict[str, Any]:
    """The world's row of a source; {} for one it doesn't use."""
    return next((row for row in map(_d, _l(_row(simulation).get("sources"))) if _s(row.get("source")) == name), {})


def harm_kinds(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The kinds of harm the world uses, each with its own name for it."""
    return {_s(row.get("kind")): _s(row.get("name")) for row in map(_d, _l(_row(simulation).get("harm_kinds")))}


__all__ = ["KEY", "harm_kinds", "source", "with_powers"]
