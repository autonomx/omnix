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
    CombatAdvanced,
    ConditionsChanged,
    EndingShut,
    ExperienceGained,
    HpChanged,
    ItemAdded,
    ItemDropped,
    ItemPickedUp,
    ItemRemoved,
    LayerSettled,
    LevelReached,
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
    StateChange,
    TradeChanged,
    TradeLeft,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.crafts import trades
from app.apps.rpg.rules.economy import currency
from app.apps.rpg.rules.health import course, words as health_words
from app.apps.rpg.rules.routines import clock

FactKind = Literal["coin", "item", "health", "condition", "experience", "level", "quest", "offer", "check", "regard",
                   "fight", "craft"]
Tone = Literal["gain", "loss", "neutral"]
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
    names = {_s(_d(row).get("id")): _s(_d(row).get("name")) for row in known}
    names.update({_s(_d(row).get("item_id")): _s(_d(row).get("name")) for row in carried})
    return {key: value for key, value in names.items() if key and value}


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
    titles, items = _quest_titles(document), _item_names(document)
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
        """A piece's name; one gone from the pack by its definition's (its own id may name an order or a theft)."""
        named = items.get(item_id) or items.get(definition_id)
        return named or (definition_id or item_id.split("!", 1)[0]).rsplit(":", 1)[-1].replace("-", " ").replace("_", " ")

    def quest(quest_id: str) -> str:
        return titles.get(quest_id) or quest_id

    facts: list[OutcomeFact] = []
    for change in changes:
        if isinstance(change, PurseChanged) and change.delta_copper:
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
        elif isinstance(change, ExperienceGained) and change.amount:
            facts.append(OutcomeFact(kind="experience", text=f"+{change.amount} experience", tone="gain"))
        elif isinstance(change, PatternLearned):
            facts.append(OutcomeFact(kind="craft", text=f"You can make now: {item(change.definition_id)}", tone="gain"))
        elif isinstance(change, TradeChanged) and change.reached:
            facts.append(OutcomeFact(kind="craft", text=f"{change.reached.capitalize()} in {trades.word(simulation, change.trade)}",
                                     tone="gain"))
        elif isinstance(change, TradeLeft):
            facts.append(OutcomeFact(kind="craft", text=f"Given up: {trades.word(simulation, change.trade)}", tone="loss"))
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
        elif isinstance(change, CheckResolved):
            facts.append(OutcomeFact(
                kind="check", text=(f"{change.kind.replace('_', ' ').capitalize()}: d20 {change.natural} "
                                    f"{'+' if change.bonus >= 0 else '-'} {abs(change.bonus)} = {change.total} against "
                                    f"{change.difficulty}, {_BANDS[change.band]}"),
                tone="loss" if change.band == "failure" else "gain"))
        elif isinstance(change, RegardChanged) and change.held and not change.guise:
            continue  # kept to themself (stealth-and-intrigue.md, 7)
        elif isinstance(change, RegardChanged) and change.delta and change.guise:
            words = _s(change.guise.get("words")) or "a stranger"
            whom = _s(change.guise.get("name")) or f"the {words.removeprefix('an ').removeprefix('a ')}"
            facts.append(OutcomeFact(kind="regard", text=f"{change.name} thinks {'more' if change.delta > 0 else 'less'} of {whom}",
                                     tone="gain" if change.delta > 0 else "loss"))
        elif isinstance(change, RegardChanged) and change.delta:
            facts.append(OutcomeFact(kind="regard", text=f"{change.name} trusts you {'more' if change.delta > 0 else 'less'}",
                                     tone="gain" if change.delta > 0 else "loss"))
        elif isinstance(change, CombatAdvanced) and change.combat_state.get("active") is True:
            # A fight going on: each foe's health as the turn leaves it, once (the playtest: the card told only the
            # hero's wounds, so eight rounds against the Rootbound Knight read as eight misses).
            facts = [fact for fact in facts if not (fact.kind == "fight" and fact.text.endswith(" health"))]
            for row in _d(change.combat_state.get("participants")).values():
                row = _d(row)
                if _s(row.get("side")) == "enemy" and int(row.get("max_hp") or 0) > 0:
                    facts.append(OutcomeFact(kind="fight", text=f"{_s(row.get('name')) or 'The foe'}: "
                                             f"{max(0, int(row.get('hp') or 0))} of {int(row['max_hp'])} health"))
        elif isinstance(change, CombatAdvanced) and change.combat_state.get("active") is not True:
            ended = _s(change.combat_state.get("ended_reason"))
            said = {"enemy_side_defeated": ("Fight won", "gain"), "party_side_defeated": ("Fight lost", "loss"),
                    "party_fled": ("Broke away", "neutral"), "enemy_fled": ("It got away", "neutral"),
                    "evaded": ("Slipped past", "gain"), "talked_down": ("Talked down", "gain"),
                    "let_pass": ("Let pass", "neutral")}.get(ended)
            if said:
                facts.append(OutcomeFact(kind="fight", text=said[0], tone=said[1]))  # type: ignore[arg-type]
    return tuple(facts)


__all__ = ["OutcomeFact", "Suggestion", "outcome_facts"]
