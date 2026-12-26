"""Teaching ACE-Step the owner's own style, inside the engine's process.

ACE-Step's own trainer does the work: it reads each song into numbers, then changes a small addition to the model (a
LoRA), never the model itself. The service may end this process at any moment, so what was reached is saved every few
rounds, and the next start goes on from there.
"""
from __future__ import annotations

import json
import logging
import shutil
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.platform.music.contracts import SAMPLE_RATE, TeachingRun

from .ace_step_engine import LOAD_RAM_GB, failed, straight_to_the_card
from .engine_child import Progress, RunFailed
from .styles import STYLE_FILES
from .working_set import held_to

logger = logging.getLogger(__name__)

RANK = 64
ALPHA = 128
# With ACE-Step's own 1e-4 and four songs a step, a style learned from a few songs was hardly heard.
LEARNING_RATE = 3e-4
SONGS_A_STEP = 1
LONGEST_SECONDS = 240.0
# The share of the work that reading the songs is, for the progress bar.
READING_SHARE = 0.1
# A stop loses less than this many rounds.
SAVE_EVERY = 5
_SAVED = "training_state.pt"


def newest_saved(folder: Path) -> Path | None:
    """The last whole saved state. A process ended while it was saving leaves one without its last file."""
    saved = [path for path in folder.glob("epoch_*") if (path / "training_state.safetensors").is_file()]
    return max(saved, key=lambda path: int(path.name.split("_")[1]), default=None)


def drop_older(folder: Path) -> None:
    """Keep the two newest: the one being written may turn out to be half of one."""
    saved = sorted(folder.glob("epoch_*"), key=lambda path: int(path.name.split("_")[1]))
    for path in saved[:-2]:
        shutil.rmtree(path, ignore_errors=True)


def go_on_from(trainer: Any, saved: str, optimizer: Any, scheduler: Any) -> Iterator[Any]:
    """In place of ACE-Step's own function, which looks for names PEFT doesn't write and so goes on from nothing."""
    import torch
    from acestep.training_v2.ui import TrainingUpdate
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file

    decoder = trainer.module.model.decoder
    decoder = getattr(decoder, "_forward_module", decoder)
    left = set_peft_model_state_dict(decoder, load_file(str(Path(saved) / "adapter_model.safetensors")))
    if left.unexpected_keys:
        raise RuntimeError(f"the saved style doesn't fit the model: {left.unexpected_keys[:3]}")
    state = torch.load(Path(saved) / _SAVED, map_location=trainer.module.device, weights_only=True)
    optimizer.load_state_dict(state["optimizer_state_dict"])
    scheduler.load_state_dict(state["scheduler_state_dict"])
    yield TrainingUpdate(0, 0.0, f"goes on after round {state['epoch']}", kind="info")
    return state["epoch"], state["global_step"]


@contextmanager
def omnix_ways(work: Path) -> Iterator[None]:
    """ACE-Step's trainer reads files only below one folder, and its way of going on is replaced."""
    from acestep.training import path_safety
    from acestep.training_v2 import trainer_helpers

    root, resume = path_safety.get_safe_root(), trainer_helpers.resume_checkpoint
    path_safety.set_safe_root(str(work))
    trainer_helpers.resume_checkpoint = go_on_from
    try:
        yield
    finally:
        path_safety.set_safe_root(root)
        trainer_helpers.resume_checkpoint = resume


def songs_file(work: Path, songs: list[Mapping[str, Any]]) -> Path:
    path = work / "songs.json"
    path.write_text(json.dumps({"metadata": {}, "samples": songs}, ensure_ascii=False), encoding="utf-8")
    return path


def read_songs(options: Mapping[str, Any], work: Path, songs: list[Mapping[str, Any]], progress: Progress) -> None:
    """Every song as the numbers the trainer reads. A song that was read before is left as it is."""
    from acestep.training_v2.preprocess import preprocess_audio_files

    def tell(done: int, total: int, what: str) -> None:
        second = 0.5 if "[Pass 2]" in what else 0.0
        progress("reading", READING_SHARE * (second + done / max(1, total) / 2))

    result = preprocess_audio_files(
        None, str(work / "tensors"), options["core"], variant=options["dit"], max_duration=LONGEST_SECONDS,
        dataset_json=str(songs_file(work, songs)), device="cuda", precision="bf16", progress_callback=tell)
    missing = [song for song in songs if not (work / "tensors" / (Path(song["audio_path"]).stem + ".pt")).is_file()]
    if missing:
        raise failed(f"{len(missing)} of {result['total']} songs couldn't be read", "songs_unreadable")


