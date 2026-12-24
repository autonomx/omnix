"""What the intent model is shown of the scene and the hero: the rows of people, places and things a line may name, the hero's own state, and the growth choices and settlements a line names."""
from __future__ import annotations
import re
from typing import Any, Mapping
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import SceneView
from app.apps.rpg.session.turn.naming import (
    named_in as _named_in,
    words_of as _words,
)

_MY_HOME = re.compile(r"\bmy (?:own )?(?:\w+ )?(?:room|house|home|lodgings?|bed|bunk|flat|apartment)\b"
                      r"|\b(?:go|goes|head|walk|ride|drive|run|return|get) (?:straight )?(?:back )?home\b", re.I)
SCENE_MOST = 150
PLACES_KEPT = 40  # the places elsewhere always shown, past ``SCENE_MOST`` if need be: a row is an id and a name
_LEFT_OUT = {"place": 1, "item": 4, "offer": 5}  # by kind, the first to go last; people, groups and quests are 2


def _of_trades(scene: SceneView, text: str) -> frozenset[int]:
    """Which things of the trades the model is shown, by their place in the scene: those that share a word with the
    line, then the others, ``LISTED`` in all (professions.md, 12)."""
    from app.apps.rpg.session.turn.crafts import LISTED

    said = set(re.findall(r"\w{3,}", text.casefold()))
    rows = [(not said & set(re.findall(r"\w{3,}", " ".join(entity.names).casefold())), index)
            for index, entity in enumerate(scene.entities) if entity.trade]
    return frozenset(index for _, index in sorted(rows)[:LISTED])


def _in_prompt(scene: SceneView, text: str = "", *, fighting: bool = False) -> list[Any]:
    """The entities the model is shown: past ``SCENE_MOST``, first what is sold elsewhere is left out, then the things
    that aren't here, the rooms of sites elsewhere, the people, groups and quests that aren't here, and the places a
    journey goes to last. What is here and what the hero can do always stays: a rich world lists some 70 offers, and
    they cut off the hero's quests, skills and abilities, so a power named in a typed line was never read; its city of
    people and places did the same (Vesper-9, some 110). A campaign's seventh day had filled the scene with what is
    here, and no place elsewhere was left in it: "I go back to the Undertone" was answered "which place is that?"; its
    eleventh left five, and "the autocab to Saint Voltage Market" was a place not known, and walked to. So the first
    ``PLACES_KEPT`` stay however much is here, and so does whatever ``text``, the line read, names (its twelfth: "where
    is Inspector Vale?", whom a quest sent the hero to, was asked of people told nothing of any Vale). In a fight the
    people who aren't here are left out unless the line names them: a city's sixty hid the two collectors in it. Of the
    things the hero's trades could make, only a few are shown at all (``_of_trades``)."""
    trades = _of_trades(scene, text)
    left_out = [(0 if entity.here or index in trades or entity.kind == "ability" else 3 if entity.part
                 else _LEFT_OUT.get(entity.kind, 2), index)
                for index, entity in enumerate(scene.entities) if not entity.trade or index in trades]
    ranked = sorted(left_out)
    kept = {index for _, index in ranked[:SCENE_MOST]}
    kept.update([index for rank, index in ranked if rank == _LEFT_OUT["place"]
                 and scene.entities[index].kind == "place"][:PLACES_KEPT])
    said = f" {_words(text)} "
    kept.update([index for index, entity in enumerate(scene.entities)
                 if index not in kept and not entity.trade and _named_in(entity, said)][:PLACES_KEPT] if text else [])
    if fighting:
        kept = {index for index in kept if scene.entities[index].here or scene.entities[index].kind != "person"
                or _named_in(scene.entities[index], said)}
    return [scene.entities[index] for index in sorted(kept)]


def _scene_rows(scene: SceneView, text: str = "", *, fighting: bool = False) -> list[dict[str, Any]]:
    # A person's other names (what they do, what they are called) let the model read "the union leader" or "the
    # bartender" as the one meant; one present also says what a line may ask them about and the steps it may answer.
    rows = []
    for entity in _in_prompt(scene, text, fighting=fighting):
        row: dict[str, Any] = {"id": entity.entity_id, "kind": entity.kind,
                               "name": entity.names[0] if entity.names else entity.entity_id}
        if entity.kind == "person" and len(entity.names) > 1:
            row["also"] = list(entity.names[1:6])
        if entity.here:
            row["here"] = "yes"
        if entity.trade:
            row["trade"] = "yes"
        if entity.topics:
            row["topics"] = [{"id": topic, "about": about} for topic, about in entity.topics[:24]]
        if entity.steps:
            row["steps"] = [{"step": address, "asks": asks} for address, asks in entity.steps[:8]]
        if entity.now:
            row.update(now=entity.now, checks=list(entity.checks))
        if entity.working:
            row["working"] = entity.working
        if entity.weaknesses:
            row["weaknesses"] = [{"weakness": tag, "names": names} for tag, names in entity.weaknesses[:4]]
        rows.append(row)
    return rows


