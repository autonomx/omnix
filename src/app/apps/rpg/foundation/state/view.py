"""A typed view of a campaign document, section by section (RQ-1.1).

``CampaignStateView(document)`` reads each section on first use and keeps the reading; it never changes the
document. Untyped code keeps reading the document's paths as before; typed code (the reducer, TurnOutcome,
new resolvers) reads the view.
"""
from __future__ import annotations

from collections.abc import Mapping
from functools import cached_property
from typing import Any

from .sections import (
    SECTIONS,
    AmbientTalkSection,
    ArcSection,
    BeliefSection,
    BrokersSection,
    FamilySection,
    FindsSection,
    CombatSection,
    DirectionSection,
    EconomySection,
    FactsSection,
    InteractionsSection,
    IntrigueSection,
    InventorySection,
    JobsSection,
    SocialSection,
    AspirationsSection,
    LifeStoriesSection,
    HealthSection,
    HomesSection,
    CharactersSection,
    ConductSection, CraftsSection, LeisureSection,
    LaterFactsSection,
    PlaceWorksSection,
    UndertakingsSection,
    DaysSection,
    UnfinishedSection,
    KnowledgeSection,
    LawSection,
    LocationSection,
    MetaSection,
    NatureSection,
    NarrativeSection,
    NpcsSection,
    PartySection,
    PassageSection,
    PowersSection,
    PlayerSection,
    PoliticsSection,
    QuestsSection,
    Section,
    SurvivalSection,
    TimeSection,
    WordSection,
    WorldSection,
)


class CampaignStateView:
    """The sections of one campaign document, typed."""

    def __init__(self, document: Mapping[str, Any]) -> None:
        self.document = document

    def section(self, name: str) -> Section:
        return getattr(self, name)

    @cached_property
    def player(self) -> PlayerSection:
        return PlayerSection.from_document(self.document)

    @cached_property
    def inventory(self) -> InventorySection:
        return InventorySection.from_document(self.document)

    @cached_property
    def location(self) -> LocationSection:
        return LocationSection.from_document(self.document)

    @cached_property
    def time(self) -> TimeSection:
        return TimeSection.from_document(self.document)

    @cached_property
    def party(self) -> PartySection:
        return PartySection.from_document(self.document)

    @cached_property
    def combat(self) -> CombatSection:
        return CombatSection.from_document(self.document)

    @cached_property
    def quests(self) -> QuestsSection:
        return QuestsSection.from_document(self.document)

    @cached_property
    def survival(self) -> SurvivalSection:
        return SurvivalSection.from_document(self.document)

    @cached_property
    def npcs(self) -> NpcsSection:
        return NpcsSection.from_document(self.document)

    @cached_property
    def interactions(self) -> InteractionsSection:
        return InteractionsSection.from_document(self.document)

    @cached_property
    def world(self) -> WorldSection:
        return WorldSection.from_document(self.document)

    @cached_property
    def economy(self) -> EconomySection:
        return EconomySection.from_document(self.document)

    @cached_property
    def narrative(self) -> NarrativeSection:
        return NarrativeSection.from_document(self.document)

    @cached_property
    def knowledge(self) -> KnowledgeSection:
        return KnowledgeSection.from_document(self.document)

    @cached_property
    def facts(self) -> FactsSection:
        return FactsSection.from_document(self.document)

    @cached_property
    def direction(self) -> DirectionSection:
        return DirectionSection.from_document(self.document)

    @cached_property
    def arc(self) -> ArcSection:
        return ArcSection.from_document(self.document)

    @cached_property
    def law(self) -> LawSection:
        return LawSection.from_document(self.document)

    @cached_property
    def passage(self) -> PassageSection:
        return PassageSection.from_document(self.document)

    @cached_property
    def powers(self) -> PowersSection:
        return PowersSection.from_document(self.document)

    @cached_property
    def brokers(self) -> BrokersSection:
        return BrokersSection.from_document(self.document)

    @cached_property
    def family(self) -> FamilySection:
        return FamilySection.from_document(self.document)

    @cached_property
    def politics(self) -> PoliticsSection:
        return PoliticsSection.from_document(self.document)

    @cached_property
    def ambient_talk(self) -> AmbientTalkSection:
        return AmbientTalkSection.from_document(self.document)

    @cached_property
    def word(self) -> WordSection:
        return WordSection.from_document(self.document)

    @cached_property
    def belief(self) -> BeliefSection:
        return BeliefSection.from_document(self.document)

    @cached_property
    def jobs(self) -> JobsSection:
        return JobsSection.from_document(self.document)

    @cached_property
    def undertakings(self) -> UndertakingsSection:
        return UndertakingsSection.from_document(self.document)

    @cached_property
    def social(self) -> SocialSection:
        return SocialSection.from_document(self.document)

    @cached_property
    def aspirations(self) -> AspirationsSection:
        return AspirationsSection.from_document(self.document)

    @cached_property
    def life_stories(self) -> LifeStoriesSection:
        return LifeStoriesSection.from_document(self.document)

    @cached_property
    def homes(self) -> HomesSection:
        return HomesSection.from_document(self.document)

    @cached_property
    def later_facts(self) -> LaterFactsSection:
        return LaterFactsSection.from_document(self.document)

    @cached_property
    def place_works(self) -> PlaceWorksSection:
        return PlaceWorksSection.from_document(self.document)

    @cached_property
    def unfinished(self) -> UnfinishedSection:
        return UnfinishedSection.from_document(self.document)

    @cached_property
    def days(self) -> DaysSection:
        return DaysSection.from_document(self.document)

    @cached_property
    def conduct(self) -> ConductSection:
        return ConductSection.from_document(self.document)

    @cached_property
    def crafts(self) -> CraftsSection:
        return CraftsSection.from_document(self.document)

    @cached_property
    def finds(self) -> FindsSection:
        return FindsSection.from_document(self.document)

    @cached_property
    def leisure(self) -> LeisureSection:
        return LeisureSection.from_document(self.document)

    @cached_property
    def intrigue(self) -> IntrigueSection:
        return IntrigueSection.from_document(self.document)

    @cached_property
    def characters(self) -> CharactersSection:
        return CharactersSection.from_document(self.document)

    @cached_property
    def health(self) -> HealthSection:
        return HealthSection.from_document(self.document)

    @cached_property
    def nature(self) -> NatureSection:
        return NatureSection.from_document(self.document)

    @cached_property
    def meta(self) -> MetaSection:
        return MetaSection.from_document(self.document)

    def validate(self) -> dict[str, Section]:
        """Every section read (``pydantic.ValidationError`` if one cannot be)."""
        return {name: self.section(name) for name in SECTIONS}
