"""The play sections' groups: members, watches, brokers, fairs, and a world's words."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, model_validator

from app.apps.rpg.rules.powers.contract import SOURCES

from .play_sections_people import _Section, QuestCondition
from app.apps.rpg.rules.word.reputation import LEVELS, TRAIT_LIST


class GroupMembers(_Section):
    """Who answers for a group in conversation, where the lore does not say (EV-1)."""

    group_id: str = Field(min_length=1)
    members: tuple[str, ...] = Field(min_length=1, max_length=50)


class Licence(_Section):
    """What a watch sells leave to use a forbidden power under, and for how much (meals x1000; two meals for none)."""

    name: str = Field(default="", max_length=80)
    price: int | None = Field(default=None, ge=1, le=1_000_000)


class Watch(_Section):
    """Who keeps the peace at a place or settlement (real-people.md, 4, version 2): the people who answer a call for
    the guard there, and the group whose standing a report costs. Its group makes it a law (crime-and-law.md, 3):
    ``jail_id`` its cells (a place of its settlement), ``strictness`` how sharp its notice and fines, ``corrupt``
    whether its guards take bribes, ``court_id`` where it hears a case and who judges there (stealth-and-intrigue.md, 13:
    ``judge_id``, or an office of its government), ``court_name`` what the court is called. ``forbids``: the sources of power its law bars (powers.md, 9), and ``licence`` the
    leave it sells for them, or "none" where nobody may."""

    location_id: str = Field(min_length=1)
    npc_ids: tuple[str, ...] = Field(min_length=1, max_length=8)
    group_id: str = ""
    jail_id: str = ""
    strictness: Literal["lax", "normal", "strict"] = "normal"
    corrupt: bool = False
    forbids: tuple[Literal[*SOURCES], ...] = Field(default=(), max_length=4)  # type: ignore[valid-type]
    licence: Licence | Literal["none"] | None = None
    court_id: str = ""
    judge_id: str = ""
    judge_office: str = ""
    court_name: str = Field(default="", max_length=80)


# Brokers of paid work (docs/rpg/design/guilds-and-fixers.md, sections 4 and 5): a world's guild, fixer, sheriff's office.
BROKER_WORD_KEYS = ("broker", "keeper", "job", "jobs", "board", "grade", "renown", "join", "member", "report")
BROKER_SOURCES = ("authored", "pressure", "master", "shortage", "haul", "wanted", "person", "story")
BROKER_PERKS = ("discount", "access", "intel")


class BrokerGrade(_Section):
    """One grade of a broker's ladder: its id and the world's label, the renown it starts at, the hero level its work
    is made for, and (certified only) whether promotion to it asks a test job."""

    id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=80)
    renown: int = Field(ge=0, le=100000)
    level: int = Field(ge=1, le=50)
    test: bool = False


class BrokerLadder(_Section):
    """``certified``: the grade is stored, and promotions are offered and taken; ``reputed``: the grade is read from
    renown. 3 to 10 grades, lowest first, floors from 0 and levels strictly rising; ``story_from``, the grade story
    jobs begin at ("" none)."""

    kind: Literal["certified", "reputed"] = "certified"
    grades: tuple[BrokerGrade, ...] = Field(min_length=3, max_length=10)
    story_from: str = ""

    @model_validator(mode="after")
    def _rising(self) -> "BrokerLadder":
        if len({grade.id for grade in self.grades}) != len(self.grades):
            raise ValueError("broker_grade_named_twice")
        if self.grades[0].renown != 0:
            raise ValueError("broker_first_floor_not_zero")
        if any(lower.renown >= upper.renown or lower.level >= upper.level
               for lower, upper in zip(self.grades, self.grades[1:])):
            raise ValueError("broker_grades_not_rising")
        if self.kind == "reputed" and any(grade.test for grade in self.grades):
            raise ValueError("broker_test_on_reputed_ladder")
        if self.story_from and self.story_from not in {grade.id for grade in self.grades}:
            raise ValueError("broker_unknown_story_grade")
        return self


class BrokerJoining(_Section):
    """What joining asks, every one listed required (section 6): a ``fee`` in meals, a ``test`` job, an
    ``introduction`` by a member who trusts the hero, ``standing`` neutral or better with the group, a ``level``."""

    fee: int = Field(default=0, ge=0, le=1000)
    test: bool = False
    introduction: bool = False
    standing: bool = False
    level: int = Field(default=0, ge=0, le=50)


class BrokerPerk(_Section):
    """A perk at a grade and above (section 12): a shop's ``discount`` (``percent``, at most 20), ``access`` to the
    broker's restricted places, or ``intel`` in a job's notice."""

    kind: Literal["discount", "access", "intel"]
    grade: str = Field(min_length=1, max_length=40)
    shop_id: str = ""
    percent: int = Field(default=10, ge=1, le=20)
    location_ids: tuple[str, ...] = Field(default=(), max_length=6)


class BrokerJob(_Section):
    """An authored job template (section 7): its grade, its conditions (a step each, then the report unless
    ``report`` is false), its pay in meals (0: the pay formula) and payer (a treasury, or a person who holds an
    account; none: the mint), the days a listing lasts, and whether it is quiet or a promotion's test."""

    id: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=120)
    notice: str = Field(default="", max_length=600)
    grade: str = Field(min_length=1, max_length=40)
    conditions: tuple[QuestCondition, ...] = Field(min_length=1, max_length=4)
    report: bool = True
    pay: int = Field(default=0, ge=0, le=5000)
    payer: str = ""
    lapse_days: int = Field(default=7, ge=1, le=60)
    deadline_hours: int | None = Field(default=None, ge=1, le=24 * 60)
    quiet: bool = False
    test: bool = False


