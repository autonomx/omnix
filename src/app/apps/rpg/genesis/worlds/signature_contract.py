"""The signature contracts a world's topics may carry: which topics owe one, and how one is read.

A signature is a small record of categories (``food_staple: barley``), one per component of its kind. Every audit of
a signature vocabulary reads it here; the kind names its problems (``local_market_component_required:price_level``).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import normalised_key

from .topic_graph import mapping, rows

_CATEGORY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def contract_domains(graph: Mapping[str, Any] | None, contract: str) -> set[str]:
    """The topics whose node requires ``contract``, and those the graph's own contract lists."""
    value = mapping(graph)
    listed = mapping(mapping(value.get("metadata")).get(contract)).get("domain_ids") or ()
    domains = {str(item) for item in listed}
    for node in rows(value.get("nodes")):
        if mapping(mapping(node.get("metadata")).get(contract)).get("required"):
            domains.add(str(node.get("topic_id") or ""))
    domains.discard("")
    return domains


def field_domains(graph: Mapping[str, Any] | None, field_id: str) -> set[str]:
    """The topics whose node asks for the field ``field_id``."""
    domains = set()
    for node in rows(mapping(graph).get("nodes")):
        asked = rows(mapping(node.get("metadata")).get("field_definitions"))
        if any(str(row.get("field_id") or "") == field_id for row in asked):
            domains.add(str(node.get("topic_id") or ""))
    domains.discard("")
    return domains


def signature_payload(
    value: Any,
    kind: str,
    components: Iterable[str],
    *,
    refused: Iterable[str] = (),
    refused_as: str = "unbounded",
) -> tuple[dict[str, str] | None, tuple[str, ...]]:
    """A signature's categories by component, or None with the codes of what is wrong with it.

    ``refused`` are categories no signature of the kind may claim.
    """
    if not isinstance(value, Mapping):
        return None, (f"{kind}_signature_must_be_object",)
    payload: dict[str, str] = {}
    problems: list[str] = []
    for component in components:
        category = normalised_key(value.get(component))
        if not category:
            problems.append(f"{kind}_component_required:{component}")
        elif not _CATEGORY.fullmatch(category):
            problems.append(f"{kind}_component_invalid:{component}")
        elif category in refused:
            problems.append(f"{kind}_component_{refused_as}:{component}")
        else:
            payload[component] = category
    return (payload if not problems else None), tuple(problems)


__all__ = ["contract_domains", "field_domains", "signature_payload"]
