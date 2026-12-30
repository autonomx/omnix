"""The campaign as its player may see it: what the play screen reads, and nothing the world keeps private.

The stored campaign holds the world model (each person's secrets, the economy, the pressures), the campaign bible,
creation prompts, NPC memories and the runtime's internals. A route that returns a campaign to the browser returns
this view: the manifest, the public sheet (``state``), and the parts of the simulation and runtime state the play
screen reads (the hero, their needs, the fight, quests, recent events, the journal, the scene). Beside them it
carries what the screen shows that the rules decide: who is ``here`` and how pressing the hero's ``needs`` are.
"""
from __future__ import annotations

from typing import Any, Mapping
from app.apps.rpg.edge.api.payloads.finds_view import read_card, with_finds
from app.apps.rpg.edge.api.payloads.health_view import ailing, with_shown_bodies, with_shown_sheet
from app.apps.rpg.edge.api.payloads.places_view import with_places
from app.apps.rpg.edge.api.payloads.trades_view import pack_cards
from app.apps.rpg.foundation.safe_values import (
    safe_dict as _d, safe_list as _l, safe_mapping as _mapping, safe_str as _s,
)
from app.apps.rpg.foundation.state import (
    access as sections, access as _sections, politics_book as S, word_book as W,
)
from app.apps.rpg.foundation.state.reads import is_hardcore
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.party_book import member
from app.apps.rpg.foundation.state.witnesses import shown_journal
from app.apps.rpg.rules import held_abilities, routines, spots, survival, weather
from app.apps.rpg.rules.arc.view import stories_view
from app.apps.rpg.rules.brokers.view import brokers_view
from app.apps.rpg.rules.character.telling import since
from app.apps.rpg.rules.combat.companion_arms import arming
from app.apps.rpg.rules.combat.offers import ammunition_view
from app.apps.rpg.rules.combat.told import fight_told
from app.apps.rpg.rules.conduct.telling import card as character_card
from app.apps.rpg.rules.contracts import memories_shown, secrets_held
from app.apps.rpg.rules.creature_kinds import kind_of
from app.apps.rpg.rules.crime.court_card import hearing_card
from app.apps.rpg.rules.crime.law import today
from app.apps.rpg.rules.dialogue import asks as asking
from app.apps.rpg.rules.dialogue.profiles import told
from app.apps.rpg.rules.ecology import year_said
from app.apps.rpg.rules.economy import carrying
from app.apps.rpg.rules.economy.trade import carried, coins
from app.apps.rpg.rules.family.card import family_card
from app.apps.rpg.rules.finds import was_read
from app.apps.rpg.rules.interactions.gear_cards import card, sheet
from app.apps.rpg.rules.interactions.gear_items import definition_id_of
from app.apps.rpg.rules.interactions.items import is_worn, pack_actions, use_of
from app.apps.rpg.rules.intrigue.captives import unknown_place
from app.apps.rpg.rules.intrigue.captives_card import captives_card, help_card
from app.apps.rpg.rules.intrigue.view import hidden_card, on_card
from app.apps.rpg.rules.life_stories.card import cards as life_stories
from app.apps.rpg.rules.party.member_powers import open_to
from app.apps.rpg.rules.party.paths import offered
from app.apps.rpg.rules.places.music import cues_of
from app.apps.rpg.rules.places.scenery import scene_of
from app.apps.rpg.rules.politics import posts
from app.apps.rpg.rules.politics.card import court_cards, polity_card, war_cards
from app.apps.rpg.rules.quest.story import public_rows as redacted
from app.apps.rpg.rules.survival import need_level, nourishment
from app.apps.rpg.rules.undertakings.beside import by_person
from app.apps.rpg.rules.undertakings.card import cards
from app.apps.rpg.rules.undertakings.peacing import notes
from app.apps.rpg.rules.undertakings.view import FIGHT_PRIVATE
from app.apps.rpg.rules.word import travel as T
from app.apps.rpg.rules.word.records import day_of
from app.apps.rpg.rules.word.reputation import heard_here, level_word, reputation, told_of_hero, trait_word
from app.apps.rpg.session.survival_persistence import current_survival
from app.apps.rpg.session.turn.animals import panel_card
from app.apps.rpg.session.turn.unfinished import waiting_view
from app.apps.rpg.world.looks import campaign_style, creature_look, hero_look, item_look, person_look

