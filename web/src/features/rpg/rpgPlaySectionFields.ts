import type { RpgPlaySectionsDraft, RpgPlaySectionsReferences } from './api/rpgWorldPlaySectionsClient';
import { BROKERS } from './rpgBrokerSectionFields';
import { CONDITIONS, conditionText, nextId, text } from './rpgPlaySectionBasics';
import { WORD_ROWS, readWord, writeWord } from './rpgWordSectionFields';

export { CHECK_KINDS, CONDITION_SUBJECTS } from './rpgPlaySectionBasics';

/**
 * The fields of each play section (RQ-4.1), as the world editor's form shows them. A section is a list of rows; a
 * field names a person, place, item, creature, region or quest of the world by its id (``ref``). New rows start as
 * the server's own defaults (``world_play_sections.py``), with an id of their own.
 */
export type RefKind = keyof RpgPlaySectionsReferences;
export type PlayRow = Record<string, unknown>;
export type PlaySectionId = 'currency' | 'economy' | 'routines' | 'knowledge' | 'pressures' | 'bestiary' | 'quests'
  | 'fact_effects' | 'brokers' | 'word';
export type NameOf = (id: unknown) => string;

export type PlayField =
  | { key: string; label: string; kind: 'text' | 'textarea' }
  | { key: string; label: string; kind: 'number'; min?: number; max?: number; step?: number; nullable?: boolean }
  | { key: string; label: string; kind: 'select'; options: Array<[string, string]>; nullable?: string }
  | { key: string; label: string; kind: 'ref'; refs: RefKind[]; optional?: string }
  | { key: string; label: string; kind: 'tags' }
  | { key: string; label: string; kind: 'facts' }
  | { key: string; label: string; kind: 'bool' }
  | { key: string; label: string; kind: 'price'; nullable?: boolean }
  | { key: string; label: string; kind: 'lever' }
  | { key: string; label: string; kind: 'subject'; by: string }
  | { key: string; label: string; kind: 'list'; rows: PlayRows }
  | { key: string; label: string; kind: 'group'; fields: PlayField[]; blank: () => PlayRow };

export interface PlayRows {
  fields: PlayField[];
  blank: (siblings: PlayRow[]) => PlayRow;
  title: (row: PlayRow, name: NameOf) => string;
  add: string;
  max?: number; // at most this many rows (the world's words: one)
}

export interface PlaySection {
  id: PlaySectionId;
  label: string;
  summary: string;
  rows: PlayRows;
  read: (draft: RpgPlaySectionsDraft) => PlayRow[];
  write: (draft: RpgPlaySectionsDraft, rows: PlayRow[]) => RpgPlaySectionsDraft;
}

const HOURS = { min: 0, max: 24, step: 1 };

/** One of the world's coins (world-economy.md, section 3): what it is called and what it is worth. */
export interface CoinUnit { id: string; name: string; plural: string; worth: number }

/** The world's coins, largest first, when its draft names a valid set (else the usual gold, silver and copper). */
export function worldCoins(draft: RpgPlaySectionsDraft | null | undefined): CoinUnit[] | null {
  const rows = (draft?.economy as { currency?: { units?: unknown } } | undefined)?.currency?.units;
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 3) return null;
  const coins = rows.map((row) => ({
    id: String((row as PlayRow).id ?? ''), name: String((row as PlayRow).name ?? ''),
    plural: String((row as PlayRow).plural || (row as PlayRow).name || ''), worth: Number((row as PlayRow).worth ?? 0),
  })).sort((a, b) => b.worth - a.worth);
  const worths = new Set(coins.map((coin) => coin.worth));
  if (coins.some((coin) => !coin.id || !coin.name || !Number.isInteger(coin.worth) || coin.worth < 1)) return null;
  if (worths.size !== coins.length || coins[coins.length - 1].worth !== 1) return null;
  return coins;
}

/** Internal units as the stored encoding: gold, silver and copper at 100/10/1, whatever the world calls them. */
export function storedPrice(total: number): { gold: number; silver: number; copper: number } {
  const whole = Math.max(0, Math.floor(total));
  return { gold: Math.floor(whole / 100), silver: Math.floor(whole / 10) % 10, copper: whole % 10 };
}

export function priceTotal(price: PlayRow): number {
  return Number(price.gold ?? 0) * 100 + Number(price.silver ?? 0) * 10 + Number(price.copper ?? 0);
}

const COINS: PlayRows = {
  fields: [
    { key: 'id', label: 'Id', kind: 'text' },
    { key: 'name', label: 'Name (one)', kind: 'text' },
    { key: 'plural', label: 'Name (many)', kind: 'text' },
    { key: 'worth', label: 'Worth (in the smallest coin)', kind: 'number', min: 1 },
  ],
  blank: (siblings) => ({ id: nextId('coin', siblings, 'id'), name: '', plural: '', worth: siblings.length ? 10 : 1 }),
  title: (row) => text(row.plural, text(row.name, 'A coin')),
  add: 'Add a coin',
};

