"""A world's brokers as the campaign's world model keeps them (guilds-and-fixers.md, sections 4, 13 and 15).

The world's ``brokers`` rows come from its play sections (``published_world_setup``); a world that wrote none has
one from its genre kit (Q-310, Q-314), made once at launch or by the version 48 upgrade (``with_default_broker``).
The kits are engine data and name no world (AL021).
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

SOURCES = ("authored", "pressure", "master", "shortage", "haul", "wanted", "person", "story")
DEFAULT_GROUP_PREFIX = "group:broker:"

# The genre kits (Q-314): a fantasy world's guild and a world to come's fixer. Anything else plays the fantasy kit.
_FANTASY_GRADES = (("F", 0, 1), ("E", 10, 3), ("D", 25, 5), ("C", 45, 7), ("B", 70, 9), ("A", 100, 12), ("S", 140, 15))
_FUTURE_GRADES = (("unknown", 0, 1), ("a name", 10, 3), ("known", 25, 6), ("respected", 50, 9), ("legend", 90, 12))
KITS: dict[str, dict[str, Any]] = {
    "fantasy": {
        "name": "the Adventurers' Guild", "channel": "board", "cut": 10,
        "ladder": {"kind": "certified", "story_from": "C",
                   # Q-318: tests a third of the way up and at the top
                   "grades": [{"id": grade, "label": f"rank {grade}", "renown": floor, "level": level,
                               "test": grade in {"D", "S"}} for grade, floor, level in _FANTASY_GRADES]},
        "words": {"broker": "guild", "keeper": "guild clerk", "job": "request", "jobs": "requests",
                  "board": "request board", "grade": "rank", "renown": "merit", "join": "register with",
                  "member": "registered", "report": "report"},
    },
    "future": {
        "name": "the fixer", "channel": "message", "cut": 15,
        "ladder": {"kind": "reputed", "story_from": "known",
                   "grades": [{"id": grade.replace(" ", "-"), "label": grade, "renown": floor, "level": level}
                              for grade, floor, level in _FUTURE_GRADES]},
        "words": {"broker": "fixer", "keeper": "fixer", "job": "gig", "jobs": "gigs", "board": "gig list",
                  "grade": "street cred", "renown": "cred", "join": "get on the books with", "member": "on the books",
                  "report": "ping"},
    },
}
# What a word reads as where neither the broker nor its kit names it.
_PLAIN = {"broker": "broker", "keeper": "keeper", "job": "job", "jobs": "jobs", "board": "board", "grade": "grade",
          "renown": "renown", "join": "join", "member": "member", "report": "report"}
_SOURCE_LABELS = {"authored": "job", "pressure": "hunt", "master": "hunt", "shortage": "supply run", "haul": "haul",
                  "wanted": "bounty", "person": "request", "story": "commission"}


def brokers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's brokers, in their order."""
    return [_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("brokers")) if _s(_d(row).get("id"))]


def broker(simulation: Mapping[str, Any], broker_id: str) -> dict[str, Any]:
    return next((row for row in brokers(simulation) if row.get("id") == broker_id), {})


def kept(row: Mapping[str, Any]) -> bool:
    """Whether a broker can do business: it has a keeper (a default broker waits for one, section 15)."""
    return bool([npc for npc in _l(row.get("keeper_ids")) if _s(npc)])


def word(row: Mapping[str, Any], key: str) -> str:
    """The world's word for ``key`` at this broker ("guild", "gig", "street cred")."""
    return _s(_d(row.get("words")).get(key)) or _PLAIN.get(key, key)


def source_word(row: Mapping[str, Any], source: str) -> str:
    return _s(_d(row.get("words")).get(f"source:{source}")) or _SOURCE_LABELS.get(source, word(row, "job"))


def grades(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(grade) for grade in _l(_d(row.get("ladder")).get("grades")) if _s(_d(grade).get("id"))]


def certified(row: Mapping[str, Any]) -> bool:
    return _s(_d(row.get("ladder")).get("kind")) != "reputed"


def name(row: Mapping[str, Any]) -> str:
    return _s(row.get("name")) or word(row, "broker")


def lists_source(row: Mapping[str, Any], source: str) -> bool:
    """Whether a broker lists work of ``source``: its ``sources`` weights name it above 0, or it names none."""
    weights = _d(row.get("sources"))
    return not weights or int(weights.get(source) or 0) > 0


def opening_name(row: Mapping[str, Any]) -> str:
    """The broker's name where it opens a sentence ("The Wayfarers' Guild keeps...")."""
    text = name(row)
    return text[:1].upper() + text[1:]


def channel(row: Mapping[str, Any]) -> str:
    return _s(row.get("channel")) or "board"


def keepers(row: Mapping[str, Any]) -> list[str]:
    return [_s(npc) for npc in _l(row.get("keeper_ids")) if _s(npc)]


