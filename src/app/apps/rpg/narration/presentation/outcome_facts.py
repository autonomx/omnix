"""What a turn changed, as the play screen's outcome card states it (RQ-7.2): coin, items, health, conditions,
experience, quest steps, offers and the dice, each a plain fact with a tone (a gain, a loss, or neither).

Built from the turn's changes and the campaign as the turn left it (for the names the changes only carry as ids);
the rules decided all of it, so the card says only what the changes say.
"""
from __future__ import annotations

from typing import Any, Literal, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CheckResolved,
    ClueFound,
    ChildBorn,
    ChildExpected,
    CarerSet,
    ChildNamed,
    HomeSet,
    CombatAdvanced,
    ConditionsChanged,
    EndingShut,
    ExperienceGained,
    GamePlayed,
    HpChanged,
    ItemAdded,
    ItemDropped,
    ItemPickedUp,
    ItemRemoved,
    LayerSettled,
    LevelReached,
    MealsNoted,
    PurseChanged,
    QuestionAnswered,
    QuestionLetLie,
    QuestionLost,
    QuestionOpened,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    PatternLearned,
    RomanceEnded,
    RomanceStageChanged,
    SkillProgressed,
    StateChange,
    TradeChanged,
    TradeLeft,
    Wed,
)
from app.apps.rpg.foundation.state import access as _sections, kinship
from app.apps.rpg.rules.combat.alike import told_apart
from app.apps.rpg.rules.crafts import trades
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.health import course, words as health_words
from app.apps.rpg.rules.health.effects import rows_of
from app.apps.rpg.foundation.state.party_book import member, members_away
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.interactions import ammunition
from app.apps.rpg.rules.meals.counter import BOUGHT
from app.apps.rpg.rules.player.progression import practiced_to
from app.apps.rpg.rules.wording import listed

FactKind = Literal["coin", "item", "health", "condition", "experience", "level", "quest", "offer", "check", "regard",
                   "fight", "craft", "game"]
Tone = Literal["gain", "loss", "neutral"]
CROWD = 4  # of a crowd whose regard moved alike, how many are named
_GAME_ENDED = {"won": "you won", "lost": "you lost", "tie": "nobody won", "void": "broken off"}
_GAME_TONE: dict[str, Tone] = {"won": "gain", "lost": "loss", "void": "loss"}
_BANDS = {"strong": "a strong success", "success": "a success", "cost": "a success at a cost", "failure": "a failure"}


