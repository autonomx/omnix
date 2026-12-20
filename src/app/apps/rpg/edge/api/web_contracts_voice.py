"""What the RPG web client reads from the voice routes (EV-13); see ``web_contracts``."""
from __future__ import annotations

from typing_extensions import NotRequired, Required, TypedDict


class RpgVoiceCastEntry(TypedDict, total=False):
    """The narrator or a person who speaks, and their voice (EV-13)."""

    speaker_id: Required[str]
    name: Required[str]
    voice_id: NotRequired[str]
    voice_revision: NotRequired[str]
    chosen_by: NotRequired[str]


class RpgCastableVoice(TypedDict, total=False):
    """A voice in the library: castable ones may be given automatically; any may be chosen by the player."""

    voice_id: Required[str]
    name: Required[str]
    description: Required[str]
    castable: NotRequired[bool]


class RpgVoiceDesignEntry(TypedDict):
    """Where a speaker's voice designed for the world stands (designed-voices.md): queued, describing, described,
    designing, ready or failed; the line it is cast by, whether the model judged age or gender, and why it failed;
    the directions kept for making it again (Q-161), and whether there is a previous voice to go back to (Q-162)."""

    speaker_id: str
    status: str
    description: str
    inferred: bool
    error: str
    has_voice: bool
    directions: str
    can_go_back: bool


class RpgVoiceDesigns(TypedDict):
    """The world's designed voices: whether the campaign has a world to keep them for, whether its people are given
    them as they are met (Q-159), and whether this player may ask for them (``voice:clone``)."""

    available: bool
    automatic: bool
    may_design: bool
    designs: list[RpgVoiceDesignEntry]


class RpgVoiceCastResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    cast: Required[list[RpgVoiceCastEntry]]
    voices: Required[list[RpgCastableVoice]]
    designs: Required[RpgVoiceDesigns]


class RpgSpeechSegment(TypedDict):
    speaker_id: str
    voice_id: str
    sentences: list[str]


class RpgSpeechPlanResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    ready: bool
    segments: Required[list[RpgSpeechSegment]]
