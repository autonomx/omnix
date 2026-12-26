"""What music a world may carry, and whether its bundle holds what it names (docs/rpg/design/music.md, 3). Pure.

The world's metadata names each piece by its asset. A bundle comes from somebody else, so its pieces may name only the
MP3s that are in it: never one of the installer's own songs, and nothing without a piece that plays it.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.places.music import CUES

MUSIC_KEY = "music"  # in the world's metadata
MUSIC_TYPE, MUSIC_MIME, MUSIC_EXTENSION = "music", "audio/mpeg", ".mp3"
MOST_OF_A_CUE = 3
MOST_PIECES = 16
LONGEST_SECONDS = 240
MOST_BYTES = 64 * 1024 * 1024  # together; a file that two moments share counts once
_TEXTS = {"id": 80, "title": 200, "asset_id": 300, "made_with": 300}


def pieces_of(metadata: Any) -> list[dict[str, Any]]:
    """The pieces a world's metadata names, as far as they can be read."""
    return [piece for piece in map(_d, _l(_d(_d(metadata).get(MUSIC_KEY)).get("pieces")))
            if piece.get("cue") in CUES and _s(piece.get("id")) and _s(piece.get("asset_id"))]


def without_asked(metadata: Mapping[str, Any]) -> dict[str, Any]:
    """The metadata as a bundle carries it: not what its author still has the Music Studio making."""
    music = _d(metadata.get(MUSIC_KEY))
    if "asked" not in music:
        return dict(metadata)
    kept = {key: value for key, value in music.items() if key != "asked"}
    rest = {key: value for key, value in metadata.items() if key != MUSIC_KEY}
    return {**rest, MUSIC_KEY: kept} if kept.get("pieces") else rest


def uses_music(data: Any) -> bool:
    """Whether an exported world carries music, for the version of its bundle: an older install refuses the sound."""
    return bool(pieces_of(_d(_d(data).get("world")).get("metadata")))


def is_mp3(content: bytes) -> bool:
    """Its first bytes: a tag, or a frame of MPEG layer III."""
    return content[:3] == b"ID3" or len(content) > 1 and content[0] == 0xFF and content[1] & 0xE6 == 0xE2


def total_bytes(pieces: Iterable[Mapping[str, Any]]) -> int:
    return sum({_s(piece.get("asset_id")): int(piece.get("bytes") or 0) for piece in pieces}.values())


def limits_problem(pieces: list[dict[str, Any]]) -> str:
    """Why a world can't have these pieces: ``cue_full``, ``world_full`` or ``too_large``; empty when it can."""
    if any(count > MOST_OF_A_CUE for count in Counter(piece["cue"] for piece in pieces).values()):
        return "cue_full"
    if len(pieces) > MOST_PIECES:
        return "world_full"
    return "too_large" if total_bytes(pieces) > MOST_BYTES else ""


def _well_formed(piece: Any) -> bool:
    seconds, size = _d(piece).get("seconds"), _d(piece).get("bytes")
    return (isinstance(piece, Mapping) and set(piece) == {"cue", "seconds", "bytes", *_TEXTS} and piece["cue"] in CUES
            and all(isinstance(piece[key], str) and len(piece[key]) <= most for key, most in _TEXTS.items())
            and bool(piece["id"]) and bool(piece["asset_id"])
            and isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and 0 < seconds <= LONGEST_SECONDS + 1
            and isinstance(size, int) and not isinstance(size, bool) and size > 0)


def bundle_problem(metadata: Any, sounds: Mapping[str, bytes]) -> str:
    """Why a bundle's music is refused, from its world's metadata and its sounds by asset; empty when it is right."""
    named = _d(metadata).get(MUSIC_KEY)
    if named is None:
        return "sound_without_a_piece" if sounds else ""
    if not isinstance(named, Mapping) or set(named) != {"pieces"} or not isinstance(named["pieces"], list):
        return "unreadable"
    pieces = named["pieces"]
    if not all(_well_formed(piece) for piece in pieces) or len({piece["id"] for piece in pieces}) != len(pieces):
        return "unreadable"
    assets = {piece["asset_id"] for piece in pieces}
    if assets - set(sounds):
        return "sound_missing"
    if set(sounds) - assets:
        return "sound_without_a_piece"
    if any(piece["bytes"] != len(sounds[piece["asset_id"]]) for piece in pieces):
        return "unreadable"
    if not all(map(is_mp3, sounds.values())):
        return "not_mp3"
    return limits_problem(pieces)


__all__ = ["LONGEST_SECONDS", "MOST_BYTES", "MOST_OF_A_CUE", "MOST_PIECES", "MUSIC_EXTENSION", "MUSIC_KEY", "MUSIC_MIME",
           "MUSIC_TYPE", "bundle_problem", "is_mp3", "limits_problem", "pieces_of", "total_bytes", "uses_music",
           "without_asked"]
