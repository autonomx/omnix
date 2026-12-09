import type { AssetListResponse, JobListResponse, ReportListResponse } from '../../api/client';

export interface RpgHeroSummaryPreview {
  avatar: string;
  name: string;
  subtitle: string;
  origin: string;
  xpLabel: string;
  xpPercent: number;
  gold: string;
  source: 'live' | 'preview';
  /** The six attributes, as the character sheet shows them; empty when the sheet has none. */
  attributes: RpgAttributePreview[];
  /** The growth points waiting to be spent on the growth tree (ability-trees.md). */
  pointsWaiting: number;
}

export interface RpgAttributePreview {
  id: 'strength' | 'dexterity' | 'constitution' | 'intelligence' | 'wisdom' | 'charisma';
  label: string;
  value: number;
  /** The modifier, signed: "+2", "-1", "+0". */
  modifier: string;
  /** What the attribute grows with each level, where it grows something. */
  growth?: string;
}

export interface RpgStatPreview {
  label: string;
  value: string;
  percent: number;
  tone: 'danger' | 'success' | 'mana';
}

export interface RpgSurvivalNeedPreview {
  id: 'hunger' | 'thirst' | 'fatigue';
  label: string;
  percent: number;
  severity: 'stable' | 'warning' | 'critical';
  value: string;
}

/** A timed effect on the hero (needs.md): well fed, sick; with the game time it has left. */
export interface RpgSurvivalEffectPreview {
  kind: string;
  label: string;
  timeLeft: string;
}

export interface RpgSurvivalPreview {
  actions: RpgQuickActionPreview[];
  detail: string;
  needs: RpgSurvivalNeedPreview[];
  source: 'live' | 'preview';
  status: 'Stable' | 'Warning' | 'Critical';
  warnings: string[];
  /** The body over time (needs.md): timed effects, the water carried, attribute points going without has worn. */
  effects?: RpgSurvivalEffectPreview[];
  waterskin?: string;
  worn?: Record<string, number>;
  fatiguePenalty?: number;
}

export interface RpgPartyMemberPreview {
  avatar: string;
  name: string;
  role: string;
  hp: string;
  percent: number;
}

export interface RpgQuestPreview {
  icon: string;
  title: string;
  detail: string;
  status?: string;
  /** The quest's id, which the log's actions name (dynamic-quests.md, 7). */
  id?: string;
  /** Moved out of the log by the player; still found by search. */
  archived?: boolean;
  /** One of the game master's stories rather than the world's own quests. */
  story?: boolean;
  /** Who gave it and where it goes, by name, for search. */
  giver?: string;
  /** The places it leads to, by name. */
  places?: string[];
  /** The step it is on (1-based) and how many it has; a quest of no steps has neither. */
  step?: number;
  steps?: number;
  /** What the hero has already done for it, step by step (the steps ahead stay unseen). */
  done?: string[];
  /** What it promises, as the world words it. */
  rewards?: string[];
}

/** Who is here and where the paths lead, by name (the player view's). */
export interface RpgHerePreview {
  people: string[];
  exits: string[];
  /** The people here by id and name: a typed line can be said to one of them. */
  talkTo?: RpgPersonHerePreview[];
  /** The id of the one the hero is talking with, when they are here. */
  talkingWith?: string;
}

export interface RpgPersonHerePreview {
  id: string;
  name: string;
  /** What they remember of the hero, newest first (docs/rpg/design/memory.md, Q-75); read-only. */
  remembers?: RpgPersonMemoryPreview[];
}

export interface RpgPersonMemoryPreview {
  id: string;
  /** The campaign day it happened. */
  day: number;
  text: string;
  /** A promise the hero made them: open, kept or broken. */
  promise?: string;
}

export interface RpgQuickActionPreview {
  label: string;
  icon: string;
  command: string;
  /** A card the game offered (evolution roadmap EV-9): the reading it plays, with no model call. */
  card?: Record<string, unknown>;
}

