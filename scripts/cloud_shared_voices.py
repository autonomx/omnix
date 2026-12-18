"""Stage the voices a hosted server may share with every account (cloud profile, CH-11).

    python scripts/cloud_shared_voices.py --source resources/voice_clones --target <empty folder>

Copies only the voices ``casting.json`` marks castable and designed, each voice's top-level files
(``<id>.wav``/``.mp3``/``.json``, as the library keeps them), and a ``casting.json`` that lists just those voices.
Nothing else in the library is copied: not the owner's own clones, not clones of real people. Upload the target
folder to the server's ``resources/voice_clones``; the server lists nothing else even if more is there.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


def shared_voice_ids(casting: dict) -> list[str]:
    voices = casting.get("voices") if isinstance(casting, dict) else None
    if not isinstance(voices, dict):
        return []
    return sorted(
        str(voice_id)
        for voice_id, row in voices.items()
        if isinstance(row, dict) and row.get("castable") is True and row.get("source") == "designed"
    )


def stage(source: Path, target: Path) -> list[str]:
    casting = json.loads((source / "casting.json").read_text(encoding="utf-8"))
    ids = shared_voice_ids(casting)
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"{target} is not empty: stage into an empty folder")
    target.mkdir(parents=True, exist_ok=True)
    wanted = {voice_id.casefold() for voice_id in ids}
    copied: list[str] = []
    for path in sorted(source.iterdir()):
        if path.is_file() and path.name != "casting.json" and path.stem.casefold() in wanted:
            shutil.copy2(path, target / path.name)
            copied.append(path.name)
    kept = {key: value for key, value in casting.items() if key != "voices"}
    kept["voices"] = {voice_id: casting["voices"][voice_id] for voice_id in ids}
    (target / "casting.json").write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    args = parser.parse_args(argv)
    copied = stage(args.source, args.target)
    sys.stdout.write(json.dumps({"copied": copied}, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
