"""RPG-owned boundary to the process provider service.

Deterministic RPG packages may depend on this adapter, but not on live provider
implementations directly. Tests can replace these functions without importing
provider packages inside deterministic modules.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


CHATTER = "chatter"  # the task small talk runs as: the settings may give it a model of its own (``rpg:chatter``, Q-671)


def rpg_llm_route(task: str = "turn") -> tuple[str, str] | None:
    """RPG's provider and model from the settings' model roles (``effective_llm_route``), or those of its ``task``
    where the settings give it one of its own.

    The model is the provider's own name for it (``llm:claude_cli:haiku`` is
    ``haiku``); a model of another provider is not used. None when the
    settings name no provider.
    """
    try:
        from app.settings.access import load_settings
        from app.settings.effective_defaults import effective_llm_route
        from app.settings.profile_repository import load_settings_profile

        from app.providers.model_route import ModelRoute

        route = ModelRoute.parse(*effective_llm_route(load_settings_profile(load_settings()), "rpg", task))
    except Exception:
        # Unreadable settings leave RPG on the provider's own default route.
        logger.warning("rpg_llm_route_unavailable task=%s", task, exc_info=True)
        return None
    return (route.provider, route.own_model) if route.provider else None


def provider_for(provider_id: str | None = None, *, config: dict[str, Any] | None = None,
                 counted: bool = True, task: str = "turn") -> Any:
    """The one way RPG acquires a model provider (takes-inspector-pacing-settings.md, part 2; AL023).

    No ``provider_id``: RPG's settings route for ``task``, or the app default. A ``provider_id``: the process's provider of that
    name. A ``config`` as well: a provider of that name built from it (the World Forge's and the narrator's own
    settings). The provider comes wrapped in ``ModelBoundary``, so every call is recorded, and counted for the turn
    making it when ``counted`` (the narrative writer counts its own). None when there is no such provider.
    """
    from app.apps.rpg.foundation.model_calls import ModelBoundary
    from app.providers import service

    if config is not None:
        from app.providers import registry

        provider = registry.get_provider(provider_id, config)
    elif provider_id:
        provider = service.get_provider(provider_id)
    else:
        route = rpg_llm_route(task)
        provider = service.get_provider() if route is None else service.get_routed_provider(*route)
    if provider is None or isinstance(provider, ModelBoundary):
        return provider
    _inspected()
    return ModelBoundary(provider, counted=counted)


def _inspected() -> None:
    """The operator's prompt inspector hears this process's calls; it never keeps a provider from being handed out."""
    try:
        from app.apps.rpg.foundation import prompt_inspector

        prompt_inspector.install()
    except Exception:
        logger.warning("rpg_prompt_inspector_not_installed", exc_info=True)


def routed_provider(*, counted: bool = True, task: str = "turn") -> Any:
    """The provider RPG's model calls use: its settings route (``task``'s own, where it has one), or the app default."""
    return provider_for(counted=counted, task=task)


def get_provider() -> Any:
    from app.apps.rpg.foundation.llm_gateway_adapter import adapt_base_provider

    return adapt_base_provider(routed_provider())


def hermes_client(**options: Any) -> Any:
    """The one place RPG makes a Hermes sidecar client (AL023). The sidecar makes its model calls in its own
    process; what RPG sends it is recorded here (kind ``hermes``), and the sidecar's own prompts are its own."""
    from app.providers.hermes_client import HermesSidecarClient

    _inspected()
    return _HermesBoundary(HermesSidecarClient(**options))


class _HermesBoundary:
    """A Hermes client whose requests are recorded; every attribute is the client's own."""

    provider_name = "hermes"

    def __init__(self, client: Any) -> None:
        self._client = client

    def __getattr__(self, name: str) -> Any:
        attribute = getattr(self._client, name)
        if not callable(attribute) or name.startswith("_") or name in {"close", "health", "capabilities", "get_structured_capabilities"}:
            return attribute

        def recorded(*args: Any, **kwargs: Any) -> Any:
            from app.apps.rpg.foundation import model_records

            return model_records.recorded("hermes", name, args, kwargs, provider=self,
                                          call=lambda: attribute(*args, **kwargs))

        return recorded
