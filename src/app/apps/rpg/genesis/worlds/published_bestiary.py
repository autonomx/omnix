"""A published world's creatures: where they live, how they behave and what they do in a fight."""
from __future__ import annotations

import re
from typing import Any, Mapping

from .lore_sections import lore_rows
from .world_play_sections import CreaturePlay, parse_play_sections
from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.rules.ecology import SITE_KINDS, TERRAINS

from .play_sections_nature import SeasonalGrounds
from .published_places import _label_from_id, _mapping, region_play

# A creature's fighting numbers by the world's threat rating for it (the bestiary rates threat, not stats).
_THREAT_STATS: dict[str, dict[str, int]] = {
    "low": {"level": 1, "hp": 10, "defense": 10, "damage_min": 1, "damage_max": 4, "accuracy_bonus": 1, "xp_value": 25},
    "medium": {"level": 3, "hp": 18, "defense": 12, "damage_min": 2, "damage_max": 6, "accuracy_bonus": 2, "xp_value": 60},
    "high": {"level": 5, "hp": 28, "defense": 13, "damage_min": 3, "damage_max": 8, "accuracy_bonus": 3, "xp_value": 120},
    "extreme": {"level": 8, "hp": 45, "defense": 15, "damage_min": 4, "damage_max": 10, "accuracy_bonus": 4, "xp_value": 250},
}
_THREAT_ALIASES = {"minor": "low", "moderate": "medium", "severe": "high", "boss": "extreme", "legendary": "extreme",
                   "mythic": "extreme", "deadly": "extreme", "situational": "low", "variable": "medium",
                   "dangerous": "medium", "elite": "high"}


def threat_stats(threat: str) -> dict[str, int]:
    """A creature's fighting numbers for the world's threat rating of it (an unknown rating is a medium threat)."""
    threat = threat.casefold()
    return dict(_THREAT_STATS.get(_THREAT_ALIASES.get(threat, threat), _THREAT_STATS["medium"]))


MOVING_KINDS = ("beast", "vermin")  # those World Forge may send elsewhere for a season; an author may send any

# A creature's behaviour as its lore tells it, where the world names none (encounters.md): the first that fits.
_BEHAVIOUR_WORDS = (
    ("guards", ("guard", "guardian", "sentinel", "warden", "oath", "oaths", "post", "territorial", "keeper")),
    ("ambushes", ("ambush", "ambushes", "lurk", "lurks", "stalk", "stalks", "stolen face", "disguise", "camouflage")),
    ("calls_allies", ("pack", "swarm", "horde", "splits", "summons", "calls", "hive", "brood")),
    ("flees_when_hurt", ("wolf", "hound", "jackal", "fox", "docile", "skittish", "timid", "cowardly", "scavenger")),
)


# Creatures that can be talked to, where the world does not say (encounters.md): people of a kind, and the knowing.
_SPEAKING_WORDS = ("bandit", "brigand", "thief", "raider", "smuggler", "pirate", "cultist", "knight", "soldier",
                   "guard", "warrior", "mage", "witch", "goblin", "orc", "ogre", "troll", "giant", "archon", "oath",
                   "oaths", "speaks", "talks", "bargains")


def derived_speaks(row: Mapping[str, Any]) -> bool:
    """Whether a creature can be talked to, from its name and traits."""
    lore = " ".join([clean_text(row.get("name")), *map(clean_text, row.get("traits") or ())]).casefold()
    words = f" {' '.join(re.findall(r'[a-z]+', lore))} "
    return any(f" {cue} " in words for cue in _SPEAKING_WORDS)


def derived_behaviour(row: Mapping[str, Any]) -> str:
    """How a creature fights, from its name and traits; ``fights`` when they say nothing of it."""
    lore = " ".join([clean_text(row.get("name")), *map(clean_text, row.get("traits") or ())]).casefold()
    words = f" {' '.join(re.findall(r'[a-z]+', lore))} "
    return next((behaviour for behaviour, cues in _BEHAVIOUR_WORDS if any(f" {cue} " in words for cue in cues)), "fights")


