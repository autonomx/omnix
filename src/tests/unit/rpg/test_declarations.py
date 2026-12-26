"""What the RPG's declarations write out because they may import the kernel only."""
from __future__ import annotations

from app.apps.rpg.declarations import NEVER_OPENED
from app.apps.rpg.foundation.persistence.quick_start_rows import never_opened


def test_the_sweep_and_the_lists_agree_on_what_was_never_opened() -> None:
    assert NEVER_OPENED == never_opened()