def _hero_rows(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero already holds that SCENE lists only when it is here (intent prompt v29, from the owed intent
    gates of 2026-12-17): the passage they hold on a line, their rides and where each stands, their close kin by tie,
    and the powers of those who travel with them, with the order that asks for each (powers.md, 8). Without it "I rejoin the coach" names nothing the reader may suppose, and "keep our home" no one's spouse."""
    from app.apps.rpg.rules.family.kin import kin_of
    from app.apps.rpg.rules.lines import line_of
    from app.apps.rpg.rules.passage import trip_of
    from app.apps.rpg.rules.rides import definition_of, place_of, ride_id_of, ride_rows

    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    out: dict[str, Any] = {}
    trip = trip_of(simulation)
    if trip:
        line = line_of(simulation, _s(trip.get("line_id")))
        to = _s(trip.get("to"))
        out["passage"] = {"line": _s(line.get("name")) or _s(trip.get("line_id")),
                          "to": _s(_d(places.get(to)).get("name")) or to,
                          "stopped": _s(trip.get("status")) == "interrupted"}
    rides = []
    for row in ride_rows(simulation):
        where, place = place_of(row)
        ride = {"name": _s(row.get("name")) or _s(definition_of(simulation, ride_id_of(row)).get("name")),
                "where": "with the hero" if where == "with_party" else f"{where} at "
                         + (_s(_d(places.get(place)).get("name")) or place)}
        if row.get("broken") is True:
            ride["broken"] = True
        rides.append(ride)
    if rides:
        out["rides"] = rides[:6]
    kin = [{"id": person, "tie": _s(row.get("word"))} for person, row in sorted(kin_of(simulation, "hero").items())
           if row.get("close")]
    if kin:
        out["kin"] = kin[:12]
    from app.apps.rpg.rules.party.member_powers import held
    from app.apps.rpg.rules.party.members import active_members
    from app.apps.rpg.rules.party.orders import POWER

    theirs = [{"who": _s(row.get("npc_id")), "power": _s(power.get("name")), "order": f"{POWER}{_s(power.get('ability_id'))}"}
              for row in active_members(simulation) for power in held(simulation, _s(row.get("npc_id")))]
    if theirs:
        out["companions_powers"] = theirs[:12]
    beside = [_s(row.get("npc_id")) for row in active_members(simulation) if not _s(row.get("waiting_at"))]
    if beside:
        out["travels_with"] = beside
    return out


def _foes(simulation: Mapping[str, Any]) -> list[str]:
    """The names of the foes still standing in the fight that is on; none, with no fight."""
    combat = _d(_sections.combat_state_of(simulation))
    if combat.get("active") is not True:
        return []
    return [_s(_d(row).get("name")) for _, row in sorted(_d(combat.get("participants")).items())
            if _d(row).get("side") == "enemy" and int(_d(row).get("hp") or 0) > 0 and _s(_d(row).get("name"))][:12]


def _level_choices(simulation: Mapping[str, Any], document: Mapping[str, Any]) -> list[str]:
    """What the hero's growth offers a reading to name (ability-trees.md): with points waiting, each skill's next
    rank, each ability not yet known and each attribute (the rule says what one still needs); and the services
    someone here could do (an augment installed or removed, a respec, a power taught)."""
    from app.apps.rpg.rules.player import tree as growth_tree
    from app.apps.rpg.rules.player.progression import ATTRIBUTES
    from app.apps.rpg.rules.player.services import service_choices

    from app.apps.rpg.rules.party.paths import choices as member_choices
    from app.apps.rpg.rules.powers import learning

    player = _d(_sections.player_state_of(simulation))
    state = _d(document.get("state"))
    tree = _d(state.get("ability_tree"))
    members = member_choices(simulation, tree)  # a member's waiting pick (party.md, 5)
    if not growth_tree.is_growth_tree(tree):
        return members
    offered: list[str] = []
    if int(player.get("unspent_points") or 0) > 0:
        known = {_s(item) for item in _l(_d(state.get("ability_state")).get("unlocked"))}
        offered += [f"skill:{skill_id}" for skill_id in sorted(_d(player.get("skills")))]
        offered += [f"ability:{ability_id}" for ability_id in growth_tree.abilities(tree) if ability_id not in known]
        offered += [f"attribute:{name}" for name in ATTRIBUTES]
    return [*offered, *service_choices(document), *learning.choices(simulation), *members]


def _all_growth(document: Mapping[str, Any]) -> list[str]:
    """Every skill and ability of the hero's tree as a choice, whether or not a point waits to be spent."""
    from app.apps.rpg.rules.player import tree as growth_tree

    skills = _d(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("skills"))
    abilities = growth_tree.abilities(_d(_d(document.get("state")).get("ability_tree")))
    return [*(f"skill:{skill_id}" for skill_id in skills), *(f"ability:{ability_id}" for ability_id in abilities)]


def choice_names(document: Mapping[str, Any], choices: list[str]) -> dict[str, str]:
    """What a growth choice is called, where its id does not say it: the player says the name ("Forensic Overlay" was
    asked back about, its id being another word)."""
    from app.apps.rpg.rules.player import tree as growth_tree

    abilities = growth_tree.abilities(_d(_d(document.get("state")).get("ability_tree")))
    names = {}
    for choice in choices:
        kind, _, value = choice.partition(":")
        name = _s(_d(abilities.get(value)).get("name")) if kind in {"ability", "learn"} else ""
        if name and re.findall(r"[a-z0-9]+", name.casefold()) != value.casefold().split("_"):
            names[choice] = name
    return names


def _choice_named(document: Mapping[str, Any], choices: list[str], text: str) -> str:
    """The one growth choice a line names ("I learn Triage."), for a reading of growing that left it out; "" when the
    line names none, or two alike."""
    named = _choices_said(document, choices, text)
    longest = [choice for choice, (_at, length) in named.items() if length == max(length for _at, length in named.values())]
    return longest[0] if len(longest) == 1 else ""


def _each_named(document: Mapping[str, Any], choices: list[str], text: str) -> str:
    """Several skills, abilities or attributes named in one line ("I learn Black Ice, Ping and Short Circuit"), in its
    order and joined by "+" for the growth rule; "" for fewer than two. A name inside a longer one is not its own."""
    named = {choice: at for choice, at in _choices_said(document, choices, text).items()
             if choice.partition(":")[0] in {"skill", "ability", "attribute"}}
    spans = sorted((at, -length, choice) for choice, (at, length) in named.items())
    kept: list[str] = []
    end = -1
    for at, length, choice in spans:
        if at >= end:
            kept.append(choice)
            end = at - length
    return "+".join(kept) if len(kept) > 1 else ""


def _choices_said(document: Mapping[str, Any], choices: list[str], text: str) -> dict[str, tuple[int, int]]:
    """The growth choices a line says by name: each one's place in the line's words, and its length."""
    from app.apps.rpg.rules.player import tree as growth_tree

    skills = _d(_d(_sections.player_state_of(_d(_sections.simulation_state_of(document)))).get("skills"))
    abilities = growth_tree.abilities(_d(_d(document.get("state")).get("ability_tree")))
    said = f" {' '.join(re.findall(r'[a-z0-9]+', text.casefold()))} "
    named: dict[str, tuple[int, int]] = {}
    for choice in choices:
        kind, _, value = choice.partition(":")
        rows = {"skill": skills, "ability": abilities}.get(kind, {})
        name = " ".join(re.findall(r"[a-z0-9]+", (_s(_d(rows.get(value)).get("name")) or value.replace("_", " ")).casefold()))
        if name and f" {name} " in said:
            named[choice] = (said.index(f" {name} "), len(name))
    return named


def _towns_named(simulation: dict[str, Any], text: str) -> list[str]:
    """The settlements a line names, by market id."""
    from app.apps.rpg.rules.economy import market_trade

    said = f" {_words(text)} "
    return [str(market) for market in _d(market_trade.model_of(simulation).get("settlements"))
            if (name := _words(market_trade.market_name(simulation, str(market)).removeprefix("the "))) and f" {name} " in said]


def _town_meant(simulation: dict[str, Any], scene: SceneView, text: str) -> str:
    """The place a journey goes to when the line names a town or a district rather than one of its places ("the Sump
    Levels"), or the hero's own room or house across the country: the place of it they come to first; "" otherwise."""
    from app.apps.rpg.rules.economy import market_trade, property as holdings

    if any(entity.kind == "place" and _named_in(entity, f" {_words(text)} ") for entity in scene.entities):
        return ""
    named = _towns_named(simulation, text)
    home = holdings.home_market(simulation) if not named and _MY_HOME.search(text) else ""
    return market_trade.way_into(simulation, named[0] if len(named) == 1 else home)


__all__ = ["PLACES_KEPT", "SCENE_MOST", "choice_names"]