def creature_habitats(row: Mapping[str, Any], play: Any = None) -> dict[str, Any]:
    """Where a world's creature lives (enemies.md, 2): the terrains and site kinds its author wrote, else those its
    name, traits and free-text habitats tell (none where no word fits: it lives anywhere); the regions it keeps to
    (its author's, else World Forge's ``region_ids``); whether it is one of a kind."""
    from app.apps.rpg.rules.ecology import derived_habitats

    authored = {"terrains": list(getattr(play, "terrains", ()) or ()),
                "site_kinds": list(getattr(play, "site_kinds", ()) or ())}
    habitats = authored if any(authored.values()) else derived_habitats(
        row.get("name"), row.get("traits"), row.get("habitats"), row.get("habitat"))
    regions = list(getattr(play, "regions", ()) or ()) or [
        clean_text(region) for region in row.get("region_ids") or () if clean_text(region)]
    return {"habitats": habitats, "regions": regions, "unique": bool(getattr(play, "unique", False))}


def creature_ecology(row: Mapping[str, Any], play: Any = None, *, behaviour: str = "", kind: str = "") -> dict[str, Any]:
    """How common a world's creature is where it lives, its habit of company and who joins it (enemies.md, 3 and 12):
    its author's, else weight 6 and the company its words, behaviour and kind tell."""
    from app.apps.rpg.rules.ecology import DEFAULT_WEIGHT, derived_group

    weight = getattr(play, "encounter_weight", None)
    group = getattr(play, "group", None) or derived_group(
        {"name": row.get("name"), "traits": row.get("traits"), "behaviour": behaviour, "kind": kind})
    return {"encounter_weight": weight or DEFAULT_WEIGHT, "group": group,
            "companions": [clean_text(ref) for ref in getattr(play, "companions", ()) or () if clean_text(ref)]}


def lore_choices(row: Mapping[str, Any]) -> dict[str, Any]:
    """What World Forge chose for a creature from the game's closed lists (enemies.md, 14), as ``CreaturePlay``
    fields, each kept only when it is on its list: its kind, archetype, company and behaviour, the terrain and site
    kind it lives in, its regions, how common it is, and how it likes to stand, its build and its pace
    (fight-tactics.md, 13). The lore row has them under names of their own, since publishing play takes every play field
    off it; a world published before that has four of them under the play field's name."""
    from app.apps.rpg.rules.combat.distance import PACES, SIZE_WORDS, ranged_foe
    from app.apps.rpg.rules.combat.habits import HABITS
    from app.apps.rpg.rules.creature_kinds import ARCHETYPES, KINDS
    from app.apps.rpg.rules.designs import BEHAVIOURS, WEIGHT_WORDS
    from app.apps.rpg.rules.ecology import GROUPS

    named = (("kind", "creature_kind", KINDS), ("archetype", "creature_archetype", ARCHETYPES),
             ("group", "creature_company", GROUPS), ("behaviour", "creature_behaviour", BEHAVIOURS))
    chosen: dict[str, Any] = {}
    for key, own, values in named:
        word = next((word for word in (clean_text(row.get(own)), clean_text(row.get(key))) if word in values), "")
        if word:
            chosen[key] = word
    moves = clean_text(row.get("fights_from"))
    if moves in HABITS and (moves != "keep_away" or ranged_foe({**row, "tags": row.get("traits")})):
        chosen["moves"] = moves  # nobody keeps away without a shot: it fights by its archetype
    if clean_text(row.get("build")) in SIZE_WORDS:
        chosen["size"] = SIZE_WORDS[clean_text(row.get("build"))]
    if clean_text(row.get("pace_word")) in PACES:
        chosen["pace"] = clean_text(row.get("pace_word"))
    if clean_text(row.get("terrain")) in TERRAINS:
        chosen["terrains"] = (clean_text(row.get("terrain")),)
    if clean_text(row.get("site_kind")) in SITE_KINDS:
        chosen["site_kinds"] = (clean_text(row.get("site_kind")),)
    regions = tuple(clean_text(region) for region in row.get("region_ids") or () if clean_text(region))
    if regions:
        chosen["regions"] = regions
    season, away = clean_text(row.get("away_season")), clean_text(row.get("away_terrain"))
    if season in SEASON_ORDER and away in TERRAINS and row.get("creature_kind") in MOVING_KINDS:
        chosen["grounds"] = (SeasonalGrounds(seasons=(season,), terrains=(away,)),)  # where it goes (living-nature.md, 3.1)
    if clean_text(row.get("how_common")) in WEIGHT_WORDS:
        chosen["encounter_weight"] = WEIGHT_WORDS[clean_text(row.get("how_common"))]
    if clean_text(row.get("carries")) == "bite":  # what its bite gives (disease-and-medicine.md, 13)
        chosen["carries"] = "bite"
    return chosen


