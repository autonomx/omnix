"""Checks outside a fight (RQ-5.2; docs/rpg/design/checks.md): try something, see the roll, and fail forward.

Pure and seeded: ``check`` reads the campaign and returns the changes. The roll is d20 + what the hero's skill for
it gives (its ranks' check effects; ability-trees.md) + the attribute's modifier + the situation's (+2 from someone
who trusts the hero, -2 from someone wary of them, less the hero's condition penalties) against the difficulty: what
the world sets for the target, else moderate. The margin decides: a strong success, a success, a success at a cost,
or a failure with a consequence; a natural 20 is at least a success and a natural 1 at most a success at a cost.
Trying the same thing again on the same target, in the same place within two hours, has disadvantage and teaches nothing
(perks-and-styles.md, 3.3); a first try at something of moderate difficulty or harder teaches a little even failed.

The hero's perks (``rules/perks.py``) act in one order: trying again on the roll, a second chance on the first result,
and only then the consequence, its time (quick work), the practice and the record, all by the final result.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import tries_book
from app.apps.rpg.foundation.state.changes import (
    EcologyAdvanced,
    CheckResolved,
    ConditionsChanged,
    HpChanged,
    PerkUsed,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import held_abilities, perks, rolls, routines, spots, survival
from app.apps.rpg.rules.callings import help_terms
from app.apps.rpg.rules.crime.scene import awake_at
from app.apps.rpg.rules.intrigue.esteem import trust_met
from app.apps.rpg.rules.dice import check_label, die
from app.apps.rpg.rules.health import effects, injuries
from app.apps.rpg.rules.interactions.equipment_runtime import check_bonus, tool_help
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules import check_kinds
from app.apps.rpg.rules.powers import finding, harm as harms
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.quest import searching
from app.apps.rpg.rules.quest.progress import check_asked
from app.apps.rpg.rules.rumours import news_here, tell
from app.apps.rpg.rules.settings import check_shift
from app.apps.rpg.rules.spots import spot_here, within_reach
from app.apps.rpg.rules.word.reputation import talk_of_you
from app.apps.rpg.rules.wording import weakness_told

DIFFICULTIES = {"trivial": 5, "easy": 10, "moderate": 13, "hard": 16, "very_hard": 19, "heroic": 22}
MINUTES = 10
SLOWLY = "It takes longer than it should."  # what a success at a cost costs where nobody and nothing is hurt by it
# The attribute each kind of check rests on; the skill is the hero's own that covers it (ability-trees.md).
_RESTS_ON = {
    "persuade": "charisma", "intimidate": "strength", "deceive": "charisma", "haggle": "charisma", "sneak": "dexterity",
    "climb": "strength", "pick_lock": "dexterity", "recall_lore": "intelligence", "search": "wisdom", "notice": "wisdom",
    "steal": "dexterity",  # theft and pockets (crime-and-law.md, 7, Q-257)
    "medicine": "wisdom",  # care of wounds, limbs and the sick (disease-and-medicine.md, 5)
    "handle": "wisdom",  # winning a beast's trust (living-nature.md, 5.2)
    "burn": "dexterity",  # setting fire to a building (building-and-places.md, 4.2): only its own rule asks for it
}
_AS = {"burn": "pick_lock"}  # a check made as another is: its difficulty, its skill and what helps it, but for the tools
_TALKS = frozenset({"persuade", "deceive", "intimidate"})  # the checks that are about something (``retried``)
# What a quest's step may ask a check of (world_play_sections.QuestCondition), and a world's check skills cover.
CHECK_KINDS = check_kinds.CHECK_KINDS
_XP_SCALE = {5: 0.2, 10: 0.5, 13: 1.0, 16: 1.5, 19: 2.0, 22: 3.0}
SKILL_XP = 10  # a success at moderate difficulty
TEACHES_FAILED = DIFFICULTIES["moderate"]  # a failure at something easier teaches nothing
WORKING = "working"  # a power that takes hours (powers.md, 10): its own rule asks for the check, no player or quest does


@dataclass(frozen=True)
class Worked:
    """What sets a working's check apart: the attribute its power skill names, that skill (whose ranks at a blow stand
    in for a check's), what it is worked on, and how often it was tried on the same thing in the two hours
    before it began."""

    ability_id: str
    name: str
    skill: str
    attribute: str
    seed: str
    on: str = ""  # what it is worked on, by name
    again: int = 0


@dataclass(frozen=True)
class CheckOutcome(RuleOutcome):
    minutes: int = MINUTES
    band: str = ""


def band_of(margin: int, natural: int) -> str:
    band = "strong" if margin >= 5 else "success" if margin >= 0 else "cost" if margin >= -4 else "failure"
    if natural == 20 and band in {"cost", "failure"}:
        return "success"
    if natural == 1 and band in {"strong", "success"}:
        return "cost"
    return band


def _target(simulation: Mapping[str, Any], target_id: str) -> tuple[str, dict[str, Any]]:
    """The target's kind (person, creature, place, item, or "" for the scene) and its world record."""
    world = _d(_sections.world_model_of(simulation))
    if target_id in _d(world.get("npcs")):
        return "person", _d(_d(world.get("npcs")).get(target_id))
    creatures = _d(_d(simulation.get("campaign_mechanics")).get("creatures"))
    if target_id in creatures:
        return "creature", _d(creatures.get(target_id))
    if target_id in _d(world.get("locations")):
        return "place", _d(_d(world.get("locations")).get(target_id))
    if target_id in _d(world.get("groups")):
        return "group", _d(_d(world.get("groups")).get(target_id))
    from app.apps.rpg.rules.spots import keeps_spots

    spot = spot_here(simulation, target_id)
    if spot:  # a part of the place the hero is at, at its own difficulty (deep-quests.md, 2)
        return "spot", spot
    here = routines.hero_location(simulation)
    if not target_id and keeps_spots(simulation, here):  # the place as a whole, at its own
        return "", {"check_difficulty": _d(_d(world.get("locations")).get(here)).get("check_difficulty")}
    if not target_id:
        return "", {}
    lying = next((row for _, row in within_reach(simulation) if target_id in {row.get("item_id"), row.get("id")}), {})
    return "item", {"name": _s(lying.get("name"))} if _s(lying.get("name")) else {}  # its name, never its id


