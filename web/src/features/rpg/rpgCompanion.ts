import { itemLookOf, type ItemLook } from './figures/ItemIcon';
import { gearTotals, itemCard } from './rpgItemCard';
import { firstNumber, firstString, recordsOf, recordValue, textsOf } from './rpgUiRecords';
import type { RpgGearTotal, RpgItemCard } from './rpgUiTypes';

/** The three places a companion can hold something in, in the order their pack shows them (party.md, 5). */
export type RpgCompanionSlot = 'weapon' | 'armour' | 'trinket';

/** A thing in a companion's hands or pack, or in the hero's for them: its card is read at their level, not the hero's. */
export interface RpgCompanionThing {
  slot: RpgCompanionSlot;
  name: string;
  itemId?: string;
  card?: RpgItemCard;
  look?: ItemLook;
  /** The hero's own, lent: it can be taken back. */
  lent?: boolean;
}

export interface RpgCompanionPlace {
  slot: RpgCompanionSlot;
  /** What is there; nothing when the place is empty. */
  thing?: RpgCompanionThing;
}

/** Something of the hero's that fits one of their places, and what it would change in their hands. */
export interface RpgCompanionOffer extends RpgCompanionThing {
  change: string;
  better: boolean;
}

/** A companion who isn't with the hero: how they were when the two parted, and that the hero knows no more. */
export interface RpgCompanionAway {
  /** Where they are, as far as the hero knows ("Waiting at the mill"). */
  where?: string;
  seen?: { when: string; lines: string[]; gear: Array<{ name: string; lent: boolean }> };
  /** "You don't know how she is now." */
  now: string;
}

/** A companion's own sheet, whole as the server made it: the browser adds nothing up (after-hollowmere-plan.md, 8). */
export interface RpgCompanionSheet {
  level?: number;
  /** What they are here for, as far as the hero knows. */
  purpose?: string;
  fights: RpgGearTotal[];
  checks: RpgGearTotal[];
  /** Why they are no help with checks yet, or that they are no help with any. */
  checksNote?: string;
  picks: Array<{ level: number; gives: string }>;
  /** The level at which they next learn something; none when there is no more to come. */
  nextPick?: number;
  places: RpgCompanionPlace[];
  spare: RpgCompanionThing[];
  fromPack: RpgCompanionOffer[];
  /** False while something forbids handing things over (a fight): the tab reads, and offers nothing. */
  canChange: boolean;
  /** Why nothing changes hands now. */
  closed?: string;
  away?: RpgCompanionAway;
}

type Row = Record<string, unknown>;
const SLOTS: RpgCompanionSlot[] = ['weapon', 'armour', 'trinket'];

function thingOf(row: Row): RpgCompanionThing | undefined {
  const name = firstString(row.name);
  const slot = SLOTS.find((one) => one === row.slot);
  if (!name || !slot) return undefined;
  const itemId = firstString(row.item_id);
  const card = itemCard(row.card);
  const look = itemLookOf(row.look);
  return {
    slot, name, ...(itemId ? { itemId } : {}), ...(card ? { card } : {}), ...(look ? { look } : {}),
    ...(row.lent === true ? { lent: true } : {}),
  };
}

function awayOf(value: unknown): RpgCompanionAway | undefined {
  const row = recordValue(value);
  const now = firstString(row?.now);
  if (!row || !now) return undefined;
  const seen = recordValue(row.seen);
  const when = firstString(seen?.when);
  const where = firstString(row.where);
  return {
    now, ...(where ? { where } : {}),
    ...(seen && when ? { seen: {
      when, lines: textsOf(seen.lines),
      gear: recordsOf(seen.gear).map((worn) => ({ name: firstString(worn.name) ?? '', lent: worn.lent === true })).filter((worn) => worn.name),
    } } : {}),
  };
}

/** The sheet of a party row; none from a server that sends none. */
export function partyCompanion(record: Row): { companion?: RpgCompanionSheet } {
  const row = recordValue(record.companion);
  if (!row) return {};
  const level = firstNumber(row.level);
  const purpose = firstString(row.purpose);
  const closed = firstString(row.closed);
  const checksNote = firstString(row.checks_note);
  const nextPick = firstNumber(row.next_pick);
  const away = awayOf(row.away);
  return { companion: {
    ...(level !== undefined ? { level } : {}), ...(purpose ? { purpose } : {}),
    fights: gearTotals(row.fights), checks: gearTotals(row.checks), ...(checksNote ? { checksNote } : {}),
    picks: recordsOf(row.picks).flatMap((pick) => {
      const at = firstNumber(pick.level);
      const gives = firstString(pick.gives);
      return at !== undefined && gives ? [{ level: at, gives }] : [];
    }),
    ...(nextPick !== undefined ? { nextPick } : {}),
    places: recordsOf(row.places).flatMap((place) => {
      const slot = SLOTS.find((one) => one === place.slot);
      const thing = thingOf(place);
      return slot ? [{ slot, ...(thing ? { thing } : {}) }] : [];
    }),
    spare: recordsOf(row.spare).flatMap((thing) => thingOf(thing) ?? []),
    fromPack: recordsOf(row.from_pack).flatMap((offer) => {
      const thing = thingOf(offer);
      return thing ? [{ ...thing, change: firstString(offer.change) ?? '', better: offer.better === true }] : [];
    }),
    canChange: row.can_change === true,
    ...(closed ? { closed } : {}),
    ...(away ? { away } : {}),
  } };
}
