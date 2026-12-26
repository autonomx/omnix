"""One d20 for every rule (edge-reactions-and-sustain.md, section 2): its edge, its seeds, and what the dice show."""
from __future__ import annotations

import re
from pathlib import Path

from app.apps.rpg.foundation.core.d20 import ADVANTAGE, DISADVANTAGE, Rolled, deterministic_roll, edge_of, roll_d20
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.dice import die, offered

PACKAGE = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg"


def test_causes_never_stack_and_one_of_each_leaves_a_single_die() -> None:
    assert edge_of(()) == "" and edge_of([ADVANTAGE]) == ADVANTAGE
    assert edge_of([ADVANTAGE, ADVANTAGE]) == ADVANTAGE and edge_of([ADVANTAGE, DISADVANTAGE, DISADVANTAGE]) == ""


def test_an_edge_rolls_twice_and_keeps_the_higher_or_the_lower() -> None:
    for number in range(200):
        seed = f"s{number}"
        plain = deterministic_roll(seed, 1, 20)
        second = deterministic_roll(f"{seed}|2", 1, 20)
        assert roll_d20(seed) == Rolled(plain) == roll_d20(seed, gives=[ADVANTAGE, DISADVANTAGE])  # today's roll
        assert roll_d20(seed, gives=[ADVANTAGE]) == Rolled(max(plain, second), min(plain, second), ADVANTAGE)
        assert roll_d20(seed, gives=[DISADVANTAGE]) == Rolled(min(plain, second), max(plain, second), DISADVANTAGE)
        assert roll_d20(seed, gives=[ADVANTAGE], first=7).natural == max(7, second)  # a stream's own first roll
        assert roll_d20(seed, first=7) == Rolled(7)


def test_every_d20_in_the_game_goes_through_it() -> None:
    """A rule that rolls its own d20 would never have an edge."""
    own = re.compile(r"deterministic_roll\([^#\n]*\b1, ?20\)")
    stream = re.compile(r"randint\(1, ?20\)")
    handed_on = re.compile(r"\b(?:roll_d20|rolls\.d20)\([^#\n]*\bfirst=[^#\n]*randint\(1, ?20\)")
    for path in PACKAGE.rglob("*.py"):
        if path.name == "d20.py":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            assert not own.search(line), f"{path.name}:{number}"
            assert not stream.search(line) or handed_on.search(line), f"{path.name}:{number}"


def test_the_dice_name_the_edge_and_the_offer_shows_neither_roll() -> None:
    rolled = Rolled(8, 14, DISADVANTAGE)
    shown = die("Parting blow", 8, bonus=1, against=13, chosen=True, rolled=rolled, causes=("parting_blow",))
    assert (shown["edge"], shown["other"], shown["edges"]) == (DISADVANTAGE, 14, ["A parting blow"])
    offer = offered([shown])
    assert offer is not None and offer["edge"] == DISADVANTAGE and offer["edges"] == ["A parting blow"]
    assert "other" not in offer and "natural" not in offer
    assert rolls.edge_words(rolled, ("parting_blow",)) == " (8 and 14, disadvantage: a parting blow)"
    assert rolls.edge_words(Rolled(8)) == "" and rolls.edge_record(Rolled(8)) == {}
