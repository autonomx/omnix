"""Where an engine's code and weights are, and whether they are all there.

The files come from the model catalog (``src/app/models/catalog.json``, kind ``music``): installed from the Models tool
under ``resources/models/music``, or in the desktop app's model store. An engine is never started with a file missing,
because ACE-Step would then try to download it by itself.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config.env import env_int
from app.config.launcher import load_launcher_config
from app.models import catalog
from app.models.local import installed_snapshot
from app.platform.music.engines import ENGINES
from app.runtime.paths import repo_root, resources_models_root

CODE = "ace-step-code"
CORE = "ace-step-1.5"
XL_TURBO = "ace-step-1.5-xl-turbo"
FLASH_CODE = "ace-music-v1-flash-code"
FLASH = "ace-music-v1-flash"


# What sings a song again in another voice: its code, its model, the reader of pitches and the model that hears words.
SINGER = ("soulx-singer-code", "soulx-singer-svc", "soulx-singer-pitch", "soulx-singer-whisper")


@dataclass(frozen=True)
class EngineParts:
    """The catalogued models an engine is made of; ``dit`` names the diffusion model's folder inside its model, and
    ``python`` the launcher's name for an environment of its own."""

    models: tuple[str, ...]
    dit_model: str = ""
    dit: str = ""
    python: str = ""


PARTS: dict[str, EngineParts] = {
    "fake": EngineParts(()),
    "ace-step-1.5-turbo": EngineParts((CODE, CORE), CORE, "acestep-v15-turbo"),
    "ace-step-1.5-xl-turbo": EngineParts((CODE, CORE, XL_TURBO), XL_TURBO),
    "ace-music-v1-flash": EngineParts((FLASH_CODE, FLASH), python="music-flash"),
}


def model_folder(model_id: str) -> Path:
    entry = catalog.load().model(model_id)
    return installed_snapshot(model_id) or resources_models_root() / entry.kind / entry.folder_name


def interpreter(engine: str) -> str:
    """The Python an engine's process runs in; empty for the service's own."""
    role = PARTS[engine].python
    return load_launcher_config(repo_root()).python(role) if role else ""


def missing_files(engine: str) -> list[str]:
    """The catalogued files that aren't there or have another size. Their digests were checked at the installation."""
    return _missing(PARTS[engine].models)


def _missing(models: tuple[str, ...]) -> list[str]:
    known = catalog.load()
    missing = []
    for model_id in models:
        folder = model_folder(model_id)
        for file in known.model(model_id).files:
            path = folder / file.path
            if not path.is_file() or path.stat().st_size != file.size:
                missing.append(f"{model_id}/{file.path}")
    return missing


def what_is_missing(engine: str) -> str:
    """For the owner; empty when the engine can be loaded."""
    missing = missing_files(engine)
    if not missing:
        python = interpreter(engine)
        if python and not Path(python).is_file():
            return f"{ENGINES[engine].label} has no Python environment yet. Run the setup with OMNIX_SETUP_MUSIC_FLASH=1."
        return ""
    return f"{ENGINES[engine].label} isn't installed completely ({len(missing)} files are missing). Install it in Models."


def singer_missing() -> str:
    """For the owner; empty when a song can be sung by somebody else."""
    missing = _missing(SINGER)
    return f"The model that changes singers isn't installed completely ({len(missing)} files are missing). Install it " \
           "in Models." if missing else ""


def singer_options() -> dict[str, Any]:
    code, model, pitch, whisper = (model_folder(model_id) for model_id in SINGER)
    known = catalog.load()
    return {
        "code": str(code), "weights": str(model / "model-svc.pt"), "pitch": str(pitch / "rmvpe" / "rmvpe.pt"),
        "whisper": str(whisper), "versions": {model_id: known.model(model_id).revision for model_id in SINGER},
    }


def load_options(engine: str) -> dict[str, Any]:
    if engine == "fake":
        return {
            "load_seconds": env_int("OMNIX_MUSIC_FAKE_LOAD_SECONDS", 0, minimum=0),
            "make_seconds": env_int("OMNIX_MUSIC_FAKE_SECONDS", 0, minimum=0),
        }
    parts, known = PARTS[engine], catalog.load()
    versions = {model_id: known.model(model_id).revision for model_id in parts.models}
    if engine == FLASH:
        return {"code": str(model_folder(FLASH_CODE)), "models": str(model_folder(FLASH)), "versions": versions}
    dit = model_folder(parts.dit_model)
    return {
        "code": str(model_folder(CODE)), "core": str(model_folder(CORE)), "dit": str(dit / parts.dit if parts.dit else dit),
        "timing": ENGINES[engine].timing,
        "versions": versions,
    }