SIMULATION_VIEW = frozenset({
    "player_state", "survival", "climate_survival", "combat_state", "quest_state", "present_npc_state",
    "environment", "tick", "turn_index", "location_id", "current_location_id", "current_location_name",
    "recent_events", "timeline", "history", "events", "active_services", "world_items",
})
RUNTIME_VIEW = frozenset({
    "recent_interactions", "player_journal", "campaign_calendar", "current_scene", "last_turn_contract",
    "state_revision", "tick", "dialogue_focus", "turn_history",
})
# The campaign bible holds the world's private canon; the setup payload, how the campaign was made.
_PRIVATE_TOP = frozenset({"simulation_state", "runtime_state", "setup_payload", "campaign_bible_projection"})
_PRIVATE_STATE = frozenset({"campaign_bible"})
# The hero's own record, less what the rules keep about them for later (the rest point is fine to show).
_PLAYER_PRIVATE = frozenset({"progression_log", "animal", "handling"})  # the last two are said by their own cards


def _opening_day(simulation: Mapping[str, Any]) -> int:
    """The day of the year the campaign began on (weather-and-seasons.md, 2.7); 1 when its world says none."""
    environment = _d(_sections.environment_of(simulation))
    return int(_d(environment.get("calendar")).get("opening_day") or 1)


def _runtime_view(runtime: Mapping[str, Any], opening_day: int = 0) -> dict[str, Any]:
    """The runtime state the play screen reads, without who was there and who missed what (conduct-and-character.md,
    step 1b): that a guard noticed nothing is not for the player to read."""
    from app.apps.rpg.foundation.state.witnesses import without

    view = {key: value for key, value in runtime.items() if key in RUNTIME_VIEW}
    if isinstance(view.get("recent_interactions"), list):
        view["recent_interactions"] = [without(row) for row in view["recent_interactions"]]
    if "player_journal" in view:
        view["player_journal"] = shown_journal(view["player_journal"], opening_day)
    return view


