"""Bran's story, five ways (docs/rpg/design/life-stories.md, section 10, step 2): the same trouble, answered in five ways,
is five stories, and each gives the hero the part they had and no other. Played by the rules with no model."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))

from rpg_life_stories_bran import WAYS, faults, told  # noqa: E402

pytestmark = POSTGRES

SEEDS, DAYS = (1, 4, 8), 50  # a talk may fail, and life goes on around him: the first seed that tells the way


@pytest.mark.parametrize("way", WAYS)
def test_the_way_the_hero_took_is_the_story_that_is_told(launch, way):
    session, found = launch("starter").stored(), []
    for seed in SEEDS:
        story = told(session, way, seed, DAYS)
        wrong = faults(story)
        if not wrong:
            assert story["chapters"][0]["kind"] == "first"
            return
        found.append((seed, wrong))
    pytest.fail(f"no seed tells it: {found}")
