"""Political kits (docs/rpg/design/politics.md, section 1; Q-354): what a polity is like, as engine data.

A kit names no world (AL021): its words are generic. It sets a polity's forms, offices and their succession, the blocs
it expects, legitimacy's word and weights, the moves and challenges it may make, how it fights and which authorities it
takes when it wins ground. A polity's kit is its explicit ``kit``, else the fallback for its world's era.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

RULER, COUNCIL, RULER_AND_COUNCIL = "ruler", "council", "ruler_and_council"
FORMS = (RULER, COUNCIL, RULER_AND_COUNCIL)  # Q-339: an ungoverned place has no sovereign, which is not a form

# Legitimacy's causes (section 9): their base, and the kit columns' weights (the other kits name their nearest).
CAUSES: dict[str, int] = {
    "scarcity": -1, "unrest": -2, "unpaid": -2, "surplus": 1, "battle": 5, "ground": 10, "occupied": -1,
    "defied": -3, "exposed": -10, "claim": 10, "answered": 3, "relieved": 5, "quiet": 1,
    "defeat": -5, "anathema": -2}  # anathema: belief-and-culture.md, 10.2
_WEIGHTS: dict[str, dict[str, int]] = {
    "feudal": {"scarcity": 1, "unrest": 1, "unpaid": 1, "surplus": 0, "battle": 2, "ground": 2, "occupied": 2,
               "defied": 1, "exposed": 1, "claim": 2, "answered": 1, "relieved": 1, "quiet": 1,
               "anathema": 2},
    "corporate": {"scarcity": 0, "unrest": 1, "unpaid": 2, "surplus": 3, "battle": 1, "ground": 2, "occupied": 1,
                  "defied": 1, "exposed": 2, "claim": 0, "answered": 1, "relieved": 0, "quiet": 1,
                  "anathema": 0},
    "civic": {"scarcity": 2, "unrest": 2, "unpaid": 1, "surplus": 1, "battle": 1, "ground": 1, "occupied": 2,
              "defied": 1, "exposed": 2, "claim": 2, "answered": 1, "relieved": 1, "quiet": 1, "anathema": 1},
    "warlord": {"scarcity": 1, "unrest": 0, "unpaid": 3, "surplus": 0, "battle": 3, "ground": 2, "occupied": 2,
                "defied": 0, "exposed": 0, "claim": 0, "answered": 1, "relieved": 1, "quiet": 1, "anathema": 0},
    "theocratic": {"scarcity": 1, "unrest": 1, "unpaid": 1, "surplus": 0, "battle": 1, "ground": 1, "occupied": 1,
                   "defied": 1, "exposed": 2, "claim": 1, "answered": 1, "relieved": 2, "quiet": 1,
                   "anathema": 2},
}

# The kit moves (section 8; Q-355): each built once, allowed by kit.
MOVES = ("appoint", "grant", "revoke", "marriage", "privatise", "election", "excommunicate", "tribute", "protection",
         "ransom", "sovereignty_sale")
CHALLENGES = ("uprising", "coup", "claimant", "rebellion", "no_confidence", "schism", "secession")
AUTHORITIES = ("sovereign", "law", "market", "customs", "occupier")


@dataclass(frozen=True)
class Kit:
    """One kit's data (section 1). ``nearest`` names the legitimacy column its weights follow."""

    id: str
    forms: tuple[str, ...]
    offices: Mapping[str, str]  # office kind -> its default title
    blocs: tuple[str, ...]  # bloc archetypes for a polity given none
    legitimacy_word: str
    tiers: tuple[str, ...]  # legitimacy's words from lowest to highest, in five bands
    succession: str  # how the ruler's office passes by default
    eligibility: str  # who may hold it by default
    aggression_k: int  # thousandths: how readily it looks at a weak neighbour (section 11)
    nearest: str
    moves: tuple[str, ...]
    challenges: tuple[str, ...]
    besieges: bool = True
    march_pace: int = 1  # times the travel plan's edge time
    takes: tuple[str, ...] = ("sovereign", "law", "market")  # what it claims with ground it wins
    sovereign: bool = True  # a syndicate never becomes sovereign
    sits: Mapping[str, int] = field(default_factory=lambda: {RULER: 3, COUNCIL: 7, RULER_AND_COUNCIL: 7})

    def weight(self, cause: str) -> int:
        return _WEIGHTS[self.nearest].get("battle" if cause == "defeat" else cause, 1)  # a defeat weighs as a victory

    def tier(self, legitimacy: int) -> str:
        """Legitimacy (0 to 100) in this kit's words, five bands of 20 (a new polity's 60 reads as the fourth)."""
        return self.tiers[min(len(self.tiers) - 1, max(0, legitimacy) // 20)]


_EVERY = ("appoint", "ransom")
_TIERS = ("broken", "shaken", "doubted", "held", "secure")
KITS: dict[str, Kit] = {kit.id: kit for kit in (
    Kit("feudal", (RULER, RULER_AND_COUNCIL), {"ruler": "lord", "chair": "chancellor", "seat": "vassal lord",
                                               "marshal": "marshal", "treasurer": "steward"},
        ("the nobles", "the church", "the burghers", "the peasantry"), "right", _TIERS, "heir", "kin", 700, "feudal",
        (*_EVERY, "grant", "revoke", "marriage", "tribute", "sovereignty_sale"),
        ("uprising", "coup", "claimant", "rebellion", "secession"), march_pace=2),
    Kit("republic", (COUNCIL, RULER_AND_COUNCIL), {"ruler": "doge", "chair": "consul", "seat": "councillor",
                                                   "marshal": "captain", "treasurer": "treasurer"},
        ("the great houses", "the guilds", "the commons"), "standing", _TIERS, "elected", "member", 300, "civic",
        (*_EVERY, "grant", "election", "sovereignty_sale"), ("uprising", "coup", "no_confidence", "secession")),
    Kit("theocratic", (RULER, COUNCIL), {"ruler": "high priest", "chair": "first of the conclave",
                                         "seat": "conclave seat", "marshal": "inquisitor", "treasurer": "almoner"},
        ("the clergy", "the orders", "the faithful", "the heretics"), "grace", _TIERS, "chosen", "member", 400,
        "theocratic", (*_EVERY, "excommunicate"), ("uprising", "coup", "schism", "secession")),
    Kit("imperial", (RULER_AND_COUNCIL,), {"ruler": "emperor", "chair": "first senator", "seat": "senator",
                                           "marshal": "legate", "treasurer": "treasurer", "governor": "governor"},
        ("the houses", "the legions", "the merchants", "the provinces"), "mandate", _TIERS, "appointed", "member",
        800, "feudal", (*_EVERY, "grant", "revoke", "marriage", "tribute", "sovereignty_sale"),
        ("uprising", "coup", "claimant", "rebellion", "secession")),
    Kit("corporate", (RULER_AND_COUNCIL,), {"ruler": "chief executive", "chair": "chair of the board",
                                            "seat": "board seat", "marshal": "head of security",
                                            "treasurer": "chief financial officer"},
        ("the shareholders", "the executives", "the security division", "the workforce"), "confidence", _TIERS,
        "chosen", "member", 500, "corporate", (*_EVERY, "privatise", "sovereignty_sale"),
        ("coup", "no_confidence", "secession"), besieges=False, takes=("sovereign", "market")),
    Kit("civic", (COUNCIL, RULER_AND_COUNCIL), {"ruler": "mayor", "chair": "speaker", "seat": "councillor",
                                                "marshal": "chief of police", "treasurer": "treasurer"},
        ("the parties", "the unions", "business", "the press"), "approval", _TIERS, "elected", "member", 100, "civic",
        (*_EVERY, "privatise", "election", "sovereignty_sale"), ("uprising", "coup", "no_confidence", "secession")),
    Kit("frontier", (RULER, COUNCIL), {"ruler": "mayor", "chair": "judge", "seat": "selectman", "marshal": "sheriff",
                                       "treasurer": "clerk"},
        ("the ranchers", "the railroad", "the saloon", "the settlers"), "respect", _TIERS, "elected", "member", 400,
        "civic", (*_EVERY, "election"), ("uprising", "coup", "secession")),
    Kit("warlord", (RULER,), {"ruler": "boss", "seat": "lieutenant", "marshal": "war chief",
                              "treasurer": "quartermaster"},
        ("the fighters", "the traders", "the farmers", "the raiders"), "fear", _TIERS, "contest", "contender", 1000,
        "warlord", (*_EVERY, "tribute", "protection"), ("uprising", "coup", "rebellion", "secession")),
    Kit("clan", (RULER_AND_COUNCIL,), {"ruler": "chief", "chair": "eldest", "seat": "elder", "marshal": "war leader",
                                       "treasurer": "keeper"},
        ("the families", "the warriors", "the elders"), "honour", _TIERS, "chosen", "kin", 600, "warlord",
        (*_EVERY, "marriage", "tribute"), ("uprising", "coup", "claimant", "secession")),
    Kit("sect", (RULER_AND_COUNCIL,), {"ruler": "master", "chair": "first elder", "seat": "elder",
                                       "marshal": "senior disciple", "treasurer": "steward"},
        ("the inner disciples", "the outer disciples", "the patrons"), "face", _TIERS, "contest", "member", 300,
        "theocratic", _EVERY, ("uprising", "coup", "schism", "secession")),
    Kit("syndicate", (RULER,), {"ruler": "boss", "seat": "underboss", "marshal": "enforcer",
                                "treasurer": "consigliere"},
        ("the crews", "the fences", "the paid officials"), "respect", _TIERS, "seized", "member", 500, "warlord",
        (*_EVERY, "protection"), ("coup", "secession"), takes=(), sovereign=False),
)}

# The archetype blocs marked ``devout`` (belief-and-culture.md, 10.2): where an anathema of the realm's creed bites.
DEVOUT_BLOCS = frozenset({("theocratic", "the clergy"), ("theocratic", "the faithful"), ("feudal", "the church"),
                          ("sect", "the inner disciples")})

# The fallback from a world's era (travel-modes.md's classifier, Q-333): never a restriction (section 1).
ERA_KITS = {"pre_industrial": "feudal", "industrial": "frontier", "modern": "civic", "future": "corporate",
            "post_collapse": "warlord"}


def kit_of(polity: Mapping[str, Any], era: str = "") -> Kit:
    """A polity's kit: its explicit ``kit``, else its era's fallback, else ``feudal``."""
    named = str(polity.get("kit") or "")
    return KITS.get(named) or KITS[ERA_KITS.get(era, "feudal")]


def weighted(kit: Kit, cause: str, base: int | None = None) -> int:
    """A cause's effect on legitimacy in ``kit``: its base times the kit's weight."""
    return (CAUSES.get(cause, 0) if base is None else base) * kit.weight(cause)


__all__ = ["AUTHORITIES", "CAUSES", "CHALLENGES", "COUNCIL", "ERA_KITS", "FORMS", "KITS", "Kit", "MOVES", "RULER",
           "RULER_AND_COUNCIL", "kit_of", "weighted"]
