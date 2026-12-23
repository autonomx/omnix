import { firstString, recordValue } from './rpgUiRecords';

/** The work open on the place the hero is in, in words: what is done, how far it is, what it waits for, who pays. */
export interface RpgPlaceWorkPreview {
  what: string;
  far: string;
  waits?: string;
  pays: string;
}

/** How the place the hero is in stands, when it isn't sound or is being worked on (building-and-places.md, 14). */
export interface RpgPlaceStatePreview {
  /** "" in a sound place that is being worked on. */
  condition: string;
  /** "Damaged", "Out of use" or "In ruins". */
  label: string;
  line: string;
  since: string;
  why?: string;
  work?: RpgPlaceWorkPreview;
}

/** The campaign view's ``place_state``; undefined in a place that is as it should be. */
export function buildPlaceState(session: Record<string, unknown> | undefined): RpgPlaceStatePreview | undefined {
  const row = recordValue(session?.place_state);
  const label = firstString(row?.label);
  const work = buildWork(recordValue(row?.work));
  if (!row || (!label && !work)) return undefined;
  return {
    condition: firstString(row.condition) ?? '',
    label: label ?? '',
    line: firstString(row.line) ?? '',
    since: firstString(row.since) ?? '',
    why: firstString(row.why) || undefined,
    work,
  };
}

function buildWork(row: Record<string, unknown> | undefined): RpgPlaceWorkPreview | undefined {
  const what = firstString(row?.what);
  if (!row || !what) return undefined;
  return {
    what,
    far: firstString(row.far) ?? '',
    waits: firstString(row.waits) || undefined,
    pays: firstString(row.pays) ?? '',
  };
}

/** What a player can press for a work: its label, the line the log keeps and the reading it plays as a turn. */
export interface RpgBuildOfferPreview {
  label: string;
  command: string;
  card?: Record<string, unknown>;
}

/** A work to be done where the hero is (building-and-places.md, 6.6 and 14). */
export interface RpgWorkHerePreview {
  id: string;
  name: string;
  far: string;
  pays: string;
  waits?: string;
  /** The coin and the goods it still lacks, in words. */
  coin?: string;
  goods?: string;
  offers: RpgBuildOfferPreview[];
}

/** The campaign view's ``works_here``. */
export function buildWorksHere(session: Record<string, unknown> | undefined): RpgWorkHerePreview[] {
  return records(session?.works_here).flatMap((row) => {
    const id = firstString(row.id);
    const name = firstString(row.name);
    if (!id || !name) return [];
    return [{
      id, name, far: firstString(row.far) ?? '', pays: firstString(row.pays) ?? '',
      waits: firstString(row.waits) || undefined, coin: firstString(row.coin) || undefined,
      goods: firstString(row.goods) || undefined, offers: buildOffers(row.offers),
    }];
  });
}

export function buildOffers(value: unknown): RpgBuildOfferPreview[] {
  return records(value).flatMap((row) => {
    const label = firstString(row.label);
    const command = firstString(row.command);
    return label && command ? [{ label, command, card: recordValue(row.card) }] : [];
  });
}

function records(value: unknown): Record<string, unknown>[] {
  return (Array.isArray(value) ? value : []).flatMap((row) => {
    const record = recordValue(row);
    return record ? [record] : [];
  });
}
