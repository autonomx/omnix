"""What the play screen offers next (RQ-7.3): suggestions from the scene as the turn left it, and, when the game
asks a question, the choices that answer it. Each is a card (evolution roadmap EV-9): a label, the command its log
shows, and the action it carries (the reading the game made of it: family, target, slots), played with no model call.
The Rest, Wait and Status cards are always on offer outside a fight."""
from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.conduct import ways as conduct_ways
from app.apps.rpg.rules.contracts import hero_ways, step_address
from app.apps.rpg.rules.intrigue.guise import passes_for
from app.apps.rpg.rules.quest.marks import way_marks
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.wording import the

_LOGGER = logging.getLogger(__name__)
MAX_SUGGESTIONS = 6
MAX_STORY = 8


def card(label: str, command: str, family: str, target_id: str = "", *, second_target_id: str = "", check: str = "",
         group: str = "", quest: str = "", reason: str = "", **slots: Any) -> Suggestion:
    """A card: what it shows, the command its log keeps, the reading it plays, where the play screen files it
    (``Suggestion.group``), and why it is there where the label doesn't say (``reason``: the hero's conduct, whom a
    quest sends them to; no model reads it)."""
    action: dict[str, Any] = {"family": family, **({"target_id": target_id} if target_id else {}),
                              **({"second_target_id": second_target_id} if second_target_id else {}),
                              **({"check": check} if check else {}),
                              **({"slots": {key: value for key, value in slots.items() if value}}
                                 if any(slots.values()) else {})}
    return Suggestion(label=label, command=command, action=action, group=group, quest=quest, reason=reason)


def dealt(document: Mapping[str, Any], rows: list[Suggestion]) -> list[dict[str, Any]]:
    """The cards as the play screen gets them, each marked with the turn it is offered at: an older one is refused."""
    offered_at = _sections.turn_count_of(document)
    return [{**row.model_dump(), "action": {**row.action, "offered_turn": offered_at}} if row.action
            else row.model_dump() for row in rows]


def offered_now(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the scene offers as the campaign stands, for a screen that has no turn's outcome yet (just opened, or the
    last turn undone). A read never fails for it: none when it cannot be told."""
    try:
        return dealt(document, suggestions(document))
    except Exception:
        _LOGGER.warning("rpg_suggestions_read_failed", exc_info=True)
        return []


def _once(offered: list[Suggestion]) -> list[Suggestion]:
    """Each command once, the first that offers it kept: a road a quest asks for stays filed under the story. Two that
    each answer a way of a step (``step``), and not the same one, are both kept, for what is said is told apart by it.
    Of others alike, one with a reason takes the first one's place (conduct-and-character.md, 5)."""
    kept: list[Suggestion] = []
    for row in offered:
        alike = [at for at, one in enumerate(kept) if one.command == row.command]
        step = _step_of(row)
        same = next((at for at in alike if not step or _step_of(kept[at]) in {"", step}), None)
        if same is None:
            kept.append(row)
        elif row.reason and not kept[same].reason and _step_of(kept[same]) == step:
            kept[same] = row
    return kept


def _step_of(row: Suggestion) -> str:
    return _s(_d(row.action.get("slots")).get("step"))


def standing_cards(fighting: bool) -> list[Suggestion]:
    """The cards always on offer: rest and wait out of a fight, and how the hero stands (EV-9)."""
    standing = [card("Status", "How do I stand?", "status", group="more")]
    return standing if fighting else [card("Rest", "I rest for a while.", "rest", rest="while", group="more"),
                                      card("Wait", "I wait a while.", "wait", group="more"), *standing]


def _place_ids(simulation: Mapping[str, Any]) -> dict[str, str]:
    return {_s(_d(place).get("name")): str(place_id)
            for place_id, place in _d(_d(_sections.world_model_of(simulation)).get("locations")).items()}


