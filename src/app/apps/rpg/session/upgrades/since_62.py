"""The document's versions from 62 on, each as one step from the version before it (``session/campaign_state.py``, which
has the older ones and runs them all in order).

Each names what its version added. The work is in that subject's own module beside this one, read only when a campaign
needs it.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _to_v62_undertakings(document: dict[str, Any]) -> dict[str, Any]:
    """Version 62 (docs/rpg/design/undertakings.md, section 14): the record of work taken since, empty
    (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_undertakings

    return upgrade_undertakings(document)


def _to_v63_others(document: dict[str, Any]) -> dict[str, Any]:
    """Version 63 (docs/rpg/design/undertakings.md, section 7): the law section's record of other people's acts,
    empty (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_others

    return upgrade_others(document)


def _to_v64_known(document: dict[str, Any]) -> dict[str, Any]:
    """Version 64 (docs/rpg/design/undertakings.md, section 8): what the hero knows of the world's undertakings, empty
    (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_known

    return upgrade_known(document)


def _to_v65_social(document: dict[str, Any]) -> dict[str, Any]:
    """Version 65 (docs/rpg/design/social-life.md, section 11): the world's people with each other, empty
    (``session/upgrades/social.py``)."""
    from app.apps.rpg.session.upgrades.social import upgrade_social

    return upgrade_social(document)


def _to_v66_aspirations(document: dict[str, Any]) -> dict[str, Any]:
    """Version 66 (docs/rpg/design/npc-lives.md, section 10): what the world's people want from life, empty
    (``session/upgrades/aspirations.py``)."""
    from app.apps.rpg.session.upgrades.aspirations import upgrade_aspirations

    return upgrade_aspirations(document)


def _to_v67_homes(document: dict[str, Any]) -> dict[str, Any]:
    """Version 67 (docs/rpg/design/lives-that-change.md, section 3): where people live now and the goods they hold,
    empty (``session/upgrades/homes.py``)."""
    from app.apps.rpg.session.upgrades.homes import upgrade_homes

    return upgrade_homes(document)


def _to_v68_conduct(document: dict[str, Any]) -> dict[str, Any]:
    """Version 68 (docs/rpg/design/conduct-and-character.md, section 8): the hero's conduct, in the middle and
    counting from today (``session/upgrades/conduct.py``)."""
    from app.apps.rpg.session.upgrades.conduct import upgrade_conduct

    return upgrade_conduct(document)


def _to_v69_later_facts(document: dict[str, Any]) -> dict[str, Any]:
    """Version 69 (docs/rpg/design/delayed-consequences.md, section 7): the facts that wait for their day, empty
    (``session/upgrades/later_facts.py``)."""
    from app.apps.rpg.session.upgrades.later_facts import upgrade_later_facts

    return upgrade_later_facts(document)


def _to_v70_health(document: dict[str, Any]) -> dict[str, Any]:
    """Version 70 (docs/rpg/design/disease-and-medicine.md, section 10): outbreaks and the world's people's illnesses,
    empty, and medicine to be bought at the settlements' stalls (``session/upgrades/health.py``)."""
    from app.apps.rpg.session.upgrades.health import upgrade_health

    return upgrade_health(document)


def _to_v71_deep_quests(document: dict[str, Any]) -> dict[str, Any]:
    """Version 71 (docs/rpg/design/deep-quests.md, section 8): layers, spots and keys may be there. A campaign keeps its
    quests (Q-829): the version alone keeps an older Omnix from playing one it would finish by a visit."""
    return document


def _to_v72_intrigue(document: dict[str, Any]) -> dict[str, Any]:
    """Version 72 (docs/rpg/design/stealth-and-intrigue.md, section 16): the plain hood on the stalls that may sell it
    (``session/upgrades/intrigue.py``)."""
    from app.apps.rpg.session.upgrades.intrigue import upgrade_intrigue

    return upgrade_intrigue(document)


def _to_v73_life_stories(document: dict[str, Any]) -> dict[str, Any]:
    """Version 73 (docs/rpg/design/life-stories.md, section 10): the version alone keeps an older Omnix from dropping them."""
    return document


def _to_v74_place_works(document: dict[str, Any]) -> dict[str, Any]:
    """Version 74 (docs/rpg/design/building-and-places.md, section 14): the world's buildings, all of them sound
    (``session/upgrades/place_works.py``)."""
    from app.apps.rpg.session.upgrades.place_works import upgrade_place_works

    return upgrade_place_works(document)


def _to_v75_trades(document: dict[str, Any]) -> dict[str, Any]:
    """Version 75 (docs/rpg/design/professions.md, section 10.1): the hero's trades (``session/upgrades/trades.py``)."""
    from app.apps.rpg.session.upgrades.trades import upgrade_trades

    return upgrade_trades(document)


def _to_v76_perks(document: dict[str, Any]) -> dict[str, Any]:
    """Version 76 (docs/rpg/design/perks-and-styles.md, section 7): a check's or a fight's row without the new fields
    reads as it did, so nothing is written into old ones; the version alone keeps an older Omnix from dropping them."""
    return document


def _to_v77_fight_squares(document: dict[str, Any]) -> dict[str, Any]:
    """Version 77 (docs/rpg/design/fight-tactics.md): where a fight's people stand
    (``session/upgrades/fight_squares.py``)."""
    from app.apps.rpg.session.upgrades.fight_squares import upgrade_fight_squares

    return upgrade_fight_squares(document)


def _to_v78_a_storys_concern(document: dict[str, Any]) -> dict[str, Any]:
    """Version 78 (docs/rpg/design/life-stories-next.md, section 7): what each life story is about now, and what the
    turning points no chapter has told mean for it (``session/upgrades/life_stories.py``)."""
    from app.apps.rpg.session.upgrades.life_stories import upgrade_life_stories

    return upgrade_life_stories(document)


def _to_v79_leisure(document: dict[str, Any]) -> dict[str, Any]:
    """Version 79 (docs/rpg/design/leisure.md, section 6): games, wagers and contests. An old campaign has played none:
    it gets the empty section, and has dice by default."""
    from app.apps.rpg.foundation.state import access

    simulation = access.simulation_state_of(document)
    if isinstance(simulation, dict) and access.leisure_of(simulation) is None:
        simulation["leisure"] = {}
    return document


def _to_v80_nature(document: dict[str, Any]) -> dict[str, Any]:
    """Version 80 (docs/rpg/design/living-nature.md, sections 6 and 10): creatures on the move, floods and wildfires, and
    the hero's animal (``session/upgrades/nature.py``)."""
    from app.apps.rpg.session.upgrades.nature import upgrade_nature

    return upgrade_nature(document)


def _to_v81_ease(document: dict[str, Any]) -> dict[str, Any]:
    """Version 81 (docs/rpg/improvements-after-vesper-9.md): the coarse ration on every provisions stall
    (``session/upgrades/ease.py``)."""
    from app.apps.rpg.session.upgrades.ease import upgrade_ease

    return upgrade_ease(document)


def _to_v82_finds(document: dict[str, Any]) -> dict[str, Any]:
    """Version 82 (docs/rpg/design/finds-and-old-stories.md, section 10): texts and old stories may be there. A campaign
    keeps its own copy of the world, so none appears in it, and ``finds`` is written with the first thing read: the
    version alone keeps an older Omnix from sending a letter's words or dropping what was found."""
    return document


SINCE_62: tuple[tuple[int, Callable[[dict[str, Any]], dict[str, Any]]], ...] = (
    (62, _to_v62_undertakings),
    (63, _to_v63_others),
    (64, _to_v64_known),
    (65, _to_v65_social),
    (66, _to_v66_aspirations),
    (67, _to_v67_homes),
    (68, _to_v68_conduct),
    (69, _to_v69_later_facts),
    (70, _to_v70_health),
    (71, _to_v71_deep_quests),
    (72, _to_v72_intrigue),
    (73, _to_v73_life_stories),
    (74, _to_v74_place_works),
    (75, _to_v75_trades),
    (76, _to_v76_perks),
    (77, _to_v77_fight_squares),
    (78, _to_v78_a_storys_concern),
    (79, _to_v79_leisure),
    (80, _to_v80_nature),
    (81, _to_v81_ease),
    (82, _to_v82_finds),
)

__all__ = ["SINCE_62"]