const MATERIALS: PlayRows = {
  fields: [
    { key: 'item_id', label: 'Material', kind: 'ref', refs: ['items'] },
    { key: 'quantity', label: 'How many a tier', kind: 'number', min: 1, max: 10 },
  ],
  blank: () => ({ item_id: '', quantity: 1 }),
  title: (row, name) => `${String(row.quantity ?? 1)} × ${name(row.item_id)}`,
  add: 'Add material',
};

/** What a way, an ending or a beat leaves behind (EV-1): a fact, its value, and the author's line for it. */
const FACT_WRITES: PlayRows = {
  fields: [
    { key: 'fact', label: 'Fact', kind: 'text' },
    { key: 'value', label: 'Value', kind: 'text' },
    { key: 'told', label: 'Its line in "What has changed"', kind: 'textarea' },
  ],
  blank: () => ({ fact: '', value: 'true', told: '' }),
  title: (row) => `${text(row.fact, 'New fact')} = ${String(row.value ?? true)}`,
  add: 'Add fact',
};

/** A beat's facts: as above, and how far its word carries each (news-and-reputation.md, 6 and 12). */
const BEAT_FACT_WRITES: PlayRows = {
  ...FACT_WRITES,
  fields: [
    ...FACT_WRITES.fields,
    { key: 'told_to', label: 'Its word carries the fact as far as', kind: 'select', nullable: 'Near (the default)',
      options: [['here', 'Here only'], ['near', 'Near'], ['far', 'Far'], ['distant', 'Distant']] },
  ],
};

const OFFER: PlayRows = {
  fields: [
    { key: 'name', label: 'Name', kind: 'text' },
    { key: 'service', label: 'Service', kind: 'select', options: [
      ['shop_goods', 'Goods'], ['lodging', 'Lodging'], ['meal', 'Meal'], ['drink', 'Drink'], ['repair', 'Repair'],
      ['paid_information', 'Information'], ['upgrade', 'Upgrade (improves gear)'],
    ] },
    { key: 'item_id', label: 'Item sold (goods)', kind: 'ref', refs: ['items', 'shots'], optional: 'None' },
    { key: 'price', label: 'Price', kind: 'price' },
    { key: 'stock', label: 'Stock (blank: never runs out)', kind: 'number', min: 0, nullable: true },
    { key: 'restock_per_day', label: 'Restocks per day', kind: 'number', min: 0 },
    { key: 'description', label: 'Description', kind: 'textarea' },
    { key: 'recipe', label: 'What an upgrade takes (EV-5)', kind: 'group', blank: () => ({ slots: ['main_hand'],
      materials: [], per_tier: { damage_max: 1, armor: 1 }, max_tier: 3 }), fields: [
      { key: 'slots', label: 'Gear it improves, by slot (main_hand, body, …)', kind: 'tags' },
      { key: 'materials', label: 'Materials', kind: 'list', rows: MATERIALS },
      { key: 'max_tier', label: 'Last tier', kind: 'number', min: 1, max: 5 },
    ] },
    { key: 'offer_key', label: 'Offer key', kind: 'text' },
  ],
  blank: (siblings) => ({ offer_key: nextId('offer', siblings, 'offer_key'), service: 'shop_goods', name: '',
    description: '', price: { gold: 0, silver: 1, copper: 0 }, item_id: '', stock: null, restock_per_day: 0 }),
  title: (row) => text(row.name, 'New offer'),
  add: 'Add offer',
};

const PROVIDERS: PlayRows = {
  fields: [
    { key: 'provider_id', label: 'Seller', kind: 'ref', refs: ['people'] },
    { key: 'location_id', label: 'Where they sell', kind: 'ref', refs: ['places'], optional: 'Where they are found' },
    { key: 'sells', label: 'Sells', kind: 'list', rows: OFFER },
    { key: 'buys', label: 'Buys back', kind: 'group', blank: () => ({ item_types: [], price_fraction: 0.5 }), fields: [
      { key: 'item_types', label: 'Item types (comma separated)', kind: 'tags' },
      { key: 'price_fraction', label: 'Share of the price paid', kind: 'number', min: 0, max: 1, step: 0.05 },
    ] },
  ],
  blank: () => ({ provider_id: '', location_id: '', sells: [], buys: null }),
  title: (row, name) => name(row.provider_id),
  add: 'Add seller',
};

const SCHEDULE: PlayRows = {
  fields: [
    { key: 'from_hour', label: 'From hour', kind: 'number', ...HOURS },
    { key: 'to_hour', label: 'To hour', kind: 'number', ...HOURS },
    { key: 'location_id', label: 'Where', kind: 'ref', refs: ['places'] },
    { key: 'activity', label: 'Doing', kind: 'text' },
  ],
  blank: () => ({ from_hour: 8, to_hour: 20, location_id: '', activity: '' }),
  title: (row, name) => `${String(row.from_hour ?? 0)}:00–${String(row.to_hour ?? 24)}:00 · ${name(row.location_id)}`,
  add: 'Add hours',
};

