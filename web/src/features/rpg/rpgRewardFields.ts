import type { RpgDraftedRewards, RpgPlaySectionsDraft } from './api/rpgWorldPlaySectionsClient';
import type { NameOf, PlayField, PlayRow, PlayRows } from './rpgPlaySectionFields';
import { text } from './rpgPlaySectionBasics';
import { asRecord, asRecords } from './rpgValues';

/**
 * What each of a quest's rewards is (docs/rpg/design/after-hollowmere-plan.md, 5), in the world editor: the lore says a
 * reward in words, and here each has a kind the game can pay. The rules: worlds/play_sections_rewards.py.
 */
const KINDS: Array<[string, string]> = [
  ['item', 'A thing'], ['coin', 'Coin'], ['experience', 'Experience'], ['standing', 'Someone’s regard, or a group’s'],
  ['right', 'A right: a price waived, a way let through'], ['knowledge', 'Something learned'],
  ['world', 'A change in the world'], ['story', 'Only said: nothing comes of it'],
];

/** The fields a reward says itself with; changing its kind drops what the new one doesn't have. */
const SAYS: Record<string, string[]> = {
  item: ['item', 'thing', 'quantity'], coin: ['copper'], experience: ['xp'], standing: ['group', 'person', 'by'],
  right: ['fact', 'item', 'thing'], knowledge: ['fact', 'entry'], world: ['fact'], story: [],
};
const ALL_SAID = [...new Set(Object.values(SAYS).flat())];

const says = (key: string) => (row: PlayRow) => (SAYS[String(row.kind)] ?? []).includes(key);

function ofKind(row: PlayRow, next: unknown): PlayRow {
  const kept = SAYS[String(next)] ?? [];
  return { ...Object.fromEntries(Object.entries(row).filter(([key]) => !ALL_SAID.includes(key) || kept.includes(key))), kind: next };
}

const THING: PlayField[] = [
  { key: 'id', label: 'Id (item:…)', kind: 'text' },
  { key: 'name', label: 'Name', kind: 'text' },
  { key: 'type', label: 'What it is (blade, coat, meal, remedy…)', kind: 'text' },
  { key: 'effect', label: 'What it does, in words', kind: 'textarea' },
  { key: 'use', label: 'What using it does (heal, cure:…, restore:…; blank: nothing)', kind: 'text' },
  { key: 'permit', label: 'The way it opens to whoever carries it', kind: 'text' },
];

export const PROMISES: PlayRows = {
  fields: [
    { key: 'line', label: 'The reward, as the quest’s lore says it', kind: 'text' },
    { key: 'kind', label: 'What it is', kind: 'select', options: KINDS, edit: ofKind },
    { key: 'item', label: 'A thing the world has', kind: 'ref', refs: ['items'], optional: 'None', shown: says('item') },
    { key: 'thing', label: 'New thing', kind: 'group', fields: THING, blank: () => ({ id: 'item:', name: '', type: '' }), none: 'No new thing',
      shown: (row) => says('thing')(row) && !row.item },
    { key: 'quantity', label: 'How many', kind: 'number', min: 1, max: 20, shown: says('quantity'), read: (row) => row.quantity ?? 1 },
    { key: 'copper', label: 'How much, in the smallest coin', kind: 'number', min: 1, shown: says('copper') },
    { key: 'xp', label: 'How much', kind: 'number', min: 1, shown: says('xp') },
    { key: 'group', label: 'Which group', kind: 'ref', refs: ['groups'], optional: 'None', shown: (row) => says('group')(row) && !row.person },
    { key: 'person', label: 'Or which person', kind: 'ref', refs: ['people'], optional: 'None', shown: (row) => says('person')(row) && !row.group },
    { key: 'by', label: 'By how much', kind: 'number', min: -50, max: 50, shown: says('by') },
    { key: 'fact', label: 'The fact it is (one the quest leaves)', kind: 'text', shown: (row) => says('fact')(row) && !row.item && !row.thing && !row.entry },
    { key: 'entry', label: 'Or who, what or where is heard of', kind: 'ref', refs: ['people', 'places', 'items', 'groups'], optional: 'None',
      shown: (row) => says('entry')(row) && !row.fact },
    { key: 'step', label: 'Only for one way of a step: the step’s id', kind: 'text', shown: (row) => !row.ending,
      edit: (row, next) => ({ ...row, step: next, way: next ? row.way ?? 0 : null }) },
    { key: 'way', label: '… and which way of it (1 is the first)', kind: 'number', min: 1, max: 8, shown: (row) => Boolean(row.step),
      read: (row) => Number(row.way ?? 0) + 1, edit: (row, next) => ({ ...row, way: Math.max(0, Number(next ?? 1) - 1) }) },
    { key: 'ending', label: 'Only for one ending: its id', kind: 'text', shown: (row) => !row.step },
  ],
  blank: () => ({ line: '', kind: 'story' }),
  title: (row, name) => `${text(row.line, 'New reward')} · ${promiseText(row, name)}`,
  add: 'Add reward',
};

