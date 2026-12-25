"""What a creature is and how it fights (docs/rpg/design/enemies.md, sections 6 and 7). Pure.

Two closed lists: a creature's ``kind`` (what it is: whether it talks, its usual habitats and loot, its rank words)
and its ``archetype`` (how it fights: what it changes of its level's numbers). Both derive from a definition's words
where a world names none, with generic words only (AL021). A definition has a range of levels (``levels``) and is met
at one of them; its numbers at a level are its written numbers scaled by the level curve's ratio, then its
archetype's changes.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

Kind = Literal["beast", "vermin", "humanoid", "undead", "construct", "spirit", "elemental", "aberration", "plant",
               "dragon"]
Archetype = Literal["brute", "skirmisher", "striker", "guardian", "ranged", "swarm"]
KINDS: tuple[str, ...] = get_args(Kind)
ARCHETYPES: tuple[str, ...] = get_args(Archetype)
DEFAULT_KIND, DEFAULT_ARCHETYPE = "beast", "striker"
# How dangerous a creature is, as a world rates it (World Forge's threats choose one): its fighting numbers
# (``genesis/worlds/published_world_setup.threat_stats``) and how dangerous it makes its region's roads; ``extreme``
# is a world's boss.
ThreatLevel = Literal["low", "medium", "high", "extreme"]
THREAT_LEVELS: tuple[str, ...] = get_args(ThreatLevel)

# The first kind whose words the name has, else the traits', in this order; else a beast.
_KIND_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("dragon", ("dragon", "dragons", "drake", "drakes", "wyrm", "wyrms", "wyvern", "wyverns")),
    ("undead", ("skeleton", "skeletons", "zombie", "zombies", "ghoul", "ghouls", "wight", "wights", "wraith",
                "wraiths", "lich", "revenant", "revenants", "mummy", "vampire", "vampires", "undead", "corpse",
                "corpses", "ghast", "dead")),
    ("construct", ("golem", "golems", "construct", "constructs", "automaton", "automata", "drone", "drones",
                   "machine", "machines", "robot", "robots", "clockwork", "mech", "mechs", "turret", "turrets")),
    ("elemental", ("elemental", "elementals", "salamander", "djinn", "efreet")),
    ("spirit", ("spirit", "spirits", "ghost", "ghosts", "specter", "specters", "spectre", "spectres", "phantom",
                "phantoms", "wisp", "wisps", "shade", "shades", "haunt")),
    ("aberration", ("aberration", "aberrations", "horror", "horrors", "abomination", "abominations", "tentacle",
                    "tentacles", "ooze", "oozes", "slime", "mutant", "mutants", "mutated")),
    ("plant", ("plant", "plants", "vine", "vines", "treant", "treants", "fungus", "fungal", "mushroom", "moss",
               "thorn", "thorns", "briar", "creeper", "creepers")),
    ("vermin", ("rat", "rats", "bat", "bats", "insect", "insects", "beetle", "beetles", "spider", "spiders", "wasp",
                "wasps", "scorpion", "scorpions", "centipede", "leech", "leeches", "roach", "roaches", "maggot",
                "worm", "worms", "vermin", "mosquito", "mosquitoes", "locust", "locusts", "ant", "ants")),
    ("humanoid", ("bandit", "bandits", "brigand", "brigands", "thief", "thieves", "raider", "raiders", "smuggler",
                  "smugglers", "pirate", "pirates", "cultist", "cultists", "knight", "knights", "soldier", "soldiers",
                  "guard", "guards", "warrior", "warriors", "mage", "mages", "witch", "witches", "goblin", "goblins",
                  "orc", "orcs", "ogre", "ogres", "troll", "trolls", "giant", "giants", "squad", "squads", "mercenary",
                  "mercenaries", "assassin", "assassins", "archer", "archers", "collector", "collectors", "outlaw",
                  "outlaws", "poacher", "poachers", "deserter", "deserters", "thug", "thugs", "man", "men", "woman",
                  "women")),
    ("beast", ("wolf", "wolves", "bear", "bears", "boar", "boars", "cat", "cats", "hound", "hounds", "dog", "dogs",
               "lion", "tiger", "stag", "elk", "hawk", "eagle", "serpent", "snake", "adder", "viper", "fox", "jackal",
               "beast", "beasts", "panther", "lynx", "ape", "bull", "crocodile", "lizard", "manta", "bird", "birds")),
)
_ARCHETYPE_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("swarm", ("swarm", "swarms", "brood", "horde", "hordes", "hive")),
    ("ranged", ("archer", "archers", "bow", "bows", "shoots", "spits", "distance", "sniper", "slinger", "ranged")),
    ("guardian", ("guardian", "sentinel", "sentinels", "warden", "armored", "armoured", "shell", "shelled", "plated")),
    ("brute", ("brute", "brutes", "hulking", "huge", "massive", "giant", "ogre", "troll")),
    ("skirmisher", ("fast", "quick", "swift", "nimble", "darting", "skirmisher", "agile")),
)

# Section 6's kind table: whether it talks (True, False, or "lore": by its words), whether it ever breaks, its usual
# habitats (terrains, site kinds), its usual loot, and its rank words (young, elder, alpha).
KIND_TABLE: dict[str, dict[str, Any]] = {
    "beast": {"speaks": False, "breaks": True, "terrains": ("forest", "hills", "fields", "mountain", "snow"),
              "site_kinds": ("lair", "cave"), "loot": ("trophy", "provisions", "material"),
              "ranks": ("Young", "Elder", "Alpha")},
    "vermin": {"speaks": False, "breaks": True, "terrains": ("swamp",), "site_kinds": ("cellar", "sewer", "cave"),
               "loot": ("trophy",), "ranks": ("Young", "Elder", "Alpha")},
    "humanoid": {"speaks": True, "breaks": True, "terrains": ("road", "hills"), "site_kinds": ("camp", "ruin", "tower"),
                 "loot": ("coin", "gear", "provisions"), "ranks": ("Green", "Veteran", "Leader")},
    "undead": {"speaks": "lore", "breaks": False, "terrains": ("ruin",), "site_kinds": ("crypt",),
               "loot": ("gear", "coin"), "ranks": ("Lesser", "Greater", "Lord")},
    "construct": {"speaks": False, "breaks": False, "terrains": ("ruin",), "site_kinds": ("tower", "mine"),
                  "loot": ("material",), "ranks": ("Lesser", "Greater", "Prime")},
    "spirit": {"speaks": "lore", "breaks": True, "terrains": ("forest", "ruin"), "site_kinds": ("grove",),
               "loot": ("material",), "ranks": ("Lesser", "Greater", "Prime")},
    "elemental": {"speaks": False, "breaks": False, "terrains": ("mountain", "snow", "volcanic", "desert"),
                  "site_kinds": (), "loot": ("material",), "ranks": ("Lesser", "Greater", "Prime")},
    "aberration": {"speaks": "lore", "breaks": True, "terrains": ("underground",), "site_kinds": ("cave", "ruin"),
                   "loot": ("trophy", "material"), "ranks": ("Lesser", "Greater", "Prime")},
    "plant": {"speaks": False, "breaks": False, "terrains": ("forest", "jungle", "swamp"), "site_kinds": ("grove",),
              "loot": ("material", "provisions"), "ranks": ("Young", "Elder", "Ancient")},
    "dragon": {"speaks": True, "breaks": False, "terrains": ("mountain", "volcanic"), "site_kinds": ("lair",),
               "loot": ("coin", "signature"), "ranks": ("Young", "Elder", "Ancient")},
}

# Section 6's archetype table: health share, accuracy, damage, defence, initiative, armour.
ARCHETYPE_TABLE: dict[str, dict[str, float]] = {
    "brute": {"hp": 1.3, "accuracy": -1, "damage": 1, "defense": -1, "initiative": 0, "armor": 0},
    "skirmisher": {"hp": 0.8, "accuracy": 0, "damage": 0, "defense": 2, "initiative": 3, "armor": 0},
    "striker": {"hp": 0.9, "accuracy": 1, "damage": 2, "defense": -1, "initiative": 0, "armor": 0},
    "guardian": {"hp": 1.2, "accuracy": 0, "damage": -1, "defense": 1, "initiative": 0, "armor": 2},
    "ranged": {"hp": 0.8, "accuracy": 1, "damage": 0, "defense": 0, "initiative": 0, "armor": 0},
    "swarm": {"hp": 0.5, "accuracy": 0, "damage": -1, "defense": -1, "initiative": 0, "armor": 0},
}


_PLAIN = {"hp": 1.0, "accuracy": 0, "damage": 0, "defense": 0, "initiative": 0, "armor": 0}


def _words(*texts: Any) -> list[str]:
    return re.findall(r"[a-z]+", " ".join(_s(text) for text in texts).casefold())


def matched_kind(name: Any, traits: Any = ()) -> str:
    """The kind a creature's name's words tell, else its traits'; ``""`` when no word fits."""
    for texts in ((name,), tuple(_l(traits))):
        words = set(_words(*texts))
        found = next((kind for kind, cues in _KIND_WORDS if words & set(cues)), "")
        if found:
            return found
    return ""


