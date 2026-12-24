"""Changes in the land: the signs the hero was shown (living-nature.md, section 6)."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from .change_base import _Change


class NatureSignTold(_Change):
    """A region's sign of creatures on the move was shown to the hero on a day: one a day for each region (3.6)."""

    type: Literal["nature_sign_told"] = "nature_sign_told"
    region_id: str = Field(min_length=1)
    day: int = Field(ge=0)