def songs_of(run: TeachingRun, sounds: list[Path]) -> list[dict[str, Any]]:
    """The recordings as ACE-Step's list of songs. What isn't known is left out, not guessed."""
    songs = []
    for song, sound in zip(run.songs, sounds, strict=True):
        known = {"bpm": round(song.tempo) if song.tempo else None, "keyscale": song.musical_key,
                 "timesignature": song.time_signature}
        songs.append({
            "audio_path": str(sound), "caption": song.caption, "lyrics": song.lyrics or "[Instrumental]",
            "is_instrumental": not song.lyrics, "language": song.language or "unknown",
            "duration": round(song.length_samples / SAMPLE_RATE), **{name: value for name, value in known.items() if value},
        })
    return songs


def learn(engine: str, options: Mapping[str, Any], run: TeachingRun, sounds: list[Path], work: Path, target: Path,
          progress: Progress) -> dict[str, Any]:
    """One lesson as the service asks for it."""
    train(options, songs_of(run, sounds), run.rounds, SAVE_EVERY, run.seed, work, target, progress)
    return {"id": engine, "weights": options.get("versions", {}), "rounds": run.rounds, "songs": len(run.songs),
            "rank": RANK}


def train(options: Mapping[str, Any], songs: list[Mapping[str, Any]], rounds: int, save_every: int, seed: int,
          work: Path, target: Path, progress: Progress, seen: Callable[[Any], None] = lambda update: None) -> None:
    """Teach the model from ``songs`` and leave the style's two files in ``target``."""
    sys.path.insert(0, options["code"])
    import torch

    limit = float(options.get("gpu_limit_gb") or 0)
    if limit:
        total = torch.cuda.get_device_properties(0).total_memory / 1024 ** 3
        torch.cuda.set_per_process_memory_fraction(min(1.0, limit / total))
    work.mkdir(parents=True, exist_ok=True)
    try:
        with omnix_ways(work), straight_to_the_card(torch), held_to(LOAD_RAM_GB):
            read_songs(options, work, songs, progress)
            _train(torch, options, rounds, save_every, seed, work, progress, seen)
    except RunFailed:
        raise
    except Exception as exc:
        raise failed(f"{type(exc).__name__}: {exc}", "training_failed") from exc
    target.mkdir(parents=True, exist_ok=True)
    for name in STYLE_FILES:
        shutil.copyfile(work / "result" / "final" / name, target / name)


def _train(torch: Any, options: Mapping[str, Any], rounds: int, save_every: int, seed: int, work: Path,
           progress: Progress, seen: Callable[[Any], None]) -> None:
    from acestep.training_v2.configs import LoRAConfigV2, TrainingConfigV2
    from acestep.training_v2.model_loader import load_decoder_for_training, read_model_config
    from acestep.training_v2.trainer_fixed import FixedLoRATrainer

    progress("loading", READING_SHARE)
    known = read_model_config(options["core"], options["dit"])
    result = work / "result"
    saved = newest_saved(result / "checkpoints")
    config = TrainingConfigV2(
        learning_rate=LEARNING_RATE, batch_size=1, gradient_accumulation_steps=SONGS_A_STEP, max_epochs=rounds,
        save_every_n_epochs=save_every, seed=seed, output_dir=str(result), num_workers=0, persistent_workers=False,
        gradient_checkpointing=True, model_variant=options["dit"], checkpoint_dir=options["core"],
        dataset_dir=str(work / "tensors"), device="cuda", precision="bf16",
        resume_from=str(saved) if saved else None, log_every=1, log_heavy_every=10 ** 9,
        timestep_mu=known.get("timestep_mu", -0.4), timestep_sigma=known.get("timestep_sigma", 1.0),
        data_proportion=known.get("data_proportion", 0.5),
    )
    model = load_decoder_for_training(options["core"], options["dit"], "cuda", "bf16")
    trainer = FixedLoRATrainer(model, LoRAConfigV2(r=RANK, alpha=ALPHA, dropout=0.1), config)
    for update in trainer.train():
        seen(update)
        if update.kind == "fail":
            raise failed(update.msg, "training_failed")
        if update.kind == "warn":
            logger.warning("ACE-Step's trainer: %s", update.msg)
        if update.kind == "checkpoint":
            drop_older(result / "checkpoints")
        if update.kind == "epoch":
            progress("training", READING_SHARE + (1 - READING_SHARE) * update.epoch / rounds)