const BEATS: PlayRows = {
  fields: [
    { key: 'rumour', label: 'The word that goes about', kind: 'textarea' },
    { key: 'chance', label: 'Chance a day (0–1)', kind: 'number', min: 0, max: 1, step: 0.05 },
    { key: 'when', label: 'Once these facts hold', kind: 'facts' },
    { key: 'visited', label: 'Once the hero has been to', kind: 'ref', refs: ['places'], optional: 'Anywhere' },
    { key: 'after_day', label: 'Not before day', kind: 'number', min: 0, max: 365 },
    { key: 'told_at', label: 'Told at (place ids, comma separated; blank: where they keep)', kind: 'tags' },
    { key: 'reach', label: 'How far its word travels (1–5; blank: 2)', kind: 'number', min: 1, max: 5, nullable: true },
    { key: 'sets', label: 'Facts it sets', kind: 'list', rows: BEAT_FACT_WRITES },
    { key: 'move', label: 'Where it takes them (no place: away for good)', kind: 'group',
      blank: () => ({ location: '', activity: '' }), fields: [
        { key: 'location', label: 'Place', kind: 'ref', refs: ['places'], optional: 'Away for good' },
        { key: 'activity', label: 'Doing', kind: 'text' },
      ] },
    { key: 'id', label: 'Beat id', kind: 'text' },
  ],
  blank: (siblings) => ({ id: nextId('beat', siblings, 'id'), chance: 0.5, when: {}, visited: '', after_day: 0,
    sets: [], move: null, rumour: '', told_at: [] }),
  title: (row) => text(row.rumour, text(row.id, 'New beat')),
  add: 'Add beat',
};

const GOALS: PlayRows = {
  fields: [
    { key: 'summary', label: 'Goal', kind: 'textarea' },
    { key: 'priority', label: 'Priority (5 leads)', kind: 'number', min: 1, max: 5 },
    { key: 'topics', label: 'Topics that touch it (comma separated)', kind: 'tags' },
    { key: 'location_id', label: 'Where it leads them', kind: 'ref', refs: ['places'], optional: 'Nowhere in particular' },
    { key: 'beats', label: 'Beats, the steps they take toward it (EV-4)', kind: 'list', rows: BEATS },
    { key: 'goal_id', label: 'Goal id', kind: 'text' },
  ],
  blank: (siblings) => ({ goal_id: nextId('goal', siblings, 'goal_id'), summary: '', priority: 3, topics: [], location_id: '',
    beats: [] }),
  title: (row) => text(row.summary, 'New goal'),
  add: 'Add goal',
};

const ROUTINES: PlayRows = {
  fields: [
    { key: 'npc_id', label: 'Person', kind: 'ref', refs: ['people'] },
    { key: 'schedule', label: 'Their day', kind: 'list', rows: SCHEDULE },
    { key: 'goals', label: 'Goals', kind: 'list', rows: GOALS },
  ],
  blank: () => ({ npc_id: '', schedule: [], goals: [] }),
  title: (row, name) => name(row.npc_id),
  add: 'Add person',
};

const FACTS: PlayRows = {
  fields: [
    { key: 'text', label: 'What they know', kind: 'textarea' },
    { key: 'shares', label: 'Shares it', kind: 'select', options: [
      ['freely', 'Freely'], ['for_price', 'For a price'], ['when_trusted', 'When trusted'], ['never', 'Never'],
    ] },
    { key: 'price', label: 'Price (for a price)', kind: 'price', nullable: true },
    { key: 'trust_needed', label: 'Trust needed (0–100)', kind: 'number', min: 0, max: 100 },
    { key: 'topics', label: 'Topics (comma separated)', kind: 'tags' },
    // Shared, it may start a game master's story (dynamic-quests.md, 1).
    { key: 'hook', label: 'A story hook', kind: 'bool' },
    { key: 'fact_id', label: 'Fact id', kind: 'text' },
  ],
  blank: (siblings) => ({ fact_id: nextId('fact', siblings, 'fact_id'), text: '', shares: 'freely', price: null,
    trust_needed: 0, topics: [] }),
  title: (row) => text(row.text, 'New fact'),
  add: 'Add fact',
};

const KNOWLEDGE: PlayRows = {
  fields: [
    { key: 'npc_id', label: 'Person', kind: 'ref', refs: ['people'] },
    { key: 'facts', label: 'Knows', kind: 'list', rows: FACTS },
  ],
  blank: () => ({ npc_id: '', facts: [] }),
  title: (row, name) => name(row.npc_id),
  add: 'Add person',
};

const LEVERS: PlayRows = {
  fields: [
    { key: 'action', label: 'Pulled by', kind: 'lever' },
    { key: 'effect', label: 'Effect', kind: 'select', options: [['lower', 'Eases it'], ['raise', 'Worsens it']] },
    { key: 'amount', label: 'By', kind: 'number', min: 0.5, max: 100, step: 0.5 },
  ],
  blank: () => ({ action: 'defeat:', effect: 'lower', amount: 5 }),
  title: (row, name) => {
    const [kind, subject] = String(row.action ?? '').split(/:(.*)/s);
    return `${kind === 'quest' ? 'Finishing' : 'Defeating'} ${name(subject)}`;
  },
  add: 'Add lever',
};

