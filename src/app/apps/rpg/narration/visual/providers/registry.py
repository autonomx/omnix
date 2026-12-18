from __future__ import annotations

from app.config.env import environment

from typing import Any, Dict, List, Tuple

from .base import BaseImageProvider
from .disabled_provider import DisabledImageProvider


def _disabled_provider_factory(config: Dict[str, Any]) -> BaseImageProvider:
    return DisabledImageProvider(config or {})


def _flux_klein_provider_factory(config: Dict[str, Any]) -> BaseImageProvider:
    from .flux_klein_provider import FluxKleinImageProvider

    return FluxKleinImageProvider(config or {})


_REGISTRY: Dict[str, Dict[str, Any]] = {
    "disabled": {
        "factory": _disabled_provider_factory,
        "label": "Disabled",
        "runtime_validator": None,
    },
    "flux_klein": {
        "factory": _flux_klein_provider_factory,
        "label": "FLUX.2 [klein] 4B",
        "runtime_validator": "flux_klein",
    },
}


def list_visual_provider_options() -> List[Dict[str, str]]:
    return [
        {
            "key": key,
            "label": entry["label"],
        }
        for key, entry in sorted(_REGISTRY.items())
    ]


def has_visual_provider(provider_key: str) -> bool:
    return provider_key in _REGISTRY


def _normalize_provider_key(provider_key: str | None) -> str:
    key = (provider_key or "").strip().lower()
    if not key:
        return "flux_klein"
    if key in {"none", "off", "disabled"}:
        return "disabled"
    return key


def resolve_visual_provider_key(config: Dict[str, Any] | None = None) -> str:
    cfg = dict(config or {})

    env_key = environment().get("OMNIX_VISUAL_PROVIDER", "").strip()
    if env_key:
        key = _normalize_provider_key(env_key)
        if has_visual_provider(key):
            return key

    enabled = cfg.get("enabled")
    if enabled is False:
        return "disabled"

    key = _normalize_provider_key(
        cfg.get("visual_provider")
        or cfg.get("provider")
        or cfg.get("image_provider")
    )
    if has_visual_provider(key):
        return key

    return "flux_klein"


def build_visual_provider(config: Dict[str, Any] | None = None) -> Tuple[str, BaseImageProvider]:
    cfg = dict(config or {})
    key = resolve_visual_provider_key(cfg)
    from app.runtime.config import is_cloud_profile

    if is_cloud_profile():
        key = "disabled"  # scene pictures run on the server's GPU; a shared server has none (CH-6)
    entry = _REGISTRY.get(key)
    if not entry:
        key = "disabled"
        entry = _REGISTRY[key]
    provider = entry["factory"](cfg)
    return key, provider