def _people_here(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    party = set(routines.with_hero(simulation))  # a member waiting here is someone to talk to (party.md, 3)
    return [(npc_id, _s(_d(people.get(npc_id)).get("name"))) for npc_id in routines.present_now(simulation)[1]
            if npc_id not in party and _s(_d(people.get(npc_id)).get("name"))]


def _exits(simulation: Mapping[str, Any]) -> list[str]:
    world = _d(_sections.world_model_of(simulation))
    here, places = routines.hero_location(simulation), _d(world.get("locations"))
    ends = [(_s(_d(route).get("from")), _s(_d(route).get("to"))) for route in _l(world.get("routes"))]
    neighbours = dict.fromkeys(b if a == here else a for a, b in ends if here in (a, b))
    return [_s(_d(places.get(place)).get("name")) for place in neighbours if _s(_d(places.get(place)).get("name"))]


def _wayside(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The encounter under way on the road (encounters.md): others' fight to join or stand aside from, a situation
    to try or leave, or travellers to leave to their road."""
    from app.apps.rpg.rules import wayside

    from app.apps.rpg.rules.party.scouting import spotted

    seen = spotted(simulation)
    if seen:  # what a scout spotted ahead (party.md, 3): meet it, go around it, or wait for it to move on
        what = _s(seen.get("what")) or "it"
        return [card("Go on", f"I go on and meet {what}.", "wayside", wayside="go_on"),
                card("Go around", f"I go around {what} by a longer way.", "wayside", wayside="go_around"),
                card("Wait for it to move on", "I wait an hour for it to move on.", "wait", wait_minutes=60)]
    encounter = wayside.encounter_of(simulation)
    if not encounter or _s(encounter.get("place")) != routines.hero_location(simulation):
        return []
    here = set(wayside.strangers_here(simulation))
    shape = _s(encounter.get("shape"))
    offered: list[Suggestion] = []
    if shape == "holdup" and encounter.get("joined") is None:  # a band stopping the hero's line (travel-modes.md, 10)
        from app.apps.rpg.rules.economy.trade import coins

        first = next((_s(npc) for npc in _l(encounter.get("strangers")) if _s(npc) in here), "")
        offered.append(card(f"Pay the toll ({coins(int(encounter.get('toll') or 0), simulation)})", "I pay the toll.",
                            "wayside", wayside="pay"))
        offered.append(card("Stand aside for the guards", "I stand aside and let the guards deal with them.", "wayside",
                            wayside="stand_aside"))
        if first:
            offered.append(card("Help the guards", "I help the guards.", "wayside", first, wayside="help"))
    if shape == "skirmish" and encounter.get("joined") is None:
        for side in map(_d, _l(encounter.get("sides"))):
            first = next((_s(npc) for npc in _l(side.get("strangers")) if _s(npc) in here), "")
            if first:
                offered.append(card(f"Help {_s(side.get('name'))}", f"I help {_s(side.get('name'))}.", "wayside", first,
                                    wayside="help"))
        if wayside.can_be_talked_down(simulation):
            offered.append(card("Talk them down", "I try to talk both sides out of it.", "check", check="persuade"))
        offered.append(card("Stand aside", "I stand aside and watch.", "wayside", wayside="stand_aside"))
    elif shape == "situation":
        tried = _s(_d(encounter.get("situation")).get("try")) or "Try it"
        offered.append(card(tried, f"I try: {tried.casefold()}.", "wayside", wayside="try"))
    if shape in {"traveller", "situation"}:
        offered.append(card("Go on your way", "I go on my way.", "wayside", wayside="go_on"))
    return offered


_CARE_MOST = 3
_CARE = {"dress": ("Dress {} wound", "I dress {} wound"), "set": ("Set {} broken limb", "I set {} broken limb"),
         "nurse": ("Nurse {}", "I nurse {}"), "dose": ("Give {} a remedy", "I give {} a remedy"),
         "examine": ("Look {} over", "I look {} over")}


def _helped(simulation: Mapping[str, Any], people: Sequence[tuple[str, str]]) -> list[Suggestion]:
    """What somebody close to a hero in need gives them for nothing (improvements-after-vesper-9.md, 3): food, or a bed."""
    from app.apps.rpg.rules.family import help as family_help, offered

    rows: list[Suggestion] = []
    if fed := next(((npc_id, name) for npc_id, name in people if offered.meal_now(simulation, npc_id)), None):
        rows.append(card(f"Eat with {fed[1]}", f"I ask {fed[1]} for something to eat.", "party", fed[0], kin="meal", group="more"))
    if (given := family_help.bed_here(simulation)[1]) is not None:
        name = next((name for npc_id, name in people if npc_id == given.npc_id), "") or family_help.name_of(simulation, given.npc_id)
        rows.append(card(f"Sleep in the bed {name} gives you", "I lie down to sleep until morning.", "rest", rest="sleep", group="more"))
    elif bed := next(((npc_id, name) for npc_id, name in people if offered.bed_now(simulation, npc_id)), None):
        rows.append(card(f"Ask {bed[1]} for a bed", f"I ask {bed[1]} for a bed for the night.", "party", bed[0], kin="bed", group="more"))
    return rows


def _care(simulation: Mapping[str, Any], people: Sequence[tuple[str, str]]) -> list[Suggestion]:
    """What would do the hero or a companion here some good (disease-and-medicine.md, 5 and 6): asked of a healer
    here at their price, else done with what is carried. A healer's remedy names both prices, what a dose costs and
    what the look costs when none is given, so the card tells nothing of what they will find."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.health import treat
    from app.apps.rpg.rules.party.members import active_members

    healer, called = next(((npc_id, name) for npc_id, name in people if not treat.may_ask(simulation, npc_id)), ("", ""))
    here = set(treat.here(simulation))
    party = [(npc_id, _s(row.get("name")) or npc_id) for row in active_members(simulation)
             if (npc_id := _s(row.get("npc_id"))) in here]
    offered: list[Suggestion] = []
    for actor, name in [("", ""), *party]:
        for treatment in treat.wanted(simulation, actor or treat.HERO):
            whose = (f"{name}'s" if name else "my") if treatment in {"dress", "set"} else name or "myself"
            label, command = (words.format(whose if name else {"my": "your", "myself": "yourself"}[whose])
                              if index == 0 else words.format(whose) for index, words in enumerate(_CARE[treatment]))
            if healer:
                price = coins(treat.fee(simulation, healer, treatment), simulation)
                if treatment == "dose":
                    price += f", or {coins(treat.fee(simulation, healer, 'examine'), simulation)} for the look alone"
                asked = command[2:].replace("myself", "me")
                offered.append(card(f"{label}: ask {called} ({price})", f"I ask {called}: {asked}.", "treat", actor,
                                    second_target_id=healer, treatment=treatment, group="more"))
            elif treat.can(simulation, treatment):
                offered.append(card(label, f"{command}.", "treat", actor, treatment=treatment, group="more"))
    return offered[:_CARE_MOST]


def _growth(document: Mapping[str, Any]) -> list[Suggestion]:
    """Points waiting (ability-trees.md): a skill whose practice is full, else an ability the hero's points buy now,
    in the words the growth rule reads (the playtest: level 2 was reached and nothing said a choice waited)."""
    from app.apps.rpg.rules.player import tree as growth_tree
    from app.apps.rpg.rules.player.progression import growth_choices, growth_of

    choices = growth_choices(document)
    if not choices:
        return _member_growth(document)
    simulation = _d(_sections.simulation_state_of(document))
    player = _d(_sections.player_state_of(simulation))
    tree = _d(_d(document.get("state")).get("ability_tree"))
    path = growth_of(player)["path_id"]
    skills, abilities = _d(player.get("skills")), growth_tree.abilities(tree)
    offered: list[Suggestion] = []
    for choice in choices:
        kind, _, value = choice.partition(":")
        if kind == "skill":
            row = _d(skills.get(value))
            name = _s(row.get("name")) or value
            offered.append(card(f"Grow: {name} rank {growth_tree.hero_rank(row) + 1}", f"put a point in {name}", "grow",
                                choice=choice, group="more"))
    by_path = sorted((choice for choice in choices if choice.startswith("ability:")),
                     key=lambda choice: _s(_d(abilities.get(choice.partition(":")[2])).get("path_id")) != path)
    for choice in by_path:
        name = _s(_d(abilities.get(choice.partition(":")[2])).get("name"))
        if name:
            offered.append(card(f"Grow: learn {name}", f"learn {name}", "grow", choice=choice, group="more"))
    return offered[:2] + _member_growth(document)


def _ultimatum(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The open "Her or me" (party.md, 8): keep one, keep the other, or refuse to choose."""
    from app.apps.rpg.rules.party.members import active_members
    from app.apps.rpg.rules.party.pairs import ultimatum

    open_ = ultimatum(simulation)
    names = {_s(row.get("npc_id")): _s(row.get("name")) or _s(row.get("npc_id")) for row in active_members(simulation)}
    maker, rival = _s(open_.get("npc_id")), _s(open_.get("rival_id"))
    if maker not in names or rival not in names:
        return []
    return [card(f"Keep {names[maker]}", f"I keep {names[maker]}.", "party", maker, ultimatum="keep", group="story"),
            card(f"Keep {names[rival]}", f"I keep {names[rival]}.", "party", rival, ultimatum="keep", group="story"),
            card("Refuse to choose", "I won't choose between you.", "party", maker, ultimatum="refuse", group="story")]


def _member_growth(document: Mapping[str, Any]) -> list[Suggestion]:
    """A member's waiting pick (party.md, 5): the first such member's own choice by their leanings, and letting them
    choose from now on."""
    from app.apps.rpg.rules.party.members import active_members
    from app.apps.rpg.rules.party.paths import CHOICE, PICK_WORDS, their_pick
    from app.apps.rpg.foundation.state.member_path import picks_waiting

    simulation = _d(_sections.simulation_state_of(document))
    row = next((row for row in active_members(simulation) if picks_waiting(row)), None)
    if row is None:
        return []
    npc_id, name = _s(row.get("npc_id")), _s(row.get("name")) or _s(row.get("npc_id"))
    words = PICK_WORDS[their_pick(simulation, row)]
    return [card(f"{name}: {words}", f"{name} learns {words}", "grow", choice=f"{CHOICE}:{npc_id}:"
                 f"{their_pick(simulation, row)}", group="more"),
            card(f"Let {name} choose", f"let {name} choose what to learn", "grow", choice=f"{CHOICE}:{npc_id}:let",
                 group="more")]


def _held(simulation: Mapping[str, Any]) -> dict[str, str]:
    """What the hero carries: item id -> its name."""
    items = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    return {_s(_d(item).get("item_id") or _d(item).get("id")): _s(_d(item).get("name")) for item in items
            if _s(_d(item).get("item_id") or _d(item).get("id"))}


class _QuestCards:
    """The cards one turn's quests ask for, each filed under the story with the quest it serves."""

    def __init__(self, simulation: Mapping[str, Any], people: list[tuple[str, str]]) -> None:
        from app.apps.rpg.rules.hero_knowledge import known_entries

        world = _d(_sections.world_model_of(simulation))
        self.simulation, self.places = simulation, _d(world.get("locations"))
        self.npcs, self.here, self.present = _d(world.get("npcs")), routines.hero_location(simulation), dict(people)
        self.creatures = _d(_d(simulation.get("campaign_mechanics")).get("creatures"))
        self.known, self.held = set(known_entries(simulation)), _held(simulation)
        self._where: dict[str, routines.Whereabouts] | None = None
        self.offered: list[Suggestion] = []

    def where(self, npc_id: str) -> str:
        """Where someone is now (none for one the hero cannot go to find, or doesn't know where to)."""
        from app.apps.rpg.rules.intrigue.captives import unknown_place

        if npc_id in unknown_place(self.simulation):
            return ""
        if self._where is None:
            self._where = routines.whereabouts(self.simulation, routines.clock(self.simulation))
        found = self._where.get(npc_id)
        return found.location_id if found else ""

    def go(self, place_id: str, title: str, quest_places: set[str], reason: str = "") -> None:
        """Set out for a place, when it is elsewhere and the hero knows of it (or the quest names it)."""
        name = _s(_d(self.places.get(place_id)).get("name"))
        if name and place_id != self.here and (place_id in self.known or place_id in quest_places):
            self.offered.append(card(f"Go to {name}", f"go to {name}", "move", place_id, group="story", quest=title,
                                     reason=reason))

    def seek(self, npc_id: str, title: str, quest_places: set[str], reason: str = "") -> str:
        """Someone a step names: their name when they are here, else the road to where they are."""
        if npc_id in self.present:
            return self.present[npc_id]
        name = _s(_d(self.npcs.get(npc_id)).get("name"))  # why there: the card alone said only the place
        self.go(self.where(npc_id), title, quest_places, reason or (f"{name} is there now." if name else ""))
        return ""

    def log(self, quest: Mapping[str, Any]) -> None:
        """What a deep quest's log offers (deep-quests.md, 4): the endings that can be taken now, and what to look
        into. Never a clue still to be found."""
        from app.apps.rpg.rules.quest.log import row

        title = _s(quest.get("title"))
        for asked in _l(row(quest, self.simulation).get("questions")):
            for ending in _l(_d(asked).get("settle")):
                self.offered.append(card(_s(ending.get("label")), _s(ending.get("label")), "settle", _s(ending.get("id")),
                                         group="story", quest=title))
            loose = _d(_d(asked).get("loose_end"))
            if _s(loose.get("id")):
                self.offered.append(card("Look into it", f"I look into it: {_s(loose.get('line'))}", "settle",
                                         _s(loose.get("id")), group="story", quest=title))

    def step(self, quest: Mapping[str, Any]) -> None:
        """What a quest's open step asks now, each way of it open to this hero."""
        if _l(quest.get("layers")):
            self.log(quest)
            return
        steps, stage = [_d(step) for step in _l(quest.get("steps"))], int(_d(quest.get("progress")).get("stage") or 0)
        if quest.get("status") != "active" or stage >= len(steps):
            return
        title, quest_id = _s(quest.get("title")), _s(quest.get("quest_id") or quest.get("id"))
        quest_places = {_s(place) for place in _l(quest.get("locations"))}
        for index, way, _ in hero_ways(self.simulation, steps[stage]):
            why = conduct_ways.reason(self.simulation, way_marks(steps[stage], index).get(conduct_ways.MARK))
            for condition in way:
                self.condition(condition, title, quest_places,
                               step_address(quest_id, _s(steps[stage].get("id")), index), why)

    def condition(self, condition: Mapping[str, Any], title: str, quest_places: set[str], address: str,
                  why: str = "") -> None:
        if condition.get("defeat"):
            name = _s(_d(self.creatures.get(_s(condition["defeat"]))).get("name"))
            if name and (self.here in quest_places or (not quest_places and routines.is_wild(self.simulation))):
                self.offered.append(card(f"Fight {the(name)}", f"I attack {the(name)}.", "attack", _s(condition["defeat"]),
                                         group="story", quest=title, reason=why))
            elif name and quest_places:  # where the quest meets it: the road there
                self.go(sorted(quest_places)[0], title, quest_places, why)
        elif condition.get("reach"):  # the step names it: the hero sets out for it
            self.go(_s(condition["reach"]), title, quest_places | {_s(condition["reach"])}, why)
        elif condition.get("talk"):
            name = self.seek(_s(condition["talk"]), title, quest_places, why)
            if name:  # the step answered by what is said to them (EV-3): the card names it
                self.offered.append(card(f"Ask {name} about {title}", f"I ask {name} about {title}.", "talk",
                                         _s(condition["talk"]), group="story", quest=title, reason=why, step=address))
        elif condition.get("guise"):  # to be said while taken for one of them: the road there, and the words once dressed
            target = _s(condition.get("target"))
            name = self.seek(target, title, quest_places, why)
            if name and _s(condition["guise"]) in passes_for(self.simulation):
                self.offered.append(card(f"Ask {name} about {title}", f"I ask {name} about {title}.", "talk", target,
                                         group="story", quest=title, reason=why, step=address))
        elif condition.get("freed"):  # the road there once the hero knows where; the ways to free them have their cards
            self.seek(_s(condition["freed"]), title, quest_places, why)
        elif condition.get("give") and _s(condition["give"]) in self.held:
            target, item = _s(condition.get("target")), self.held[_s(condition["give"])] or "it"
            name = self.seek(target, title, quest_places, why) if target else ""
            if name:
                self.offered.append(card(f"Give {item} to {name}", f"I give {item} to {name}.", "give",
                                         _s(condition["give"]), second_target_id=target, group="story", quest=title,
                                         reason=why))


def _quest_steps(simulation: Mapping[str, Any], people: list[tuple[str, str]]) -> list[Suggestion]:
    """What the hero's quests ask now (quests.md), every active quest's open step: a creature it names, where the
    quest meets it, else the road there; the place it names, set out for; someone it names, asked about it when they
    are here, else the road to where they are; a thing to hand someone, once the hero holds it (the playtest: at the
    Hollow Meridian the Archon's fight was not offered; "bring the frame back to Brother Static at the Undertone"
    offered nothing while he was away)."""
    cards = _QuestCards(simulation, people)
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        cards.step(quest)
    return _once(cards.offered)


def _yielded(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """*Let them go*, for each who yielded in the fight just won and is here (conduct-and-character.md, 3). Of people
    with the same name, one at a time: the next card comes once this one is settled."""
    from app.apps.rpg.rules.combat.yielded import yielded
    from app.apps.rpg.rules.routines import present_now

    waiting = yielded(simulation)
    present = present_now(simulation)[1] if waiting else []
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    named = [(npc_id, _s(_d(people.get(npc_id)).get("name")) or "them") for npc_id in waiting if npc_id in present]
    return _once([card(f"Let {name} go", f"I let {name} go.", "spare", npc_id) for npc_id, name in named])


def _talking_to(document: Mapping[str, Any], people: list[tuple[str, str]]) -> tuple[str, str]:
    """Whom the hero is talking to (the conversation's focus), when they are here: their id and name."""
    focus = _s(_d(_d(_sections.runtime_state_of(document)).get("dialogue_focus")).get("target_id"))
    return (focus, dict(people)[focus]) if focus in dict(people) else ("", "")


def _talked_of(simulation: Mapping[str, Any], focus: str, name: str) -> list[Suggestion]:
    """From the conversation: the hero's running quests the one they are talking to gave them, to ask after."""
    return [card(f"Ask {name} about {title}", f"I ask {name} about {title}.", "talk", focus, group="story", quest=title)
            for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
            if focus and quest.get("status") == "active" and (title := _s(quest.get("title")))
            and focus in {_s(quest.get("giver_id")), _s(quest.get("offered_by"))}]


def suggestions(document: Mapping[str, Any], *, replies: tuple[str, ...] = (), replying_to: str = "",
                written: Sequence[Mapping[str, Any]] = ()) -> list[Suggestion]:
    """What to do next where the hero stands: in a fight, its moves; else points to spend, what the hero's quests ask
    now, an offered quest, a seller's wares and a look around (at most ``MAX_SUGGESTIONS``), then every road out. The
    people here are not cards: the play screen names them, to pick whom a line is said to. ``replies``: what the hero
    might say next to ``replying_to`` (an id), who has just answered them (rules/dialogue/replies.py), first in the
    story's menu, before what the quests ask (owner, 2026-12-08). ``written``: the maps as the turn under way leaves
    them, for a fight's cards."""
    simulation = _d(_sections.simulation_state_of(document))
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        from app.apps.rpg.session.turn.fight_cards import fight_cards

        return [*fight_cards(document, written), *standing_cards(True)]
    from app.apps.rpg.rules.crime import cells

    if cells.held(simulation):  # in the cells, or before the court: nothing else is open (stealth-and-intrigue.md, 18)
        from app.apps.rpg.session.turn.stealth_cards import law_cards

        return [*law_cards(simulation, held=True), *standing_cards(True)]
    people = _people_here(simulation)
    spared = _yielded(simulation)  # who yielded in the fight just won: outside the scene's six, before all else
    from app.apps.rpg.session.turn.nature_stop import stay_or_leave

    offered = _ultimatum(simulation)  # "Her or me" waits on the hero before anything else (party.md, 8)
    offered += stay_or_leave(document)  # a place under water or burning (living-nature.md, 4.4)
    offered += _wayside(simulation)  # the road's encounter first: it is what stands before the hero
    from app.apps.rpg.session.turn.passage_ride import line_choices, trip_choices

    offered += trip_choices(document)  # the open trip's ticket (travel-modes.md, section 10)
    offered += _helped(simulation, people)
    offered += _care(simulation, people)  # the hurt and ill of the party, by the hero's hands or a healer's
    from app.apps.rpg.session.turn.stealth_cards import asked_cards, law_cards, stealth_cards

    offered = asked_cards(simulation) + law_cards(simulation, held=False) + offered  # a guard who waits to see a face (stealth-and-intrigue.md, 18)
    offered += _growth(document)
    from app.apps.rpg.session.turn.power_cards import power_cards

    offered += power_cards(document)  # a working that could be begun here, a ward in reach (powers.md, section 10)
    from app.apps.rpg.session.turn.building import building_cards

    offered += building_cards(simulation)  # the buildings being mended or put up here (building-and-places.md, 14)
    from app.apps.rpg.session.turn.animals import animal_cards

    offered += animal_cards(simulation)  # the beast being won with food here, the animal hurt (living-nature.md, 8)
    from app.apps.rpg.session.turn.leisure import table_cards

    offered = table_cards(simulation) + offered  # the stake just won, to be given back (leisure.md, 2.7)
    focus, name = _talking_to(document, people)
    # Only to the one the hero is still talking with, here (``replying_to``: their id).
    said = [Suggestion(label=reply, command=reply, group="story", reply_to=name)
            for reply in replies if replying_to and replying_to == focus]
    story = said + _quest_steps(simulation, people) + _talked_of(simulation, focus, name)
    # No "Talk to" card for each person here: the play screen names them, and a line is said to the one picked.
    available = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                 if _s(_d(row).get("status")) == "available" and _s(_d(row).get("title"))]
    # The one the hero is talking to offers first, then one someone offered, a finale last (the playtest: the finale
    # was suggested on every screen).
    quest = min(available, key=lambda row: (not focus or _s(row.get("offered_by")) != focus, not row.get("offered_by"),
                                            _s(row.get("tier")) == "finale"), default=None)
    if quest:
        title = _s(quest.get("title"))
        story.append(card(f"Take on {title}", f"I accept the quest {title}.", "quest",
                          _s(quest.get("quest_id") or quest.get("id")), group="story"))
    sellers = _d(_d(_sections.world_model_of(simulation)).get("offers"))
    seller = next(((npc_id, name) for npc_id, name in people if _l(sellers.get(npc_id))), None)
    if seller:  # a buy naming no offer: the seller's wares, listed
        offered.append(card(f"See {seller[1]}'s wares", f"I buy supplies from {seller[1]}.", "buy",
                            second_target_id=seller[0], group="more"))
    offered.append(card("Look around", "look around", "look", group="more"))
    # The story's own are filed in their menu, so they are not held to the scene's six: each quest's, up to eight.
    story = _once(story)[:MAX_STORY]
    scene = [row for row in _once(offered) if row.command not in {kept.command for kept in story}][:MAX_SUGGESTIONS]
    # Every road out, filed apart (the play screen's Go list), so they no longer crowd the scene's own.
    places = _place_ids(simulation)
    roads = []
    from app.apps.rpg.session.turn.travel import travel_choices
    from app.apps.rpg.session.turn.travel_search import Memo

    from app.apps.rpg.session.turn import bed

    held = bed.cards(document)  # too ill for the road (disease-and-medicine.md, section 8): the ways left open
    if held is not None:
        return [row for row in _once([*story, *scene, *held, *bed.help_cards(document), *standing_cards(False)])
                if not row.action or bed.still_open(document, row.action)]
    from app.apps.rpg.session.turn.nature_stop import ways_through

    roads += ways_through(document)  # shut in by a flood or a fire: a closed road to get through (living-nature.md, 4.4)
    roads += bed.help_cards(document)  # a companion as ill, waiting here, taken to a healer
    memo = Memo()  # one turn's edge times for every card's estimate (travel-modes.md, section 5)
    for place in _exits(simulation):
        # With rides, each road offers each means with its time (travel-modes.md, section 1); else "Go to".
        roads += (travel_choices(document, places.get(place, ""), memo=memo)
                  or [card(f"Go to {place}", f"go to {place}", "move", places.get(place, ""), group="go")])
    roads += line_choices(document, [places.get(place, "") for place in _exits(simulation) if places.get(place)])
    return _once([*spared, *story, *scene, *_once(stealth_cards(simulation)), *roads, *standing_cards(False)])


MEANS_KEYS = ("means", "ride_id", "ride_act", "line_id", "trip_act")


def travel_means(document: Mapping[str, Any], place_id: str) -> list[dict[str, str]]:
    """The ways to a place chosen on the map, the same cards the play screen offers (travel-modes.md, section 11):
    on foot, by each own ride, by each line that stops there. Each is its label and the means the map sends back."""
    from app.apps.rpg.session.turn.passage_ride import line_choices
    from app.apps.rpg.session.turn.travel import travel_choices
    from app.apps.rpg.session.turn import bed

    if not bed.may_go(document, place_id):  # too ill for that road (disease-and-medicine.md, section 8)
        return []
    offered = [*travel_choices(document, place_id),
               *line_choices(bed.setting_out(document, place_id), [place_id], to=place_id)]
    return [{"label": row.label, **{key: _s(row.action.get(key)) for key in MEANS_KEYS if _s(row.action.get(key))}}
            for row in offered]


def choices(document: Mapping[str, Any], reason: str) -> list[Suggestion]:
    """The answers to the game's question (``reason`` is the reading's: what the command left out)."""
    simulation = _d(_sections.simulation_state_of(document))
    people = _people_here(simulation)
    reason = {"unclear:attack": "attack_without_target", "unclear:move": "move_without_place",
              "unclear:give": "give_without_item"}.get(reason, "unclear" if reason.startswith("unclear") else reason)
    if reason == "attack_without_target":
        from app.apps.rpg.session.turn.fight_cards import standing_foes

        foes = [(_s(foe.get("definition_id")), _s(foe.get("name"))) for foe in standing_foes(simulation)] or people
        return [card(name, f"I attack {name}.", "attack", target) for target, name in foes[:MAX_SUGGESTIONS]]
    if reason == "move_without_place":
        places = _place_ids(simulation)
        return [card(place, f"go to {place}", "move", places.get(place, "")) for place in _exits(simulation)[:MAX_SUGGESTIONS]]
    if reason in {"unclear", "speech_without_listener", "vague_reference", "pronoun_without_antecedent"}:
        return [card(name, f"Talk to {name}", "talk", npc_id) for npc_id, name in people[:MAX_SUGGESTIONS]]
    return []


__all__ = ["MAX_STORY", "MAX_SUGGESTIONS", "Suggestion", "card", "choices", "dealt", "offered_now",
           "standing_cards", "suggestions"]
