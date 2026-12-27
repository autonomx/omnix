"""ACE-Step 1.5 inside the engine's process: the only file that knows ACE-Step's own functions and settings.

Its code and weights are catalogued files (``engine_files``); nothing is downloaded here. The turbo model makes a song in
eight steps. Two settings are Omnix's choice on purpose: the planner doesn't rewrite the owner's style (its rewrites
lose what was asked for), and an edit's loudness isn't normalised (the join with the kept part would be heard).
"""
from __future__ import annotations

import functools
import gc
import hashlib
import logging
import os
import random
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np

from app.platform.music.audio import write
from app.platform.music.captions import sung_by, whole_sentences
from app.platform.music.contracts import (
    BLOCK_SAMPLES,
    SAMPLE_RATE,
    Description,
    EngineRun,
    LineTime,
    RunResult,
    TeachingRun,
)

from .engine_child import NO_MEMORY, Progress, RunFailed, fresh_folder
from .working_set import held_to

logger = logging.getLogger(__name__)

PLANNER = "acestep-5Hz-lm-1.7B"
STEPS = 8
SHIFT = 3.0
_TASKS = {"create": "text2music", "cover": "cover", "redo": "repaint", "continue": "repaint", "intro": "repaint"}
# What a song or an edit takes beside the weights, in GB (measured); with less left the planner goes first.
WORK_GB = 3.0
# RAM while weights are read: without a limit the pages already copied to the card took 5.4 GB (measured).
LOAD_RAM_GB = 1.5
# A recording is read in pieces of 15 seconds, as ACE-Step does on small cards; its 30 seconds take 2 GB more.
READ_SAMPLES = SAMPLE_RATE * 15
# How long its own description of a recording may be: as long as a style that is typed.
DESCRIBED = 512
# The planner reports up to a half; the music itself starts just after it.
_PLANNING_SHARE = 0.5
_TEACHING = {
    "songs_unreadable": "ACE-Step couldn't read all of the recordings.",
    "training_failed": "ACE-Step couldn't learn this style. The music service's log says why.",
}


def failed(message: str, code: str = "engine_failed") -> RunFailed:
    """The reason in ACE-Step's words stays in the log; the owner reads ours."""
    logger.error("ACE-Step: %s", message)
    if NO_MEMORY.search(message):
        if code in _TEACHING:
            return RunFailed("out_of_memory", "There wasn't enough memory to learn the style.")
        return RunFailed("out_of_memory", "There wasn't enough memory for this song. Try a shorter one.")
    return RunFailed(code, {
        "load_failed": "ACE-Step couldn't be loaded. The music service's log says why.",
        "analyze_failed": "ACE-Step couldn't make out this recording.",
        "style_unreadable": "ACE-Step couldn't put on this style.",
        **_TEACHING,
    }.get(code, "ACE-Step couldn't make this take."))


def settings(run: EngineRun, source: Path | None, reference: Path | None = None) -> dict[str, Any]:
    """A run as ACE-Step's ``GenerationParams``."""
    if run.operation not in _TASKS:
        raise RunFailed("not_supported", "ACE-Step can't do this.")
    values: dict[str, Any] = {
        "task_type": _TASKS[run.operation], "caption": run.style,
        "lyrics": "[Instrumental]" if run.instrumental else run.lyrics, "instrumental": run.instrumental,
        "vocal_language": run.language or "unknown", "bpm": round(run.tempo) if run.tempo else None,
        "keyscale": run.musical_key, "timesignature": run.time_signature,
        "duration": run.length_samples / SAMPLE_RATE, "inference_steps": STEPS, "shift": SHIFT, "seed": run.seed,
        # The planner writes out the song's sound first, and knows nothing of a learned style: with it the style is
        # hardly heard. A song like a recording keeps it, because without it such a song may lose its words.
        "thinking": run.operation == "create" and not run.trained_style, "use_cot_metas": True, "use_cot_caption": False,
        "use_cot_language": False,
    }
    if run.sounds_like:
        if reference is None:
            raise RunFailed("no_reference", "The recording to sound like is missing.")
        values["reference_audio"] = str(reference)
    if run.operation == "create":
        return values
    if source is None:
        raise RunFailed("no_source", "The song to change is missing.")
    values["src_audio"] = str(source)
    if run.operation == "cover":
        return {**values, "audio_cover_strength": run.cover_strength}
    return {
        **values, "repainting_start": run.working_start / SAMPLE_RATE, "repainting_end": run.working_end / SAMPLE_RATE,
        "chunk_mask_mode": "explicit", "repaint_mode": "balanced", "enable_normalization": False,
        # inference.py's comment says 1.0 keeps the most; the handler that uses it makes 1.0 the biggest change.
        "repaint_strength": run.difference,
    }


