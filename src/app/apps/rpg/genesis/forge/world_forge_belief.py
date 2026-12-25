"""World Forge's creeds and cultures (belief-and-culture.md, section 13): the ``cultures`` stage may write a closed
``culture`` block on a culture it forges, the "Creeds and Beliefs" stage (``pantheon``, a genre profile's ``creeds``) a
closed ``creed`` block on a faith, and publication gathers them into the world's ``belief`` block,
keeping only what the world can hold.

The blocks are proposals. ``culture_contract`` and ``creed_contract`` are what the two stages are told they may write;
``forged_belief`` cleans them against the forged canon before release, deterministically: closed fields keep only
their lists' values, places only the world's places and regions, days only days of the engine's default calendar (a
forged world writes no structured calendar), a place's creeds at most six and a thousand thousandths; then a creed,
culture or place entry the import would still refuse is dropped, until the block passes the import's checks
(``rules/belief/world.checked``). A draft whose words harm a child is refused outright (Q-482).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import DEFAULT_DAYS_PER_WEEK, DEFAULT_DAYS_PER_YEAR
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

from .world_forge_leisure import contest_word

CHILD_HARM = "harms_a_child"
_RULES = ("Invent the world's own faiths: never a real-world religion, its gods, scriptures, prophets or names, and no "
          "doctrine on real-world questions. No rite, taboo, penance or description harms, binds or offers a child.")


class ForgedBeliefRefused(ValueError):
    """A forged creed or culture whose words harm a child (Q-482): publication refuses the draft."""


def culture_contract() -> dict[str, Any]:
    """What the culture architect may write on a culture: how its people live, in closed fields."""
    from app.apps.rpg.rules.belief import world as W

    return {
        "field": "culture",
        "rules": _RULES,
        "shape": {
            "hospitality": f"one of {list(W.HOSPITALITY)}", "outsiders": f"one of {list(W.OUTSIDERS)}",
            "naming": f"one of {list(W.NAMINGS)}",
            "taboos": f"up to {W.MOST_TABOOS} of {list(W.CULTURE_TABOOS)}, or eat:<goods> / drink:<goods>",
            "funeral": {"kind": f"one of {list(W.FUNERALS)}", "words": "what is said, in the world's words"},
            "festivals": f"up to {W.MOST_FESTIVALS} of {{name, day_of_year (1-360), contest}}; contest is the name of the "
                         "game of skill or of the body its fair is held for, one of the games this stage names",
            "regions": "the region or settlement ids from the dependencies where this culture is how people live",
        },
    }


def creed_contract() -> dict[str, Any]:
    """What the creeds architect may write on a faith, an ancestor cult, a philosophy or an ideology."""
    from app.apps.rpg.rules.belief import world as W
    from app.apps.rpg.rules.dialogue.profiles import LEANINGS, STANCES
    from app.apps.rpg.rules.player.tree import CHECK_KINDS

    return {
        "field": "creed",
        "rules": _RULES,
        "shape": {
            "kind": f"one of {list(W.KINDS)}", "followers_called": "what its believers are called",
            "tenets": f"up to {W.MOST_TENETS} of leaning -> stance; leanings {list(LEANINGS)}, stances {list(STANCES)}",
            "taboos": f"up to {W.MOST_TABOOS} of {list(W.CREED_TABOOS)}, or eat:<goods> / drink:<goods>",
            "rites": f"any of {list(W.RITES)}", "penances": f"any of {list(W.PENANCES)}",
            "officiant_roles": "words of the roles that lead its rites, as a person's role says them, such as priest; "
                               "someone of the world must hold one, or no service, initiation or confession is ever held",
            "observance_days": f"up to {W.MOST_OBSERVANCE_DAYS} of {{name, day_of_year (1-360), no_work}}",
            "rest_day": "{weekday (1-7), name, no_work}", "service_hours": "{from_hour, to_hour}",
            "observance_places": "[{location: a location id from the dependencies, primary, pilgrimage}]",
            "sanctuary": "true when its places shelter the hunted", "rite_effect": f"one of {list(CHECK_KINDS)} or none",
            "heresy_of": "another creed's entity id, when it broke from that one",
            "held_in": "region or settlement id -> its believers there, in thousandths of the people (0-1000)",
        },
    }


def _id(entity_id: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "_:-" else "-" for ch in entity_id.casefold())[:80]


def _days(raw: Any, keys: tuple[str, ...]) -> list[dict[str, Any]]:
    """Days of the year on the engine's default calendar (a forged world writes no structured calendar)."""
    return [{key: _d(row)[key] for key in keys if key in _d(row)} for row in _l(raw)
            if isinstance(_d(row).get("day_of_year"), int) and not isinstance(_d(row).get("day_of_year"), bool)
            and 1 <= _d(row)["day_of_year"] <= DEFAULT_DAYS_PER_YEAR]


