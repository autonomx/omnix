"""The base of every state change: a frozen model that takes only the fields it names."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _Change(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
