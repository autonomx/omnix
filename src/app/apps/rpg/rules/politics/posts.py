"""What a post is (politics.md, section 16): for each office the hero holds, three things kept apart: its duties, what
it lets the hero do, and its pay. Pure.

Taking one said only that the office was the hero's. Said when it is taken, when who governs is asked, and on its card.
Nobody is paid for an office: the figure kept for bribes and a founding's capital (``government.capital``) prices those
alone, and is never shown as pay.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.foundation.state import politics_book as S

PAY = "It pays no wage."


def _kit(polity: Mapping[str, Any]) -> K.Kit:
    return K.KITS.get(_s(polity.get("kit"))) or K.kit_of({}, "")


def may_grant(polity: Mapping[str, Any]) -> bool:
    """Whether a polity's ruler may give ground of it to one of its office holders, by its kit."""
    return "grant" in _kit(polity).moves


def leads_its_host(polity: Mapping[str, Any]) -> bool:
    """Whether a polity's ruler leads its host themselves, by its kit."""
    return _kit(polity).id in ("feudal", "warlord", "clan", "imperial")


def _duties(kind: str, votes: bool) -> str:
    if kind in ("ruler", "chair"):
        return "To decide what comes before its sittings; your steward decides what you leave."
    if votes:
        return "To vote on what comes before its sittings."
    return "None you are held to: it is an office of trust."


def _lets(polity: Mapping[str, Any], kind: str, votes: bool) -> str:
    if kind in ("ruler", "chair"):
        host = kind == "ruler" and leads_its_host(polity)
        return ("Decide its matters while on its ground, and leave your steward standing orders" +
                ("; command its host in the field." if host else "."))
    vote = "Vote while on its ground before a sitting, and leave word how you vote whenever a matter comes up" if votes else ""
    fief = "Ask its ruler, if they trust you, for a settlement of its ground as a fief" if may_grant(polity) else ""
    if vote and fief:
        return f"{vote}; {_low(fief)}."
    return f"{vote or fief}." if vote or fief else "Nothing of itself: it has no vote at its sittings."


def post(polity: Mapping[str, Any], office_id: str) -> dict[str, str]:
    """An office as the hero holds it: its title, its polity, its duties, what it lets them do, and its pay."""
    office = _d(_d(polity.get("offices")).get(office_id))
    kind = _s(office.get("kind"))
    votes = kind == "seat" and _s(polity.get("form")) != K.RULER
    return {"office": _s(office.get("title")) or office_id, "polity": _s(polity.get("name")),
            "duties": _duties(kind, votes), "lets": _lets(polity, kind, votes), "pay": PAY}


def said(polity: Mapping[str, Any], office_id: str) -> str:
    """The three things in a line, for the turn a post is taken and for whoever asks of it."""
    row = post(polity, office_id)
    return f"Its duties: {_low(row['duties'])} What it lets you do: {_low(row['lets'])} {row['pay']}"


def said_of_rule(polity: Mapping[str, Any]) -> str:
    """The same of the office a new polity's ruler holds."""
    office = next((office_id for office_id, office in sorted(_d(polity.get("offices")).items())
                   if _s(_d(office).get("holder")) == S.HERO), "")
    return said(polity, office) if office else ""


def _low(words: str) -> str:
    return words[:1].lower() + words[1:]


def held(simulation: Mapping[str, Any]) -> list[dict[str, str]]:
    """Every post the hero holds, by polity and office."""
    return [post(_d(row), office_id) for _, row in sorted(S.polities(simulation).items())
            for office_id, office in sorted(_d(_d(row).get("offices")).items()) if _s(_d(office).get("holder")) == S.HERO]


__all__ = ["PAY", "held", "leads_its_host", "may_grant", "post", "said", "said_of_rule"]