const PRESSURES: PlayRows = {
  fields: [
    { key: 'name', label: 'Name', kind: 'text' },
    { key: 'description', label: 'Description', kind: 'textarea' },
    { key: 'region_id', label: 'Where it bears', kind: 'ref', refs: ['regions', 'places'] },
    { key: 'dimension', label: 'What it wears down', kind: 'select', options: [
      ['political_stability', 'Who governs'], ['trade_access', 'Trade'], ['resource_access', 'Resources'],
      ['population_index', 'The people'],
    ] },
    { key: 'severity', label: 'Severity (0–100)', kind: 'number', min: 0, max: 100 },
    { key: 'trend', label: 'Trend', kind: 'select', options: [
      ['escalating', 'Escalating'], ['volatile', 'Volatile'], ['contained', 'Contained'], ['stable', 'Stable'],
    ] },
    { key: 'escalation_threshold', label: 'Boils over at', kind: 'number', min: 0, max: 100 },
    { key: 'resolution_threshold', label: 'Resolved below', kind: 'number', min: 0, max: 100 },
    { key: 'levers', label: 'What the hero can do about it', kind: 'list', rows: LEVERS },
    { key: 'pressure_id', label: 'Pressure id', kind: 'text' },
  ],
  blank: (siblings) => ({ pressure_id: nextId('pressure', siblings, 'pressure_id'), name: '', description: '',
    region_id: '', dimension: 'political_stability', severity: 40, trend: 'escalating', escalation_threshold: 75,
    resolution_threshold: 15, levers: [] }),
  title: (row) => text(row.name, 'New pressure'),
  add: 'Add pressure',
};

const LOOT: PlayRows = {
  fields: [
    { key: 'item_id', label: 'Item', kind: 'ref', refs: ['items'] },
    { key: 'chance', label: 'Chance (0–1)', kind: 'number', min: 0.01, max: 1, step: 0.01 },
    { key: 'quantity', label: 'Quantity', kind: 'number', min: 1, max: 99 },
  ],
  blank: () => ({ item_id: '', chance: 0.25, quantity: 1 }),
  title: (row, name) => name(row.item_id),
  add: 'Add drop',
};

const PHASES: PlayRows = {
  fields: [
    { key: 'at', label: 'Below this share of its health (0–1)', kind: 'number', min: 0.05, max: 0.95, step: 0.05 },
    { key: 'defense_bonus', label: 'Defense bonus', kind: 'number', min: -10, max: 10 },
    { key: 'damage_bonus', label: 'Damage bonus', kind: 'number', min: -10, max: 20 },
    { key: 'calls_ally', label: 'Calls an ally', kind: 'bool' },
    { key: 'exposes_weakness', label: 'Lays its weakness bare', kind: 'bool' },
    { key: 'told', label: 'Said when it begins', kind: 'textarea' },
  ],
  blank: () => ({ at: 0.5, defense_bonus: 0, damage_bonus: 2, calls_ally: false, exposes_weakness: false, told: '' }),
  title: (row) => `Below ${Math.round(Number(row.at ?? 0.5) * 100)}%`,
  add: 'Add phase',
};

// The ways a creature strikes (action-points.md, 6), used in the order they are written; all blows or all shots.
const ATTACKS: PlayRows = {
  fields: [
    { key: 'name', label: 'Attack', kind: 'text' },
    { key: 'points', label: 'Costs (points)', kind: 'number', min: 2, max: 8 },
    { key: 'damage_min', label: 'Damage from', kind: 'number', min: 0, max: 200 },
    { key: 'damage_max', label: 'Damage to', kind: 'number', min: 1, max: 200 },
    { key: 'a_turn', label: 'At most this often a turn (empty: as its points allow)', kind: 'number', min: 1, max: 7, nullable: true },
    { key: 'mode', label: 'Way', kind: 'select', options: [['blow', 'A blow'], ['shot', 'A shot']] },
  ],
  blank: () => ({ name: '', points: 4, damage_min: 1, damage_max: 2, a_turn: null, mode: 'blow' }),
  title: (row) => `${text(row.name, 'New attack')} (${Number(row.points ?? 0)})`,
  add: 'Add attack',
};

// Its powers (powers.md, 7): one prepared where the hero sees it when it is strong, takes an area or lays them low.
const SOURCES: Array<[string, string]> = [['mundane', 'Mundane'], ['martial', 'Martial'], ['magic', 'Magic'],
  ['technology', 'Technology'],
  ['psionic', 'Psionic'], ['divine', 'Divine'], ['occult', 'Occult'], ['mutation', 'Mutation'], ['mythic', 'Mythic'],
  ['social_power', 'Social power'], ['scrap', 'Scrap'], ['custom', 'The world’s own']];
