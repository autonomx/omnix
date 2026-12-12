"""The polity card (politics.md, sections 4 and 21): who is sovereign at a place, every authority there that differs
from the sovereign, the sovereign's kit and form, its holders, and its legitimacy in its kit's word.

Pure: it reads the campaign and returns a view. Holders the hero hasn't met are named by their office alone, and a
bloc's private stances, numbers and secrets are never shown. Later steps add the policies, relations, vassalages,
wars and the next sitting.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.politics import authority as A
from app.apps.rpg.rules.politics import kits as K
from app.apps.rpg.rules.politics import state as S

FORM_WORDS = {K.RULER: "rule by one", K.COUNCIL: "a council", K.RULER_AND_COUNCIL: "a ruler with a council"}


def _name(simulation: Mapping[str, Any], holder: str, names: Mapping[str, str]) -> str:
    return _s(_d(S.polity(simulation, holder)).get("name")) or _s(names.get(holder)) or holder


def polity_card(simulation: Mapping[str, Any], place: str, *, met: Mapping[str, str],
                names: Mapping[str, str] | None = None) -> dict[str, Any] | None:
    """The card for ``place``; None where the world keeps no politics. ``met`` names the people the hero has met (id
    to name); ``names`` the world's groups that aren't polities (a watch row's group), by id."""
    if not S.has_politics(simulation):
        return None
    names = names or {}
    sovereign = A.sovereign_of(simulation, place)
    readings = {A.LAW: A.law_authority_of(simulation, place), A.MARKET: A.market_authority_of(simulation, place),
                A.OCCUPIER: A.occupier_of(simulation, place)}
    region = A.region_of(_d(_sections.world_model_of(simulation)), place)
    if region:
        readings[A.CUSTOMS] = A.customs_authority_of(simulation, region)
    differs = [{"authority": kind, "holder": _name(simulation, holder, names)}
               for kind, holder in readings.items() if holder and holder != sovereign]
    card: dict[str, Any] = {"place": place, "sovereign": _name(simulation, sovereign, names) if sovereign else "",
                            "differs": differs}
    row = S.polity(simulation, sovereign) if sovereign else {}
    if not row:
        return card
    kit = K.KITS.get(_s(row.get("kit"))) or K.kit_of({}, "")
    holders = [{"office": _s(_d(office).get("title")),
                **({"name": met[_s(_d(office).get("holder"))]} if _s(_d(office).get("holder")) in met else {}),
                **({"vacant": True} if not _s(_d(office).get("holder")) else {})}
               for _, office in sorted(_d(row.get("offices")).items())]
    words = _d(row.get("words"))
    return {**card, "kit": kit.id, "form": _s(words.get("form")) or FORM_WORDS.get(_s(row.get("form")), ""),
            "holders": holders, "legitimacy": {"word": kit.legitimacy_word,
                                               "tier": kit.tier(int(row.get("legitimacy") or 0))}}


__all__ = ["FORM_WORDS", "polity_card"]
