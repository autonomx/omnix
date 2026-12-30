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
    advanced: bool  # a tuning row, shown in its group's Advanced part
    hint: str  # what an advanced row's choices count
    while_on: str  # the settings this one only matters beside, by a space: hidden while every one is off or hidden
    options: list[RpgSettingOption]


class RpgSettingsPresetOption(TypedDict):
    value: str
    label: str
    settings: dict[str, str]  # every one of the preset's rows, at this choice's value
    refused: str  # why the campaign would refuse it (a hardcore one's settings only get harder); empty: it would not


class RpgSettingsPreset(TypedDict):
    """One control over several of its group's settings; ``value`` is ``custom`` when they hold no choice's values."""

    key: str
    label: str
    description: str
    value: str
    rows: list[str]
    options: list[RpgSettingsPresetOption]


class RpgSettingsGroup(TypedDict):
    id: str
    label: str
    presets: list[RpgSettingsPreset]
    settings: list[RpgSetting]


class RpgSettingsResponse(TypedDict, total=False):
    """The campaign's settings (docs/rpg/design/settings.md), by group; a hardcore campaign's only get harder."""

    ok: Required[bool]
    session_id: Required[str]
    hardcore: Required[bool]
    groups: Required[list[RpgSettingsGroup]]