const HARMS: Array<[string, string]> = [['heat', 'Heat'], ['cold', 'Cold'], ['shock', 'Shock'], ['blast', 'Blast'],
  ['corrosion', 'Corrosion'], ['toxin', 'Toxin'], ['mind', 'Mind'], ['signal', 'Signal'], ['spirit', 'Spirit']];
const CONDITION_KINDS: Array<[string, string]> = [['burning', 'Burning'], ['bleeding', 'Bleeding'],
  ['poisoned', 'Poisoned'], ['slowed', 'Slowed'], ['dimmed', 'Dimmed'], ['off_guard', 'Off guard'], ['pinned', 'Pinned'],
  ['silenced', 'Silenced'], ['stunned', 'Stunned']];
const POWERS: PlayRows = {
  fields: [
    { key: 'name', label: 'Power', kind: 'text' },
    { key: 'power', label: 'Source', kind: 'select', options: SOURCES },
    { key: 'points', label: 'Costs (points)', kind: 'number', min: 2, max: 8 },
    { key: 'shape', label: 'Takes', kind: 'select', options: [['one', 'One fighter'],
      ['burst', 'A square and those around it'], ['line', 'A line of six squares'], ['around', 'All beside it']] },
    { key: 'range', label: 'Range in squares (one fighter or a burst; empty: 6)', kind: 'number', min: 1, max: 20, nullable: true },
    { key: 'harm', label: 'Kind of harm (with damage)', kind: 'select', nullable: 'It does no damage', options: HARMS },
    { key: 'damage_min', label: 'Damage from', kind: 'number', min: 0, max: 200, nullable: true },
    { key: 'damage_max', label: 'Damage to', kind: 'number', min: 1, max: 200, nullable: true },
    { key: 'condition', label: 'Leaves its target', kind: 'select', nullable: 'As it was', options: CONDITION_KINDS },
    { key: 'strength', label: 'Strength of that (1 to 4; empty: by its level)', kind: 'number', min: 1, max: 4, nullable: true },
    { key: 'rest', label: 'Turns it rests after', kind: 'number', min: 0, max: 6 },
  ],
  blank: () => ({ name: '', power: 'magic', points: 4, shape: 'one', range: null, harm: 'heat', damage_min: 1,
    damage_max: 4, condition: null, strength: null, rest: 2 }),
  title: (row) => `${text(row.name, 'New power')} (${Number(row.points ?? 0)})`,
  add: 'Add power',
};

const HARM_KINDS = 'heat, cold, shock, blast, corrosion, toxin, mind, signal, spirit';

const BESTIARY: PlayRows = {
  fields: [
    { key: 'id', label: 'Creature', kind: 'ref', refs: ['creatures'] },
    { key: 'behaviour', label: 'Behaviour', kind: 'select', nullable: 'As its lore tells', options: [
      ['fights', 'Fights'], ['flees_when_hurt', 'Flees when hurt'], ['calls_allies', 'Calls allies'],
      ['guards', 'Guards'], ['ambushes', 'Ambushes'],
    ] },
    { key: 'stats', label: 'Numbers', kind: 'group', blank: () => ({ level: 1, hp: 10, defense: 10, damage_min: 1,
      damage_max: 4, accuracy_bonus: 0, xp_value: 25 }), fields: [
      { key: 'level', label: 'Level', kind: 'number', min: 1, max: 30 },
      { key: 'hp', label: 'Health', kind: 'number', min: 1, max: 1000 },
      { key: 'defense', label: 'Defense', kind: 'number', min: 1, max: 40 },
      { key: 'damage_min', label: 'Damage from', kind: 'number', min: 0, max: 200 },
      { key: 'damage_max', label: 'Damage to', kind: 'number', min: 1, max: 200 },
      { key: 'accuracy_bonus', label: 'Accuracy', kind: 'number', min: -5, max: 20 },
      { key: 'xp_value', label: 'Experience', kind: 'number', min: 0, max: 10000 },
    ] },
    { key: 'points', label: 'Points a turn (6 to 14; empty: 8)', kind: 'number', min: 6, max: 14, nullable: true },
    { key: 'attacks', label: 'Attacks, in the order it uses them (none: one blow a turn, by its numbers)', kind: 'list', rows: ATTACKS },
    { key: 'powers', label: 'Powers, in the order it uses them', kind: 'list', rows: POWERS },
    { key: 'power_user', label: 'Or it has a plain power of', kind: 'select', nullable: 'No source', options: SOURCES },
    { key: 'ammunition', label: 'Shots it may leave (a type: arrow, bolt, light_round; empty: none)', kind: 'text' },
    { key: 'loot', label: 'Drops', kind: 'list', rows: LOOT },
    { key: 'resists', label: 'Resists (weapon materials, comma separated)', kind: 'tags' },
    { key: 'harm', label: 'What powers do to it, where its kind would not say so', kind: 'group',
      blank: () => ({ untouched: [], resists: [], usual: [], weak: [], weak_effect: null }), fields: [
      { key: 'weak', label: `Weak to (${HARM_KINDS})`, kind: 'tags' },
      { key: 'resists', label: 'Takes half of', kind: 'tags' },
      { key: 'untouched', label: 'Untouched by', kind: 'tags' },
      { key: 'usual', label: 'Takes in full, though its kind would not', kind: 'tags' },
      { key: 'weak_effect', label: 'What striking its weakness does', kind: 'select', nullable: 'More harm', options: [
        ['stun', 'Stuns it'], ['damage', 'More harm'], ['morale', 'Breaks its nerve'],
      ] },
    ] },
    { key: 'no_escape', label: 'No escape from a fight with it', kind: 'bool' },
    { key: 'recovers', label: 'Share of lost health it regains when left (0–1)', kind: 'number', min: 0, max: 1, step: 0.05, nullable: true },
    { key: 'phases', label: 'Phases (a boss)', kind: 'list', rows: PHASES },
  ],
  blank: () => ({ id: '', stats: null, behaviour: null, loot: [], resists: [], no_escape: false, recovers: null, phases: [],
    points: null, attacks: [], powers: [], power_user: null, ammunition: '' }),
  title: (row, name) => name(row.id),
  add: 'Add creature',
};

