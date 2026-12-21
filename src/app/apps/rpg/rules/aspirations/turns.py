"""When it goes wrong (docs/rpg/design/npc-lives.md, section 6). Pure. Built in step 3; until then a way that failed is
only kept in ``tried``."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state.changes import StateChange


def failed(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], tried: Mapping[str, Any], day: int
           ) -> list[StateChange]:
    return []


__all__ = ["failed"]
