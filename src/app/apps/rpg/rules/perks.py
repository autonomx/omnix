"""Perks (docs/rpg/design/perks-and-styles.md, 4): passive abilities that change how the hero does things, each by one
name of a closed list (``KEEPS``).

One reader: which perks the hero has (``rows``: the reducer keeps them beside the hero's growth), and which of them
acts for a check made with a skill (``through``) or for a blow with the weapon in hand (``with_weapon``). The rules ask
and apply the effect themselves, so each mechanic keeps its one owner. Pure."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.interactions import gear

CHECK, HAND_BLOW, BLOW, HELD = "check", "hand_blow", "blow", "held"  # what a perk's skill must cover for it to act


@dataclass(frozen=True)
class Kept:
    """One effect a rule keeps: from which tier, through what, and in words, for the player and for an author."""

    tier: int
    needs: str
    words: str
    stronger: str = ""  # the tier 4 form; "" for an effect that has none


KEEPS: dict[str, Kept] = {
    "try_again": Kept(2, CHECK, "Trying the same thing again within two hours isn't at disadvantage.",
                      "The first time you try the same thing again within two hours is at advantage, and later ones "
                      "aren't at disadvantage."),
    "quick_work": Kept(2, CHECK, "A strong success on a first try takes none of its ten minutes."),
    "second_chance": Kept(3, CHECK, "Once a day, a failed check of moderate difficulty or harder becomes a success "
                                    "at a cost.",
                          "Twice a day, a failed check of moderate difficulty or harder becomes a success at a cost."),
    "answer": Kept(2, HAND_BLOW, "When a foe strikes at you by hand and misses, you strike back at once, for half "
                                 "damage. It uses your reaction.",
                   "When a foe strikes at you by hand and misses, you strike back at once, for whole damage. It uses "
                   "your reaction."),
    "first_steps": Kept(2, BLOW, "The first two points of ordinary movement in each of your turns are free."),
    "keep_hold": Kept(2, HELD, "The first heavy blow of a fight doesn't end what you sustain."),
    "fresh_foe": Kept(3, BLOW, "Your first blow at a foe nobody has hurt in this fight is at advantage."),
    "step_between": Kept(3, HAND_BLOW, "When a foe strikes at a companion beside you, you take it instead. It uses "
                                       "your reaction.",
                         "When a foe strikes at a companion beside you, you take it instead, for half its damage. It "
                         "uses your reaction."),
    "press_on": Kept(3, BLOW, "Once a turn, a blow that brings a foe down gives you 2 points back.",
                     "Once a turn, a blow that brings a foe down gives you 3 points back."),
}

SECOND_CHANCES = {False: 1, True: 2}  # a day, by whether the perk is the stronger form
FIST_WORDS = frozenset({"fist", "fists", "unarmed", "knuckle", "knuckles", "brawling"})
_MINUTES_PER_DAY = 1440


# -- what the hero has ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Perk:
    ability_id: str
    name: str
    keeps: str
    skill_id: str
    stronger: bool = False

    def acted(self, did: str) -> dict[str, str]:
        """What a record keeps of a perk that acted: its name, its effect and what came of it."""
        return {"name": self.name, "keeps": self.keeps, "did": did}


def rows(simulation: Mapping[str, Any]) -> list[Perk]:
    """The perks the hero has bought, whose effect a rule keeps; one that needs an augment only while it is
    installed."""
    growth = _d(_d(_sections.player_state_of(simulation)).get("growth"))
    fitted = {"", *map(_s, _l(growth.get("augments")))}
    return [Perk(_s(row.get("ability_id")), _s(row.get("name")), _s(row.get("keeps")), _s(row.get("skill_id")),
                 row.get("stronger") is True)
            for row in map(_d, _l(growth.get("perks")))
            if _s(row.get("keeps")) in KEEPS and _s(row.get("augment")) in fitted]


def row_of(ability: Mapping[str, Any]) -> dict[str, Any]:
    """A perk as the hero's growth keeps it: the rules never read the world's tree for it."""
    augment = _s(ability.get("requires_augment"))
    return {"ability_id": _s(ability.get("ability_id")), "name": _s(ability.get("name")),
            "keeps": _s(ability.get("keeps")), "skill_id": _s(_d(ability.get("requires_skill")).get("skill_id")),
            **({"stronger": True} if ability.get("stronger") is True else {}), **({"augment": augment} if augment else {})}


def of(ability: Mapping[str, Any]) -> Perk:
    """An ability of the tree as the perk it would be."""
    row = row_of(ability)
    return Perk(row["ability_id"], row["name"], row["keeps"], row["skill_id"], row.get("stronger") is True)


def words(perk: Perk) -> str:
    """What the perk does, in the game's own words."""
    kept = KEEPS[perk.keeps]
    return kept.stronger if perk.stronger and kept.stronger else kept.words


def _better(found: Iterable[Perk]) -> Perk | None:
    """Two perks with one effect count once, the better one."""
    held = sorted(found, key=lambda perk: (not perk.stronger, perk.ability_id))
    return held[0] if held else None