const WAYS: PlayRows = {
  fields: [
    { key: 'conditions', label: 'All of', kind: 'list', rows: CONDITIONS },
    { key: 'told', label: 'What came of it, told when it is done this way (an ending, a choice)', kind: 'textarea' },
    { key: 'sets', label: 'Facts it leaves', kind: 'list', rows: FACT_WRITES },
  ],
  blank: () => ({ conditions: [CONDITIONS.blank([])] }),
  title: (row, name) => rowsOf(row.conditions).map((condition) => conditionText(condition, name)).join(' and ') || 'New way',
  add: 'Add another way (a branch)',
};

const STEPS: PlayRows = {
  fields: [
    { key: 'summary', label: 'What the hero is told', kind: 'textarea' },
    { key: 'ways', label: 'Done by any one of', kind: 'list', rows: WAYS },
    { key: 'id', label: 'Step id', kind: 'text' },
  ],
  blank: (siblings) => ({ id: nextId('step', siblings, 'id'), summary: '', ways: [WAYS.blank([])] }),
  title: (row) => text(row.summary, 'New step'),
  add: 'Add step',
};

const QUESTS: PlayRows = {
  fields: [
    { key: 'id', label: 'Quest', kind: 'ref', refs: ['quests'] },
    { key: 'giver_id', label: 'Given by', kind: 'ref', refs: ['people'], optional: 'No one in particular' },
    { key: 'deadline_hours', label: 'Deadline in hours (blank: none)', kind: 'number', min: 1, max: 1440, nullable: true },
    { key: 'steps', label: 'Steps, in order', kind: 'list', rows: STEPS },
    { key: 'sets', label: 'Facts its completion leaves (an ending)', kind: 'list', rows: FACT_WRITES },
    { key: 'requires', label: 'Offered only while these facts hold', kind: 'facts' },
    { key: 'forbids', label: 'Never offered while these hold', kind: 'facts' },
  ],
  blank: () => ({ id: '', giver_id: '', deadline_hours: null, steps: [], sets: [], requires: {}, forbids: {} }),
  title: (row, name) => name(row.id),
  add: 'Add quest',
};

const EFFECT_KINDS: Array<[string, string]> = [
  ['price', 'Prices move'], ['waive', 'An offer given free once'], ['closes', 'A seller stops trading'],
  ['place', 'A line added to a place'], ['whereabouts', 'A person keeps to one place, or is gone'],
  ['standing', 'A group’s standing moves'], ['quest', 'A quest opens or closes'],
];

/** What the world's facts change (EV-1), one effect a row; the form keeps the effect's kind beside its fields. */
const FACT_EFFECTS: PlayRows = {
  fields: [
    { key: 'when', label: 'While these facts hold', kind: 'facts' },
    { key: 'effect', label: 'Effect', kind: 'select', options: EFFECT_KINDS },
    { key: 'provider', label: 'Seller (price, free offer, closes)', kind: 'ref', refs: ['people'], optional: 'None' },
    { key: 'region', label: 'Region (price)', kind: 'ref', refs: ['regions'], optional: 'None' },
    { key: 'percent', label: 'Percent (price)', kind: 'number', min: -90, max: 500 },
    { key: 'offer', label: 'Offer key (free offer)', kind: 'text' },
    { key: 'location', label: 'Place (a line, whereabouts)', kind: 'ref', refs: ['places'], optional: 'None' },
    { key: 'line', label: 'The line (place)', kind: 'textarea' },
    { key: 'npc', label: 'Person (whereabouts)', kind: 'ref', refs: ['people'], optional: 'None' },
    { key: 'activity', label: 'Doing (whereabouts)', kind: 'text' },
    { key: 'group', label: 'Group (standing)', kind: 'text' },
    { key: 'delta', label: 'By (standing)', kind: 'number', min: -100, max: 100 },
    { key: 'opens', label: 'Opens quest', kind: 'ref', refs: ['quests'], optional: 'None' },
    { key: 'closes_quest', label: 'Closes quest', kind: 'ref', refs: ['quests'], optional: 'None' },
    { key: 'told', label: 'Told when it comes to hold', kind: 'textarea' },
  ],
  blank: () => ({ when: {}, effect: 'place', location: '', line: '', told: '' }),
  title: (row) => `${EFFECT_KINDS.find(([kind]) => kind === row.effect)?.[1] ?? 'An effect'} · ${factsLabel(row.when)}`,
  add: 'Add effect',
};

