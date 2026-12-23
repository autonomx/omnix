import { firstString, recordValue } from './rpgUiRecords';

/** How the place the hero is in stands, when it isn't sound (docs/rpg/design/building-and-places.md, section 14). */
export interface RpgPlaceStatePreview {
  condition: string;
  /** "Damaged", "Out of use" or "In ruins". */
  label: string;
  line: string;
  since: string;
  why?: string;
}

/** The campaign view's ``place_state``; undefined in a place that is as it should be. */
export function buildPlaceState(session: Record<string, unknown> | undefined): RpgPlaceStatePreview | undefined {
  const row = recordValue(session?.place_state);
  const label = firstString(row?.label);
  if (!row || !label) return undefined;
  return {
    condition: firstString(row.condition) ?? '',
    label,
    line: firstString(row.line) ?? '',
    since: firstString(row.since) ?? '',
    why: firstString(row.why) || undefined,
  };
}
