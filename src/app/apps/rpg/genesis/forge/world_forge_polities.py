"""World Forge's polities (politics.md, section 23): the faction stage may write a ``polity`` block on a faction that
governs, and publication keeps only what the world can hold.

The block is a proposal. ``POLITY_CONTRACT`` is what the faction architect is told it may write; ``forged_polities``
cleans each block against the forged canon before release, deterministically: an unknown kit becomes the era's, an
unknown form the kit's first; ground and seat keep only the world's places and regions; an office's holder only the
world's people; blocs and shares are shared out to sum to 100; a liege only another polity, and a vassalage that would
close a cycle is dropped; ground another polity already holds (by id order), or a place inside another's region, is
dropped unless the two are liege and vassal. The release's checks (``polities.checks``) then hold for a forged world as
for an authored one.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.genesis.worlds.lore_sections import lore_location_rows, lore_rows
from app.apps.rpg.genesis.worlds.published_finds import without_hidden
from app.apps.rpg.rules import political_kits as K
from app.apps.rpg.rules.politics import polities as P

OFFICES_MOST, BLOCS_MOST = 8, 6


def polity_contract() -> dict[str, Any]:
    """What the faction architect may write on a faction that governs ground or acts as a power in one."""
    return {
        "field": "polity",
        "when": ("Only on a faction that governs: a realm, city, council, corporation that rules ground, clan, warlord "
                 "band, theocracy or syndicate. Leave it out for a faction that holds no political power."),
        "shape": {
            "kit": f"one of {sorted(K.KITS)}, the one that fits the world's flavour (lords are feudal, "
                   "megacorporations corporate, a crime family a syndicate)",
            "form": f"one of {[K.RULER, K.COUNCIL, K.RULER_AND_COUNCIL]}",
            "ground": "region or location ids from the dependencies that it is sovereign over",
            "seat": "the location id it sits at",
            "liege": "another governing faction's id, when this one is its vassal",
            "offices": {"<office id>": {"title": "in the world's words", "kind": f"one of {list(P.OFFICE_KINDS)}",
                                        "holder": "an npc id from the dependencies, or empty",
                                        "succession": f"one of {list(P.SUCCESSIONS)}",
                                        "eligibility": f"one of {list(P.ELIGIBILITY)}", "bloc": "a bloc id"}},
            "blocs": {"<bloc id>": {"name": "in the world's words", "influence": "0-100, all blocs summing to 100",
                                    "stances": "issue -> -2..2 (scarcity, crime, beasts, treasury, trade, order, sickness)"}},
            "shares": "corporate only: holder id -> percent, summing to 100",
            "creed": "a theocracy's or sect's creed: the creed entity id from the dependencies whose faith it serves",
            "honours_sanctuary": "true when it lets the hunted shelter in its creeds' sanctuaries",
            "blocs.<bloc id>.devout": "true on a bloc of the faithful",
            "naming": "kit -> a name for a polity made in play, with {place} and {founder}, in the world's words",
        },
    }


def _shared(weights: Mapping[str, int], total: int = 100) -> dict[str, int]:
    """Weights shared out to sum to ``total`` by largest remainder (ties by key); equal shares when all are 0."""
    keys = sorted(weights)
    if not keys:
        return {}
    raw = {key: max(0, weights[key]) for key in keys}
    whole = sum(raw.values())
    if not whole:
        raw, whole = dict.fromkeys(keys, 1), len(keys)
    out = {key: raw[key] * total // whole for key in keys}
    rest = total - sum(out.values())
    for key in sorted(keys, key=lambda key: (-(raw[key] * total % whole), key))[:rest]:
        out[key] += 1
    return out


def _int(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    try:
        return int(float(_s(value)))
    except ValueError:
        return 0


def cleaned(block: Mapping[str, Any], *, era: str, places: set[str], people: set[str], polities: set[str],
            self_id: str, creeds: Collection[str] = frozenset()) -> dict[str, Any]:
    """One faction's ``polity`` block as the world can hold it: its ``creed`` only one of the world's ``creeds``
    (belief-and-culture.md, section 13)."""
    kit = K.kit_of(block, era)
    out: dict[str, Any] = {"kit": kit.id,
                           "form": _s(block.get("form")) if _s(block.get("form")) in kit.forms else kit.forms[0]}
    ground = sorted({_s(scope) for scope in _l(block.get("ground")) if _s(scope) in places}) if kit.sovereign else []
    if ground:
        out["ground"] = ground
    if _s(block.get("seat")) in places:
        out["seat"] = _s(block["seat"])
    for key in ("name", "liege"):
        value = _s(block.get(key))
        if value and (key != "liege" or (value in polities and value != self_id)):
            out[key] = value
    if _s(block.get("creed")).casefold() in creeds:
        out["creed"] = _s(block["creed"]).casefold()
    if block.get("honours_sanctuary") is True:
        out["honours_sanctuary"] = True
    if out.get("liege") and _d(block.get("owes")):
        out["owes"] = {_s(key): max(0, _int(value)) for key, value in sorted(_d(block.get("owes")).items()) if _s(key)}
    offices = {}
    for oid, row in sorted(_d(block.get("offices")).items())[:OFFICES_MOST]:
        row = _d(row)
        holder = _s(row.get("holder"))
        # The groups are written before the people, so most offices name nobody: open, and succession fills them from the
        # group's own members (politics.md, 12); one whom the world calls by the title has it from the start.
        offices[_s(oid)] = {**{key: _s(row.get(key)) for key in ("title", "kind", "succession", "eligibility", "bloc")
                               if _s(row.get(key))},
                            **({"holder": holder} if holder in people else {"holder": "", "vacant": True})}
    blocs = {_s(bid): _d(row) for bid, row in sorted(_d(block.get("blocs")).items())[:BLOCS_MOST] if _s(bid)}
    if blocs:
        influence = _shared({bid: _int(row.get("influence")) for bid, row in blocs.items()})
        out["blocs"] = {bid: {**{key: row[key] for key in ("name", "stances", "public", "leanings") if key in row},
                              **({"devout": True} if row.get("devout") is True else {}),
                              "influence": influence[bid]} for bid, row in blocs.items()}
    if offices:
        known = set(out.get("blocs", {}))
        out["offices"] = {oid: {key: value for key, value in row.items() if key != "bloc" or value in known}
                          for oid, row in offices.items()}
    if kit.id == "corporate":
        shares = {_s(key): _int(value) for key, value in _d(block.get("shares")).items()
                  if _s(key) in people or _s(key) in polities}
        if shares:
            out["shares"] = _shared(shares)
    blocs_in = sorted({_s(pid) for pid in _l(block.get("blocs_in")) if _s(pid) in polities and _s(pid) != self_id})
    if blocs_in:
        out["blocs_in"] = blocs_in
    naming = {_s(key): _s(value) for key, value in sorted(_d(block.get("naming")).items())
              if _s(key) in K.KITS and _s(value)}
    if naming:
        out["naming"] = naming
    if _d(block.get("words")):
        out["words"] = {_s(key): _s(value) for key, value in sorted(_d(block["words"]).items()) if _s(key)}
    return out


def _settled(blocks: dict[str, dict[str, Any]], regions: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """No vassalage cycle, and each scope one sovereign's (by id order) but a liege's and its vassal's."""
    lieges: dict[str, str] = {}
    for pid in sorted(blocks):
        liege = _s(blocks[pid].get("liege"))
        at, seen = liege, {pid}
        while at and at not in seen:
            seen.add(at)
            at = lieges.get(at, "")
        if liege and at in seen and at:
            blocks[pid] = {key: value for key, value in blocks[pid].items() if key not in ("liege", "owes")}
            continue
        if liege:
            lieges[pid] = liege

    def related(a: str, b: str) -> bool:
        return lieges.get(a) == b or lieges.get(b) == a

    held: dict[str, str] = {}
    for pid in sorted(blocks):
        kept = []
        for scope in blocks[pid].get("ground", ()):
            other = held.get(scope) or held.get(_s(regions.get(scope)))
            inner = next((place for place, region in regions.items() if region == scope and held.get(place)), "")
            if (other and not related(pid, other)) or (inner and not related(pid, held[inner])):
                continue
            held.setdefault(scope, pid)
            kept.append(scope)
        if kept:
            blocks[pid]["ground"] = kept
        else:
            blocks[pid].pop("ground", None)
    return blocks