export interface RpgJournalEntryPreview {
  time: string;
  title: string;
  detail: string;
}

export interface RpgJournalDetailPreview {
  title: string;
  detail: string;
  bullets: string[];
  tags: string[];
}

export interface RpgInventoryItemPreview {
  icon: string;
  count: string;
  label: string;
  /** What the item rules let the hero do with it (use, equip, unequip, drop, sell), as the game says. */
  actions?: string[];
  category?: string;
  description?: string;
  worn?: boolean;
  /** Food's or drink's size and quality, as the rules read it (needs.md): "800 kcal, plain". */
  size?: string;
}

export interface RpgHotbarAbilityPreview {
  key: string;
  icon: string;
  label: string;
  abilityId?: string;
  description?: string;
}

export interface RpgWorldStateRowPreview {
  icon: string;
  label: string;
  value: string;
}

export interface RpgNpcRelationshipPreview {
  name: string;
  stance: string;
  score: number;
}

export interface RpgJobCardPreview {
  id: string;
  title: string;
  status: string;
  progress: number;
  detail: string;
  errorDetail?: string;
  source: 'live' | 'preview';
}

export interface RpgSessionSummaryPreview {
  id: string;
  worldId?: string;
  title: string;
  location: string;
  summary: string;
  updatedAt: string;
  turnLabel: string;
  checkpointLabel: string;
  sortRank: number;
  /** When the campaign was last played (epoch ms), when the list says. */
  lastPlayedMs?: number;
  source: 'live' | 'preview';
}

export interface RpgCheckpointSummaryPreview {
  label: string;
  detail: string;
  source: 'live' | 'preview';
}

export interface RpgOutcomeFactPreview {
  kind: string;
  text: string;
  tone?: 'gain' | 'loss' | 'neutral';
}

export interface RpgStoryMessagePreview {
  id?: string;
  interactionId?: string;
  submissionId?: string;
  messageKind?: string;
  messageIndex?: number;
  avatar: string;
  speaker: string;
  text: string;
  tone: 'player' | 'npc' | 'narrator';
  /** The outcome card's facts (RQ-7.2): what the turn changed. */
  facts?: RpgOutcomeFactPreview[];
  /** Who speaks it (EV-13): a person's id, or "narrator". */
  speakerId?: string;
  /** The quotes inside a narration and who speaks each (EV-13). */
  voices?: { speaker_id: string; start: number; end: number }[];
  /** The names in the text that open their lore (EV-12), as the turn's final text gave them. */
  links?: { entry_id: string; start: number; end: number }[];
  /** The hero's rolls this turn, as dice (dice.md, Q-123). */
  dice?: RpgDiceRollPreview[];
  /** A roll the game shows before it is made (dice.md, Q-124): Roll plays it. */
  rollOffer?: RpgRollOfferPreview;
}

/** One of the hero's rolls: a die from `low` to `high` landed on `natural`, plus `bonus`, against `against`. */
export interface RpgDiceRollPreview {
  label: string;
  low: number;
  high: number;
  natural: number;
  bonus: number;
  total: number;
  against?: number | null;
  against_label?: string;
  /** A check's band (strong, success, cost, failure) or a blow's (hit, miss, critical); empty for none. */
  result?: string;
  chosen?: boolean;
}

/** What is about to be rolled, before the roll (Q-126): never the roll itself. */
export interface RpgRollOfferPreview {
  label: string;
  low: number;
  high: number;
  bonus: number;
  against?: number | null;
  against_label?: string;
  /** What Roll sends: the player's line and the card that plays it. */
  command: string;
  card: Record<string, unknown>;
}

export type RpgSession = Record<string, unknown>;

export type RpgJob = JobListResponse['jobs'][number];

export type RpgAsset = AssetListResponse['assets'][number];

export type RpgReport = NonNullable<ReportListResponse['reports']>[number];