def as_samples(tensor: Any, length: int | None) -> np.ndarray[Any, np.dtype[np.int32]]:
    """ACE-Step's sound (channels, samples) as Omnix's 24-bit samples: whole blocks, or exactly ``length``."""
    values = np.asarray(tensor.detach().cpu().float().numpy(), dtype=np.float64)
    if values.ndim != 2 or values.shape[0] not in (1, 2) or not np.isfinite(values).all():
        raise failed(f"the sound has the shape {values.shape} or holds values that aren't numbers")
    values = np.repeat(values, 2, axis=0).T if values.shape[0] == 1 else values.T
    wanted = len(values) // BLOCK_SAMPLES * BLOCK_SAMPLES if length is None else length
    # An edit's sound may end a few samples early or late; the join reads it by position.
    values = np.pad(values[:wanted], ((0, max(0, wanted - len(values))), (0, 0)))
    whole = np.clip(np.rint(values * 2 ** 23), -(2 ** 23), 2 ** 23 - 1).astype(np.int32)
    return np.asarray(whole << 8, dtype=np.int32)


def line_times(lyrics: str, sentences: list[Any]) -> list[LineTime]:
    """The engine's sentence times as lines of the text that was sent, in order; a line it didn't find is left out."""
    lines = [line.strip() for line in lyrics.split("\n") if line.strip() and not line.lstrip().startswith("[")]
    times: list[LineTime] = []
    index = 0
    for sentence in sentences:
        text = str(sentence.text).strip()
        found = next((at for at in range(index, len(lines)) if lines[at] == text), None)
        if found is None:
            continue
        times.append(LineTime(
            index=found, start_sample=round(sentence.start * SAMPLE_RATE), end_sample=round(sentence.end * SAMPLE_RATE),
            confidence=float(sentence.confidence),
        ))
        index = found + 1
    return times


def _tempo(value: Any) -> float | None:
    try:
        return float(value) or None
    except (TypeError, ValueError):
        return None


def _known(value: Any) -> str:
    text = str(value or "").strip()
    return "" if text.lower() in ("n/a", "none", "unknown") else text


@contextmanager
def straight_to_the_card(torch: Any) -> Iterator[None]:
    """Read the weights onto the GPU in the format they run in.

    ACE-Step reads the planner and the text encoder into RAM at four bytes a value, and every part into RAM before the
    GPU. That took 19 GB of commit for the small model, and the large one would not have fitted at all.
    """
    from transformers import AutoModel, AutoModelForCausalLM

    def patched(kind: Any) -> Any:
        original = kind.from_pretrained

        def from_pretrained(_cls: Any, *args: Any, **options: Any) -> Any:
            if "dtype" not in options and "torch_dtype" not in options:
                options["dtype"] = torch.bfloat16
            return original(*args, **{"device_map": {"": "cuda:0"}, **options})
        return classmethod(from_pretrained)

    kinds = (AutoModel, AutoModelForCausalLM)
    for kind in kinds:
        kind.from_pretrained = patched(kind)
    try:
        yield
    finally:
        for kind in kinds:
            del kind.from_pretrained