def _difficulty(record: Mapping[str, Any], kind: str) -> int:
    set_for = record.get("check_difficulty")
    value = _d(set_for).get(kind) if isinstance(set_for, Mapping) else set_for
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return DIFFICULTIES.get(_s(value).casefold().replace(" ", "_"), DIFFICULTIES["moderate"])


def lock_difficulty(simulation: Mapping[str, Any], target_id: str) -> int:
    """How hard a lock is of itself, before the campaign's own check difficulty: what a power opens is measured by it."""
    return _difficulty(_target(simulation, target_id)[1], "pick_lock")


def _terms(simulation: Mapping[str, Any], kind: str, target_kind: str, target_id: str,
           worked: Worked | None = None) -> tuple[list[dict[str, Any]], str]:
    """What the roll adds, term by term (``rules/rolls.py``): the skill, the attribute, the situation, what the
    hero's body takes (conditions, fatigue; a load on the body's checks, armour on sneaking, Q-185), and the party's
    help (party.md, 3)."""
    player = _d(_sections.player_state_of(simulation))
    attribute = worked.attribute if worked else _RESTS_ON[kind]
    skills = _d(player.get("skills"))
    skill = worked.skill if worked else growth_tree.check_skill(skills, kind)
    rank = growth_tree.hero_effects(_d(skills.get(skill))).get("hit" if worked else "check", 0) if skill else 0
    terms = [rolls.term(skill.replace("_", " ").capitalize() if skill else "Skill", rank),
             # worn points and effects included (needs.md)
             rolls.term(attribute.capitalize(), survival.attribute_modifier(simulation, attribute))]
    if target_kind == "person" and kind in {"persuade", "deceive", "intimidate", "haggle"}:
        trust = trust_met(simulation, target_id)  # in whoever they take the hero for
        terms.append(rolls.term("Trusts you" if trust >= 50 else "Wary of you", 2 if trust >= 50 else -2 if trust < 0 else 0))
        terms += finding.wants_terms(simulation, kind, target_id)  # what a power read they want (powers.md, 6)

    # the members with the hero whose calling fits the check, and one scouting ahead (party.md, 3)
    return [*terms, *rolls.check_body_terms(simulation, kind), *help_terms(simulation, kind, target_id)], skill