def _without_unknown_places(player: dict[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's row without where a companion who was carried off is, until the hero knows it
    (stealth-and-intrigue.md, section 15)."""
    unknown, party = unknown_place(simulation), player.get("party_state")
    if not unknown or not isinstance(party, Mapping):
        return player
    rows = [{key: value for key, value in row.items() if key not in {"waiting_at", "waiting_since"}}
            if isinstance(row, Mapping) and row.get("npc_id") in unknown else row for row in party.get("companions") or ()]
    return {**player, "party_state": {**party, "companions": rows}}


def player_session_view(session: Any) -> Any:
    """``session`` as its player may see it; anything that is not a campaign document is returned as it is."""
    if not isinstance(session, Mapping) or "simulation_state" not in session and "runtime_state" not in session:
        return session
    simulation = raw_simulation_state if isinstance(raw_simulation_state := session.get("simulation_state"), Mapping) else {}
    runtime = raw_runtime_state if isinstance(raw_runtime_state := session.get("runtime_state"), Mapping) else {}

    style = campaign_style(session)  # how people, creatures and items look (looks.md)
    view = {key: value for key, value in session.items() if key not in _PRIVATE_TOP}
    if isinstance(view.get("state"), Mapping):
        view["state"] = {key: value for key, value in view["state"].items() if key not in _PRIVATE_STATE}
        view["state"] = _with_pack_actions(view["state"], simulation, style, turn=_sections.turn_count_of(session))
        view["state"] = _with_party_looks(view["state"], simulation, style)
        view["state"] = _with_powers_to_learn(view["state"], simulation)
        view["state"] = _with_arms(view["state"], simulation)
        view["state"] = _with_hero_look(view["state"], simulation, style)
        view["state"] = with_shown_sheet(simulation, view["state"])
    view["simulation_state"] = {key: value for key, value in simulation.items() if key in SIMULATION_VIEW}
    view["simulation_state"] = _with_fighter_looks(view["simulation_state"], _hero_sheet(session, simulation),
                                                   simulation, style)
    view["simulation_state"] = with_shown_bodies(simulation, view["simulation_state"])

    fight = view["simulation_state"].get("combat_state")
    if isinstance(fight, Mapping):  # which look the watch wants, and the one a foe was let go by, stay the law's own
        # And nobody's square: those go with the map's answer, cut to what the hero sees (fight-tactics.md, 15).
        view["simulation_state"]["combat_state"] = {key: value for key, value in fight_told(fight).items()
                                                    if key not in FIGHT_PRIVATE}
    _redact_quests(view, simulation, session)
    player = view["simulation_state"].get("player_state")
    if isinstance(player, Mapping):
        view["simulation_state"]["player_state"] = _without_unknown_places(
            {k: v for k, v in player.items() if k not in _PLAYER_PRIVATE}, simulation)
    view["runtime_state"] = _runtime_view(runtime, _opening_day(simulation))
    view["stories"] = _stories(simulation)
    view["brokers"] = _brokers(simulation)
    view["here"] = _here(simulation, style)
    scene = _scene(simulation, style)
    if scene:
        view["scene"] = scene
    if is_hardcore(simulation):  # no turn of it can be taken back, so no tip says so (after-hollowmere-plan.md, 9)
        view["hardcore"] = True
    view["needs"] = _needs(simulation)
    view["bestiary"] = _bestiary(simulation, style)
    view["gear_sheet"] = _gear_sheet(simulation)
    view["ammunition"] = _ammunition(simulation)
    view["purse"] = _purse(simulation)
    politics = _politics(simulation)
    if politics:
        view["politics"] = politics

    family = family_card(simulation)  # the household and the family acts (family.md, sections 12 and 17)
    if family:
        view["family_card"] = family

    character = character_card(simulation)  # what the hero's own deeds say of them (conduct-and-character.md, 4)
    if character:
        view["your_character"] = character
    from app.apps.rpg.rules.intrigue.view import guise_card

    guise = guise_card(simulation)  # the look worn and the false name in use (stealth-and-intrigue.md, 18)
    if guise:
        view["guise"] = guise

    hidden = hidden_card(simulation)  # out of everybody's sight, and how well
    if hidden:
        view["hidden"] = hidden
    hearing = hearing_card(simulation)  # the hearing set for the hero, or going on (section 13)
    if hearing:
        view["hearing"] = hearing

    taken = captives_card(simulation)  # those held, as far as the hero knows (section 18)
    if taken:
        view["captives"] = taken
    came = help_card(simulation)  # who came by the cells, and what they brought
    if came:
        view["help"] = came

    waits = waiting_view(session)  # the open question and the acts left of a line (after-hollowmere-plan.md, 1)
    if waits:
        view["unfinished"] = waits
    animal = panel_card(session)  # the animal that follows the hero, and what it can be told (living-nature.md, 8)
    if animal:
        view["animal"] = animal
    reputation = _reputation(simulation)
    if reputation:
        view["reputation"] = reputation

    known = cards(simulation)  # what the world's people are up to, as far as the hero knows (undertakings.md, 12)
    if known:
        view["undertakings"] = known

    beside = by_person(simulation)  # what the hero could do for what somebody here wants (life-stories-next.md, 3)
    if beside:
        view["person_moves"] = beside

    between = notes(simulation)  # how what the hero does between two people at odds stands (the same, 4)
    if between:
        view["person_notes"] = between

    lives = life_stories(simulation)  # whose story the hero follows, and whose they could (life-stories.md, 2)
    if lives:
        view["life_stories"] = lives

    return _without_marks(with_finds(session, simulation, with_places(session, simulation, view)), simulation)


def _without_marks(view: dict[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The view with nothing in it that says which thing holds a clue, nor what lies in a spot the hero hasn't
    searched (deep-quests.md, 6)."""
    ground = view["simulation_state"].get("world_items")
    if isinstance(ground, Mapping) and isinstance(ground.get("by_location"), Mapping):
        view["simulation_state"]["world_items"] = {**ground, "by_location": spots.shown_ground(simulation)}
    for part in ("state", "simulation_state", "runtime_state"):
        if part in view and spots.marked(view[part]):
            view[part] = spots.unmarked(view[part])
    return view


def _reputation(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What people say of the hero, place by place (news-and-reputation.md, section 7 and build step 6): each
    settlement the hero has been to that has heard of them, here first, with its level and what the hero is known for
    in words and up to two things said, as hearsay; ``here`` marks the hero's own settlement, the line on the place's
    card (build step 3). Never a number. [] where no one has heard of them."""
    if not W.words(simulation):
        return []
    world = T.world_of(simulation)
    places = [routines.hero_location(simulation), *routines.visited(simulation)]
    here = settlement_of(world, places[0])
    settlements = list(dict.fromkeys(settlement_of(world, place) for place in places if settlement_of(world, place)))
    day = day_of(simulation)
    names = {key: str(_mapping(row).get("name") or key)
             for key, row in [*_mapping(world.get("regions")).items(), *_mapping(world.get("locations")).items()]}
    # a cyber district's settlement id is its region's: the region's name stands for it
    rows = []
    for settlement in settlements:
        read = reputation(simulation, settlement, day)
        if read["level"] == "unknown":
            continue
        rows.append({"place_id": settlement, "place": names.get(settlement, settlement), "here": settlement == here,
                     "level": level_word(simulation, read["level"]),
                     "known_for": [trait_word(simulation, trait) for trait in read["traits"]],
                     "said": told_of_hero(simulation, settlement, day)})
    return rows


def _politics(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Who governs where the hero stands, and for a hero who rules or is at war, the court and war cards, with
    what each post they hold is (politics.md, section 21); {} in a world that keeps no politics."""
    if not S.has_politics(simulation):
        return {}
    world = _mapping(simulation.get("world_model"))
    npcs = _mapping(world.get("npcs"))
    relations = _mapping(simulation.get("relationship_state"))
    met = {str(npc): str(_mapping(npcs.get(npc)).get("name") or npc) for npc in relations if npc in npcs}
    location = routines.hero_location(simulation)
    here = settlement_of(world, location) or location
    groups = {str(row.get("id") or ""): str(row.get("name") or "")
              for row in (*(world.get("factions") or ()), *(world.get("groups") or ())) if isinstance(row, Mapping)}
    card = polity_card(simulation, here, met=met, names=groups)
    courts = court_cards(simulation, day=today(simulation))
    wars = war_cards(simulation, met=met, here=here)
    heard = [str(row.get("text") or "") for row in reversed(S.part(simulation, S.HERO).get("tellings") or ())
             if isinstance(row, Mapping) and row.get("text")][:3]  # proclamations and tellings, newest first
    return {**({"here": card} if card and card.get("sovereign") else {}), **({"courts": courts} if courts else {}),
            **({"posts": held} if (held := posts.held(simulation)) else {}),
            **({"wars": wars} if wars else {}), **({"heard": heard} if heard else {})}


def _bestiary(simulation: Mapping[str, Any], style: str = "village") -> list[dict[str, Any]]:
    """Each kind of creature the hero has met, as they know it (enemies.md, 13b): its name and kind, its look
    (looks.md), where it was met and where it goes with the year, the ranks met, how many beaten, its weakness once
    learned, how it fights once seen (fight-tactics.md, 15), what it resisted and what it left. No numbers, and nothing the hero has not seen; the
    record itself (``ecology``) and the definitions stay private."""
    record = _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    regions = {_s(_d(row).get("region_id")): _s(_d(row).get("region_name"))
               for row in _d(_d(_sections.world_model_of(simulation)).get("locations")).values()
               if _s(_d(row).get("region_id"))}
    rows = []
    for definition_id, entry in sorted(record.items()):
        entry, definition = _d(entry), _d(creatures.get(definition_id))
        if not int(entry.get("met") or 0):
            continue
        rows.append({
            "id": str(definition_id), "name": _s(definition.get("name")) or str(definition_id),
            "kind": kind_of(definition), "portrait": None,
            "look": creature_look(definition, key=str(definition_id), style=style, kind=kind_of(definition)),
            "regions": [regions.get(_s(region)) or _s(region) for region in _l(entry.get("regions"))],
            "terrains": [_s(row) for row in _l(entry.get("terrains"))],
            "grounds": year_said(simulation, definition),
            "ranks": [_s(row) for row in _l(entry.get("ranks"))],
            "met": int(entry.get("met") or 0), "beaten": int(entry.get("beaten") or 0),
            "weakness": _s(entry.get("learned")).replace("_", " "), "habit": _s(entry.get("habit")),
            "resisted": [_s(row) for row in _l(entry.get("resisted"))],
            "drops": [_s(row) for row in _l(entry.get("drops"))]})
    return sorted(rows, key=lambda row: row["name"].casefold())


def _purse(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's coin as the play screen says it, in the world's money (world-economy.md, 3)."""
    from app.apps.rpg.rules.economy.trade import purse

    from app.apps.rpg.rules.economy.market_trade import active, today

    total = purse(simulation)
    said: dict[str, Any] = {"total": total, "said": coins(total, simulation)}
    if active(simulation):  # the trade goods carried, and how much the hero can carry (world-economy.md, 20)
        said["load"] = {"bulk": carrying.load(simulation), "capacity": carrying.capacity(simulation, today(simulation))}
    return said


def _redact_quests(view: dict[str, Any], simulation: Mapping[str, Any], session: Mapping[str, Any]) -> None:
    """Both copies of the quest log, a game master's story as its player may see it: held ones left out, and of the
    rest only the stages done and the current one by its ways' labels (dynamic-quests.md, 4). A deep quest shows its
    log, with what can be done about it now (deep-quests.md, 4)."""
    played = _sections.played_turns_of(session)

    def public_rows(rows: Any) -> list[Any]:
        return redacted(rows, simulation, played=played)

    state = view.get("state")
    if isinstance(state, Mapping) and isinstance(state.get("quests"), list):
        view["state"] = {**state, "quests": public_rows(state["quests"])}
    quest_state = view["simulation_state"].get("quest_state")
    if isinstance(quest_state, Mapping) and isinstance(quest_state.get("quests"), list):
        view["simulation_state"]["quest_state"] = {**quest_state, "quests": public_rows(quest_state["quests"])}


def _brokers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The broker cards: the brokers of paid work the hero knows, their board and standing (guilds-and-fixers.md, 17)."""
    return brokers_view(simulation)


def _stories(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The story threads' cards: the revealed ones, only as far as the hero knows them (main-story.md, 4)."""
    return stories_view(simulation)


def _here(simulation: Mapping[str, Any], style: str = "village") -> dict[str, list[Any]]:
    """Who is here and where the paths lead, by name: what looking around tells the hero, and no more of the world.
    ``talk_to`` names the same people with their ids and looks (looks.md), for the play screen to say a line to one of
    them, and what each remembers of the hero."""
    raw_world = sections.world_model_of(simulation)
    world = raw_world if isinstance(raw_world, Mapping) else {}
    people = _people(simulation)
    location_id, present = routines.present_now(simulation)
    talk_to = [{"id": str(npc_id), "name": str(person.get("name") or ""),
                "look": person_look(person, key=str(npc_id), style=style), **_remembers(simulation, str(npc_id)),
                **_asks(simulation, str(npc_id)), **_like(simulation, str(npc_id)),
                **_heard_of_you(simulation, str(npc_id)), **on_card(simulation, str(npc_id)),
                **ailing(simulation, str(npc_id))}
               for npc_id, person in ((npc_id, people.get(npc_id)) for npc_id in dict.fromkeys(present))
               if isinstance(person, Mapping) and str(person.get("name") or "")]
    return {"people": list(dict.fromkeys(row["name"] for row in talk_to)), "talk_to": talk_to,
            "exits": routines.paths_from(world, location_id)}


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Every person the world knows, by id: the index under the world model's own records."""
    raw_world = sections.world_model_of(simulation)
    raw_index = sections.npc_index_of(simulation)
    raw_people = raw_world.get("npcs") if isinstance(raw_world, Mapping) else None
    return {**(raw_index if isinstance(raw_index, Mapping) else {}),
            **(raw_people if isinstance(raw_people, Mapping) else {})}


def _person_look_of(people: Mapping[str, Any], npc_id: str, fallback: Mapping[str, Any], style: str) -> dict[str, Any]:
    """A person's look (looks.md) from their world record, keyed by their id so they look the same everywhere; their
    card's own words when the world has no record of them."""
    person = people.get(npc_id)
    return person_look(person if isinstance(person, Mapping) else fallback, key=npc_id, style=style)


def _with_party_looks(state: Mapping[str, Any], simulation: Mapping[str, Any], style: str) -> dict[str, Any]:
    """The sheet, each party member's card with their look (looks.md). The stored card is left as it is."""
    party = state.get("party")
    if not isinstance(party, list):
        return dict(state)
    people = _people(simulation)
    return {**state, "party": [
        {**row, "look": _person_look_of(people, str(row.get("npc_id") or row.get("name") or ""), row, style)}
        if isinstance(row, Mapping) else row for row in party]}


def _with_powers_to_learn(state: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The sheet, each member with something to learn with the numbers picks open to them (party.md, 5) and the powers
    they could take for it (powers.md, 8)."""
    party, tree = state.get("party"), _mapping(state.get("ability_tree"))
    if not isinstance(party, list) or not any(isinstance(row, Mapping) and row.get("learn") for row in party):
        return dict(state)
    from app.apps.rpg.rules.powers.contract import told

    def open_now(row: Mapping[str, Any]) -> dict[str, Any]:
        theirs = member(simulation, str(row.get("npc_id") or "")) or {}
        if not theirs:
            return {"can_learn": []}
        return {"can_pick": list(offered(theirs)), "can_learn": [
                {"ability_id": str(ability.get("ability_id")), "name": str(ability.get("name") or ability.get("ability_id")),
                 "description": str(ability.get("description") or ""), "told": told(tree, ability)}
                for ability in open_to(simulation, theirs, tree)]}

    return {**state, "party": [{**row, **open_now(row)} if isinstance(row, Mapping) and row.get("learn") else row
                               for row in party]}


def _with_arms(state: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The sheet, each member with what is to be said of how they are armed and what in the pack would serve them better
    (party.md, 5); nothing for one well armed. The stored card is left as it is."""
    party = state.get("party")
    if not isinstance(party, list) or not party:
        return dict(state)
    said = {id(row): arming(simulation, str(row.get("npc_id") or "")) for row in party if isinstance(row, Mapping)}
    return {**state, "party": [{**row, "arming": said[id(row)]} if said.get(id(row)) else row for row in party]}


def _hero_sheet(document: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero as their sheet has them, over what the simulation keeps: what their look is read from."""
    state = _mapping(document.get("state"))
    return {**_mapping(simulation.get("player_state")), **_mapping(state.get("player"))}


def _with_hero_look(state: Mapping[str, Any], simulation: Mapping[str, Any], style: str) -> dict[str, Any]:
    """The sheet, the hero with their look (looks.md), for their portrait. The stored sheet is left as it is."""
    player = state.get("player")
    if not isinstance(player, Mapping) or not player.get("name"):
        return dict(state)
    sheet = _hero_sheet({"state": state}, simulation)
    return {**state, "player": {**player, "look": hero_look(sheet, style=style)}}


def _with_fighter_looks(shown: Mapping[str, Any], hero: Mapping[str, Any], simulation: Mapping[str, Any],
                        style: str) -> dict[str, Any]:
    """The fight, each fighter with their look (looks.md): a creature's by its definition, keyed as its bestiary row
    so it looks the same there; a member's as on their card; the hero's as on theirs."""
    combat = shown.get("combat_state")
    participants = combat.get("participants") if isinstance(combat, Mapping) else None
    if not isinstance(participants, Mapping) or not participants:
        return dict(shown)
    creatures = _d(_d(sections.campaign_mechanics_of(simulation)).get("creatures"))
    people = _people(simulation)

    def look(actor_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
        # a creature called to the hero's side is one still, and so is their animal
        if row.get("side") == "enemy" or row.get("summoned_by") or row.get("animal"):
            definition_id = str(row.get("definition_id") or actor_id)
            definition = _d(creatures.get(definition_id)) or row
            return creature_look(definition, key=definition_id, style=style, kind=kind_of(definition))
        if actor_id == "player":
            return hero_look(hero, style=style)
        return _person_look_of(people, actor_id, row, style)

    return {**shown, "combat_state": {**combat, "participants": {
        actor_id: {**row, "look": look(str(actor_id), row)} if isinstance(row, Mapping) else row
        for actor_id, row in participants.items()}}}


def _asks(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What the person asks of the hero, for their card (real-people.md, 2, Q-135): each open ask with its price, the
    reading its Pay button sends and why it can't be paid now, and the checks that may meet it; a met ask that waits,
    as ready. Never a difficulty or a number the rules weigh."""
    from app.apps.rpg.rules.dialogue.disposition import conversation_ended
    from app.apps.rpg.rules.economy.trade import purse

    closed = conversation_ended(simulation, npc_id)
    rows = []
    for row in asking.unresolved_asks_of(simulation, npc_id):
        ways = row.get("ways") if isinstance(row.get("ways"), Mapping) else {}
        coin = asking.coin_asked(row, simulation)
        ask: dict[str, Any] = {"id": str(row.get("ask_id") or ""), "about": str(row.get("about") or ""),
                               "status": str(row.get("status") or "")}
        if row.get("status") == "open":
            ask["terms"] = asking.describe(row, simulation)
            if coin:
                ask["price"] = coins(coin, simulation)
                ask["pay_command"] = f"I pay {asking.person_name(simulation, npc_id) or 'them'} {coins(coin, simulation)}"
                ask["pay_card"] = {"family": "pay", "target_id": ask["id"]}  # the reading the button plays
                if purse(simulation) < coin:
                    ask["cannot_pay"] = "You don't have enough coin."
            if int(ways.get("buy") or 0) > 0:  # buying first (version 2)
                ask["buy"] = coins(int(ways["buy"]), simulation)
            favour = ways.get("favour") if isinstance(ways.get("favour"), Mapping) else {}
            if favour.get("name"):  # a favour (version 2): the Give button when the hero carries it
                ask["bring"] = str(favour["name"])
                # Held by its definition: a piece of gear or a used-up thing is an instance (``item:x@2~fp``), and the
                # button gives that row (gear-and-items.md section 3).
                held = next((row_id for row_id, held_row in carried(simulation).items()
                             if row_id == str(favour.get("item") or "")
                             or definition_id_of(held_row) == str(favour.get("item") or "")), "")
                if held:
                    ask["give_command"] = (f"I give the {favour['name']} to "
                                           f"{asking.person_name(simulation, npc_id) or 'them'}")
                    ask["give_card"] = {"family": "give", "target_id": held, "second_target_id": npc_id}
            checks = ways.get("checks") if isinstance(ways.get("checks"), Mapping) else {}
            if closed:  # a failed threat: no check on them today, though paying, buying and giving still work
                ask["no_talk"] = "They won't hear another word from you today."
                checks = {}
            ask["convince"] = sorted(str(kind) for kind in checks)
            # Each check's reading, aimed at the ask's subject: a way's step, or the fact as a topic.
            aimed = ({"step": str(row.get("subject") or "")} if row.get("kind") == "way"
                     else {"topics": [str(row.get("subject") or "")]})
            ask["convince_cards"] = {kind: {"family": "check", "check": kind, "target_id": npc_id, "slots": aimed}
                                     for kind in ask["convince"]}
            if "intimidate" in checks:
                ask["threat_warning"] = "A failed threat can turn on you."
        rows.append(ask)
    return {"asks": rows} if rows else {}


def _like(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """"What they're like" (real-people.md, 5, Q-134): the profile in words, for a section the player opens; never a
    number, a weight or a secret, and nothing for a person with no profile yet. ``changed``: since when they are
    other than they were, once the hero has noticed (conduct-and-character.md, 6), with a profile or without."""
    world = sections.world_model_of(simulation)
    people = world.get("npcs") if isinstance(world, Mapping) else {}
    like = told(simulation, npc_id, list(secrets_held(people)))
    changed = since(simulation, npc_id)
    if changed:
        like = {**like, "changed": changed}
    return {"like": like} if like else {}


def _heard_of_you(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What a person here has heard of the hero, for their card (news-and-reputation.md, build step 6): up to two
    things said where they are, as hearsay ("has heard you beat the Red Hand"); none where no one has heard of them."""
    said = heard_here(simulation, npc_id).get("hearsay") or []
    return {"heard_of_you": [str(line) for line in said][:2]} if said else {}


def _remembers(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """What a person here remembers of the hero, by day, newest first, for their card (Q-75): each memory's day and
    words, and a promise's standing. None when they remember nothing. A memory never names a secret of theirs
    (memory.md)."""
    rows = [{"id": str(row.get("memory_id") or ""), "day": int(row.get("day") or 1), "text": str(row.get("text") or ""),
             **({"promise": str(row.get("status") or "open")} if row.get("kind") == "promised" else {})}
            for _, row in sorted(enumerate(memories_shown(simulation, npc_id)), reverse=True,
                                 key=lambda item: (int(item[1].get("day") or 1), item[0])) if row.get("text")]
    return {"remembers": rows} if rows else {}


def _needs(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Hunger, thirst and fatigue as the survival rules keep them, each with its level, and the most pressing level."""
    survival = current_survival(simulation)
    values = {need: int(survival[need]) for need in ("hunger", "thirst", "fatigue")}
    return {**{need: {"value": value, "level": need_level(value)} for need, value in values.items()},
            "level": need_level(max(values.values())), **_body(simulation)}


def _body(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The body over time as the play screen shows it (needs.md): the water carried, the timed effects with the
    minutes left, the attribute points going without has worn, the fatigue penalty, and how far each need has gone
    without, in words."""
    body = survival.body_of(simulation)
    now = routines.clock(simulation)
    skins = survival.waterskins(simulation)
    stage_words = {0: "", 1: "critical", 2: "weakening", 3: "weakening", 4: "failing", 5: "dead"}
    return {
        "waterskin": {"draughts": int(body["waterskin"]["draughts"]), "holds": skins * survival.WATERSKIN_DRAUGHTS,
                      "quality": body["waterskin"]["quality"], "carried": skins},
        "effects": [{"kind": row["kind"], "label": survival.effect_label(row),
                     "minutes_left": max(0, int(row["expires_at"]) - now)}
                    for row in survival.effects_now(simulation, now)],
        "held_abilities": held_abilities.view(simulation),  # what the hero holds, and has ready for a check
        "worn": survival.worn_points(body),
        "fatigue_penalty": survival.fatigue_penalty(simulation),
        "going_without": {need: stage_words.get(stage, "") for need, stage in survival.stages(simulation).items()},
    }


def _gear_sheet(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The totals fights and checks use, and where each comes from (gear-and-items.md section 9)."""
    return sheet(simulation)


def _ammunition(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What the weapon in hand has left to shoot (ammunition.md, 9); {} for one that uses nothing up."""
    return ammunition_view(simulation, _mapping(simulation.get("combat_state")))


def _with_pack_actions(state: Mapping[str, Any], simulation: Mapping[str, Any],
                       style: str = "village", *, turn: int = 0) -> dict[str, Any]:
    """The sheet, each carried thing with what the item rules let the hero do with it, whether it is worn, its card
    (gear-and-items.md section 9), its look (looks.md) and the cards of the acts of a trade it is good for
    (professions.md, 10.3): the play screen offers those actions and no others."""
    player = state.get("player")
    if not isinstance(player, Mapping) or not isinstance(player.get("inventory"), list):
        return dict(state)

    def fed(item: Mapping[str, Any]) -> dict[str, Any]:  # food's and drink's size and quality (needs.md)
        eats = nourishment(simulation, item)
        return {key: eats[key] for key in ("kcal", "ml", "quality") if key in eats}

    def acts(item: Mapping[str, Any]) -> dict[str, Any]:
        offered = pack_actions(simulation, item)
        cards = pack_cards(item, offered, turn)
        if "read" in offered:
            cards["read"] = read_card(str(item.get("item_id") or item.get("id") or ""),
                                      str(item.get("name") or "writing"), turn)
        unread = "read" in offered and not was_read(simulation, str(item.get("reads") or ""))
        return {"actions": list(offered), **({"turn_cards": cards} if cards else {}),
                **({"unread": True} if unread else {})}

    inventory = [
        {**item, **acts(item), "worn": is_worn(simulation, item), **fed(item),
         "card": card(simulation, item, use=use_of(simulation, item)),
         "look": item_look(item, key=str(item.get("item_id") or item.get("id") or item.get("name") or ""), style=style)}
        if isinstance(item, Mapping) else item
        for item in player["inventory"]
    ]
    return {**state, "player": {**player, "inventory": inventory}}


def _scene(simulation: Mapping[str, Any], style: str) -> dict[str, Any]:
    """What the hero's place looks like now, drawn behind the story as on the title (opening-screen.md, 2.4), and the
    music that fits the moment, best first (music.md, 2)."""
    place = weather.hero_place(simulation)
    if not place:
        return {}
    scene = scene_of(simulation, place, style=style)
    return {"place_id": place, "style": style, "scene": scene.as_row(),
            "music": list(cues_of(simulation, place, scene=scene))}


def with_player_session_view(payload: dict[str, Any]) -> dict[str, Any]:
    """A route's payload with its campaign, if it has one, as the player may see it."""
    if isinstance(payload, dict) and isinstance(payload.get("session"), Mapping):
        session = player_session_view(payload["session"])
        # The sheet beside it (``game``) is the projected session's, so its quests are the redacted rows.
        game = ({"game": session.get("state", {})} if "game" in payload and isinstance(session, Mapping) else {})
        return {**payload, "session": session, **game}
    return payload


__all__ = ["RUNTIME_VIEW", "SIMULATION_VIEW", "player_session_view", "with_player_session_view"]
