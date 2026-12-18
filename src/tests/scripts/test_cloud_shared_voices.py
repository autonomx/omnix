from __future__ import annotations

import json

import pytest

from scripts import cloud_shared_voices


def test_only_castable_designed_voices_are_staged(tmp_path) -> None:
    source, target = tmp_path / "library", tmp_path / "staged"
    source.mkdir()
    casting = {"schema_version": 1, "voices": {
        "Designed-One": {"castable": True, "source": "designed"},
        "Owner": {"castable": True, "source": "cloned"},
        "Unlisted-Design": {"castable": False, "source": "designed"},
    }}
    (source / "casting.json").write_text(json.dumps(casting), encoding="utf-8")
    for name in ("Designed-One.wav", "Designed-One.json", "Owner.wav", "Unlisted-Design.wav", "Someone Real.mp3"):
        (source / name).write_bytes(b"x")

    assert cloud_shared_voices.stage(source, target) == ["Designed-One.json", "Designed-One.wav"]
    assert sorted(path.name for path in target.iterdir()) == ["Designed-One.json", "Designed-One.wav", "casting.json"]
    staged = json.loads((target / "casting.json").read_text(encoding="utf-8"))
    assert list(staged["voices"]) == ["Designed-One"] and staged["schema_version"] == 1
    with pytest.raises(SystemExit):
        cloud_shared_voices.stage(source, target)