def derived_kind(name: Any, traits: Any = ()) -> str:
    """What a creature is, from its words; a beast when none fits."""
    return matched_kind(name, traits) or DEFAULT_KIND


def derived_archetype(name: Any, traits: Any = (), *, group: str = "") -> str:
    """How a creature fights, from its words (a swarm by its company); a striker when none fits."""
    if group == "swarm":
        return "swarm"
    words = set(_words(name, *_l(traits)))
    return next((archetype for archetype, cues in _ARCHETYPE_WORDS if words & set(cues)), DEFAULT_ARCHETYPE)


def kind_of(definition: Mapping[str, Any]) -> str:
    kind = _s(definition.get("kind"))
    return kind if kind in KINDS else derived_kind(definition.get("name"), definition.get("tags"))


def archetype_of(definition: Mapping[str, Any]) -> str:
    archetype = _s(definition.get("archetype"))
    return archetype if archetype in ARCHETYPES else DEFAULT_ARCHETYPE


def speaks_by_kind(kind: str, lore_speaks: bool) -> bool:
    said = KIND_TABLE.get(kind, KIND_TABLE[DEFAULT_KIND])["speaks"]
    return lore_speaks if said == "lore" else bool(said)


def usual_habitats(kind: str) -> dict[str, list[str]]:
    row = KIND_TABLE.get(kind, KIND_TABLE[DEFAULT_KIND])
    return {"terrains": list(row["terrains"]), "site_kinds": list(row["site_kinds"])}