def forged_polities(canon: Mapping[str, Any], topology: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The canon with each governing faction's ``polity`` block cleaned (the module's rules); a canon with none is
    returned as it was."""
    entities = canon.get("entities")
    rows = entities.values() if isinstance(entities, Mapping) else entities or ()
    governing = {_s(_d(row).get("id")): _d(row) for row in rows
                 if isinstance(_d(row).get("polity"), Mapping) and _s(_d(row).get("id"))}
    if not governing:
        return dict(canon)
    era = _s(_d(canon.get("travel")).get("era"))
    locations = without_hidden(lore_location_rows(canon, _d(topology)))
    regions = {_s(row.get("id")): _s(row.get("region_id")) for row in locations if _s(row.get("id"))}
    places = set(regions) | {_s(row.get("id")) for row in lore_rows(canon, "regions")} | set(regions.values())
    places.discard("")
    people = {_s(row.get("id")) for row in lore_rows(canon, "characters")} - {""}
    creeds = {_s(_d(row).get("id")) for row in _l(_d(canon.get("belief")).get("creeds"))} - {""}
    blocks = {pid: cleaned(_d(row["polity"]), era=era, places=places, people=people, polities=set(governing),
                           self_id=pid, creeds=creeds) for pid, row in sorted(governing.items())}
    blocks = _settled(blocks, regions)
    out = dict(canon)
    if isinstance(entities, Mapping):
        out["entities"] = {key: ({**_d(row), "polity": blocks[_s(_d(row).get("id"))]}
                                 if _s(_d(row).get("id")) in blocks else row) for key, row in entities.items()}
    else:
        out["entities"] = [({**_d(row), "polity": blocks[_s(_d(row).get("id"))]}
                            if _s(_d(row).get("id")) in blocks else row) for row in rows]
    return out


__all__ = ["cleaned", "forged_polities", "polity_contract"]