def _creed(entity: Mapping[str, Any], block: Mapping[str, Any], places: set[str], ids: Mapping[str, str]) -> dict[str, Any]:
    from app.apps.rpg.rules.belief import world as W

    row: dict[str, Any] = {"id": ids[_s(entity.get("id"))], "name": _s(entity.get("name")),
                           "description": _s(block.get("description")) or _s(entity.get("short_summary"))}
    from app.apps.rpg.rules.dialogue.profiles import LEANINGS, STANCES
    from app.apps.rpg.rules.player.tree import CHECK_KINDS

    for key in ("followers_called", "secret"):
        if _s(block.get(key)):
            row[key] = _s(block.get(key))
    if _s(block.get("kind")) in W.KINDS:
        row["kind"] = _s(block.get("kind"))
    if _s(block.get("rite_effect")) in CHECK_KINDS:
        row["rite_effect"] = _s(block.get("rite_effect"))
    row["tenets"] = dict([(_s(key), _s(value)) for key, value in _d(block.get("tenets")).items()
                          if _s(key) in LEANINGS and _s(value) in STANCES][:W.MOST_TENETS])
    row["taboos"] = [taboo for taboo in (_s(item) for item in _l(block.get("taboos")))
                     if taboo in W.CREED_TABOOS or any(taboo.startswith(p) and len(taboo) > len(p) for p in W.GOODS_TABOOS)]
    row["rites"] = [rite for rite in (_s(item) for item in _l(block.get("rites"))) if rite in W.RITES]
    row["officiant_roles"] = [_s(item) for item in _l(block.get("officiant_roles")) if _s(item)]
    row["penances"] = [item for item in (_s(entry) for entry in _l(block.get("penances"))) if item in W.PENANCES]
    row["observance_days"] = _days(block.get("observance_days"), ("name", "day_of_year", "no_work"))[:W.MOST_OBSERVANCE_DAYS]
    rest, hours = _d(block.get("rest_day")), _d(block.get("service_hours"))
    weekday = rest.get("weekday")
    if isinstance(weekday, int) and not isinstance(weekday, bool) and 1 <= weekday <= DEFAULT_DAYS_PER_WEEK:
        row["rest_day"] = {"weekday": weekday, "name": _s(rest.get("name")), "no_work": rest.get("no_work") is True}
    start, end = hours.get("from_hour"), hours.get("to_hour")
    if all(isinstance(value, int) and not isinstance(value, bool) for value in (start, end)) and 0 <= start < end <= 24:
        row["service_hours"] = {"from_hour": start, "to_hour": end}
    row["observance_places"] = [{"location": _s(_d(item).get("location")), "primary": _d(item).get("primary") is True,
                                 "pilgrimage": _d(item).get("pilgrimage") is True}
                                for item in _l(block.get("observance_places")) if _s(_d(item).get("location")) in places]
    row["sanctuary"] = block.get("sanctuary") is True
    heresy = ids.get(_s(block.get("heresy_of")), "")
    if heresy and heresy != row["id"]:
        row["relations"] = [{"heresy_of": heresy}]
    return row


