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