class AceStepEngine:
    def __init__(self, name: str) -> None:
        self.name = name
        self.timing = False
        self.worn: Path | None = None
        # The last recording it described, for the other takes of the same song.
        self.described: tuple[str, RunResult] | None = None

    def load(self, options: dict[str, Any]) -> dict[str, Any]:
        os.environ.update({
            "ACESTEP_CHECKPOINTS_DIR": options["core"], "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
            # Where it keeps its own estimates; nothing of Omnix's is written there.
            "ACESTEP_PROJECT_ROOT": str(fresh_folder()),
        })
        self.timing = bool(options.get("timing"))
        sys.path.insert(0, options["code"])
        try:
            self._load(options)
        except RunFailed:
            raise
        except Exception as exc:
            raise failed(f"{type(exc).__name__}: {exc}", "load_failed") from exc
        self.identity = {
            "id": self.name, "weights": options.get("versions", {}), "steps": STEPS, "shift": SHIFT,
        }
        return self.identity

    def _load(self, options: Mapping[str, Any]) -> None:
        import torch
        from acestep import inference
        from acestep.handler import AceStepHandler
        from acestep.llm_inference import LLMHandler

        self.torch, self.inference = torch, inference
        limit = float(options.get("gpu_limit_gb") or 0)
        if limit:
            total = torch.cuda.get_device_properties(0).total_memory / 1024 ** 3
            torch.cuda.set_per_process_memory_fraction(min(1.0, limit / total))
        self.dit, self.planner = AceStepHandler(), LLMHandler()
        with straight_to_the_card(torch), held_to(LOAD_RAM_GB):
            status, ok = self.dit.initialize_service(
                os.environ["ACESTEP_PROJECT_ROOT"], options["dit"], device="cuda", use_flash_attention=False,
                compile_model=False, offload_to_cpu=False, offload_dit_to_cpu=False)
            if not ok:
                raise failed(str(status), "load_failed")
        self.core, self.limit = str(options["core"]), limit
        self._load_planner()
        self._wrap_the_sound()

    def _wrap_the_sound(self) -> None:
        """Room is made before every sound, and a recording is read in small pieces."""
        make, read = self.dit.generate_music, self.dit.tiled_encode

        # ACE-Step looks at the function's own arguments to choose what it passes.
        @functools.wraps(make)
        def make_with_room(*args: Any, **values: Any) -> Any:
            self._make_room()
            return make(*args, **values)

        @functools.wraps(read)
        def read_in_pieces(audio: Any, chunk_size: int | None = None, **values: Any) -> Any:
            return read(audio, chunk_size=chunk_size or READ_SAMPLES, **values)

        self.dit.generate_music, self.dit.tiled_encode = make_with_room, read_in_pieces

    def _load_planner(self) -> None:
        if self.planner.llm_initialized:
            return
        with straight_to_the_card(self.torch), held_to(LOAD_RAM_GB):
            if self.planner.llm_tokenizer is not None and self.planner.constrained_processor is not None:
                ok, status = self.planner._load_pytorch_model(os.path.join(self.core, PLANNER), "cuda")
            else:
                status, ok = self.planner.initialize(self.core, PLANNER, backend="pt", device="cuda")
        if not ok or not self.planner.llm_initialized:
            raise failed(str(status), "load_failed")

    def _make_room(self) -> None:
        """Let the planner's weights go before the sound is made, when both don't fit. The next new song reads them again.

        ACE-Step's own ``unload`` also drops the planner's word list, and that takes 25 of the 28 seconds to read.
        """
        gib = 1024 ** 3
        free, _total = self.torch.cuda.mem_get_info(0)
        held = self.torch.cuda.memory_reserved(0)
        unused = held - self.torch.cuda.memory_allocated(0)
        room = free / gib
        if self.limit:
            room = min(room, self.limit - held / gib)
        if room + unused / gib < WORK_GB:
            self.planner.llm, self.planner.llm_initialized = None, False
            gc.collect()
            self.torch.cuda.empty_cache()

    def _wear(self, style: Path | None) -> None:
        """Put the trained style on the model, or take it off again. ACE-Step's own way keeps a second copy of the
        model in RAM for that; taking the added layers out leaves the model as it was."""
        if style == self.worn:
            return
        from peft import PeftModel

        model = self.dit.model
        if self.worn is not None:
            model.decoder, self.worn = model.decoder.unload(), None
        if style is None:
            return
        plain = model.decoder
        kind = next(plain.parameters()).dtype
        try:
            worn = PeftModel.from_pretrained(plain, str(style), torch_device="cuda")
        except Exception as exc:
            # The model may be half dressed: only a new process is sure to be plain again, and a failure brings one.
            raise failed(f"{type(exc).__name__}: {exc}", "style_unreadable") from exc
        # Only the added layers take the model's own number format: changing all of it would also round the tables the
        # model keeps in a finer one, and they'd stay rounded once the style is off.
        for name, value in worn.named_parameters():
            if "lora_" in name:
                value.data = value.data.to(kind)
        model.decoder, self.worn = worn.eval(), style

    def teach(self, options: dict[str, Any], run: TeachingRun, songs: list[Path], work: Path, target: Path,
              progress: Progress) -> dict[str, Any]:
        from .ace_step_training import learn

        return learn(self.name, options, run, songs, work, target, progress)

    def make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress,
             style: Path | None = None, reference: Path | None = None) -> RunResult:
        try:
            if run.operation != "analyze":
                self._wear(style)
            return self._understand(source, progress) if run.operation == "analyze" else self._make(
                run, source, target, progress, reference)
        except RunFailed:
            raise
        except Exception as exc:
            raise failed(f"{type(exc).__name__}: {exc}") from exc
        finally:
            gc.collect()
            self.torch.cuda.empty_cache()

    def _make(self, run: EngineRun, source: Path | None, target: Path, progress: Progress,
              reference: Path | None = None) -> RunResult:
        heard: Description | None = None
        if run.sounds_like and not run.style.strip():
            run, heard = self._after_the_recording(run, reference, progress)
        values = settings(run, source, reference)
        planned = values["thinking"]
        progress("planning" if planned else "generating", 0.0)
        if planned:
            self._load_planner()

        def tell(share: float, desc: str = "", **_more: Any) -> None:
            stage = "planning" if planned and share <= _PLANNING_SHARE else "decoding" if share >= 0.8 else "generating"
            progress(stage, max(0.0, min(1.0, float(share))))

        # ACE-Step listens to three pieces of the reference, which it picks with Python's own dice.
        random.seed(run.seed)
        params = self.inference.GenerationParams(**values)
        made = self.inference.generate_music(
            self.dit, self.planner, params,
            self.inference.GenerationConfig(batch_size=1, use_random_seed=False, seeds=[run.seed]),
            save_dir=None, progress=tell)
        if made.error == "Invalid reference audio":
            raise RunFailed("reference_unusable", "The recording to sound like is silent or can't be read.")
        if not made.success or not made.audios:
            raise failed(str(made.error or made.status_message))
        sound = made.audios[0]
        if int(sound["sample_rate"]) != SAMPLE_RATE:
            raise failed(f"the sound has {sound['sample_rate']} Hz")
        edit = run.operation in ("redo", "continue", "intro")
        samples = as_samples(sound["tensor"], run.length_samples if edit else None)
        progress("decoding", 1.0)
        write(target, samples)
        extra = made.extra_outputs
        plan = extra.get("lm_metadata") or {}
        return RunResult(
            length_samples=len(samples), style_used=run.style, lyrics=run.lyrics, language=run.language,
            tempo=run.tempo or _tempo(plan.get("bpm")), musical_key=run.musical_key or _known(plan.get("keyscale")),
            time_signature=run.time_signature or _known(plan.get("timesignature")),
            line_times=self._line_times(run, extra, len(samples)) if self.timing else [], heard=heard,
            engine=dict(self.identity),
        )

    def _line_times(self, run: EngineRun, extra: Mapping[str, Any], length: int) -> list[LineTime]:
        """When each line is sung. A take without times is still a take."""
        if run.instrumental or not run.lyrics or extra.get("pred_latents") is None:
            return []
        found = self.dit.get_lyric_timestamp(
            extra["pred_latents"], extra["encoder_hidden_states"], extra["encoder_attention_mask"],
            extra["context_latents"], extra["lyric_token_idss"], total_duration_seconds=length / SAMPLE_RATE,
            vocal_language=run.language or "unknown", inference_steps=STEPS, seed=run.seed)
        if not found.get("success"):
            logger.warning("ACE-Step gave no lyric times: %s", found.get("error"))
            return []
        return line_times(run.lyrics, found["sentence_timestamps"])

    def _after_the_recording(self, run: EngineRun, reference: Path | None,
                             progress: Progress) -> tuple[EngineRun, Description]:
        """The run of a song without a style of its own: the recording leads, in ACE-Step's own description of it. The
        sound alone only colours a song, and with nothing said the model would make up a style. Also what was heard, so
        that the next song needs no new listening."""
        if reference is None:
            raise RunFailed("no_reference", "The recording to sound like is missing.")
        with reference.open("rb") as sound:
            digest = hashlib.file_digest(sound, "sha256").hexdigest()
        if self.described is None or self.described[0] != digest:
            self.described = digest, self._understand(reference, progress)
        heard = self.described[1]
        style = whole_sentences(heard.style_used, DESCRIBED)
        if not style:
            raise failed("no description of the recording", "analyze_failed")
        # What it hears differs from one listening to the next, the singer too: the owner's word counts.
        style = sung_by(style, "" if run.instrumental else run.singer, DESCRIBED)
        cover = run.operation == "cover"
        known = Description(style=" ".join(heard.style_used.split()), tempo=heard.tempo, musical_key=heard.musical_key,
                            time_signature=heard.time_signature)
        return run.model_copy(update={
            "style": style, "tempo": run.tempo or (None if cover else heard.tempo),
            "musical_key": run.musical_key or ("" if cover else heard.musical_key),
            "time_signature": run.time_signature or ("" if cover else heard.time_signature),
        }), known

    def _understand(self, source: Path | None, progress: Progress) -> RunResult:
        if source is None:
            raise RunFailed("no_source", "The recording is missing.")
        progress("listening", 0.1)
        self._make_room()
        codes = self.dit.convert_src_audio_to_codes(str(source))
        if not codes or codes.startswith("❌"):
            raise failed(str(codes), "analyze_failed")
        progress("listening", 0.4)
        self._load_planner()
        heard = self.inference.understand_music(self.planner, codes)
        if not heard.success:
            raise failed(str(heard.error), "analyze_failed")
        # Its words are left out: tried on songs with known words, it invents them, also at a low temperature.
        return RunResult(
            style_used=heard.caption, language=_known(heard.language), tempo=_tempo(heard.bpm),
            musical_key=_known(heard.keyscale), time_signature=_known(heard.timesignature), engine=dict(self.identity),
        )