def written_level(definition: Mapping[str, Any]) -> int:
    return max(1, int(definition.get("level") or 1))


def level_range(level: int, *, single: bool = False) -> dict[str, int]:
    """A creature type's levels from one written level (section 7): ``max(1, L - 1)`` to ``L + 3``, within the
    world's levels; a boss or a master has its one level."""
    from app.apps.rpg.rules.budgets import MAX_LEVEL

    level = max(1, min(MAX_LEVEL, int(level)))
    return {"low": level, "high": level} if single else {"low": max(1, level - 1), "high": min(MAX_LEVEL, level + 3)}


def kind_fields(name: Any, tags: Any = (), *, level: int = 1, single: bool = False, group: str = "",
                kind: Any = None, archetype: Any = None, levels: Any = None) -> dict[str, Any]:
    """A definition's kind, archetype and levels (sections 6 and 7): its author's where written, else derived from its
    words, its company and its written level (one level for a boss, a unique creature or a master)."""
    written = _d(levels)
    low, high = written.get("low"), written.get("high")
    return {"kind": _s(kind) if _s(kind) in KINDS else derived_kind(name, tags),
            "archetype": _s(archetype) if _s(archetype) in ARCHETYPES else derived_archetype(name, tags, group=group),
            "levels": ({"low": low, "high": high} if isinstance(low, int) and isinstance(high, int) and 1 <= low <= high
                       else level_range(level, single=single))}


def completed(definition: Mapping[str, Any], *, single: bool = False) -> dict[str, Any]:
    """A stored definition with the kind, archetype and levels it lacks (an older campaign's, enemies.md 16)."""
    fields = kind_fields(definition.get("name"), definition.get("tags"), level=written_level(definition), single=single,
                         group=_s(definition.get("group")), kind=definition.get("kind"),
                         archetype=definition.get("archetype"), levels=definition.get("levels"))
    return {**definition, **{key: value for key, value in fields.items() if key not in definition}}


