"""How the hero's conduct is told to the player, in words alone (conduct-and-character.md, section 4). Pure.

``card`` is what the hero's sheet shows: the words that hold now, and under each the acts that did most for it. ``line``
is what one turn says when a word is gained or lost, and ``page`` the last page of a campaign that has ended. There is
no number in any of them. **No model is given any of it:** the card goes to the hero's sheet, the line and the page have
a field of their own beside the turn's result (``your_character``), and nothing that builds a prompt reads either.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import conduct_book as _book

# Each kind of deed as the card tells it: with the person's name, and where nobody's is known.
DEEDS: dict[str, tuple[str, str]] = {
    "attacked": ("You attacked {whom}, who was no danger to you.", "You attacked someone who was no danger to you."),
    _book.KILLED_YIELDED: ("You killed {whom} after they had yielded.", "You killed someone who had yielded."),
    "let_go": ("You let {whom} go.", "You let someone go who had yielded."),
    "walked_on": ("You walked on and left {whom} alive.", "You walked on and left someone alive."),
    "threatened": ("You threatened {whom}.", "You threatened someone harmless."),
    "brought_in": ("You brought {whom} in alive.", "You brought someone in alive."),
    "deceived": ("You set out to deceive {whom}.", "You set out to deceive someone."),
    "lied": ("You spread a lie.", "You spread a lie."),
    "bribed": ("You offered {whom} a bribe.", "You offered a bribe."),
    _book.STOLE: ("You stole from {whom}.", "You took what was stolen."),
    "tried_to_steal": ("You tried to steal from {whom}.", "You tried to steal."),
    "stole_from_poor": ("You stole from {whom}, who had little.", "You stole from someone who had little."),
    "set_fire": ("You set fire to a building of {whom}'s.", "You set fire to a building."),
    _book.GAVE_BACK: ("You gave {whom} back what you had stolen.", "You gave back what you had stolen."),
    _book.CONFESSED: ("You turned yourself in.", "You turned yourself in."),
    "gift": ("You were kind to {whom} with a gift.", "You gave a gift."),
    "great_gift": ("You gave {whom} a great deal.", "You gave a great deal."),
    "kept_promise": ("You kept your word to {whom}.", "You kept your word."),
    "broke_promise": ("You broke your word to {whom}.", "You broke your word."),
    "companion_story": ("You saw {whom}'s own story through.", "You saw a companion's own story through."),
    "informed": ("You informed on {whom}, who had let you in.", "You informed on people who had let you in."),
}


def held(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The words that hold, each ``{"word", "acts": [{"text", "when"}]}``, the acts weightiest first; before them the
    world's own word, where its author wrote a scale (``ways.label``: with its two ``ends``, and no acts)."""
    from app.apps.rpg.rules.conduct.ways import label

    own = label(simulation)
    part = _book.part_of(_sections.conduct_of(simulation))
    return [*([own] if own else [])] + [
            {"word": _book.word(scale, level),
             "acts": [_act(simulation, row) for row in part["acts"][scale]["up" if level > 0 else "down"]]}
            for scale in _book.SCALES if (level := part["words"][scale])]


def card(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """*Your character* on the hero's sheet: ``{"words", "since"}``, or {} with the setting Off."""
    from app.apps.rpg.rules.settings import your_character

    if not your_character(simulation):
        return {}
    since = _book.part_of(_sections.conduct_of(simulation))["since"]
    return {"words": held(simulation), "since": f"day {since + 1}"}


def line(before: Mapping[str, Any], after: Mapping[str, Any]) -> str:
    """What the turn's screen says of a word gained or lost between the two; "" when none was."""
    from app.apps.rpg.rules.settings import your_character

    if not your_character(after):
        return ""
    was, now = (_book.part_of(_sections.conduct_of(one))["words"] for one in (before, after))
    changed = [scale for scale in _book.SCALES if was[scale] != now[scale]]
    gained = [_book.word(scale, now[scale]) for scale in changed if now[scale]]
    lost = [_book.word(scale, was[scale]) for scale in changed if not now[scale]]
    said = [", ".join(gained)] if gained else []
    if lost:
        said.append(f"{'no' if not gained else 'No'} longer {', '.join(lost)}")
    return f"Your character: {'. '.join(said)}." if said else ""


def page(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The last page of a campaign that has ended: the words that hold, as on the card; [] with the setting Off."""
    return _d(card(simulation)).get("words") or []


def _act(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, str]:
    from app.apps.rpg.rules.dialogue.asks import person_name

    named, unnamed = DEEDS[_s(row.get("kind"))]
    whom = person_name(simulation, _s(row.get("whom"))) if _s(row.get("whom")) else ""
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    place = _s(_d(places.get(_s(row.get("place")))).get("name"))
    day = f"day {int(row.get('day') or 0) + 1}"
    return {"text": named.format(whom=whom) if whom else unnamed, "when": f"{place}, {day}" if place else day}


__all__ = ["DEEDS", "card", "held", "line", "page"]