function factsLabel(value: unknown): string {
  const entries = value && typeof value === 'object' ? Object.entries(value as Record<string, unknown>) : [];
  return entries.length ? entries.map(([fact, held]) => `${fact}=${String(held)}`).join(', ') : 'always';
}

const EFFECT_FIELDS: Record<string, string[]> = {
  price: ['provider', 'region', 'percent'], waive: ['provider', 'offer'], closes: ['provider'],
  place: ['location', 'line'], whereabouts: ['npc', 'location', 'activity'], standing: ['group', 'delta'],
  quest: ['opens', 'closes_quest'],
};

/** A stored fact effect (``{when, <kind>: {...}, told}``) as the form's flat row, and back. */
export function effectRow(stored: PlayRow): PlayRow {
  const effect = Object.keys(EFFECT_FIELDS).find((kind) => stored[kind] && typeof stored[kind] === 'object') ?? 'place';
  const fields = { ...(stored[effect] as Record<string, unknown>) };
  if (effect === 'quest' && 'closes' in fields) {
    fields.closes_quest = fields.closes;
    delete fields.closes;
  }
  return { when: stored.when ?? {}, effect, told: stored.told ?? '', ...fields };
}

export function storedEffect(row: PlayRow): PlayRow {
  const effect = String(row.effect ?? 'place');
  const fields: Record<string, unknown> = {};
  for (const key of EFFECT_FIELDS[effect] ?? []) {
    const value = row[key];
    if (value === '' || value === null || value === undefined) continue;
    fields[key === 'closes_quest' ? 'closes' : key] = value;
  }
  return { when: row.when ?? {}, [effect]: fields, told: row.told ?? '' };
}

function rowsOf(value: unknown): PlayRow[] {
  return Array.isArray(value) ? value as PlayRow[] : [];
}

export const PLAY_SECTIONS: PlaySection[] = [
  {
    id: 'currency', label: 'Money', summary: 'What the world calls its money: one to three coins, the smallest worth 1. Empty: gold, silver and copper.',
    rows: COINS,
    read: (draft) => rowsOf((draft.economy as { currency?: { units?: unknown } } | undefined)?.currency?.units),
    write: (draft, rows) => {
      const { currency: _dropped, ...economy } = (draft.economy ?? {}) as Record<string, unknown>;
      void _dropped;
      return { ...draft, economy: (rows.length ? { ...economy, currency: { units: rows } } : economy) as never };
    },
  },
  {
    id: 'economy', label: 'Economy', summary: 'Who sells what, at what price and stock, and what they buy back.',
    rows: PROVIDERS,
    read: (draft) => rowsOf(draft.economy?.providers),
    write: (draft, rows) => ({ ...draft, economy: { ...draft.economy, providers: rows as never } }),
  },
  {
    id: 'routines', label: 'Routines', summary: 'Where each person is through the day, and what they are after.',
    rows: ROUTINES,
    read: (draft) => rowsOf(draft.routines),
    write: (draft, rows) => ({ ...draft, routines: rows as never }),
  },
  {
    id: 'knowledge', label: 'Knowledge', summary: 'What each person knows, and on what terms they tell it.',
    rows: KNOWLEDGE,
    read: (draft) => rowsOf(draft.knowledge),
    write: (draft, rows) => ({ ...draft, knowledge: rows as never }),
  },
  {
    id: 'pressures', label: 'Pressures', summary: 'The forces the world’s clock moves, and what eases or worsens them.',
    rows: PRESSURES,
    read: (draft) => rowsOf(draft.pressures),
    write: (draft, rows) => ({ ...draft, pressures: rows as never }),
  },
  {
    id: 'bestiary', label: 'Bestiary', summary: 'How the world’s creatures fight, and what they drop.',
    rows: BESTIARY,
    read: (draft) => rowsOf(draft.bestiary),
    write: (draft, rows) => ({ ...draft, bestiary: rows as never }),
  },
  {
    id: 'quests', label: 'Quests', summary: 'What each quest takes, step by step, and where it branches; a quest left out is done by reaching its places.',
    rows: QUESTS,
    read: (draft) => rowsOf(draft.quests),
    write: (draft, rows) => ({ ...draft, quests: rows as never }),
  },
  {
    id: 'brokers', label: 'Brokers', summary: 'Who hands out paid work: a guild, a fixer, a notice board. Empty: the world\u2019s genre gives one at launch.',
    rows: BROKERS,
    read: (draft) => rowsOf((draft as Record<string, unknown>).brokers),
    write: (draft, rows) => ({ ...draft, brokers: rows as never }),
  },
  {
    id: 'word', label: 'Word', summary: 'What the world\u2019s people call fame and the hero\u2019s traits, its crier, and how fast its news travels. Empty: the era\u2019s words.',
    rows: WORD_ROWS,
    read: readWord,
    write: writeWord,
  },
  {
    id: 'fact_effects', label: 'Consequences', summary: 'What the world’s facts change: prices, places, people, standing and quests (EV-1).',
    rows: FACT_EFFECTS,
    read: (draft) => rowsOf((draft as Record<string, unknown>).fact_effects).map(effectRow),
    write: (draft, rows) => ({ ...draft, fact_effects: rows.map(storedEffect) as never }),
  },
];