def through(simulation: Mapping[str, Any], keeps: str, skill_id: str) -> Perk | None:
    """The hero's perk with this effect for a check made with ``skill_id``."""
    return _better(perk for perk in rows(simulation) if perk.keeps == keeps and perk.skill_id == skill_id) \
        if skill_id else None


# -- the weapon in hand --------------------------------------------------------------------------------------------------
def _named(words: Iterable[Any], text: str) -> bool:
    """Whether ``text`` holds one of ``words`` (a word of two is read as written, side by side)."""
    said = gear.tokens(text)
    for word in words:
        phrase = gear.tokens(_s(word))
        if phrase and any(said[at:at + len(phrase)] == phrase for at in range(len(said) - len(phrase) + 1)):
            return True
    return False


def weapon_kinds(words: Iterable[Any]) -> set[str]:
    """The kinds of weapon a skill's words belong to. A word no kind has ("shotgun" beside "pistol") adds none; where
    no word has one, the skill's weapons are blades, as a weapon whose name says nothing is."""
    found: set[str] = set()
    weapons = False
    for word in map(_s, words):
        if not word or word.casefold() in FIST_WORDS:
            continue
        weapons = True
        found |= {kind.name for kind in gear.KINDS.values() if kind.family == gear.WEAPON
                  and (word.casefold() == kind.name or word.casefold() in kind.words)}
    return found or ({"blade"} if weapons else set())


def covers(skill_words: Iterable[Any], weapon: Mapping[str, Any] | None) -> bool:
    """Whether a weapon skill with these words is the skill for ``weapon`` (its ``name`` and ``kind``; None or without
    a name: empty hands). Stricter than ``tree.weapon_skill``, which falls back on the best weapon skill there is: a
    perk of blades never works with a bow."""
    words = [_s(word).casefold() for word in skill_words if _s(word)]
    name = _s(_d(weapon).get("name"))
    if not name:
        return bool(FIST_WORDS & set(words))
    if _named(words, name):
        return True
    kind = _s(_d(weapon).get("kind")) or gear.classify(name, slot="main_hand").kind
    return kind in weapon_kinds(words)


def in_hand(simulation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The weapon in the hero's main hand, as ``covers`` reads it: its name and its kind; None for empty hands."""
    from app.apps.rpg.rules.interactions.equipment_runtime import worn_pieces

    return next((piece for piece in worn_pieces(simulation) if piece["slot"] == "main_hand"), None)


def by_hand(skill_words: Iterable[Any]) -> bool:
    """Whether a weapon skill's weapons strike by hand (one of them is enough)."""
    words = [_s(word).casefold() for word in skill_words if _s(word)]
    return bool(FIST_WORDS & set(words)) or any("ranged" not in gear.kind_of(kind).handling
                                                for kind in weapon_kinds(words))


def works_with(simulation: Mapping[str, Any], perk: Perk, weapon: Mapping[str, Any] | None) -> bool:
    """Whether a fight's perk works while ``weapon`` is in hand. ``keep_hold`` on a defence skill needs none."""
    skill = _d(_d(_d(_sections.player_state_of(simulation)).get("skills")).get(perk.skill_id))
    if _s(skill.get("role")) == "defense":
        return KEEPS[perk.keeps].needs == HELD
    return _s(skill.get("role")) == "weapon" and covers(_l(skill.get("words")), weapon)


def at_hand(simulation: Mapping[str, Any], perk: Perk) -> bool:
    """Whether the perk can act with what the hero holds now: one of a check's always can."""
    return KEEPS[perk.keeps].needs == CHECK or works_with(simulation, perk, in_hand(simulation))


def with_weapon(simulation: Mapping[str, Any], keeps: str, weapon: Mapping[str, Any] | None) -> Perk | None:
    """The hero's perk with this effect, with ``weapon`` in hand (None: empty hands)."""
    return _better(perk for perk in rows(simulation) if perk.keeps == keeps and works_with(simulation, perk, weapon))


# -- the day's second chances --------------------------------------------------------------------------------------------
def day_of(minute: int) -> int:
    """The day a minute falls in, counted from the start of the campaign as the law counts."""
    return int(minute) // _MINUTES_PER_DAY


def used_today(simulation: Mapping[str, Any], minute: int) -> int:
    """How often a second chance was taken on this day: one count for the hero, whatever the skill."""
    book = _d(_d(_sections.player_state_of(simulation)).get("perk_day"))
    return int(book.get("used") or 0) if book and int(book.get("day") or 0) == day_of(minute) else 0


def second_chance(simulation: Mapping[str, Any], skill_id: str, minute: int) -> Perk | None:
    """The perk that may still turn a failure with ``skill_id`` today: the count is the hero's, and the perk on the
    check's own skill says how far it may go."""
    perk = through(simulation, "second_chance", skill_id)
    return perk if perk and used_today(simulation, minute) < SECOND_CHANCES[perk.stronger] else None


__all__ = ["BLOW", "CHECK", "FIST_WORDS", "HAND_BLOW", "HELD", "KEEPS", "Kept", "Perk", "at_hand", "by_hand",
           "covers", "day_of", "in_hand", "of", "row_of", "rows", "second_chance", "through", "used_today",
           "weapon_kinds", "with_weapon", "words", "works_with"]
