"""The base of every state change: a frozen model that takes only the fields it names."""
from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict


class _Change(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    if TYPE_CHECKING:
        @property
        def type(self) -> str:
            """The tag each change declares as a ``Literal`` field."""

    harms: ClassVar[bool] = False
    """It acts against a person, so the reducer refuses it for a child or a youth (family.md, section 4, Q-387)."""
    binds_actor: ClassVar[bool] = False
    """Its ``actor`` is bound by a creed or a rite, so no minor may be one (belief-and-culture.md, section 12, Q-482)."""

    def harmed(self) -> list[str]:
        """The people a change with ``harms`` acts against; one that names them elsewhere than in ``npc_id`` says where."""
        return [str(getattr(self, "npc_id", "") or "")] if self.harms else []