def levels_of(definition: Mapping[str, Any]) -> tuple[int, int]:
    """A definition's lowest and highest level (its written level alone, when it names no range)."""
    levels = _d(definition.get("levels"))
    low, high = levels.get("low"), levels.get("high")
    if isinstance(low, int) and isinstance(high, int) and 1 <= low <= high:
        return low, high
    return written_level(definition), written_level(definition)


def _curve(level: int) -> tuple[float, float, float]:
    """The middle of a level's creature band: health, top damage, defence (``rules/budgets.derived``)."""
    return 6 + 4.5 * level, 3 + level, 9.5 + 0.75 * level


def numbers_at(definition: Mapping[str, Any], level: int) -> dict[str, Any]:
    """A definition's fighting numbers at ``level`` (section 7): its written numbers scaled by the level curve's ratio
    between its written level and this one (an author's tough wolf stays tough), then its archetype's changes, and
    its experience scaled to the level. One that names its attacks (action-points.md, 6) has each of them scaled as
    written, and its archetype's harder or softer blows once a turn (``once_a_turn``); its powers (powers.md, 7) are
    scaled as written, and take nothing else."""
    written = written_level(definition)
    level = max(1, int(level))
    then, now = _curve(written), _curve(level)
    # A definition that names no archetype (one stored before kinds) keeps its written shape.
    shape = ARCHETYPE_TABLE.get(_s(definition.get("archetype")), _PLAIN)
    hp = max(1, round(int(definition.get("hp") or then[0]) * now[0] / then[0] * shape["hp"]))
    top = max(1, round(int(definition.get("damage_max") or then[1]) * now[1] / then[1] + shape["damage"]))
    low = max(1, min(top, round(int(definition.get("damage_min") or 1) * now[1] / then[1] + shape["damage"])))
    defense = max(1, round(int(definition.get("defense") or then[2]) * now[2] / then[2] + shape["defense"]))
    xp = int(definition.get("xp_value") or 0)
    steps = int((level - written) / 4)  # a point of accuracy each four levels from the written one, either way
    return {"level": level, "hp": hp, "max_hp": hp, "damage_min": low, "damage_max": top, "defense": defense,
            "accuracy_bonus": int(definition.get("accuracy_bonus") or 0) + int(shape["accuracy"]) + steps,
            "initiative_bonus": int(definition.get("initiative_bonus") or 0) + int(shape["initiative"]),
            "armor": int(definition.get("armor") or 0) + int(shape["armor"]),
            "xp_value": round(xp * level / written) if xp else 25 * level, **_attacks_at(definition, now[1] / then[1], shape),
            **_powers_at(definition, now[1] / then[1])}


def _attacks_at(definition: Mapping[str, Any], grown: float, shape: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.action_points import attacks_of

    attacks = [dict(attack) for attack in attacks_of(definition)]
    if not attacks:
        return {}
    for attack in attacks:
        attack.update(_grown(attack, grown))
    return {"attacks": attacks, "once_a_turn": int(definition.get("once_a_turn") or 0) + int(shape["damage"])}


def _powers_at(definition: Mapping[str, Any], grown: float) -> dict[str, Any]:
    powers = [_d(power) for power in _l(definition.get("powers"))]
    return {"powers": [{**power, **_grown(power, grown)} for power in powers]} if powers else {}


def _grown(row: Mapping[str, Any], grown: float) -> dict[str, int]:
    """A blow's written damage at another level; one that does none does none at any."""
    return {key: max(1, round(int(row[key]) * grown)) for key in ("damage_min", "damage_max") if row.get(key) is not None}


__all__ = ["ARCHETYPES", "ARCHETYPE_TABLE", "Archetype", "DEFAULT_ARCHETYPE", "DEFAULT_KIND", "KINDS", "KIND_TABLE",
           "Kind", "archetype_of", "completed", "derived_archetype", "derived_kind", "kind_fields", "kind_of", "level_range", "matched_kind", "levels_of",
           "numbers_at", "speaks_by_kind", "usual_habitats", "written_level"]