def _bonus(simulation: Mapping[str, Any], kind: str, target_kind: str, target_id: str) -> tuple[int, str]:
    """The roll's bonus (the sum of its terms) and the skill that covers the check."""
    terms, skill = _terms(simulation, kind, target_kind, target_id)
    return rolls.total(terms), skill


def _gear_help(simulation: Mapping[str, Any], kind: str) -> tuple[int, list[str]]:
    """What gear adds to the check (gear-and-items.md sections 5 and 6), and what helps, named on the roll's line:
    the best carried tool and the sum of the worn slots' properties. What heavier armour
    costs a sneak is the roll's own term (``rolls.stealth_terms``), not counted here too."""
    worn, pieces = check_bonus(simulation, _AS.get(kind, kind))
    tool, tool_name = tool_help(simulation, kind)
    return worn + tool, [*([tool_name] if tool_name else []), *pieces]


def retried(simulation: Mapping[str, Any], kind: str, target_id: str, here: str | None, subject: str = "",
            treatment: str = "", about: str = "") -> int:
    """How often the same try was made here within two hours: the one test for the disadvantage of a second try and for
    whether it teaches. A working's ``subject`` is the ability worked, a reading of the sky's its region and front, read
    anywhere in it (``here`` None). ``about``: what a talk with somebody is about (``tries_book.py``). While the list is
    full of recent checks nobody can tell, so every try is a repeat, and a later one."""
    tick = int(simulation.get("tick") or 0)
    history = [_d(row) for row in _l(_d(simulation.get("checks")).get("history"))]
    found = sum(1 for row in history if tries_book.recent(row, tick) and _s(row.get("kind")) == kind
                and _s(row.get("target_id")) == target_id and (not subject or _s(row.get("subject")) == subject)
                and _s(row.get("treatment")) == treatment  # another treatment of the same person is another try
                and (here is None or _s(row.get("location_id")) == here)
                and (kind not in _TALKS or tries_book.same_matter(_s(row.get("about")), about)))
    return max(2, found) if tries_book.crowded(history, tick) else found


def _second_try(simulation: Mapping[str, Any], skill: str, again: int, acted: list[dict[str, str]]
                ) -> tuple[tuple[str, ...], str]:
    """What a try made ``again`` times before does to the roll, and how its line says so: disadvantage, which a perk
    of the check's own skill takes away, or, in its stronger form, makes the first repeat's advantage."""
    perk = perks.through(simulation, "try_again", skill) if again else None
    if perk is None:
        return (("tried_again",) if again else ()), ""
    if perk.stronger and again == 1:
        acted.append(perk.acted("the second try at advantage"))
        return ("knows_the_way",), f"the better for trying again ({perk.name}), "
    acted.append(perk.acted("trying again is no worse"))
    return (), f"no worse for trying again ({perk.name}), "


def _hurried(simulation: Mapping[str, Any], now: int) -> bool:
    """Whether a check at this same moment took no time already: the next one takes its ten minutes, or the hero could
    do one thing after another while the world stood still."""
    return any(int(row.get("minute") or 0) == now
               and any(_s(_d(perk).get("keeps")) == "quick_work" for perk in _l(row.get("perks")))
               for row in map(_d, _l(_d(simulation.get("checks")).get("history"))))


