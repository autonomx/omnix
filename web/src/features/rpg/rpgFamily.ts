import { firstArray, firstString, recordValue } from './rpgUiRecords';

/** The hero's household and the family acts open now (docs/rpg/design/family.md, sections 12 and 17). */
export interface RpgFamilyCardPreview {
  home?: { place: string; keeper?: string };
  children: Array<{ name: string; stage: string; care?: string; unnamed?: boolean }>;
  /** The hero's own kin, by branch, the hero's own and those met. */
  tree: Partial<Record<'parents' | 'siblings' | 'partner' | 'children', string[]>>;
  bond?: string;
  carers: string[];
  requests: string[];
  feuds: string[];
  /** Each a label and the command it sends. */
  acts: Array<{ label: string; command: string }>;
}

const text = (value: unknown): string => firstString(value) ?? '';
const texts = (value: unknown): string[] => firstArray(value).map(text).filter(Boolean);
const records = (value: unknown): Record<string, unknown>[] =>
  firstArray(value).flatMap((row) => (recordValue(row) ? [recordValue(row) as Record<string, unknown>] : []));

/** The campaign view's ``family_card`` as the World panel shows it; undefined for a hero with no household or kin. */
export function buildFamilyCard(session: Record<string, unknown> | undefined): RpgFamilyCardPreview | undefined {
  const card = recordValue(session?.family_card);
  if (!card) return undefined;
  const home = recordValue(card.home);
  const tree = recordValue(card.tree) ?? {};
  const branches = (['parents', 'siblings', 'partner', 'children'] as const)
    .flatMap((branch) => (texts(tree[branch]).length ? [[branch, texts(tree[branch])] as const] : []));
  return {
    ...(home ? { home: { place: text(home.place), ...(text(home.keeper) ? { keeper: text(home.keeper) } : {}) } } : {}),
    children: records(card.children).map((row) => ({
      name: text(row.name), stage: text(row.stage), ...(text(row.care) ? { care: text(row.care) } : {}),
      ...(row.unnamed === true ? { unnamed: true } : {}),
    })),
    tree: Object.fromEntries(branches),
    ...(text(card.bond) ? { bond: text(card.bond) } : {}),
    carers: texts(card.carers),
    requests: texts(card.requests),
    feuds: texts(card.feuds),
    acts: records(card.acts).map((row) => ({ label: text(row.label), command: text(row.command) })).filter((row) => row.label && row.command),
  };
}