/** What a reward is, in a few words. ``sets`` are the facts its quest sets, where they are known: a reward that is a
 * fact is then shown by what is told of it, not by the fact's id. */
export function promiseText(row: PlayRow, name: NameOf, sets?: PlayRow[]): string {
  const set = sets?.find((one) => one.fact === row.fact);
  const fact = text(set?.told, '') || (set ? 'what comes of it is below' : text(row.fact, 'a fact'));
  const kind = String(row.kind ?? '');
  const thing = text(asRecord(row.thing).name, '') || (row.item ? name(row.item) : '');
  const by = Number(row.by ?? 0);
  const said: Record<string, string> = {
    item: `${Number(row.quantity ?? 1) > 1 ? `${String(row.quantity)} × ` : ''}${thing || 'a thing'}`,
    coin: `${String(row.copper ?? 0)} in the smallest coin`,
    experience: `${String(row.xp ?? 0)} experience`,
    standing: `${name(row.person || row.group)} ${by < 0 ? by : `+${by}`}`,
    right: thing ? `a right: ${thing}` : `a right: ${fact}`,
    knowledge: `learned: ${row.entry ? name(row.entry) : fact}`,
    world: `the world changes: ${fact}`,
    story: 'only said',
  };
  return said[kind] ?? 'no kind yet';
}

const quests = (draft: RpgPlaySectionsDraft): PlayRow[] => asRecords(draft.quests);
const told = (line: unknown): string => String(line ?? '').split(/\s+/).filter(Boolean).join(' ').slice(0, 200).toLowerCase();
const REAL = (row: PlayRow): boolean => row.kind !== 'story' && row.kind !== 'experience';

const UNKINDED = 'play_section_unkinded_reward:quests:';
const NOTHING_REAL = 'play_section_nothing_real:quests:';

/** The quest a finding about its rewards is about, and the reward's line. Ids and lines both hold colons, so the
 * quest is told by its id among the world's. */
function rewardFinding(finding: string, questIds: string[]): [string, string] | null {
  const start = [UNKINDED, NOTHING_REAL].find((code) => finding.startsWith(code));
  if (!start) return null;
  const rest = finding.slice(start.length);
  const quest = questIds.filter((id) => rest === id || rest.startsWith(`${id}:`)).sort((one, other) => other.length - one.length)[0];
  return quest ? [quest, rest.slice(quest.length + 1)] : null;
}

/** The quests somebody still has to say something of, what the page's unsaved draft says already left out. */
export function questsToDraft(findings: string[], questIds: string[], draft: RpgPlaySectionsDraft): string[] {
  const promised = new Map(quests(draft).map((row) => [String(row.id), asRecords(row.promises)]));
  const left = findings.flatMap((finding) => {
    const found = rewardFinding(finding, questIds);
    if (!found) return [];
    const [quest, line] = found;
    const rows = promised.get(quest) ?? [];
    return (line ? rows.some((row) => told(row.line) === told(line)) : rows.some(REAL)) ? [] : [quest];
  });
  return [...new Set(left)];
}

/** The draft with what World Forge says a quest's rewards are: beside what the quest says already, whose lines stay. */
export function withRewards(draft: RpgPlaySectionsDraft, drafted: RpgDraftedRewards, blank: () => PlayRow): RpgPlaySectionsDraft {
  const rows = quests(draft);
  const held = rows.find((row) => row.id === drafted.quest_id) ?? { ...blank(), id: drafted.quest_id };
  const next = { ...held, promises: [...asRecords(held.promises), ...drafted.promises], sets: [...asRecords(held.sets), ...drafted.sets] };
  return { ...draft, quests: (rows.includes(held) ? rows.map((row) => (row === held ? next : row)) : [...rows, next]) as never,
    fact_effects: [...asRecords((draft as Record<string, unknown>).fact_effects), ...drafted.fact_effects] as never };
}

/** What a finding about a quest's rewards says, or nothing for any other. The server's sentence for a bad one is whole. */
export function describeReward(finding: string, name: NameOf): string {
  const bad = /^play_section_bad_promise:quests:(.+?): (.+)$/s.exec(finding);
  if (bad) return `${name(bad[1])}: ${bad[2]}`;
  if (finding.startsWith(NOTHING_REAL)) {
    return `${name(finding.slice(NOTHING_REAL.length))} gives nothing but words: say what one of its rewards is, or give it one`;
  }
  if (!finding.startsWith(UNKINDED)) return '';
  const rest = finding.slice(UNKINDED.length);
  // The quest's id is the longest start of the rest that the world has a name for.
  for (let at = rest.lastIndexOf(':'); at > 0; at = rest.lastIndexOf(':', at - 1)) {
    const id = rest.slice(0, at);
    if (name(id) !== id) return `${name(id)} promises “${rest.slice(at + 1)}”, and nobody has said what that is`;
  }
  return `A quest’s reward has no kind: ${rest}`;
}
