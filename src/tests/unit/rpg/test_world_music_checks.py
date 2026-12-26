"""What a world's music may be (docs/rpg/design/music.md, 3): its limits, and what a shared world's is refused for."""
from __future__ import annotations

import pytest

from app.apps.rpg.genesis.worlds import music_checks as checks
from app.apps.rpg.genesis.worlds.world_bundle import (
    WorldBundleAsset,
    build_world_bundle_archive,
    parse_world_bundle_archive,
    sha256_hex,
)
from tests.rpg.response_generation.test_rpg_world_bundle import _payload

SOUND = b"ID3" + bytes(97)


def _piece(number: int = 1, cue: str = "town", **changes) -> dict:
    return {"id": f"piece:{number}", "cue": cue, "title": "Market Day", "asset_id": f"rpg-music:{number}", "seconds": 90.0,
            "bytes": len(SOUND), "made_with": "A model", **changes}


def _music(*pieces: dict, **more) -> dict:
    return {"music": {"pieces": list(pieces), **more}}


def test_limits() -> None:
    three = [_piece(number) for number in range(3)]
    assert checks.limits_problem(three) == ""
    assert checks.limits_problem([*three, _piece(4)]) == "cue_full"
    spread = [_piece(number, cue) for number, cue in enumerate(["town", "inn", "wilds", "deep", "night", "fight"] * 3)]
    assert checks.limits_problem(spread[:16]) == ""
    assert checks.limits_problem(spread) == "world_full"
    half = checks.MOST_BYTES // 2 + 1
    assert checks.limits_problem([_piece(1, bytes=half), _piece(2, bytes=half)]) == "too_large"
    same = [_piece(1, bytes=half, asset_id="a"), _piece(2, "inn", bytes=half, asset_id="a")]
    assert checks.limits_problem(same) == "", "one sound played at two moments counts once"


@pytest.mark.parametrize(("metadata", "sounds", "problem"), [
    ({}, {}, ""),
    ({}, {"x": SOUND}, "sound_without_a_piece"),
    (_music(_piece()), {"rpg-music:1": SOUND}, ""),
    (_music(_piece()), {}, "sound_missing"),
    (_music(_piece()), {"rpg-music:1": SOUND, "x": SOUND}, "sound_without_a_piece"),
    (_music(_piece()), {"rpg-music:1": b"RIFF" + bytes(96)}, "not_mp3"),
    (_music(_piece()), {"rpg-music:1": SOUND + b"!"}, "unreadable"),
    (_music(_piece(), asked={"town": "music:request:1"}), {"rpg-music:1": SOUND}, "unreadable"),
    (_music(_piece(cue="victory")), {"rpg-music:1": SOUND}, "unreadable"),
    (_music(_piece(seconds=900)), {"rpg-music:1": SOUND}, "unreadable"),
    (_music(_piece(seconds=True)), {"rpg-music:1": SOUND}, "unreadable"),
    (_music(_piece(title="x" * 5000)), {"rpg-music:1": SOUND}, "unreadable"),
    (_music(_piece(), _piece()), {"rpg-music:1": SOUND}, "unreadable"),
    ({"music": []}, {}, "unreadable"),
    (_music(*(_piece(n) for n in range(4))), {f"rpg-music:{n}": SOUND for n in range(4)}, "cue_full"),
])
def test_what_a_shared_worlds_music_is_refused_for(metadata: dict, sounds: dict, problem: str) -> None:
    assert checks.bundle_problem(metadata, sounds) == problem


def _archive(metadata: dict, *sounds: tuple[str, bytes], mime: str = "audio/mpeg", kind: str = "music") -> bytes:
    payload = _payload()
    payload.world["metadata"] = {**(payload.world.get("metadata") or {}), **metadata}
    rows = [(WorldBundleAsset(asset_id=asset_id, archive_path=f"assets/{index}.mp3", module="rpg", asset_type=kind,
                              mime_type=mime, byte_size=len(content), checksum_sha256=sha256_hex(content)), content)
            for index, (asset_id, content) in enumerate(sounds)]
    return build_world_bundle_archive(payload, rows, exported_at="2026-12-25T00:00:00+00:00").content


def test_a_world_with_music_needs_version_nine_and_one_without_does_not() -> None:
    parsed = parse_world_bundle_archive(_archive(_music(_piece()), ("rpg-music:1", SOUND)))
    assert parsed.manifest.version == 9
    assert parsed.asset_bytes == {"rpg-music:1": SOUND}
    assert parsed.payload.world["metadata"]["music"]["pieces"] == [_piece()]
    assert parse_world_bundle_archive(_archive({})).manifest.version < 9


def test_a_bundle_whose_music_is_wrong_is_refused() -> None:
    with pytest.raises(ValueError, match="world_bundle_music_invalid:sound_missing"):
        parse_world_bundle_archive(_archive(_music(_piece())))
    with pytest.raises(ValueError, match="world_bundle_music_invalid:not_mp3"):
        parse_world_bundle_archive(_archive(_music(_piece()), ("rpg-music:1", b"MZ" + bytes(98))))
    with pytest.raises(ValueError):
        parse_world_bundle_archive(_archive({}, ("image:1", SOUND), kind="image"))
    with pytest.raises(ValueError):
        parse_world_bundle_archive(_archive({}, ("video:1", SOUND), kind="video"))