def settlement_of(world: Mapping[str, Any], place_id: str) -> str:
    from app.apps.rpg.rules.survival import land_of

    return _s(land_of(_d(_d(world.get("locations")).get(place_id))).get("settlement"))


def region_of(world: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(world.get("locations")).get(place_id)).get("region_id"))


def home_settlement(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The broker's own settlement: its first place's, else its first keeper's."""
    world = _d(_sections.world_model_of(simulation))
    for place in _l(row.get("location_ids")):
        settlement = settlement_of(world, _s(place))
        if settlement:
            return settlement
    for npc in keepers(row):
        settlement = settlement_of(world, _s(_d(_d(world.get("npcs")).get(npc)).get("location_id")))
        if settlement:
            return settlement
    return ""


def served(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The settlements whose work it lists (section 4): its own ``serves``, else its places' region's settlements
    (a message broker's keeper's region)."""
    own = [_s(settlement) for settlement in _l(row.get("serves")) if _s(settlement)]
    if own:
        return own
    world = _d(_sections.world_model_of(simulation))
    places = [_s(place) for place in _l(row.get("location_ids")) if _s(place)]
    if not places:
        places = [_s(_d(_d(world.get("npcs")).get(npc)).get("location_id")) for npc in keepers(row)]
    regions = {region_of(world, place) for place in places} - {""}
    settlements = {settlement_of(world, place) for place in places} - {""}
    for place_id in _d(world.get("locations")):
        if region_of(world, str(place_id)) in regions:
            settlements.add(settlement_of(world, str(place_id)))
    return sorted(settlements - {""})


def served_regions(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    world = _d(_sections.world_model_of(simulation))
    wanted = set(served(simulation, row))
    return sorted({region_of(world, str(place_id)) for place_id in _d(world.get("locations"))
                   if settlement_of(world, str(place_id)) in wanted} - {""})


def at_post(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the hero can do business with it now: at its board with a keeper there (a ``board`` broker's board is
    read without one), with a keeper (``keeper``), or anywhere (``message``)."""
    from app.apps.rpg.rules import routines

    if channel(row) == "message":
        return True
    return bool(keeper_here(simulation, row)) or (
        channel(row) == "board" and routines.hero_location(simulation) in {_s(place) for place in _l(row.get("location_ids"))})


def keeper_here(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The first of its keepers with the hero now ("" for none), one who takes the hero for somebody else after the
    rest (stealth-and-intrigue.md, 7); a message broker's keeper answers from anywhere."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.gate import known_first

    if channel(row) == "message":
        return next(iter(keepers(row)), "")
    at, present = routines.present_now(simulation)
    if at != routines.hero_location(simulation):
        return ""
    return next((npc for npc in known_first(simulation, keepers(row)) if npc in present), "")


def stranger_to(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Why the keeper here won't do for the hero what they do for a member: they take them for somebody else
    (stealth-and-intrigue.md, 7). "" for one who knows the hero, for nobody here, and by message, where nobody is seen."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    return "" if channel(row) == "message" else only_knows(simulation, keeper_here(simulation, row))


def households_of(world: Mapping[str, Any]) -> dict[str, int]:
    """Each settlement's households in the economy's model (none for a world without one)."""
    from app.apps.rpg.rules.economy.markets import economy_of

    try:
        settlements = _d(_d(economy_of(_d(world))).get("settlements"))
    except (KeyError, TypeError, ValueError):
        return {}
    return {str(sid): int(_d(row).get("households") or 0) for sid, row in settlements.items()}


# --- the genre default (section 15) --------------------------------------------------------------------------------


def kit_of(genre: str) -> dict[str, Any]:
    from app.apps.rpg.rules.player.player_progression_state import genre_kind

    return KITS["future"] if genre_kind(genre) == "future" else KITS["fantasy"]


def _people_by_settlement(world: Mapping[str, Any]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for npc_id, person in sorted(_d(world.get("npcs")).items()):
        if _d(person).get("dead") is True or _d(person).get("stranger"):
            continue
        settlement = settlement_of(world, _s(_d(person).get("location_id")))
        if settlement:
            out.setdefault(settlement, []).append(str(npc_id))
    return out


def _largest_settlement(world: Mapping[str, Any], households: Mapping[str, int]) -> str:
    people = _people_by_settlement(world)
    settlements = sorted({*(settlement_of(world, str(place)) for place in _d(world.get("locations"))), *people} - {""})
    if not settlements:
        return ""
    return min(settlements, key=lambda settlement: (-int(households.get(settlement, 0)),
                                                    -len(people.get(settlement, [])), settlement))


def _group_of(world: Mapping[str, Any]) -> dict[str, str]:
    from app.apps.rpg.rules.consequences import group_members

    return group_members({"world_model": dict(world)})


def default_keeper(world: Mapping[str, Any], settlement: str) -> str:
    """The person there whose group keeps a watch row; else the first by id who belongs to a group; else the first."""
    people = _people_by_settlement(world).get(settlement, [])
    groups = _group_of(world)
    watch_groups = {_s(_d(row).get("group_id")) for row in _l(world.get("watch"))} - {""}
    return (next((npc for npc in people if groups.get(npc) in watch_groups), "")
            or next((npc for npc in people if groups.get(npc)), "")
            or next(iter(people), ""))


def default_broker(world: Mapping[str, Any], genre: str, households: Mapping[str, int] | None = None
                   ) -> tuple[dict[str, Any], dict[str, Any]]:
    """The genre kit's broker for a world with none, and the group row to add (empty when the keeper's group is
    used, or there is no keeper yet): in its largest settlement, kept by ``default_keeper``; with no settlement at
    all, a message broker with no place."""
    kit = kit_of(genre)
    settlement = _largest_settlement(world, households or {})
    keeper = default_keeper(world, settlement) if settlement else ""
    # where its keeper is found, else the settlement's own place
    place = _s(_d(_d(world.get("npcs")).get(keeper)).get("location_id")) or settlement
    group = _group_of(world).get(keeper, "") if keeper else ""
    new_group: dict[str, Any] = {}
    if not group:
        group = f"{DEFAULT_GROUP_PREFIX}{settlement or 'world'}"
        if keeper:
            new_group = {"name": kit["name"][:1].upper() + kit["name"][1:], "summary": "brokers of paid work"}
    slug = (settlement or "world").replace(":", "-")
    row = {**kit_broker(genre, f"broker:default:{slug}", group, keeper, place, settlement), "default": True,
           **({"settlement": settlement} if settlement else {})}
    return row, new_group


def kit_broker(genre: str, broker_id: str, group: str, keeper: str, place: str, settlement: str = "") -> dict[str, Any]:
    """The genre kit's broker row (section 13) for a group, its keeper and its place: the launch default's, and the one
    World Forge drafts for a world that wrote none (section 16)."""
    kit = kit_of(genre)
    return {"id": broker_id, "name": kit["name"], "group_id": group,
            "keeper_ids": [keeper] if keeper else [], "worker_ids": [],
            "location_ids": [place] if place and kit["channel"] != "message" else [],
            "serves": [settlement] if settlement else [],
            "channel": kit["channel"] if place or kit["channel"] == "message" else "message",
            "ladder": kit["ladder"], "joining": {}, "cut": kit["cut"], "open_jobs": True, "rivals": [], "perks": [],
            "words": dict(kit["words"]), "sources": {}, "jobs": []}


def with_keepers(world: dict[str, Any]) -> dict[str, Any]:
    """``world`` with each broker's keepers and workers members of its group (``group_members``) where it doesn't
    hold them so: a broker's people are its group's (guilds-and-fixers.md, 15), and a join on the first turn finds a
    valid group. The world's sections refuse a broker whose people answer for another group."""
    from app.apps.rpg.rules.consequences import group_members

    held = group_members({"world_model": world})
    rows_out = [_d(row) for row in _l(world.get("group_members"))]
    for row in brokers({"world_model": world}):
        group = _s(row.get("group_id"))
        missing = [npc for npc in (*map(_s, _l(row.get("keeper_ids"))), *map(_s, _l(row.get("worker_ids"))))
                   if npc and held.get(npc) != group]
        if not missing:
            continue
        found = next((item for item in rows_out if _s(item.get("group_id")) == group), None)
        if found is None:
            rows_out.append({"group_id": group, "members": missing})
        else:
            found["members"] = [*_l(found.get("members")), *(npc for npc in missing if npc not in _l(found.get("members")))]
    return {**world, "group_members": rows_out} if rows_out != _l(world.get("group_members")) else world


def with_default_broker(world: dict[str, Any], genre: str, households: Mapping[str, int] | None = None
                        ) -> dict[str, Any]:
    """``world`` with the genre's broker when it has none (Q-310): the group row and its keeper's membership written
    here, as the law upgrade adds watch rows, so a join on the first turn finds a valid group."""
    if brokers({"world_model": world}):
        return with_keepers(world)
    row, group = default_broker(world, genre, households)
    out = {**world, "brokers": [row]}
    keeper = next(iter(row["keeper_ids"]), "")
    if group and keeper:
        out["groups"] = {**_d(world.get("groups")), row["group_id"]: group}
        out["group_members"] = [*(_d(item) for item in _l(world.get("group_members"))),
                                {"group_id": row["group_id"], "members": [keeper]}]
    return out


__all__ = ["KITS", "SOURCES", "at_post", "broker", "brokers", "certified", "channel", "default_broker",
           "default_keeper", "grades", "home_settlement", "households_of", "keeper_here", "keepers", "kept", "kit_broker", "kit_of", "lists_source", "name", "opening_name",
           "region_of", "served", "served_regions", "settlement_of", "source_word", "with_default_broker", "with_keepers", "word"]
