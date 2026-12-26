"""The engines Omnix knows, so that the limits are known while the music service is off."""
from __future__ import annotations

from app.config.env import env_str

from .contracts import EngineInfo, EngineOperation

ACE_LANGUAGES = (
    "en", "zh", "ja", "ko", "es", "fr", "de", "it", "pt", "ru", "ar", "hi", "nl", "pl", "sv", "tr", "uk", "vi",
    "th", "id", "el", "he", "cs", "ro", "hu", "da", "fi", "no",
)
_ACE_OPERATIONS: tuple[EngineOperation, ...] = ("create", "redo", "continue", "intro", "cover", "analyze")
_ACE_NOTES = (
    "Licence tag on the repository: MIT",
    "The authors haven't confirmed that this covers the model files and the music you make. "
    "Check before you sell or publish it commercially.",
)
# The longest song the trial made on a 24 GB card (plan, section 10).
ACE_LONGEST_SECONDS = 480

FAKE_ENGINE = "fake"
DEFAULT_ENGINE = "ace-step-1.5-xl-turbo"

ENGINES: dict[str, EngineInfo] = {
    info.id: info for info in (
        EngineInfo(
            id=DEFAULT_ENGINE, label="ACE-Step 1.5 XL", operations=_ACE_OPERATIONS, styles=True, sounds_like=True,
            longest_seconds=ACE_LONGEST_SECONDS, languages=ACE_LANGUAGES,
            licence="MIT", licence_notes=_ACE_NOTES, credit="Music engine: ACE-Step 1.5",
        ),
        EngineInfo(
            id="ace-step-1.5-turbo", label="ACE-Step 1.5 (small)", operations=_ACE_OPERATIONS, styles=True, sounds_like=True,
            longest_seconds=ACE_LONGEST_SECONDS, languages=ACE_LANGUAGES,
            licence="MIT", licence_notes=_ACE_NOTES, credit="Music engine: ACE-Step 1.5",
        ),
        EngineInfo(
            id=FAKE_ENGINE, label="Test tones", operations=(*_ACE_OPERATIONS, "add_track"), styles=True, sounds_like=True,
            longest_seconds=600, timing=True, languages=("en", "de", "fr"),
        ),
    )
}


def longest_seconds(info: EngineInfo) -> int:
    """The longest song. ``OMNIX_MUSIC_LONGEST_SECONDS`` holds what was measured on this machine."""
    raw = env_str("OMNIX_MUSIC_LONGEST_SECONDS", "").strip()
    if not raw.isdigit() or int(raw) < 30:
        return info.longest_seconds
    return int(raw)


def selected_engine() -> EngineInfo:
    """The engine of this installation (``OMNIX_MUSIC_ENGINE``), with its measured longest song."""
    wanted = env_str("OMNIX_MUSIC_ENGINE", "").strip() or DEFAULT_ENGINE
    info = ENGINES.get(wanted, ENGINES[DEFAULT_ENGINE])
    return info.model_copy(update={"longest_seconds": longest_seconds(info)})
