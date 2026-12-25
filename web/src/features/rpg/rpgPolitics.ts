import { firstArray, firstNumber, firstString, recordValue } from './rpgUiRecords';

/** Who governs where the hero stands (docs/rpg/design/politics.md, section 21). */
export interface RpgPolityCardPreview {
  sovereign: string;
  form?: string;
  /** Legitimacy in the polity's own word ("mandate", "the mandate of heaven") and its tier. */
  legitimacy?: { word: string; tier: string };
  /** Each office, by title; the holder's name only when the hero has met them. */
  holders: Array<{ office: string; name?: string; vacant?: boolean; regent?: string }>;
  /** Authorities here that are not the sovereign's: law, market, customs, an occupier. */
  differs: Array<{ authority: string; holder: string }>;
  relations: Array<{ with: string; state: string }>;
  /** Its policies in force here, as the policy and its setting. */
  policies: Array<{ policy: string; value: string }>;
  vassalages: Array<{ liege: string; vassal: string }>;
  wars: string[];
  sitting?: { day: number; matter?: string; proposals: string[] };
}

/** A polity the hero rules: its matter, its blocs' public stances, its money, forces and standing orders. */
export interface RpgCourtCardPreview {
  polity: string;
  office: string;
  treasury: number;
  due: number;
  dueTotal: number;
  forces: Array<{ strength: number; at: string; orders: string; commanded?: boolean }>;
  orders: Array<{ issue: string; proposal: string }>;
  matter?: { issue: string; sitting: number; proposals: string[]; blocs: Array<{ name: string; stance: string }>; chosen?: string };
}

/** An office the hero holds: its duties, what it lets them do and its pay, kept apart. */
export interface RpgPostPreview {
  office: string;
  polity: string;
  duties: string;
  lets: string;
  pay: string;
}

export interface RpgWarCardPreview {
  sides: [string, string];
  aim: string;
  score: [number, number];
  forces: Array<{ side: string; strength: number; at: string }>;
  sieges: string[];
  occupied: string[];
  captives: Array<{ name: string; heldBy: string }>;
}

export interface RpgPoliticsPreview {
  here?: RpgPolityCardPreview;
  posts: RpgPostPreview[];
  courts: RpgCourtCardPreview[];
  wars: RpgWarCardPreview[];
  /** Proclamations and battle tellings the hero heard, newest first (politics.md, section 24). */
  heard: string[];
}

const text = (value: unknown): string => firstString(value) ?? '';
const count = (value: unknown): number => firstNumber(value) ?? 0;
const texts = (value: unknown): string[] => firstArray(value).map(text).filter(Boolean);
const records = (value: unknown): Record<string, unknown>[] =>
  firstArray(value).flatMap((row) => (recordValue(row) ? [recordValue(row) as Record<string, unknown>] : []));

function polityCard(value: unknown): RpgPolityCardPreview | undefined {
  const card = recordValue(value);
  if (!card || !text(card.sovereign)) return undefined;
  const legitimacy = recordValue(card.legitimacy);
  const sitting = recordValue(card.sitting);
  return {
    sovereign: text(card.sovereign),
    ...(text(card.form) ? { form: text(card.form) } : {}),
    ...(legitimacy ? { legitimacy: { word: text(legitimacy.word), tier: text(legitimacy.tier) } } : {}),
    holders: records(card.holders).map((row) => ({
      office: text(row.office), ...(text(row.name) ? { name: text(row.name) } : {}), ...(row.vacant === true ? { vacant: true } : {}),
      ...(text(row.regent) ? { regent: text(row.regent) } : {}),
    })),
    differs: records(card.differs).map((row) => ({ authority: text(row.authority), holder: text(row.holder) })),
    relations: records(card.relations).map((row) => ({ with: text(row.with), state: text(row.state) })),
    policies: Object.entries(recordValue(card.policies) ?? {}).flatMap(([policy, value]) =>
      typeof value === 'string' || typeof value === 'number' ? [{ policy, value: String(value) }] : []),
    vassalages: records(card.vassalages).map((row) => ({ liege: text(row.liege), vassal: text(row.vassal) })),
    wars: texts(card.wars),
    ...(sitting ? { sitting: { day: count(sitting.day), ...(text(sitting.matter) ? { matter: text(sitting.matter) } : {}), proposals: texts(sitting.proposals) } } : {}),
  };
}

function courtCard(card: Record<string, unknown>): RpgCourtCardPreview {
  const matter = recordValue(card.matter);
  const orders = recordValue(card.orders) ?? {};
  return {
    polity: text(card.polity),
    office: text(card.office),
    treasury: count(card.treasury),
    due: count(card.due),
    dueTotal: count(card.due_total),
    forces: records(card.forces).map((row) => ({
      strength: count(row.strength), at: text(row.at), orders: text(row.orders), ...(row.commanded === true ? { commanded: true } : {}),
    })),
    orders: Object.entries(orders).map(([issue, proposal]) => ({ issue, proposal: text(proposal) })),
    ...(matter ? {
      matter: {
        issue: text(matter.issue),
        sitting: count(matter.sitting),
        proposals: texts(matter.proposals),
        blocs: records(matter.blocs).map((row) => ({ name: text(row.name), stance: text(row.stance) })),
        ...(text(matter.chosen) ? { chosen: text(matter.chosen) } : {}),
      },
    } : {}),
  };
}

function warCard(card: Record<string, unknown>): RpgWarCardPreview {
  const [a = '', b = ''] = texts(card.sides);
  const [scoreA = 0, scoreB = 0] = firstArray(card.score).map(count);
  return {
    sides: [a, b],
    aim: text(card.aim),
    score: [scoreA, scoreB],
    forces: records(card.forces).map((row) => ({ side: text(row.side), strength: count(row.strength), at: text(row.at) })),
    sieges: texts(card.sieges),
    occupied: texts(card.occupied),
    captives: records(card.captives).map((row) => ({ name: text(row.name), heldBy: text(row.held_by) })),
  };
}

/** The campaign view's ``politics`` block as the World panel shows it; undefined in a world that keeps none. */
export function buildPolitics(session: Record<string, unknown> | undefined): RpgPoliticsPreview | undefined {
  const politics = recordValue(session?.politics);
  if (!politics) return undefined;
  const here = polityCard(politics.here);
  const posts = records(politics.posts).map((row) => ({
    office: text(row.office), polity: text(row.polity), duties: text(row.duties), lets: text(row.lets), pay: text(row.pay),
  }));
  const courts = records(politics.courts).map(courtCard);
  const wars = records(politics.wars).map(warCard);
  const heard = texts(politics.heard);
  return here || posts.length || courts.length || wars.length || heard.length
    ? { ...(here ? { here } : {}), posts, courts, wars, heard } : undefined;
}
