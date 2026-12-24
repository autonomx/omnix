"""A world newborn's name, written off the turn (docs/rpg/design/living-world.md, section 4, Q-458).

The writer reads the parents' names, the settlement, the world's voice and a few of the world's own names sampled by
code (``rules/family/lives.naming_digest``), fenced as world data, and answers with one name. The answer is only a
proposal: family's ``lives.fold_name`` checks it again when the campaign's next turn folds it in.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, labelled_prompt
from app.prompts import prompt_template

PROMPT_VERSION = "3"
TIMEOUT_SECONDS = 30.0
_PROMPT = prompt_template(
    "rpg.lives_name", PROMPT_VERSION,
    "You name a child just born to people of a role-playing game's world. Give one given name that people of this "
    "world would give, in the manner of its EXAMPLES (never one of them, never one in AVOID, never a parent's name), "
    "fitting the world's GENRE and TONE and the newborn's pronouns, where given. Letters only, one or two words, or as NAMING says where the newborn's "
    "people name a child in their own manner (at most three words). Reply with the name only. "
    + WORLD_DATA_RULE + "\nNEWBORN: ",
)


def prompt(digest: Mapping[str, Any], *, reason: str = "") -> str:
    """The writer's prompt: the digest fenced as world data; a refused answer's reason before it."""
    retry = f"YOUR LAST NAME WAS REFUSED: {reason}. Give another.\n" if reason else ""
    return labelled_prompt(_PROMPT, digest, mark="NEWBORN: ", retry=retry)


def read_reply(text: str) -> str:
    """The name in a reply: its first non-empty line, without quotes, markup or a trailing stop."""
    line = next((row.strip() for row in _s(text).splitlines() if row.strip()), "")
    line = line.removeprefix("Name:").removeprefix("NAME:").strip()
    return " ".join(line.strip("*_\"'`.,;:!? “”").split())


__all__ = ["PROMPT_VERSION", "TIMEOUT_SECONDS", "prompt", "read_reply"]