def bestiary_mechanics(revision: Any) -> dict[str, Any]:
    """The world's creatures as combat definitions: numbers by threat, its weakness stuns it for a turn, and it
    behaves as the world says (else as its lore tells, ``derived_behaviour``)."""

    from app.apps.rpg.rules.creature_kinds import kind_fields, matched_kind, speaks_by_kind

    canon = _mapping(getattr(revision, "canon", None))
    played = {entry.id: entry for entry in parse_play_sections(canon)[0].bestiary}
    masters = {row["master"]["creature"] for row in region_play(canon).values() if row.get("master")}
    creatures: dict[str, Any] = {}
    for row in lore_rows(canon, "bestiary"):
        creature_id = clean_text(row.get("id"))
        if not creature_id:
            continue
        threat = clean_text(row.get("threat")).casefold()
        stats = threat_stats(threat)
        # Its author's play, with what it leaves out taken from World Forge's choices (enemies.md, 14).
        play = played.get(creature_id)
        chosen = {**lore_choices(row), **({"unique": True} if creature_id in masters else {})}
        if chosen:
            play = (CreaturePlay(id=creature_id, **chosen) if play is None
                    else play.model_copy(update={key: value for key, value in chosen.items() if not getattr(play, key)}))
        if play is not None and play.stats is not None:
            stats = play.stats.model_dump()
        weakness = clean_text(row.get("weakness"))
        aliases = [part.strip() for part in re.split(r",|\band\b|\bor\b", weakness) if part.strip()]
        boss = threat in {"boss", "extreme", "legendary"} or bool(play is not None and play.phases)
        effect = (play.weakness_effect if play is not None and play.weakness_effect else "stun")
        creatures[creature_id] = {
            "definition_id": creature_id,
            "definition_revision": int(getattr(revision, "revision", 1) or 1),
            "name": clean_text(row.get("name")) or _label_from_id(creature_id),
            **stats,
            "armor": 0,
            "initiative_bonus": 1 if "fast" in " ".join(row.get("traits") or ()).casefold() else 0,
            "morale_threshold": 35,
            "tags": [clean_text(trait) for trait in row.get("traits") or () if clean_text(trait)],
            "budget_cost": stats["xp_value"],
            "vulnerabilities": (
                [{"trigger_tag": weakness, "aliases": aliases, "condition": "stunned", "duration_turns": 1, "magnitude": 1,
                  "effect": effect}]
                if weakness else []
            ),
            # EV-2: what blunts its hurt, a boss's phases, a fight with no escape, and what it regains when left (a
            # boss half of what it lost, by default; another all of it, as before).
            "resists": list(play.resists) if play is not None else [],
            **({"harm": play.harm.model_dump(mode="json", exclude_defaults=True)} if play is not None and play.harm else {}),
            "phases": [phase.model_dump(exclude_none=True) for phase in play.phases] if play is not None else [],
            "no_escape": bool(play is not None and play.no_escape),
            "recovers": (play.recovers if play is not None and play.recovers is not None else 0.5 if boss else 1.0),
            "boss": boss,
            # Its author's word, else World Forge's, else its lore's.
            "behaviour": (play.behaviour if play is not None and row.get("behaviour") else None)
            or chosen.get("behaviour") or derived_behaviour(row),
            "threat": threat,
            "loot": [drop.model_dump() for drop in play.loot] if play is not None else [],
            **creature_habitats(row, play),
            "source": "published_world_bestiary",
        }
        creature = creatures[creature_id]
        if seen := clean_text(row.get("summary")):  # what it is to anyone who meets it, for the narrator
            creature["summary"] = seen
        # What it is (enemies.md, 6), its company by it (12), then how it fights and the levels it is met at (6, 7).
        named = getattr(play, "kind", None) or matched_kind(creature["name"], creature["tags"])
        creature.update(creature_ecology(row, play, behaviour=creature["behaviour"], kind=named))
        creature.update(kind_fields(
            creature["name"], creature["tags"], level=int(stats.get("level") or 1), group=creature["group"],
            single=boss or creature["unique"] or creature_id in masters, kind=named,
            archetype=getattr(play, "archetype", None),
            levels=play.levels.model_dump() if play is not None and play.levels is not None else None))
        # Whether it talks: its author's word, else its kind's; by its lore, for a kind that may or may not and for
        # one no word told (a beast only by default).
        if play is not None and play.family:  # its family, the rank it stands for, its champions (enemies.md, 8)
            creature["family"] = play.family
        if play is not None and play.rank:
            creature["rank"] = play.rank
        if play is not None and play.champion_names:
            creature["champion_names"] = list(play.champion_names)
        # How many points it has, and the attacks it names (action-points.md, 6); without them it strikes once.
        if play is not None and play.points:
            creature["points"] = play.points
        if play is not None and play.attacks:
            creature["attacks"] = [attack.model_dump(exclude_none=True) for attack in play.attacks]
        if play is not None and play.powers:  # its powers, or the mark that it has one (powers.md, 7)
            creature["powers"] = [power.model_dump(exclude_none=True) for power in play.powers]
        if play is not None and play.power_user:
            creature["power_user"] = play.power_user
        if play is not None and play.ammunition:  # the shots it may leave (ammunition.md, 6)
            creature["ammunition"] = play.ammunition
        if play is not None and play.carries == "bite":  # what its bite gives (disease-and-medicine.md, 13)
            creature["carries"] = play.carries
        # How it fights on the map, as far as somebody said (fight-tactics.md, 13).
        creature.update({key: value for key in ("moves", "tactics", "size", "reach", "pace")
                         if (value := getattr(play, key, None))})
        # Where it goes with the year (living-nature.md, 3.1).
        if play is not None and play.grounds:
            creature["grounds"] = [{key: list(value) for key, value in entry.model_dump().items() if value}
                                   for entry in play.grounds]
        if play is not None and play.follows:
            creature["follows"] = play.follows
        # Whether it can be an animal of the hero's, what it eats, and what it costs (living-nature.md, 5 and 9).
        if play is not None and play.tame is not None:
            creature["tame"] = play.tame
        creature.update({key: value for key in ("diet", "large", "price_meals", "bred")
                         if (value := getattr(play, key, None))})
        if named:  # somebody or a word told what it is: it doesn't only pass for a beast (5.1)
            creature["kind_told"] = True
        if play is not None and play.signature:  # a boss's own (enemies.md, 10)
            creature["signature"] = play.signature
        if play is not None and play.entrance:
            creature["entrance"] = play.entrance
        lore_speaks = derived_speaks(row)
        creature["speaks"] = (row["speaks"] is True if "speaks" in row
                              else speaks_by_kind(creature["kind"], lore_speaks) if named else lore_speaks)
    return {"creatures": creatures} if creatures else {}