def taught(band: str, worth: int) -> int:
    """The practice a first try at difficulty ``worth`` gives: a success its share, a success at a cost half of that,
    and so does a failure at something of moderate difficulty or harder."""
    share = max(1, round(SKILL_XP * _XP_SCALE.get(worth, worth / 13)))
    if band in {"strong", "success"}:
        return share
    return max(1, share // 2) if band == "cost" or worth >= TEACHES_FAILED else 0


def _name(record: Mapping[str, Any], fallback: str) -> str:
    return _s(record.get("name")) or fallback


def _consequence(simulation: Mapping[str, Any], kind: str, band: str, target_kind: str, target_id: str,
                 record: Mapping[str, Any], subject: str = "") -> tuple[list[StateChange], list[str], int]:
    """What the try leads to: its changes, the facts the narrator is told, and any extra minutes. ``subject``: the
    quest it was for, when the line said."""
    name = _name(record, "them")
    present = [npc for npc in routines.present_now(simulation)[1] if npc != target_id]
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    won = band in {"strong", "success", "cost"}
    # The crime rules own what a theft comes to (rules/crime/steal.py; crime-and-law.md, 7), the powers' a working's.
    if kind in {"steal", WORKING}:
        return [], [], 0
    if kind == "medicine":  # what care comes to is health's own (rules/health/treat.py); this is knowing the craft
        return [], ["You see what a healer would see in it." if won else "It is beyond what you know of medicine."], 0

    if kind == "handle":  # what a try at a beast comes to is its own rule's (rules/nature/winning.py)
        return [], ["It is easy with you." if won else "It keeps its distance."], 0

    def regard(npc_id: str, delta: int, reason: str) -> RegardChanged:
        return RegardChanged(npc_id=npc_id, name=_name(_d(people.get(npc_id)), npc_id), delta=delta, reason=reason)

    if kind == "haggle":  # a seller's prices, for the rest of the day (economy.md)
        if target_kind != "person":
            return [], ["There is no one to haggle with."], 0
        if won:
            return [], [f"{name} comes down on the price, for today."], 0
        return [regard(target_id, -2, "haggle:failure")], [f"{name} will not budge, and is a little put out."], 0
    if kind in {"persuade", "intimidate", "deceive"} and target_kind == "person":
        delta = {"persuade": {"strong": 10, "success": 5, "cost": 2, "failure": -5},
                 "intimidate": {"strong": 0, "success": -3, "cost": -5, "failure": -10},
                 "deceive": {"strong": 0, "success": 0, "cost": -2, "failure": -15}}[kind][band]
        said = {"persuade": (f"{name} is won over.", f"{name} agrees.", f"{name} agrees, grudgingly.",
                             f"{name} is not persuaded, and trusts you a little less."),
                "intimidate": (f"{name} gives way at once.", f"{name} backs down.", f"{name} backs down, resentful.",
                               f"{name} stands firm, and will remember the threat."),
                "deceive": (f"{name} believes you completely.", f"{name} believes you.",
                            f"{name} believes you, for now.", f"{name} sees through the lie.")}[kind]
        line = said[("strong", "success", "cost", "failure").index(band)]
        if kind == "persuade" and delta > 0 and target_id in routines.companions(simulation):
            delta = 0  # a member gives anyway (Q-138): persuading them is no way to bond (party.md, 2)
        return ([regard(target_id, delta, f"{kind}:{band}")] if delta else []), [line], 0
    if kind in {"persuade", "intimidate", "deceive"} and target_kind != "creature":  # a crowd, or the one a quest's step speaks of
        said = {"persuade": ("They are won over.", "They are not persuaded."),
                "intimidate": ("They back down.", "They stand their ground."),
                "deceive": ("They believe you.", "They do not believe you.")}[kind]
        return [], [f"You put it to them. {said[0] if won else said[1]}"], 0
    if kind in {"persuade", "intimidate", "deceive"}:  # a creature that speaks, talked to (encounters.md)
        many = name.endswith("s") and not name.endswith("ss")  # "Marrow-Mad Diggers", a band's name
        gives, stays = ("give way", "are not swayed") if many else ("gives way", "is not swayed")
        return [], [f"The {name} {gives if won else stays}."], 0
    if kind in {"sneak", "pick_lock"}:
        if won:
            done = "You slip by unseen." if kind == "sneak" else "The lock gives."
            return [], [done + (f" {SLOWLY}" if band == "cost" else "")], MINUTES if band == "cost" else 0
        # Only someone awake sees it, and the hero's own companions and close family think no less of them for it.
        from app.apps.rpg.foundation.state.kin import kin_of
        from app.apps.rpg.rules.crime.scene import awake_at

        minute, party = routines.clock(simulation), set(routines.with_hero(simulation))
        party |= {npc for npc, row in kin_of(simulation, "hero").items() if row["close"]}
        noticers = [npc for npc in present if npc in people and npc not in party and awake_at(simulation, npc, minute)]
        seen = ("The lock jams, and the noise carries." if kind == "pick_lock" else
                "You are seen." if noticers or target_id or not present else
                "You are clumsy about it, though no one here is awake to see.")
        return [regard(npc, -5 if kind == "sneak" else -2, f"{kind}:noticed") for npc in noticers], [seen], 0
    if kind == "climb":
        if band == "failure":
            return [HpChanged(delta=-6)], ["You fall, and the ground is hard."], MINUTES
        if band == "cost":
            return [HpChanged(delta=-3)], ["You make the climb, scraped and slower than you hoped."], MINUTES
        return [], ["You make the climb."], 0
    if kind == "recall_lore":
        if not won:
            return [], ["Nothing useful comes to mind."], 0
        openly = target_kind in {"place", "group", "creature"} and (_s(record.get("summary")) or _s(record.get("description")))
        # A creature is told by its own words. Its traits only stand in for them: a forged world writes them as labels.
        known = [] if openly else [_s(row).replace("_", " ") for row in _l(record.get("tags"))[:2]]
        weak = [weakness_told(_d(row)) for row in _l(record.get("vulnerabilities"))]
        weak += harms.weaknesses(record)  # a kind of harm it is weak to (powers.md, 4)
        lines = [f"You recall what is told of {name}" + (f": {'; '.join(known)}." if known else ".") if target_id else
                 "What you know of it comes back to you."]
        if openly:  # what the world says of it openly, as anyone may tell it
            lines.append(openly)
        learned: list[StateChange] = []
        if weak and band in {"strong", "success"}:
            lines.append(f"Its weakness: {weak[0]}.")
            definition_id = _s(record.get("definition_id")) or target_id
            if target_kind == "creature" and definition_id:  # the bestiary learns it (enemies.md, 13b)
                learned.append(EcologyAdvanced(bestiary={definition_id: {"learned": weak[0]}}))
        from app.apps.rpg.rules.occupation import role_of

        known_as = role_of(simulation, target_id) if target_kind == "person" else ""  # their work now (3)
        if known_as:
            lines.append(f"{name} is known as {known_as}.")
        return learned, lines, 0
    # search, notice: what is here to be found
    here = routines.hero_location(simulation)
    beside = set(routines.with_hero(simulation))
    others = [npc for npc in routines.present_now(simulation)[1] if npc not in beside]
    people_seen = routines.described(simulation, others, routines.clock(simulation))

    # what a quest sent the hero here to find; a thing that happens to lie here is not it
    asking = check_asked(simulation, kind, subject)
    how = "see" if won and kind == "notice" else "find" if won else f"don't {'see' if kind == 'notice' else 'find'}"
    sent_for = [f"You {how} what you came here to {'watch' if kind == 'notice' else 'look'} for"
                f"{'' if won else ' this time'} ({asking})."] if asking else []
    if target_kind == "spot" or spots.keeps_spots(simulation, here):
        found, told = (searching.search_spot(simulation, target_id, band) if target_kind == "spot" else searching.look_around(
            simulation, here, band, noticing=kind == "notice", people=", ".join(people_seen)))
        return found, [*sent_for, *(line for line in told if not (sent_for and line == spots.NOTHING))], 0
    if not won:
        return [], sent_for or [spots.NOTHING], 0
    lying = _l(_d(_d(simulation.get("world_items")).get("by_location")).get(here))
    ground = [_s(_d(item).get("name")) for item in lying if _s(_d(item).get("name"))]
    lines = []
    if ground:
        lines.append(f"Lying here: {', '.join(ground)}.")
    if kind == "notice" and people_seen:
        lines.append(f"You notice: {', '.join(people_seen)}.")
    heard, talk = _overheard(simulation, others, strong=band == "strong") if kind == "notice" else ([], [])
    lines += talk

    if sent_for:
        lines = [*sent_for, *(f"Also l{line[1:]}" if line.startswith("Lying here") else line for line in lines)]
    return heard, lines or [spots.NOTHING], 0


def _overheard(simulation: Mapping[str, Any], others: Sequence[str], *, strong: bool) -> tuple[list[StateChange], list[str]]:
    """What someone who listens well picks up of the talk around them: word going about here that the hero hasn't heard
    (one piece; all there is on a strong success), else what is said of the hero. Nothing where no one is awake."""
    if not any(awake_at(simulation, npc, routines.clock(simulation)) for npc in others):
        return [], []
    news = news_here(simulation, routines.hero_location(simulation))
    changes, told = tell(simulation, news if strong else news[:1], source="overheard")
    return changes, [f"You overhear: {line}" for line in told] or talk_of_you(simulation)


def _care(treatment: str, record: Mapping[str, Any], target_id: str) -> str:
    """A treatment as its roll's line says it: whose wound, whom."""
    if target_id == effects.HERO:
        return {"dress": "dress your wound", "set": "set your broken bone", "nurse": "nurse yourself",
                "examine": "see what ails you"}[treatment]
    name = _name(record, "them")
    return {"dress": f"dress {name}'s wound", "set": f"set {name}'s broken bone", "nurse": f"nurse {name}",
            "examine": f"see what ails {name}"}[treatment]


def check(simulation: Mapping[str, Any], kind: str, target_id: str = "", *, turn_key: str = "",
          difficulty: int | None = None, ask_id: str = "", subject: str = "", about: str = "", treatment: str = "",
          worked: Worked | None = None, bare: bool = False, named: str = "", second_chance: bool = False,
          quick_work: bool = False) -> CheckOutcome:
    """One check: the roll against the difficulty (the target's, or what the situation sets: ``difficulty``), and what
    it leads to. ``ask_id`` and ``subject``: the person's ask it is aimed at, or the subject whose ask it makes
    (``rules/dialogue/disposition.aim``); the ask step reads them from ``CheckResolved``.
    ``about``: what the talk is about, to tell this try from another at the same person. ``treatment``: the care a
    ``medicine`` check is for, whose outcome health's rule says (``rules/health/treat.py``). ``worked``: a working's
    own terms (powers.md, 10), whose hours are its whole time. ``bare``: the roll leads to nothing of its own (an
    ending's check: only the ending's outcome does or says anything; deep-quests.md, 2). ``named``: what the player
    reads the target as, where the world has no record of it by its id (a ware on a stall).
    ``second_chance``, ``quick_work``: whether the hero's perk of that name may act on it (perks-and-styles.md, 4.2);
    each rule that asks for a check says so for itself."""
    like = _AS.get(kind, kind)
    target_kind, record = _target(simulation, target_id)
    here = routines.hero_location(simulation)
    worth = _difficulty(record, like) if difficulty is None else int(difficulty)  # what a success pays by
    difficulty = worth + check_shift(simulation)  # the campaign's check difficulty (settings.md)
    again = worked.again if worked else retried(simulation, kind, target_id, here, treatment=treatment,
                                                      about=about)
    terms, skill = _terms(simulation, like, target_kind, target_id, worked)
    acted: list[dict[str, str]] = []  # the perks that acted, each with what it did
    causes, noted = _second_try(simulation, skill, int(again), acted)
    helped, pieces = _gear_help(simulation, kind)  # the tool used and what is worn (gear-and-items.md)
    running = survival.check_help(simulation, like)  # a boost or a rite kept, the larger
    held = held_abilities.check_help(simulation, like, running=running)  # or an ability readied or held, if larger still
    geared = helped + (0 if held.amount else running)
    terms = [*terms, *([rolls.term("Gear", geared)] if geared else []),
             *([rolls.term(held.name, held.amount)] if held.amount else [])]
    bonus = rolls.total(terms)
    seed = worked.seed if worked else f"check.{kind}.{target_id or here}.{turn_key}{f'.{treatment}' if treatment else ''}"
    rolled = rolls.d20(seed, causes=causes)
    natural = rolled.natural
    total = natural + bonus
    margin = total - difficulty
    first_band = band = band_of(margin, natural)
    now = routines.clock(simulation)
    # The one place a perk changes a result; the consequence, the practice and the record follow the final one.
    chance = (perks.second_chance(simulation, skill, now)
              if second_chance and band == "failure" and natural != 1 and worth >= TEACHES_FAILED else None)
    if chance:
        band = "cost"
        acted.append(chance.acted("turned a failure into a success at a cost"))
    changes, lines, extra = ([], [], 0) if treatment or bare else _consequence(simulation, kind, band, target_kind,
                                                                               target_id, record, subject)
    if band == "cost" and kind in {"search", "notice", "recall_lore"} and not (treatment or bare):
        lines, extra = [*lines, SLOWLY], extra + MINUTES  # the cost of finding, which hurts no one, is time
    if kind == "climb" and band == "failure" and not bare:  # a fall may break a limb (disease-and-medicine.md, 4)
        ails = effects.rows_of(simulation)
        broken = injuries.roll(simulation, effects.HERO, seed, ails, injuries.FALLEN, at=routines.clock(simulation),
                               source="fall")
        if broken is not None:
            changes = [*changes, ConditionsChanged(actor_id=effects.HERO, conditions=(*ails, broken))]
            lines = [*lines, f"You have {injuries.INJURIES[broken['kind']].label}."]
    # Pass or fail, the readied ability that helped is spent (Q-632), and so is what a power read of them.
    wanted = finding.wants_used(simulation, kind, target_id) if target_kind == "person" and not bare else []
    changes = [*([PerkUsed(day=perks.day_of(now))] if chance else []), *held.spent, *wanted, *changes]
    quick = perks.through(simulation, "quick_work", skill) if quick_work and band == "strong" and not again else None
    if quick and not _hurried(simulation, now):
        acted.append(quick.acted("no time lost"))
        noted += f"with no time lost ({quick.name}), "
    else:
        quick = None
    words = {"strong": "a strong success", "success": "a success", "cost": "a success at a cost", "failure": "a failure"}
    on = worked.on if worked else named or _name(record, "") if target_id and not treatment else ""
    tried = (_care(treatment, record, target_id) if treatment else "use what you know of medicine" if kind == "medicine"
             else "start a fire" if kind == "burn" else "win a beast's trust" if kind == "handle"
             else "pick the lock" if kind == "pick_lock" else kind.replace("_", " "))
    roll_line = ((f"You work {worked.name}" if worked else f"You try to {tried}")
                 + (f" ({on})" if on else "")
                 + (f", with your {' and '.join(pieces)}" if pieces else "")
                 + (f", {'spending' if held.spent else 'holding'} {held.name}" if held.amount else "")
                 + f": d20 {natural}{rolls.edge_words(rolled, causes)} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {difficulty}, "
                 + noted + (f"{words[first_band]} that {chance.name} turns into " if chance else "") + f"{words[band]}.")
    practice = 0 if again else taught(band, worth)  # by the try's own difficulty, not the setting's
    if practice:
        gained, xp_lines = progression.practice(simulation, skill, practice)
        # Only a success earns the hero experience (ability-trees.md), and, as practice, only the first of the same.
        won = band in {"strong", "success"}
        earned, hero_lines = progression.gain(simulation, progression.check_xp(worth)) if won else ([], [])
        changes, lines = [*changes, *gained, *earned], [*lines, *xp_lines, *hero_lines]
    result: dict[str, Any] = {"kind": kind, "target_id": target_id, "location_id": here, "natural": natural, "bonus": bonus,
              "total": total, "difficulty": difficulty, "margin": margin, "band": band, "skill": skill,
              "minute": now, **({"ask_id": ask_id} if ask_id else {}),
              **({"subject": worked.ability_id if worked else subject} if worked or subject else {}),
              **({"about": about} if about else {}),
              **({"treatment": treatment} if treatment else {}), **rolls.edge_record(rolled),
              **({"first_band": first_band, "perks": acted} if acted else {})}
    shown = die(worked.name if worked else check_label(kind, _name(record, "") if target_id else ""), natural,
                bonus=bonus, against=difficulty, result=band, chosen=True, terms=terms, rolled=rolled, causes=causes,
                notes=[f"{row['name']}: {row['did']}" for row in acted])
    minutes = 0 if worked else extra if quick else MINUTES + extra
    return CheckOutcome([CheckResolved(**result), *changes], [roll_line, *lines], minutes=minutes, band=band,
                        record=result, rolls=(shown,))


__all__ = ["DIFFICULTIES", "WORKING", "CheckOutcome", "Worked", "check", "lock_difficulty", "retried", "taught"]