class Suggestion(BaseModel):
    """Something the play screen offers to do next (RQ-7.3): a label, the command its log shows, and the card's action
    (evolution roadmap EV-9): the reading it carries (``family``, ``target_id``, ``second_target_id``, ``check``,
    ``slots``) and the turn it was offered at, played with no model call."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    label: str
    command: str
    action: dict[str, Any] = Field(default_factory=dict)
    # Where the play screen files it: "story" (what the hero's quests and the world's offers ask), "go" (the roads
    # out), "more" (looking, resting, trading, the hero's own); "" shows it at once (a question's answers, a fight's
    # moves, what stands before the hero on the road).
    group: Literal["", "story", "go", "more"] = ""
    # The quest a story card serves (its title), shown beside it.
    quest: str = ""
    # Why a way of a quest is open, when the hero's conduct opens it ("Because you are merciful"). A field of its own:
    # a picked card's command goes to a model, and no model is told of the hero's conduct (conduct-and-character.md, 5).
    reason: str = Field(default="", exclude_if=lambda reason: not reason)
    # A reply (dialogue.md, "Replies"): who it answers, by name. It carries no action: picking it puts its words in the
    # player's line to edit and send, an ordinary turn (owner, 2026-12-08).
    reply_to: str = ""
    # In a fight (action-points.md, 8): what it costs of the hero's turn, and why it can't be paid for now ("": it can).
    price: int | None = None
    refused: str = ""
    catches: str = ""  # whom an area would strike ("Catches the Wolf, and the Troll by half": powers.md, 4)
    uses: str = ""  # what else it uses up ("Uses 1 arrow (14 left)": ammunition.md, 9)


class OutcomeFact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: FactKind
    text: str
    tone: Tone = "neutral"


def _coins(copper: int, world_model: Any) -> str:
    return currency.say(world_model, abs(copper))


def _quest_titles(document: Mapping[str, Any]) -> dict[str, str]:
    rows = _l(_d(_sections.quest_state_of(_d(_sections.simulation_state_of(document)))).get("quests"))
    return {_s(_d(row).get("quest_id") or _d(row).get("id")): _s(_d(row).get("title")) for row in rows}


def _item_names(document: Mapping[str, Any]) -> dict[str, str]:
    simulation = _d(_sections.simulation_state_of(document))
    carried = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
    known = _l(_d(_sections.world_model_of(simulation)).get("items"))
    names = {key: _s(row.get("name")) for key, row in ammunition.definitions(simulation).items()}
    names.update({_s(_d(row).get("id")): _s(_d(row).get("name")) for row in known})
    names.update({_s(_d(row).get("item_id")): _s(_d(row).get("name")) for row in carried})
    return {key: value for key, value in names.items() if key and value}


def _family_fact(change: StateChange, simulation: Mapping[str, Any]) -> OutcomeFact | None:
    """A moment of the hero's own family or romance, which moves no coin and no number (a wedding's card told only
    what its feast cost)."""
    people = kinship.people(simulation)

    def name(npc_id: str) -> str:
        return _s(_d(people.get(npc_id)).get("name")) or "them"

    if isinstance(change, RomanceStageChanged):
        said = {"courting": "are courting", "together": "are together", "committed": "are bound by a vow"}.get(change.stage)
        return OutcomeFact(kind="regard", text=f"You and {name(change.npc_id)} {said}", tone="gain") if said else None
    if isinstance(change, RomanceEnded):
        return OutcomeFact(kind="regard", text=f"You and {name(change.npc_id)} have parted", tone="loss")
    if isinstance(change, Wed):
        tie = _d(kinship.ties(simulation).get(change.tie_id))
        if kinship.HERO not in (tie.get("a"), tie.get("b")):
            return None
        return OutcomeFact(kind="regard", text=f"You and {name(kinship.other_end(tie, kinship.HERO))} are wed", tone="gain")
    if isinstance(change, ChildExpected) and kinship.HERO in _l(change.expecting.get("parents")):
        days = int(change.expecting.get("due") or 0) - int(change.expecting.get("day") or 0)
        return OutcomeFact(kind="regard", text="You are expecting a child" + (f", in {days} days" if days > 0 else ""),
                           tone="gain")
    if isinstance(change, ChildBorn) and any(kinship.HERO in (_d(tie).get("a"), _d(tie).get("b")) for tie in change.ties):
        return OutcomeFact(kind="regard", text="Your child is born", tone="gain")
    if isinstance(change, ChildNamed):
        return OutcomeFact(kind="regard", text=f"Your child is named {change.name}", tone="gain")
    if isinstance(change, HomeSet):
        # Who keeps it, where that is what the turn settled; else that the hero has a home now.
        keeper = _s(change.home.get("keeper"))
        return OutcomeFact(kind="regard", text=f"{name(keeper)} keeps your home" if keeper else "You have a home here",
                           tone="gain")
    if isinstance(change, CarerSet):
        who = name(change.carer_id) if change.carer.get("named") else "A hand of the town"
        wage = int(change.carer.get("wage") or 0)
        coin = f", for {_coins(wage, _sections.world_model_of(simulation))} a week" if wage else ""
        return OutcomeFact(kind="regard", text=f"{who} looks after your children{coin}", tone="gain")
    return None


def _simulation(document: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return _d(_sections.simulation_state_of(_d(document)))


def _said_of_hero(document: Mapping[str, Any] | None) -> tuple[list[str], bool]:
    """What the player had been told of the hero's body before the turn, and whether they were gravely ill."""
    simulation = _d(_sections.simulation_state_of(_d(document)))
    rows, now = _l(_d(_sections.player_state_of(simulation)).get("conditions")), clock(simulation)
    return health_words.told(simulation, rows, now), _grave(rows, now)


def _grave(rows: Sequence[Any], now: int) -> bool:
    return any(course.stage(_d(row), now) == course.GRAVE for row in rows)


