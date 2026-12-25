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
from app.models import catalog
from app.models.local import installed_snapshot
from app.platform.music.engines import ENGINES
from app.runtime.paths import resources_models_root

CODE = "ace-step-code"
CORE = "ace-step-1.5"
XL_TURBO = "ace-step-1.5-xl-turbo"


@dataclass(frozen=True)
class EngineParts:
    """The catalogued models an engine is made of; ``dit`` names the diffusion model's folder inside its model."""

    models: tuple[str, ...]
    dit_model: str = ""
    dit: str = ""


PARTS: dict[str, EngineParts] = {
    "fake": EngineParts(()),
    "ace-step-1.5-turbo": EngineParts((CODE, CORE), CORE, "acestep-v15-turbo"),
    "ace-step-1.5-xl-turbo": EngineParts((CODE, CORE, XL_TURBO), XL_TURBO),
}


def model_folder(model_id: str) -> Path:
    entry = catalog.load().model(model_id)
    return installed_snapshot(model_id) or resources_models_root() / entry.kind / entry.folder_name


def missing_files(engine: str) -> list[str]:
    """The catalogued files that aren't there or have another size. Their digests were checked at the installation."""
    known = catalog.load()
    missing = []
    for model_id in PARTS[engine].models:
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
        return ""
    return f"{ENGINES[engine].label} isn't installed completely ({len(missing)} files are missing). Install it in Models."


def load_options(engine: str) -> dict[str, Any]:
    if engine == "fake":
        return {
            "load_seconds": env_int("OMNIX_MUSIC_FAKE_LOAD_SECONDS", 0, minimum=0),
            "make_seconds": env_int("OMNIX_MUSIC_FAKE_SECONDS", 0, minimum=0),
        }
    parts, known = PARTS[engine], catalog.load()
    dit = model_folder(parts.dit_model)
    return {
        "code": str(model_folder(CODE)), "core": str(model_folder(CORE)), "dit": str(dit / parts.dit if parts.dit else dit),
        "timing": ENGINES[engine].timing,
        "versions": {model_id: known.model(model_id).revision for model_id in parts.models},
    }
