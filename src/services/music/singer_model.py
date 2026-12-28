"""SoulX-Singer-SVC, the model that sings a recording again in another voice (plan, section 16).

Its code comes from the model catalog as its authors published it. Three things are put in its way here, so that it
runs in the music service's own environment and never asks for anything on the network:

- ``librosa`` and ``omegaconf``, of which it uses one function and one class name;
- its transformer layer, written for an older ``transformers``: only how attention is called is different;
- the folder of the Whisper model, which it would download by name.
"""
from __future__ import annotations

import contextlib
import gc
import sys
import types
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

RATE = 24_000  # what the model hears and sings
FRAME = 480  # samples for each pitch value: fifty a second
_PITCH_RATE = 16_000
# The pitch is read in pieces of this many seconds, each with some of what is beside it, so that a long song needs no
# more memory than a short one. The singer itself sings phrases of up to 30 seconds.
_PIECE, _BESIDE = 60, 2
_STEPS = 32
_CLOSENESS = 3.0
_SEED = 1


def _mel(*, sr: int, n_fft: int, n_mels: int, fmin: float, fmax: float | None = None, htk: bool = False,
         **_more: Any) -> Any:
    """``librosa.filters.mel`` with its usual settings."""
    import torchaudio

    scale = "htk" if htk else "slaney"
    return torchaudio.functional.melscale_fbanks(
        n_fft // 2 + 1, float(fmin), float(fmax or sr / 2), n_mels, sr, norm="slaney", mel_scale=scale).T.numpy()


def _stand_ins() -> None:
    import transformers  # noqa: F401 - it looks for librosa when it is imported, and must not find this one

    librosa, filters = types.ModuleType("librosa"), types.ModuleType("librosa.filters")
    filters.mel = _mel  # type: ignore[attr-defined]
    librosa.filters = filters  # type: ignore[attr-defined]
    omegaconf = types.ModuleType("omegaconf")
    omegaconf.DictConfig = omegaconf.OmegaConf = dict  # type: ignore[attr-defined]
    for name, module in (("librosa", librosa), ("librosa.filters", filters), ("omegaconf", omegaconf)):
        sys.modules.setdefault(name, module)


class _Settings(dict[str, Any]):
    """The model's settings, read as keys or as attributes, as its code does both."""

    def __getattr__(self, name: str) -> Any:
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


def _settings(value: Any) -> Any:
    return _Settings({key: _settings(each) for key, each in value.items()}) if isinstance(value, dict) else value


def _adapt_layers() -> None:
    from soulxsinger.models.modules import llama
    from transformers.models.llama.modeling_llama import LlamaRotaryEmbedding

    layer = llama.LlamaNARDecoderLayer
    build = layer.__init__

    def init(self: Any, config: Any, layer_idx: int) -> None:
        config._attn_implementation = "sdpa"
        build(self, config, layer_idx)
        # A list, so that it is no part of the layer: the model's file knows nothing of it.
        self.places = [LlamaRotaryEmbedding(config)]

    def forward(self: Any, hidden_states: Any, cond_embedding: Any, attention_mask: Any = None,
                position_ids: Any = None, **_more: Any) -> tuple[Any, None]:
        rotary = self.places[0].to(hidden_states.device)
        heard, _weights = self.self_attn(
            hidden_states=self.input_layernorm(hidden_states, cond_embedding=cond_embedding),
            position_embeddings=rotary(hidden_states, position_ids), attention_mask=attention_mask)
        hidden_states = hidden_states + heard
        return (hidden_states
                + self.mlp(self.post_attention_layernorm(hidden_states, cond_embedding=cond_embedding)), None)

    layer.__init__, layer.forward = init, forward


class _From:
    """A ``transformers`` class that reads from one folder, whatever it is asked for."""

    def __init__(self, what: Any, folder: Path) -> None:
        self._what, self._folder = what, str(folder)

    def from_pretrained(self, _name: str) -> Any:
        return self._what.from_pretrained(self._folder, local_files_only=True)


def in_pieces(read: Callable[[Any], Any], heard: Any) -> Any:
    """What ``read`` finds in a sound at ``_PITCH_RATE``, a hundred values a second, as fifty a second."""
    value = _PITCH_RATE // (RATE // FRAME)
    piece, beside, found = _PIECE * _PITCH_RATE, _BESIDE * _PITCH_RATE, []
    for start in range(0, max(1, len(heard)), piece):
        first, last = max(0, start - beside), start + piece >= len(heard)
        values = read(heard[first:start + piece + beside])[::2][(start - first) // value:]
        found.append(values if last else values[:piece // value])
    return np.concatenate(found)


class SingerModel:
    """The pitch reader and the singer: one after the other on the card, or both on it once they are to ``stay``."""

    def __init__(self, code: Path, weights: Path, pitch: Path, whisper: Path, device: str = "cuda") -> None:
        import yaml

        self._weights, self._pitch, self._device = weights, pitch, device
        _stand_ins()
        sys.path.insert(0, str(code))
        from soulxsinger.models.modules import whisper_encoder

        _adapt_layers()
        for name in ("WhisperFeatureExtractor", "WhisperModel"):
            setattr(whisper_encoder, name, _From(getattr(whisper_encoder, name), whisper))
        text = (code / "soulxsinger" / "config" / "soulxsinger.yaml").read_text(encoding="utf-8")
        self._config = _settings(yaml.safe_load(text))
        self._config.model["flow_matching"]["sigma"] = float(self._config.model["flow_matching"]["sigma"])
        self._stays = False
        self._loaded: dict[str, Any] = {}

    def stay(self) -> None:
        """Load both now, and keep them for the songs that follow."""
        self._stays = True
        self._part("reader", self._load_reader)
        self._part("singer", self._load_singer)

    def _part(self, name: str, load: Callable[[], Any]) -> Any:
        if name in self._loaded:
            return self._loaded[name]
        part = load()
        if self._stays:
            self._loaded[name] = part
        return part

    def _load_reader(self) -> Any:
        from preprocess.tools.f0_extraction import RMVPE

        with _data_only():
            return RMVPE(str(self._pitch), False, self._device)

    def _load_singer(self) -> Any:
        import torch
        from soulxsinger.models import soulxsinger_svc

        with _data_only():
            model = soulxsinger_svc.SoulXSingerSVC(self._config)
            state = torch.load(self._weights, map_location="cpu", mmap=True)["state_dict"]
            model.load_state_dict(state, strict=True)
        del state
        model.half()
        model.mel.float()
        return model.eval().to(self._device)

    def _free(self) -> None:
        import torch

        gc.collect()
        if self._device == "cuda":
            torch.cuda.empty_cache()

    def pitches(self, *sounds: Any) -> list[Any]:
        """The sung pitch of each mono sound at ``RATE`` in Hz, fifty a second, 0 where nobody sings."""
        import torch
        import torchaudio

        reader = self._part("reader", self._load_reader)
        found = []
        with torch.no_grad():
            for sound in sounds:
                heard = torchaudio.functional.resample(torch.from_numpy(sound), RATE, _PITCH_RATE)
                values, length = in_pieces(reader.infer_from_audio, heard), len(sound) // FRAME + 1
                found.append(np.pad(values, (0, max(0, length - len(values))))[:length].astype(np.float32))
        del reader
        self._free()
        return found

    def sing(self, song: Any, song_pitch: Any, sample: Any, sample_pitch: Any, *, semitones: int,
             progress: Callable[[float], None]) -> Any:
        """The song's vocal in the sample's voice, mono at ``RATE`` and as long as the vocal."""
        import torch
        from soulxsinger.models import soulxsinger_svc

        soulxsinger_svc.tqdm = _reported(progress)
        model = self._part("singer", self._load_singer)
        torch.manual_seed(_SEED)

        def ready(values: Any) -> Any:
            return torch.as_tensor(values)[None].to(self._device)

        with torch.no_grad():
            new, _shift = model.infer(
                pt_wav=ready(sample), gt_wav=ready(song), pt_f0=ready(sample_pitch), gt_f0=ready(song_pitch),
                auto_shift=False, pitch_shift=semitones, n_steps=_STEPS, cfg=_CLOSENESS, use_fp16=True)
        out = torch.nan_to_num(new.squeeze().float()).cpu().numpy()
        del model, new
        self._free()
        return out


def _reported(progress: Callable[[float], None]) -> Any:
    """In the place of the progress bar that the model writes to the terminal."""

    def steps(values: Any, total: int = 0, **_more: Any) -> Any:
        for number, value in enumerate(values):
            progress(number / max(1, total))
            yield value

    return steps


@contextlib.contextmanager
def _data_only() -> Any:
    """The models' files are read as data: a downloaded file never runs code."""
    import torch

    load = torch.load
    torch.load = lambda *args, **options: load(*args, **{**options, "weights_only": True})
    try:
        yield
    finally:
        torch.load = load


__all__ = ["FRAME", "RATE", "SingerModel", "in_pieces"]
