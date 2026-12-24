"""The services a hero's growth needs from the world's people (docs/rpg/design/ability-trees.md, phase 4).

An augment (cyberware, a bound rune, a sea witch's charm) is installed and taken out by a person of the world's
installer kind; a respec, every point spent on skills, abilities and attributes given back, by a person of its
service kind. Both are turns with that person, here: they cost money and time, and the world's tree says who and how
much. Pure: it reads the campaign and returns the changes; no model decides any of it.

An install takes the augment's item from the pack (a carried one named by its id, its ``augment_id`` or its name),
and costs the world's install price (default its value / 2); an installer can supply one the hero does not carry, at
its value on top. A hero holds as many augments as the world's capacity (default 3 + their constitution modifier).
Taking one out costs the install price again and puts its item back in the pack; the abilities that need it stop
working until it is back in (their points stay spent). A respec costs 20 x points given back x the hero's level (the
world may set its own price) and an evening; the skills fall to the path's free ranks with their practice kept, so a
refunded rank can be bought again at once; augments stay installed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    AugmentInstalled,
    AugmentRemoved,
    ItemAdded,
    ItemRemoved,
    PointsRefunded,
    PurseChanged,
    StateChange,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy.trade import coins, copper
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as _tree

INSTALL_MINUTES = 60
RESPEC_MINUTES = 240  # an evening


@dataclass(frozen=True)
class ServiceOutcome:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 0
    detail: dict[str, Any] = field(default_factory=dict)


def _refused(line: str, **detail: Any) -> ServiceOutcome:
    return ServiceOutcome(lines=[line], refused=True, detail=detail)


def _parts(document: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    simulation = _d(_sections.simulation_state_of(document))
    return (_d(_d(document.get("state")).get("ability_tree")), simulation, _d(_sections.player_state_of(simulation)))


def _words(text: Any) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _s(text).casefold()))


def provider_here(simulation: Mapping[str, Any], kinds: list[str], *, only: str = "", asked: str = "") -> tuple[str, str]:
    """Someone here (``only`` that one, when given) whose role (or name) says they are of one of ``kinds`` (the
    world's words: "ripperdoc", "sea witch"): (their id, their name), or ("", ""). One who knows the hero comes before
    one who takes them for somebody else (stealth-and-intrigue.md, 7); then the one the hero ``asked`` comes first, and
    someone of the hero's own party last: "Oren, take my skills apart" was priced by a companion."""
    from app.apps.rpg.rules.intrigue.gate import known_first
    from app.apps.rpg.rules.party.members import active_members

    party = {_s(_d(row).get("npc_id")) for row in active_members(simulation)}
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    wanted = [_words(kind) for kind in kinds if _words(kind)]
    by_who = sorted(routines.present_now(simulation)[1], key=lambda who: (who != asked, who in party, who))
    for npc_id in known_first(simulation, by_who):
        if only and npc_id != only:
            continue
        person = _d(people.get(npc_id))
        said = _words(f"{person.get('role')} {person.get('occupation')} {person.get('name')}")
        if any(kind <= said for kind in wanted):
            return npc_id, _s(person.get("name")) or npc_id
    return "", ""


def purse_of(player: Mapping[str, Any]) -> int:
    return copper(_d(_d(_sections.inventory_state_of(player)).get("currency") or player.get("currency")))


def capacity(tree: Mapping[str, Any], player: Mapping[str, Any]) -> int:
    """How many augments the hero has room for: the world's number, else 3 + their constitution modifier."""
    own = _d(tree.get("augment_rules")).get("capacity")
    if isinstance(own, int) and not isinstance(own, bool) and own > 0:
        return own
    return max(1, _tree.BASE_AUGMENT_CAPACITY + progression.modifier(_d(player.get("stats")).get("constitution")))


def price_to_install(tree: Mapping[str, Any], augment: Mapping[str, Any]) -> int:
    own = _d(tree.get("augment_rules")).get("install_price")  # as the checked tree keeps it (tree.normalized_tree)
    if isinstance(own, int) and not isinstance(own, bool) and own > 0:
        return own
    return max(1, int(augment.get("value") or 0) // _tree.INSTALL_PRICE_SHARE)


def _definition_of(player: Mapping[str, Any], item_id: str) -> str:
    """What the carried row ``item_id`` was made from (gear-and-items.md section 3)."""
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    return next((definition_id_of(row) for row in map(_d, _l(_d(_sections.inventory_state_of(player)).get("items")))
                 if _s(row.get("item_id")) == item_id), item_id)


def _carried(player: Mapping[str, Any], augment_id: str, name: str) -> str:
    """The item id of the augment's item in the pack, or ""."""
    for row in map(_d, _l(_d(_sections.inventory_state_of(player)).get("items"))):
        fields = _d(row.get("fields"))
        if augment_id in {_s(row.get("item_id")), _s(row.get("definition_id")), _s(row.get("augment_id")),
                          _s(fields.get("augment_id"))} \
                or (name and _s(row.get("name")).casefold() == name.casefold()):
            return _s(row.get("item_id"))
    return ""


def _augment(tree: Mapping[str, Any], ref: str) -> dict[str, Any]:
    rows = _tree.augments(tree)
    if ref in rows:
        return rows[ref]
    return next((row for row in rows.values() if _s(row.get("name")).casefold() == _s(ref).casefold()), {})


def _paid(simulation: Mapping[str, Any], provider_id: str) -> str:
    """The provider's holder, else the sink (world-economy.md, section 4)."""
    from app.apps.rpg.rules.economy.market_trade import payee

    return payee(simulation, provider_id, "sink:service")


def install(document: Mapping[str, Any], ref: str, *, asked: str = "") -> ServiceOutcome:
    """An augment installed by someone here of the world's installer kind."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    tree, simulation, player = _parts(document)
    augment = _augment(tree, ref)
    if not augment:
        return _refused("Your world knows no such augment.", choice="install")
    augment_id, name = _s(augment.get("augment_id")), _s(augment.get("name"))
    installed = progression.growth_of(player)["augments"]
    if augment_id in installed:
        return _refused(f"Your {name} is already installed.", choice="install", augment_id=augment_id)
    kinds = _l(_d(tree.get("augment_rules")).get("installer"))
    who_id, who = provider_here(simulation, kinds, asked=asked)
    if not who_id:
        return _refused(f"Installing {name} needs a {_s((kinds or ['specialist'])[0])} here.", choice="install",
                        augment_id=augment_id, needs="installer")
    if stranger := only_knows(simulation, who_id):
        return _refused(stranger, choice="install", augment_id=augment_id, needs="own_name")
    room = capacity(tree, player)
    if len(installed) >= room:
        return _refused(f"You have no room for another augment ({len(installed)} of {room}).", choice="install",
                        augment_id=augment_id, needs="capacity")
    item_id = _carried(player, augment_id, name)
    price = price_to_install(tree, augment) + (0 if item_id else int(augment.get("value") or 0))
    purse = purse_of(player)
    if purse < price:
        supplied = "" if item_id else f" ({who} would supply it too)"
        return _refused(f"{who} asks {coins(price, simulation)} to install {name}{supplied}; you have {coins(purse, simulation)}.",
                        choice="install", augment_id=augment_id, needs="money")
    changes: list[StateChange] = [PurseChanged(delta_copper=-price, reason=f"{who} installed {name}",
                                                  counterparty=_paid(simulation, who_id))]
    if item_id:
        changes.append(ItemRemoved(item_id=item_id, definition_id=_definition_of(player, item_id)))
    changes.append(AugmentInstalled(augment_id=augment_id, points=1 if augment.get("points") else 0))
    lines = [f"You pay {who} {coins(price, simulation)}" + ("" if item_id else f", for {name} and the work")
             + f". An hour later your {name} is installed."]
    return ServiceOutcome(changes, lines, minutes=INSTALL_MINUTES,
                          detail={"choice": "install", "augment_id": augment_id, "provider_id": who_id})


def remove(document: Mapping[str, Any], ref: str, *, asked: str = "") -> ServiceOutcome:
    """An installed augment taken out by someone here of the installer kind; its item back in the pack."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    tree, simulation, player = _parts(document)
    augment = _augment(tree, ref)
    augment_id, name = _s(augment.get("augment_id")), _s(augment.get("name")) or ref
    if not augment or augment_id not in progression.growth_of(player)["augments"]:
        return _refused(f"You have no {name} installed.", choice="remove")
    kinds = _l(_d(tree.get("augment_rules")).get("installer"))
    who_id, who = provider_here(simulation, kinds, asked=asked)
    if not who_id:
        return _refused(f"Taking out {name} needs a {_s((kinds or ['specialist'])[0])} here.", choice="remove",
                        augment_id=augment_id, needs="installer")
    if stranger := only_knows(simulation, who_id):
        return _refused(stranger, choice="remove", augment_id=augment_id, needs="own_name")
    price, purse = price_to_install(tree, augment), purse_of(player)
    if purse < price:
        return _refused(f"{who} asks {coins(price, simulation)} to take out {name}; you have {coins(purse, simulation)}.", choice="remove",
                        augment_id=augment_id, needs="money")
    kind = _s(_d(tree.get("augment_rules")).get("item_kind")) or "augment"
    changes: list[StateChange] = [
        PurseChanged(delta_copper=-price, reason=f"{who} took out {name}", counterparty=_paid(simulation, who_id)), AugmentRemoved(augment_id=augment_id),
        # Back in the pack as a thing with no mechanics of its own (gear-and-items.md: implants are not a kind).
        ItemAdded(item_id=augment_id, name=name, category=kind, definition_id=augment_id,
                  gear={"definition_id": augment_id, "kind": "curio"},
                  fields={"augment_id": augment_id, "value": int(augment.get("value") or 0),
                          **({"description": _s(augment.get("description"))} if augment.get("description") else {})})]
    return ServiceOutcome(changes, [f"You pay {who} {coins(price, simulation)}. Your {name} is out, and back in your pack."],
                          minutes=INSTALL_MINUTES,
                          detail={"choice": "remove", "augment_id": augment_id, "provider_id": who_id})


def refund(document: Mapping[str, Any]) -> PointsRefunded | None:
    """What a respec gives back and undoes, or None when the hero has bought nothing."""
    tree, _simulation, player = _parts(document)
    growth = progression.growth_of(player)
    bought = growth["bought"]
    known = _tree.abilities(tree)
    points = (sum(bought["skills"].values()) + sum(bought["attributes"].values())
              + sum(_tree.ability_cost(_d(known.get(ability_id))) for ability_id in bought["abilities"]))
    if points <= 0:
        return None
    skills = _d(player.get("skills"))
    after = {skill_id: growth["free"]["skills"].get(skill_id, 0) for skill_id in bought["skills"] if skill_id in skills}
    lost = {"stamina": 0, "mana": 0}
    for skill_id, rank in after.items():
        row = _d(skills.get(skill_id))
        amount = _tree.rank_effects(row, _tree.hero_rank(row)).get("pool", 0) - _tree.rank_effects(row, rank).get("pool", 0)
        lost["mana" if _s(row.get("pool")) == "power" else "stamina"] += max(0, amount)
    stats = _d(player.get("stats"))
    before = {attribute: int(stats.get(attribute) or 10) - count for attribute, count in bought["attributes"].items()
              if count > 0}
    pools = progression.attribute_pools(player, {**stats, **before})  # negative: what the raised attributes gave
    return PointsRefunded(points=points, skills=after, abilities=tuple(bought["abilities"]), attributes=before,
                          max_hp_loss=max(0, -pools["hp"]), max_stamina_loss=lost["stamina"] + max(0, -pools["stamina"]),
                          max_mana_loss=lost["mana"] + max(0, -pools["mana"]))


def respec_price(tree: Mapping[str, Any], player: Mapping[str, Any], points: int) -> int:
    own = _d(tree.get("respec")).get("price_per_point_level")
    rate = own if isinstance(own, int) and not isinstance(own, bool) and own > 0 else _tree.RESPEC_PRICE
    return rate * points * max(1, int(player.get("level") or 1))


def respec(document: Mapping[str, Any], *, asked: str = "") -> ServiceOutcome:
    """Every point spent given back by someone here of the world's respec kind, for money and an evening."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    tree, simulation, player = _parts(document)
    kinds = _l(_d(tree.get("respec")).get("service"))
    who_id, who = provider_here(simulation, kinds, asked=asked)
    if not who_id:
        return _refused(f"Retraining needs a {_s((kinds or ['trainer'])[0])} here.", choice="respec", needs="trainer")
    if stranger := only_knows(simulation, who_id):
        return _refused(stranger, choice="respec", needs="own_name")
    refunded = refund(document)
    if refunded is None:
        return _refused("You have spent no points to take back.", choice="respec", needs="nothing")
    price, purse = respec_price(tree, player, refunded.points), purse_of(player)
    if purse < price:
        return _refused(f"{who} asks {coins(price, simulation)} to retrain you; you have {coins(purse, simulation)}.", choice="respec",
                        needs="money")
    return ServiceOutcome(
        [PurseChanged(delta_copper=-price, reason=f"{who} retrained you", counterparty=_paid(simulation, who_id)),
         refunded],
        [f"You pay {who} {coins(price, simulation)} and spend the evening unlearning old habits: {refunded.points} points are "
         "yours to spend again, and the practice you earned stays."],
        minutes=RESPEC_MINUTES, detail={"choice": "respec", "points": refunded.points, "provider_id": who_id})


def resolve(document: Mapping[str, Any], choice: str, *, asked: str = "") -> ServiceOutcome:
    """The service the reading (or the tree view) names: "install:<augment>", "remove:<augment>" or "respec", of the
    one ``asked`` when it is their work."""
    kind, _, value = _s(choice).partition(":")
    if not _tree.is_growth_tree(_parts(document)[0]):
        return _refused("Your growth tree is not ready yet.")
    if kind == "install":
        return install(document, value.strip(), asked=asked)
    if kind == "remove":
        return remove(document, value.strip(), asked=asked)
    if kind == "respec":
        return respec(document, asked=asked)
    return _refused("That is not a service anyone offers.")


def asked_told(document: Mapping[str, Any], speaker_id: str, choice: str) -> str:
    """What ``speaker_id``, asked about a service ("could you take back what I learned?"), can say of it: that they do
    it, for how much and how long; who here does; or that nobody here does. "" for what is no service. The Vesper 9
    playthrough's Oren Pike, who retrains the hero for a price, said he sold no fresh starts."""
    tree, simulation, player = _parts(document)
    kind, _, ref = _s(choice).partition(":")
    if kind not in {"install", "remove", "respec"} or not _tree.is_growth_tree(tree):
        return ""
    if kind == "install" and not ref:
        return _fits(document, speaker_id)
    augment = _augment(tree, ref) if ref else {}
    if kind != "respec" and not augment:
        return ""
    name = _s(augment.get("name"))
    work = {"respec": "retraining the hero", "install": f"installing {name}", "remove": f"taking out {name}"}[kind]
    kinds = _l(_d(tree.get("respec")).get("service") if kind == "respec" else _d(tree.get("augment_rules")).get("installer"))
    if not provider_here(simulation, kinds, only=speaker_id)[0]:
        other = provider_here(simulation, kinds)[1]
        return f"{work} is not their work; " + (f"here it is {other}'s" if other else f"it takes a {_s((kinds or ['specialist'])[0])}")
    if kind == "respec":
        back = refund(document)
        if back is None:
            return "they retrain people for a price, but the hero has spent no points to take back"
        return (f"they do it: all {back.points} points the hero spent on ranks, abilities and attributes come back to "
                f"spend again, for {coins(respec_price(tree, player, back.points), simulation)} and an evening's work; "
                "the hero has only to say they want it done")
    supplied = 0 if kind == "remove" or _carried(player, _s(augment.get("augment_id")), name) else int(augment.get("value") or 0)
    return (f"they do it: {work} costs {coins(price_to_install(tree, augment) + supplied, simulation)}"
            + (" with the thing itself" if supplied else "") + " and takes an hour; the hero has only to say they want it done")


def _fits(document: Mapping[str, Any], speaker_id: str) -> str:
    """What one who installs augments could fit the hero with, and for how much; "" for anyone else. Asked what she
    could fit and what it cost, Vesper 9's Dr. Kade would name nothing."""
    tree, simulation, player = _parts(document)
    installed = progression.growth_of(player)["augments"]
    rows = [(augment_id, row) for augment_id, row in _tree.augments(tree).items() if augment_id not in installed]
    if not rows or not provider_here(simulation, _l(_d(tree.get("augment_rules")).get("installer")), only=speaker_id)[0]:
        return ""
    priced = [(row, price_to_install(tree, row) + (0 if _carried(player, augment_id, _s(row.get("name"))) else int(row.get("value") or 0)))
              for augment_id, row in rows]
    listed = "; ".join(f"{_s(row.get('name'))}, {coins(price, simulation)}" for row, price in priced)
    return (f"they fit augments, an hour's work each, these for the hero, the thing and the work together: {listed}; the "
            f"hero has room for {capacity(tree, player)} in all and {len(installed)} fitted, and has only to say which")


def service_choices(document: Mapping[str, Any]) -> list[str]:
    """The services someone here could do for the hero now, as a reading names them."""
    tree, simulation, player = _parts(document)
    if not _tree.is_growth_tree(tree):
        return []
    offered: list[str] = []
    if _tree.augments(tree) and provider_here(simulation, _l(_d(tree.get("augment_rules")).get("installer")))[0]:
        installed = progression.growth_of(player)["augments"]
        offered += [f"install:{augment_id}" for augment_id in _tree.augments(tree) if augment_id not in installed]
        offered += [f"remove:{augment_id}" for augment_id in installed]
    if provider_here(simulation, _l(_d(tree.get("respec")).get("service")))[0]:
        offered.append("respec")
    return offered


__all__ = ["INSTALL_MINUTES", "RESPEC_MINUTES", "ServiceOutcome", "asked_told", "capacity", "install", "price_to_install",
           "provider_here", "refund", "remove", "resolve", "respec", "respec_price", "service_choices"]
