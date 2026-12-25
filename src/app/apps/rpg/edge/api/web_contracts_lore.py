"""What the RPG web client reads of a world's lore: authored cards and dossiers, a campaign's documents, and an entry's page."""
from __future__ import annotations

from typing import Any, Literal

from typing_extensions import NotRequired, Required, TypedDict


class RpgAuthoringDossierQuote(TypedDict, total=False):
    text: Required[str]
    attribution: NotRequired[str]


class RpgAuthoringDossierQuickFact(TypedDict, total=False):
    label: Required[str]
    value: Required[Any]


class RpgAuthoringDossierSection(TypedDict, total=False):
    id: Required[str]
    title: Required[str]
    paragraphs: Required[list[str]]


class RpgAuthoringEntityDossier(TypedDict, total=False):
    schema_version: Required[Literal['rpg_world_entity_dossier_v1'] | str]
    subtitle: NotRequired[str]
    quote: NotRequired[RpgAuthoringDossierQuote | None]
    quick_facts: Required[list[RpgAuthoringDossierQuickFact]]
    sections: Required[list[RpgAuthoringDossierSection]]
    related_entity_ids: Required[list[str]]
    generated_from_legacy: NotRequired[bool]
    quality_enriched: NotRequired[bool]


class RpgAuthoringCardHighlight(TypedDict, total=False):
    label: Required[str]
    value: Required[Any]


class RpgAuthoringCardGroup(TypedDict, total=False):
    label: Required[str]
    items: Required[list[Any]]
    style: Required[Literal['chips', 'list'] | str]


class RpgAuthoringCardPresentation(TypedDict, total=False):
    variant: Required[str]
    eyebrow: Required[str]
    badges: Required[list[Any]]
    highlights: Required[list[RpgAuthoringCardHighlight]]
    groups: Required[list[RpgAuthoringCardGroup]]


class RpgAuthoringEntityCard(TypedDict, total=False):
    id: Required[str]
    title: Required[str]
    summary: Required[str]
    short_summary: NotRequired[str]
    dossier: NotRequired[RpgAuthoringEntityDossier]
    kind: Required[str]
    card_type: Required[str]
    image_target_id: NotRequired[str]
    presentation: Required[RpgAuthoringCardPresentation]
    metadata: Required[dict[str, Any]]


class RpgCampaignLoreResponseDossierCards(TypedDict, total=False):
    characters: NotRequired[list[RpgAuthoringEntityCard]]
    locations: NotRequired[list[RpgAuthoringEntityCard]]
    factions: NotRequired[list[RpgAuthoringEntityCard]]


class RpgLoreDocumentSummary(TypedDict, total=False):
    document_id: Required[str]
    title: Required[str]
    topic_id: Required[str]
    category: Required[str]
    summary_120: Required[str]
    summary_500: Required[str]
    keywords: Required[list[str]]
    visibility: Required[str]
    status: Required[str]
    canon_revision: Required[float]


class RpgLoreGenerationJob(TypedDict, total=False):
    topic_id: NotRequired[str]
    status: NotRequired[str]
    generator_role: NotRequired[str]
    output_counts: NotRequired[dict[str, float]]
    error: NotRequired[str]


class RpgLoreDossier(TypedDict, total=False):
    id: Required[str]
    kind: Required[Literal['npc', 'location', 'faction']]
    name: Required[str]
    status: Required[str]
    appearance: NotRequired[str]
    personality: NotRequired[str]
    speech_style: NotRequired[str]
    role: NotRequired[str]
    location_id: NotRequired[str]
    faction_ids: NotRequired[list[str]]
    region_id: NotRequired[str]
    sensory_profile: NotRequired[str]
    description: NotRequired[str]
    services: NotRequired[list[str]]
    values: NotRequired[list[str]]
    public_goal: NotRequired[str]
    goals: NotRequired[list[str]]


class RpgLoreStorageCurrentLocation(TypedDict, total=False):
    id: NotRequired[str]
    name: NotRequired[str]


class RpgLoreStorage(TypedDict, total=False):
    mode: NotRequired[str]
    persisted: NotRequired[bool]
    revision: NotRequired[float]
    generated_current_location: NotRequired[bool]
    generated_document_id: NotRequired[str | None]
    current_location: NotRequired[RpgLoreStorageCurrentLocation | None]
    error: NotRequired[str]


class RpgLoreCategory(TypedDict, total=False):
    label: Required[str]
    documents: Required[list[RpgLoreDocumentSummary]]


class RpgLoreDossiers(TypedDict, total=False):
    characters: Required[list[RpgLoreDossier]]
    locations: Required[list[RpgLoreDossier]]
    factions: Required[list[RpgLoreDossier]]


class RpgLoreGeneration(TypedDict, total=False):
    status: NotRequired[str]
    stage: NotRequired[str]
    launch_ready: NotRequired[bool]
    percent: NotRequired[float]
    completed_jobs: NotRequired[float]
    total_jobs: NotRequired[float]
    jobs: NotRequired[list[RpgLoreGenerationJob]]


