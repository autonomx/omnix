"""What the RPG web client reads from the settings route (docs/rpg/design/settings.md); see ``web_contracts``."""
from __future__ import annotations

from typing_extensions import Required, TypedDict


class RpgSettingOption(TypedDict):
    value: str
    label: str


class RpgSetting(TypedDict):
    key: str
    label: str
    description: str
    value: str
    default: str
    harder: int  # 1: a larger choice is harder; -1: a smaller one is; 0: neither
    options: list[RpgSettingOption]


class RpgSettingsGroup(TypedDict):
    id: str
    label: str
    settings: list[RpgSetting]


class RpgSettingsResponse(TypedDict, total=False):
    """The campaign's settings (docs/rpg/design/settings.md), by group; a hardcore campaign's only get harder."""

    ok: Required[bool]
    session_id: Required[str]
    hardcore: Required[bool]
    groups: Required[list[RpgSettingsGroup]]
