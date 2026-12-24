"""What an animal is worth in a fight stays within the party's own band (docs/rpg/design/living-nature.md, 13;
``scripts/rpg_animal_balance``).

Measured 2026-12-24 (40 seeds at each of three levels): the hero alone wins 0.81 and loses 0.51 of their health, with a
grown companion 0.94 and 0.25, with a beast of level 4 at 70 trust 0.93 and 0.29, with a wolf of level 1 0.84 and 0.41.
Told to guard, the first takes 0.46 of the blows and is brought down in 0.23 of the fights, the wolf in 0.82: guarding
against foes of four levels more is the hero's own choice. The one who isn't told to is brought down in 0.02 and 0.18.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))


def test_an_animal_helps_no_more_than_a_companion_and_is_seldom_brought_down() -> None:
    from rpg_animal_balance import table

    rows = {name: row for name, row in table(seeds=16)}
    alone, companion = rows["the hero alone"], rows["one grown companion"]
    for name, row in rows.items():
        if name.startswith(("the hero", "one grown")):
            continue
        assert companion["lost"] - 0.05 <= row["lost"] < alone["lost"], (name, row, companion)
        assert row["win"] <= companion["win"] + 0.05 and row["rounds"] >= companion["rounds"], (name, row, companion)
        if "guarding" not in name:
            assert row["downed"] <= 0.3 and row["aimed"] <= 0.3, (name, row)