class Broker(_Section):
    """A world's broker of paid work (section 4): its group, keepers and workers, where its board is, the settlements
    it serves, how jobs reach the hero (``board``, ``keeper`` or ``message``), its ladder, what joining asks, its cut,
    open jobs, rivals, perks, the world's words for it, the sources it lists and its authored jobs."""

    id: str = Field(pattern=r"^broker:[a-z0-9][a-z0-9:_.-]*$", max_length=120)
    name: str = Field(min_length=1, max_length=120)
    group_id: str = Field(min_length=1, max_length=120)
    keeper_ids: tuple[str, ...] = Field(min_length=1, max_length=4)
    worker_ids: tuple[str, ...] = Field(default=(), max_length=8)
    location_ids: tuple[str, ...] = Field(default=(), max_length=4)
    serves: tuple[str, ...] = Field(default=(), max_length=12)
    channel: Literal["board", "keeper", "message"] = "board"
    ladder: BrokerLadder
    joining: BrokerJoining = BrokerJoining()
    cut: int = Field(default=10, ge=0, le=30)
    open_jobs: bool = True
    rivals: tuple[str, ...] = Field(default=(), max_length=6)
    perks: tuple[BrokerPerk, ...] = Field(default=(), max_length=8)
    words: dict[str, str] = Field(default_factory=dict)
    sources: dict[str, int] = Field(default_factory=dict)
    jobs: tuple[BrokerJob, ...] = Field(default=(), max_length=24)

    @model_validator(mode="after")
    def _consistent(self) -> "Broker":
        grades = {grade.id for grade in self.ladder.grades}
        if self.channel != "message" and not self.location_ids:
            raise ValueError("broker_board_without_place")
        if any(perk.grade not in grades for perk in self.perks) or any(job.grade not in grades for job in self.jobs):
            raise ValueError("broker_unknown_grade")
        if len({job.id for job in self.jobs}) != len(self.jobs):
            raise ValueError("broker_job_named_twice")
        if any(job.test and self.ladder.kind != "certified" for job in self.jobs):
            raise ValueError("broker_test_on_reputed_ladder")
        if any(key not in BROKER_WORD_KEYS and not (key.startswith("source:") and key[7:] in BROKER_SOURCES)
               or not (0 < len(value) <= 80) for key, value in self.words.items()):
            raise ValueError("broker_unknown_word")
        if any(key not in BROKER_SOURCES or not 0 <= weight <= 10 for key, weight in self.sources.items()):
            raise ValueError("broker_unknown_source")
        if self.id in self.rivals:
            raise ValueError("broker_own_rival")
        return self