const WARD_WRONG: Record<string, string> = {
  id: 'has no id, or another ward’s', job: 'does none of the jobs a ward can do (bars, sees, holds)',
  source: 'is made by no source of powers the game knows', strength: 'has a strength outside 10 to 22',
  owner: 'sees for nobody, or names an owner the world does not have', from: 'bars the road from a place the world does not have',
  holds: 'does not say what it holds', secret: 'holds a person’s secret, which is theirs alone to tell',
  key: 'names a key the world does not have', copy: 'names a copy the world does not have', person: 'names a person the world does not have',
};

/** A finding about a ward: its own id may hold colons, and what is wrong comes last. */
function describeWard(finding: string): string {
  const [code, ...parts] = finding.split(':');
  if (code !== 'play_section_bad_ward') return `The ward ${parts.join(':')} bars or holds something no one gets at another way (a note: it can be published)`;
  const why = parts.pop() ?? '';
  return `The ward ${parts.join(':')} ${WARD_WRONG[why] ?? 'is not written well'}`;
}

/** What a release finding means, for the author: ``play_section_unknown_person:routines:npc:x`` and the like. */
export function describeFinding(finding: string, name: NameOf): string {
  const [code, section, ...rest] = finding.split(':');
  const subject = rest.join(':');
  const what: Record<string, string> = {
    play_section_unknown_person: 'names a person the world does not have',
    play_section_unknown_place: 'names a place the world does not have',
    play_section_unknown_item: 'names an item the world does not have',
    play_section_unknown_creature: 'names a creature the world does not have',
    play_section_unknown_lever: 'is pulled by something the world does not have',
    play_section_unknown_quest: 'names a quest the world does not have',
    play_section_unknown_check: 'asks a check the game does not have',
    play_section_unknown_target: 'names a target the world does not have',
    play_section_unknown_group: 'names a group the world does not have',
    play_section_unknown_use: 'has a thing to use whose effect the game does not know',
    play_section_no_price: 'has a weapon or a thing to use that names no price in points',
    play_section_bad_price: 'has a price in points outside 2 to 8',
    play_section_turn_over_band: 'has a creature whose worst whole turn does more than its level allows',
    play_section_power_too_strong: 'has a creature whose power does more than three times what its level allows',
    play_section_power_too_weak_to_prepare: 'has a creature that prepares a power that does less than twice what its level allows',
    play_section_unknown_source: 'names a source of powers the world’s ability tree does not have (a note: it can be published)',
    play_section_unknown_power: 'teaches a power the world’s ability tree does not have (a note: it can be published)',
    play_section_nobody_teaches: 'has a power that has to be found, and nobody teaches it or sells a writing of it; the nearest stall sells a plain one (a note: it can be published)',
    play_section_path_cannot_touch: 'has a path whose powers can’t touch some of the world’s creatures (a note: it can be published)',
    play_section_unknown_harm: 'has a creature whose power does a kind of harm the world’s ability tree does not name (a note: it can be published)',
    play_section_bad_ammunition: 'has a type of ammunition whose details are wrong',
    play_section_bad_holds: 'has a weapon that holds fewer than 0 or more than 40 shots',
    play_section_bad_reload: 'has a weapon whose price to reload is outside 2 to 8',
    play_section_unknown_ammunition: 'has a weapon, shots or a creature of a type of ammunition the world does not have',
    play_section_unknown_reward: 'gives a reward the world does not have',
    play_section_shoots_by_name: 'has a weapon that shoots by its name only, so it uses no ammunition (a note: it can be published)',
    play_section_no_one_sells_a_shooter: 'has an ability that needs a weapon that shoots, which no one sells; stalls sell a plain bow (a note: it can be published)',
    play_section_broker_not_member: 'is kept by someone who does not answer for its group',
  };
  if (code === 'play_section_bad_ward' || code === 'play_section_ward_no_other_way') return describeWard(finding);
  const label = section ? section.charAt(0).toUpperCase() + section.slice(1).replace(/\..*$/, '') : 'A section';
  if (what[code]) return `${label} ${what[code]}: ${name(subject)}`;
  return finding.replace(/^play_section_invalid:/, 'Not valid: ');
}