def _culture(entity: Mapping[str, Any], block: Mapping[str, Any], ids: Mapping[str, str]) -> dict[str, Any]:
    from app.apps.rpg.rules.belief import world as W

    row: dict[str, Any] = {"id": ids[_s(entity.get("id"))], "name": _s(entity.get("name")),
                           "description": _s(block.get("description")) or _s(entity.get("short_summary"))}
    for key, allowed in (("hospitality", W.HOSPITALITY), ("outsiders", W.OUTSIDERS), ("naming", W.NAMINGS)):
        if _s(block.get(key)) in allowed:
            row[key] = _s(block.get(key))
    row["taboos"] = [taboo for taboo in (_s(item) for item in _l(block.get("taboos")))
                     if taboo in W.CULTURE_TABOOS or any(taboo.startswith(p) and len(taboo) > len(p) for p in W.GOODS_TABOOS)]
    funeral = _d(block.get("funeral"))
    if _s(funeral.get("kind")) in W.FUNERALS:
        row["funeral"] = {"kind": _s(funeral["kind"]), "words": _s(funeral.get("words"))}
    row["festivals"] = [{**{key: day[key] for key in ("name", "day_of_year") if key in day}, **contest_word(day)}
                        for day in _days(block.get("festivals"), ("name", "day_of_year", "contest"))][:W.MOST_FESTIVALS]
    return row