class EconomySettlement(_Section):
    """What one of the world's settlements is to its trade (world-economy.md, sections 6 and 25): its wealth class and
    the wares it makes. What it doesn't make, its people buy from the settlements its roads reach that do, so places
    that make different wares are what trade between them comes from. ``makes`` left out: every ware its size makes."""

    settlement: str = Field(min_length=1, max_length=200)
    wealth: Literal["poor", "common", "prosperous", "rich"] | None = None
    makes: tuple[Literal["cloth", "tools", "medicine", "luxury"], ...] | None = Field(default=None, max_length=4)


class EconomyFair(_Section):
    """A fair of the world's (world-economy.md, section 11): where, the day of the year it opens and its days."""

    place: str = Field(min_length=1, max_length=200)
    day_of_year: int = Field(ge=1, le=1000)
    days: int = Field(default=3, ge=1, le=7)


ECONOMY_GROUPS = ("food", "drink", "fuel", "cloth", "metal", "timber", "stone", "tools", "arms", "armour", "medicine",
                  "luxury", "livestock", "materials")


class WordMeans(_Section):
    """A world's means of word (news-and-reputation.md, section 12): its name, its divisor on days, and its coverage:
    every settlement (``all``) or the named ones, and whether it joins covered settlements no open route joins."""

    name: str = Field(default="", max_length=80)
    divisor: int = Field(default=1, ge=1, le=30)
    coverage: Literal["all"] | tuple[str, ...] = "all"
    bypass: bool = False


class WordWords(_Section):
    """A world's words for word (news-and-reputation.md, section 12), in its author's words: what its people call each
    fame level and each trait, what its crier is called, and its means of word (none: its era's)."""

    levels: dict[str, str] = Field(default_factory=dict)
    traits: dict[str, str] = Field(default_factory=dict)
    crier: str = Field(default="", max_length=80)
    means: WordMeans | None = Field(default=None, exclude_if=lambda means: means is None)

    @model_validator(mode="after")
    def _known_words(self) -> "WordWords":
        if set(self.levels) - {name for _, name in LEVELS if name != "unknown"}:
            raise ValueError("word_level_unknown")
        if set(self.traits) - set(TRAIT_LIST):
            raise ValueError("word_trait_unknown")
        if any(not word.strip() or len(word) > 60 for word in (*self.levels.values(), *self.traits.values())):
            raise ValueError("word_words_length")
        return self

    def written(self) -> bool:
        return bool(self.levels or self.traits or self.crier.strip() or self.means is not None)


def _word_dump(words: WordWords) -> dict[str, Any]:
    """The words as kept: only what the author wrote."""
    return words.model_dump(mode="json", exclude_none=True, exclude_defaults=True)


class ConductLabel(_Section):
    """A world's own single scale for what the hero's deeds say of them (conduct-and-character.md, 5; Q-794): its two
    ends, the low one first, up to three words on each side, the mildest first, and how much each of the four scales
    counts in it (below 0: the other way). Worked out from the four each time, never stored."""

    ends: tuple[Annotated[str, Field(min_length=1, max_length=40)], Annotated[str, Field(min_length=1, max_length=40)]]
    low: tuple[Annotated[str, Field(min_length=1, max_length=60)], ...] = Field(min_length=1, max_length=3)
    high: tuple[Annotated[str, Field(min_length=1, max_length=60)], ...] = Field(min_length=1, max_length=3)
    counts: dict[Literal["mercy", "honesty", "generosity", "loyalty"], Annotated[int, Field(ge=-10, le=10)]]

    @model_validator(mode="after")
    def _counts_something(self) -> "ConductLabel":
        if not any(self.counts.values()):
            raise ValueError("conduct_label_counts_nothing")
        return self