class RpgCampaignLoreResponse(TypedDict, total=False):
    """The campaign bible: the lore panel reads the documents and dossiers, the world editor the cards."""

    ok: Required[bool]
    session_id: Required[str]
    canon_revision: Required[float]
    content_hash: Required[str]
    categories: Required[list[RpgLoreCategory]]
    visible_count: Required[float]
    hidden_count: Required[float]
    dossiers: NotRequired[RpgLoreDossiers]
    generation: NotRequired[RpgLoreGeneration]
    storage: NotRequired[RpgLoreStorage]
    dossier_cards: NotRequired[RpgCampaignLoreResponseDossierCards]
    topic_cards: NotRequired[dict[str, list[RpgAuthoringEntityCard]]]


class RpgLoreLink(TypedDict, total=False):
    """A name in a text that opens its entry's lore (EV-12): the entry, and where the name stands in the text."""

    entry_id: Required[str]
    start: Required[int]
    end: Required[int]


class RpgLoreLinkable(TypedDict, total=False):
    """An entry a text may link (EV-12): its family and names. None the hero may not be shown."""

    entry_id: Required[str]
    family: Required[str]
    names: Required[list[str]]


class RpgLoreLinkablesResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    entries: Required[list[RpgLoreLinkable]]


class RpgLoreLearned(TypedDict, total=False):
    known_as: Required[str]
    told: Required[list[str]]
    facts: Required[list[str]]


class RpgLoreEntryLinks(TypedDict, total=False):
    text: Required[str]
    lore: Required[list[RpgLoreLink]]


class RpgLoreMemory(TypedDict, total=False):
    """Something a person remembers of the hero (Q-75), with its day; a promise's standing when it is one."""

    day: Required[int]
    text: Required[str]
    promise: str


class RpgLoreQuestFrom(TypedDict, total=False):
    title: Required[str]
    status: Required[str]


class RpgLoreWithYou(TypedDict, total=False):
    """A person and the hero, as the hero could tell it: how they take the hero (friendly, neutral or wary), whether
    they know the hero's name (Q-128), what they remember of the hero, the trades, their wares and their quests; their
    kin the hero has met, how they and the hero are bound, and whether they grieve (family.md, section 12)."""

    regard: Required[str]
    knows_your_name: Required[bool]
    remembers: Required[list[RpgLoreMemory]]
    dealings: Required[list[str]]
    sells: Required[list[str]]
    quests: Required[list[RpgLoreQuestFrom]]
    told_name: str  # the false name the hero gave them, until they show that they know (stealth-and-intrigue.md, 18)
    kin: list[str]  # their close kin the hero has met, in words (family.md, 12)
    family: str  # how they and the hero are bound: a spouse, a parent, separated
    grieving: bool


class RpgLoreSinceYouMet(TypedDict, total=False):
    """A turn in a person's life the hero knows of (npc-lives.md, section 8): when, in words, and how they know."""

    day: Required[int]
    text: Required[str]
    how: Required[str]


class RpgLoreWhoTheyKnow(TypedDict, total=False):
    """Someone a person knows, as the hero knows it (social-life.md, section 8): their name, how the two know each
    other ("live under one roof", "work together", "fallen out"), and how the hero knows."""

    name: Required[str]
    how: Required[str]
    known: Required[str]


class RpgLoreEntryView(TypedDict, total=False):
    """What a link opens (EV-12): the entry's public lore, what the hero has learned of it, and links onward; for a
    person, also how they and the hero stand (``with_you``) and the turns in their life the hero knows of
    (``since_you_met``)."""

    entry_id: Required[str]
    family: Required[str]
    name: Required[str]
    lore: Required[dict[str, str]]
    learned: Required[RpgLoreLearned]
    links: Required[RpgLoreEntryLinks]
    with_you: RpgLoreWithYou
    since_you_met: list[RpgLoreSinceYouMet]
    who_they_know: list[RpgLoreWhoTheyKnow]


class RpgLoreDraft(TypedDict, total=False):
    """One of the game master's inventions filed for its world's review (EV-0, part 2)."""

    id: Required[int]
    world_id: Required[str]
    campaign_id: Required[str]
    entry_id: Required[str]
    family: Required[str]
    name: Required[str]
    group_key: Required[str]
    entry: Required[dict[str, Any]]
    provenance: Required[dict[str, Any]]
    status: Required[str]
    findings: NotRequired[dict[str, Any] | None]
    canon_id: Required[str]
    linked_to: NotRequired[int | None]
    created_at: Required[str]
    decided_at: NotRequired[str | None]


class RpgLoreDraftGroup(TypedDict, total=False):
    group_key: Required[str]
    drafts: Required[list[RpgLoreDraft]]


class RpgLoreReviewResponse(TypedDict, total=False):
    ok: Required[bool]
    world_id: Required[str]
    groups: NotRequired[list[RpgLoreDraftGroup]]
    draft: NotRequired[RpgLoreDraft]


class RpgLoreEntryResponse(TypedDict, total=False):
    ok: Required[bool]
    session_id: Required[str]
    entry: Required[RpgLoreEntryView]