def _settled_shares(held: Mapping[str, int]) -> dict[str, int]:
    """A place's creeds: the six largest (ties by id), scaled down to a thousand thousandths when past it."""
    from app.apps.rpg.rules.belief import world as W

    kept = dict(sorted(held.items(), key=lambda pair: (-pair[1], pair[0]))[:W.MOST_CREEDS_A_PLACE])
    whole = sum(kept.values())
    if whole > W.SHARE_WHOLE:
        kept = {key: value * W.SHARE_WHOLE // whole for key, value in kept.items()}
    return dict(sorted(kept.items()))


def _repaired(belief: dict[str, Any]) -> dict[str, Any]:
    """What the import would refuse but code can mend: a taboo no day triggers, a confession with no penance, a
    settlement's observance places with no single primary, a place two creeds hold, a second pilgrimage place."""
    owner: set[str] = set()
    pilgrimage = False
    for row in belief["creeds"]:
        no_work = bool(_d(row.get("rest_day")).get("no_work")) or any(day.get("no_work") is True
                                                                       for day in row["observance_days"])
        if not no_work:
            row["taboos"] = [taboo for taboo in row["taboos"] if taboo != "work_on_rest_day"]
        places = []
        for place in row["observance_places"]:
            if place["location"] in owner:
                continue
            owner.add(place["location"])
            place["pilgrimage"] = place["pilgrimage"] and not pilgrimage
            pilgrimage = pilgrimage or place["pilgrimage"]
            place["primary"] = not places  # each place stands for its own settlement: the first is the primary
            places.append(place)
        row["observance_places"] = places
        settable = [item for item in row["penances"] if item == "fast" or (item == "gift" and places)
                    or (item == "pilgrimage" and any(place["pilgrimage"] for place in places))]
        if not settable:
            row["rites"] = [rite for rite in row["rites"] if rite != "confession"]
    return belief


def _pointed(finding: str, belief: Mapping[str, Any]) -> tuple[str, str]:
    """The part (creeds, cultures, places) and the entry a finding names (ids may hold ``:`` and ``.``): the longest
    known id the finding's path starts with, "" for one about the part as a whole."""
    for part in ("creeds", "cultures", "places"):
        if finding.startswith(part + ".") or finding.startswith(part + ":"):
            known = belief[part] if part == "places" else [row["id"] for row in belief[part]]
            names = [name for name in known if finding.startswith(f"{part}.{name}.") or finding.startswith(f"{part}.{name}:")]
            return part, max(names, key=len, default="")
    return "", ""


def forged_belief(canon: Mapping[str, Any], topology: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The canon with a ``belief`` block gathered from its cultures' ``culture`` and its faiths' ``creed`` blocks, kept
    to what the world holds and passing the import's checks; a canon with neither is returned as it was. Raises
    ``ForgedBeliefRefused`` for words harming a child."""
    from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows
    from app.apps.rpg.genesis.worlds.published_finds import without_hidden
    from app.apps.rpg.rules.belief.world import checked

    entities = canon.get("entities")
    rows = [_d(row) for row in (entities.values() if isinstance(entities, Mapping) else entities or ())]
    creeds = sorted((row for row in rows if _d(row.get("creed")) and _s(row.get("id"))), key=lambda row: _s(row["id"]))
    cultures = sorted((row for row in rows if _d(row.get("culture")) and _s(row.get("id"))), key=lambda row: _s(row["id"]))
    if not creeds and not cultures:
        return dict(canon)
    locations = {_s(row.get("id")): row for row in without_hidden(lore_location_rows(canon, _d(topology))) if _s(row.get("id"))}
    regions = {_s(row.get("id")) for row in lore_rows(canon, "regions")} - {""}
    scopes = set(locations) | regions
    ids = {_s(row["id"]): _id(_s(row["id"])) for row in (*creeds, *cultures)}
    belief: dict[str, Any] = {"creeds": [_creed(row, _d(row["creed"]), set(locations), ids) for row in creeds],
                              "cultures": [_culture(row, _d(row["culture"]), ids) for row in cultures]}
    places: dict[str, dict[str, Any]] = {}
    for row in creeds:
        for scope, share in sorted(_d(_d(row["creed"]).get("held_in")).items()):
            if _s(scope) in scopes and isinstance(share, int) and not isinstance(share, bool) and share > 0:
                places.setdefault(_s(scope), {}).setdefault("creeds", {})[ids[_s(row["id"])]] = min(share, 1000)
    for row in cultures:
        for scope in _l(_d(row["culture"]).get("regions")) or _l(row.get("region_ids")):
            if _s(scope) in scopes:
                places.setdefault(_s(scope), {}).setdefault("culture", ids[_s(row["id"])])
    belief["places"] = {scope: {"creeds": _settled_shares(_d(entry.get("creeds"))),
                                **({"culture": entry["culture"]} if entry.get("culture") else {})}
                        for scope, entry in sorted(places.items())}
    belief = _repaired(belief)
    # drop what the import still refuses, by where it points, until nothing is (each pass drops at least one entry)
    for _ in range(len(belief["creeds"]) + len(belief["cultures"]) + len(belief["places"]) + 1):
        _cleaned, findings = checked(belief, calendar={}, locations=locations, regions=regions)
        if not findings:
            break
        if any(finding.endswith(":" + CHILD_HARM) for finding in findings):
            raise ForgedBeliefRefused("world_forge_belief_refused:" + ",".join(
                finding for finding in findings if finding.endswith(":" + CHILD_HARM)))
        part, name = _pointed(findings[0].removeprefix("belief_invalid:"), belief)
        if part in ("creeds", "cultures") and name:
            belief[part] = [row for row in belief[part] if row["id"] != name]
            belief["places"] = {scope: {**entry, "creeds": {key: value for key, value in entry["creeds"].items()
                                                           if key != name}}
                                if part == "creeds" else {key: value for key, value in entry.items()
                                                          if not (key == "culture" and value == name)}
                                for scope, entry in belief["places"].items()}
        elif part == "places" and name:
            belief["places"].pop(name, None)
        else:  # a finding about the creeds as a whole: the second pilgrimage place, mended above
            belief["creeds"] = belief["creeds"][:-1]
    out = dict(canon)
    kept = {key: value for key, value in belief.items() if value}
    if kept:
        out["belief"] = kept
    return out


__all__ = ["CHILD_HARM", "ForgedBeliefRefused", "creed_contract", "culture_contract", "forged_belief"]