def outcome_facts(changes: Sequence[StateChange], document: Mapping[str, Any] | None, *,
                  before: Mapping[str, Any] | None = None) -> tuple[OutcomeFact, ...]:
    """The turn's facts for the outcome card, in the order the rules made them."""
    ails, grave = _said_of_hero(before)
    document = _d(document)
    simulation = _d(_sections.simulation_state_of(document))
    titles, items = _quest_titles(document), {**_item_names(_d(before)), **_item_names(document)}
    world = _sections.world_model_of(_d(_sections.simulation_state_of(document)))
    # A game master's story never offered (dynamic-quests.md, 4) is not shown, even as it expires; its offer is the
    # offer's own fact.
    stories = {_s(_d(row).get("quest_id")): _d(row) for row in _l(_d(_sections.quest_state_of(
        _d(_sections.simulation_state_of(document)))).get("quests")) if _d(row).get("story") is True}

    rows = [_d(row) for row in _l(_d(_sections.quest_state_of(_d(_sections.simulation_state_of(document)))).get("quests"))]
    finished = {_s(row.get("quest_id")) for row in rows if row.get("finished") is True}
    taken_now = {change.quest_id for change in changes if isinstance(change, QuestStatusChanged)
                 and change.status == "active" and change.quest_id not in finished}

    def item(item_id: str, definition_id: str = "") -> str:
        """A piece's name; one gone from the pack by its definition's: a piece's own id is that and a mark, or names an
        order or a theft."""
        kind = definition_id or item_id.split("~", 1)[0].split("!", 1)[0]
        return items.get(item_id) or items.get(kind) or kind.rsplit(":", 1)[-1].replace("-", " ").replace("_", " ")

    def quest(quest_id: str) -> str:
        return titles.get(quest_id) or quest_id

    # A person's regard moves for several reasons in a turn, one of them the turn's own limit taking some back
    # (party.md, 2): told once, as the turn leaves it.
    regards: dict[str, int] = {}
    for change in changes:
        if isinstance(change, RegardChanged):
            regards[change.npc_id] = regards.get(change.npc_id, 0) + change.delta
    held_by: dict[str, list[str]] = {}
    away = members_away(simulation)  # how a companion out of sight is, the hero learns when they meet
    facts: list[OutcomeFact] = []
    for change in changes:
        if isinstance(change, PurseChanged) and change.reason == BOUGHT:
            continue  # a meal had unasked: the day's are told together, once (after-hollowmere-plan.md, 3)
        if isinstance(change, MealsNoted):
            if change.what == "day" and (change.copper or change.dishes):
                dishes = f"{listed(list(change.dishes))} eaten" if change.dishes else ""
                cost = _coins(change.copper, world) if change.copper else ""
                facts.append(OutcomeFact(kind="coin", tone="loss" if cost else "neutral",
                                         text=f"Meals and drink: {', '.join(part for part in (cost, dishes) if part)}"))
        elif isinstance(change, PurseChanged) and change.delta_copper:
            gained = change.delta_copper > 0
            facts.append(OutcomeFact(kind="coin", text=f"{'+' if gained else '-'}{_coins(change.delta_copper, world)}",
                                     tone="gain" if gained else "loss"))
        elif isinstance(change, ItemAdded):
            facts.append(OutcomeFact(kind="item", text=f"+{change.name}" + (f" x{change.quantity}" if change.quantity > 1 else ""),
                                     tone="gain"))
        elif isinstance(change, ItemPickedUp):
            facts.append(OutcomeFact(kind="item", text=f"+{item(change.item_id)}", tone="gain"))
        elif isinstance(change, (ItemRemoved, ItemDropped)):
            facts.append(OutcomeFact(kind="item", text=f"-{item(change.item_id, _s(getattr(change, 'definition_id', '')))}"
                                     + (f" x{change.quantity}" if change.quantity > 1 else ""), tone="loss"))
        elif isinstance(change, HpChanged) and change.delta:
            facts.append(OutcomeFact(kind="health", text=f"{'+' if change.delta > 0 else ''}{change.delta} health",
                                     tone="gain" if change.delta > 0 else "loss"))
        elif isinstance(change, ConditionsChanged) and change.actor_id == "player":
            kinds = health_words.told(simulation, change.conditions, clock(simulation))
            abed = _grave(change.conditions, clock(simulation))
            eased = set(kinds) < set(ails) or (grave and not abed)  # one of them gone, or the worst of it over
            if kinds != ails:  # an illness that waits, or a wound closed, tells the player nothing here
                facts.append(OutcomeFact(kind="condition", text=", ".join(kinds).capitalize() if kinds else "Recovered",
                                         tone="gain" if eased else "loss"))
            ails, grave = kinds, abed
        elif isinstance(change, ConditionsChanged) and change.actor_id not in away and (name := _s(_d(member(simulation, change.actor_id)).get("name"))):
            held = held_by.get(change.actor_id)  # a companion's, told by what is new ("Rhee Calloway: ill with ...")
            if held is None:
                held = health_words.told(_simulation(before), rows_of(_simulation(before), change.actor_id), clock(_simulation(before)))
            kinds = held_by[change.actor_id] = health_words.told(simulation, change.conditions, clock(simulation))
            if fresh := [said for said in kinds if said not in held]:
                facts.append(OutcomeFact(kind="condition", text=f"{name}: {', '.join(fresh)}",
                                         tone="gain" if len(kinds) < len(held) else "loss" if len(kinds) > len(held) else "neutral"))
            elif kinds != held:
                facts.append(OutcomeFact(kind="condition", text=f"{name}: {', '.join(kinds) or 'recovered'}", tone="gain"))
        elif isinstance(change, ExperienceGained) and change.amount:
            facts.append(OutcomeFact(kind="experience", text=f"+{change.amount} experience", tone="gain"))
        elif isinstance(change, PatternLearned):
            facts.append(OutcomeFact(kind="craft", text=f"You can make now: {item(change.definition_id)}", tone="gain"))
        elif isinstance(change, TradeChanged) and change.reached:
            facts.append(OutcomeFact(kind="craft", text=f"{change.reached.capitalize()} in {trades.word(simulation, change.trade)}",
                                     tone="gain"))
        elif isinstance(change, TradeLeft):
            facts.append(OutcomeFact(kind="craft", text=f"Given up: {trades.word(simulation, change.trade)}", tone="loss"))
        elif isinstance(change, GamePlayed):
            facts.append(OutcomeFact(kind="game", text=f"{change.name[:1].upper()}{change.name[1:]} with "
                                     f"{_s(_d(_d(world.get('npcs')).get(change.who)).get('name')) or 'them'}: "
                                     f"{_GAME_ENDED[change.result]}", tone=_GAME_TONE.get(change.result, "neutral")))
        elif isinstance(change, SkillProgressed) and before is not None:  # a bar filled is told here alone: the narrator isn't
            skill = _d(_d(_sections.player_state_of(simulation)).get("skills")).get(change.skill_id)
            had = _d(_d(_d(_sections.player_state_of(_simulation(before))).get("skills")).get(change.skill_id))
            if change.practiced is not None and change.practiced > practiced_to(had):
                facts.append(OutcomeFact(kind="level", tone="gain", text=f"{_s(_d(skill).get('name')) or change.skill_id.replace('_', ' ')} "
                                         f"practice full: a point buys rank {change.level + 1}"))
        elif isinstance(change, LevelReached):
            facts.append(OutcomeFact(kind="level", text=f"Level {change.level}", tone="gain"))
        elif isinstance(change, QuestOffered):
            title = _s(change.quest.get("title")) or quest(change.quest_id)
            facts.append(OutcomeFact(kind="offer", text=f"Offered: {title}"))
        elif isinstance(change, QuestStepCompleted):
            facts.append(OutcomeFact(kind="quest", text=f"{quest(change.quest_id)}: step done"
                                     + (f"; next, {change.next_objective}" if change.next_objective else ""), tone="gain"))
        elif isinstance(change, QuestStatusChanged) and change.quest_id in stories and (
                change.status == "available" or stories[change.quest_id].get("offered_at_minute") is None):
            continue
        elif isinstance(change, QuestStatusChanged) and change.by_log and change.quest_id in finished:
            continue  # a finished quest with something left to follow, taken up again: its loose end says it
        elif isinstance(change, QuestStatusChanged):
            words = {"active": "taken on", "completed": "complete", "failed": "failed"}.get(change.status, change.status)
            facts.append(OutcomeFact(kind="quest", text=f"{quest(change.quest_id)}: {words}",
                                     tone="loss" if change.status == "failed" else "gain"))
        elif isinstance(change, ClueFound):  # a deep quest's (deep-quests.md, 4): what the log now holds
            facts.append(OutcomeFact(kind="quest", text=f"{quest(change.quest_id)}: something new in your log", tone="gain"))
            if change.gives.get("name") and not change.at:  # a thing somebody handed over with it
                facts.append(OutcomeFact(kind="item", text=f"+{change.gives['name']}", tone="gain"))
        elif isinstance(change, QuestionAnswered):
            facts.append(OutcomeFact(kind="quest", text=f"Answered: {change.question}", tone="gain"))
        elif isinstance(change, QuestionOpened) and change.quest_id not in taken_now:
            facts.append(OutcomeFact(kind="quest", text=f"A new question: {change.question}"))
        elif isinstance(change, QuestionLost):
            facts.append(OutcomeFact(kind="quest", text=f"{'Within reach again' if change.back else 'Out of reach'}: "
                                     f"{change.question}", tone="gain" if change.back else "loss"))
        elif isinstance(change, QuestionLetLie):
            facts.append(OutcomeFact(kind="quest", text=f"Let lie: {change.question}"))
        elif isinstance(change, LayerSettled):
            facts.append(OutcomeFact(kind="quest", text=f"{quest(change.quest_id)}: {change.label}",
                                     tone="loss" if change.failed else "gain"))
        elif isinstance(change, EndingShut):
            facts.append(OutcomeFact(kind="quest", text=f"No longer open to you: {change.label}", tone="loss"))
        elif isinstance(change, CheckResolved) and change.kind == "forecast":
            continue  # the sky read: the rule's own line tells it, with its roll (rules/forecast.py)
        elif isinstance(change, CheckResolved):
            facts.append(OutcomeFact(
                kind="check", text=(f"{change.kind.replace('_', ' ').capitalize()}: d20 {change.natural} "
                                    f"{'+' if change.bonus >= 0 else '-'} {abs(change.bonus)} = {change.total} against "
                                    f"{change.difficulty}, {_BANDS[change.band]}"),
                tone="loss" if change.band == "failure" else "gain"))
            # Every perk that acted, by its name and with what came of it (perks-and-styles.md, 8).
            facts += [OutcomeFact(kind="check", text=f"{perk['name']}: {perk['did']}", tone="gain")
                      for perk in change.perks]
        elif isinstance(change, RegardChanged) and change.held and not change.guise:
            continue  # kept to themself (stealth-and-intrigue.md, 7)
        elif isinstance(change, RegardChanged) and change.delta and change.guise:
            words = _s(change.guise.get("words")) or "a stranger"
            whom = _s(change.guise.get("name")) or f"the {words.removeprefix('an ').removeprefix('a ')}"
            facts.append(OutcomeFact(kind="regard", text=f"{change.name} thinks {'more' if change.delta > 0 else 'less'} of {whom}",
                                     tone="gain" if change.delta > 0 else "loss"))
        elif isinstance(change, RegardChanged) and change.delta:
            moved = regards.pop(change.npc_id, 0)
            if moved:
                facts.append(OutcomeFact(kind="regard", text=f"{change.name[:1].upper()}{change.name[1:]} trusts you {'more' if moved > 0 else 'less'}",
                                         tone="gain" if moved > 0 else "loss"))
        elif family := _family_fact(change, _d(_sections.simulation_state_of(document))):
            facts.append(family)
        elif isinstance(change, CombatAdvanced) and change.combat_state.get("active") is True:
            # A fight going on: each foe's health as the turn leaves it, once (the playtest: the card told only the
            # hero's wounds, so eight rounds against the Rootbound Knight read as eight misses).
            facts = [fact for fact in facts if not (fact.kind == "fight" and fact.text.endswith(" health"))]
            for actor_id, row in _d(change.combat_state.get("participants")).items():
                row, called = _d(row), told_apart(change.combat_state, actor_id)
                if _s(row.get("side")) == "enemy" and int(row.get("max_hp") or 0) > 0 and _s(row.get("status")) != "gone":
                    facts.append(OutcomeFact(kind="fight", text=f"{called[:1].upper() + called[1:] or 'The foe'}: "
                                             f"{max(0, int(row.get('hp') or 0))} of {int(row['max_hp'])} health"))
        elif isinstance(change, CombatAdvanced) and change.combat_state.get("active") is not True:
            ended = _s(change.combat_state.get("ended_reason"))
            said = {"enemy_side_defeated": ("Fight won", "gain"), "party_side_defeated": ("Fight lost", "loss"),
                    "party_fled": ("Broke away", "neutral"), "enemy_fled": ("It got away", "neutral"),
                    "evaded": ("Slipped past", "gain"), "talked_down": ("Talked down", "gain"),
                    "let_pass": ("Let pass", "neutral"), "handled": ("No blow struck", "neutral")}.get(ended)
            if said:
                facts.append(OutcomeFact(kind="fight", text=said[0], tone=said[1]))  # type: ignore[arg-type]
    return tuple(_crowds(facts))


def _crowds(facts: list[OutcomeFact]) -> list[OutcomeFact]:
    """The same with a crowd's regard as one fact: a theft seen by a whole square was twenty-five of them."""
    for tone, ends in (("loss", " trusts you less"), ("gain", " trusts you more")):
        moved = [fact for fact in facts if fact.kind == "regard" and fact.tone == tone and fact.text.endswith(ends)]
        if len(moved) > CROWD + 1:
            named = ", ".join(fact.text.removesuffix(ends) for fact in moved[:CROWD])
            told = OutcomeFact(kind="regard", text=f"{named} and {len(moved) - CROWD} others{ends.replace('trusts', 'trust')}", tone=moved[0].tone)
            facts = [told if fact is moved[0] else fact for fact in facts if fact is moved[0] or not any(fact is one for one in moved)]
    return facts


__all__ = ["OutcomeFact", "Suggestion", "outcome_facts"]
