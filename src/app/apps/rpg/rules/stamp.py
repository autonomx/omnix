"""What tells one stretch of a turn from the next (docs/rpg/design/after-hollowmere-plan.md, section 2).

A turn's rolls are seeded by its number, and a memory, a lead or a request gets its id from the campaign's revision. When
days pass, one turn lives several stretches, and neither number changes between them. So each stretch has a stamp: the
minute it begins at. It seeds the stretch's rolls (``seed``), and it goes at the end of the ids made in it
(``stamped``). An ordinary turn has none: its rolls and ids are made of the turn's number and the revision alone.

The revision never leaves an id: it never goes back, while the minute does when a turn is undone. Whoever reads such an id
back must know it (``foundation/state/reduce_story._lead_revision``, ``quest/story_package._lead_quest_id``: the second
part, which the minute leaves alone; ``rules/party/deeds.deed_of``: a memory's subject, where it is a part of its own).
"""
from __future__ import annotations

LONGEST = 200  # an id's most characters


class Stamp(int):
    """The campaign's revision, as every rule reads it, with the ``minute`` the stretch being lived began at (``None`` in
    an ordinary turn). Stored, it is the revision alone."""

    minute: int | None

    def __new__(cls, revision: int, minute: int | None = None) -> "Stamp":
        made = super().__new__(cls, revision)
        made.minute = minute
        return made


def minute_of(revision: int) -> int | None:
    """The minute the stretch ``revision`` stands for began at, or ``None`` in an ordinary turn."""
    return getattr(revision, "minute", None)


def stamped(made: str, revision: int) -> str:
    """``made``, an id holding ``revision``, with the stretch's minute at its end; as it is in an ordinary turn. It is
    joined to the id's last part, for many read what follows the last colon, and it always fits."""
    minute = minute_of(revision)
    if minute is None:
        return made
    end = f"@{minute}"
    return f"{made[:LONGEST - len(end)]}{end}"


def seed(minute: int) -> str:
    """The key that seeds the rolls of the stretch that begins at ``minute``, in the place of the turn's number."""
    return f"d{minute}"


__all__ = ["LONGEST", "Stamp", "minute_of", "seed", "stamped"]
