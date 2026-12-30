import { firstNumber, firstString, recordValue } from './rpgUiRecords';
import type { RpgGearTotal, RpgItemCard } from './rpgUiTypes';

function strings(value: unknown): string[] | undefined {
  const list = Array.isArray(value) ? value.filter((entry): entry is string => typeof entry === 'string') : [];
  return list.length ? list : undefined;
}

/** An item's card as the player view gives it (gear-and-items.md section 9); undefined when there is none. */
export function itemCard(value: unknown): RpgItemCard | undefined {
  const record = recordValue(value);
  const kind = firstString(record?.kind);
  if (!record || !kind) return undefined;
  const properties = (Array.isArray(record.properties) ? record.properties : []).flatMap((entry) => {
    const row = recordValue(entry);
    const name = firstString(row?.name);
    if (!row || !name) return [];
    const full = firstString(row.full);
    return [{ name, gives: firstString(row.gives) ?? '', ...(full ? { full } : {}) }];
  });
  const compared = recordValue(record.compare);
  const fullLevel = firstNumber(record.full_level);
  const card: RpgItemCard = { kind };
  const rarity = firstString(record.rarity);
  if (rarity) card.rarity = rarity;
  if (record.unique === true) card.unique = true;
  const now = strings(record.now);
  if (now) card.now = now;
  const full = strings(record.full);
  if (full && fullLevel !== undefined) Object.assign(card, { full, fullLevel });
  const handling = strings(record.handling);
  if (handling) card.handling = handling;
  if (properties.length) card.properties = properties;
  const material = firstString(record.material);
  if (material) card.material = material;
  const madeFor = firstString(record.made_for);
  if (madeFor) card.madeFor = madeFor;
  const use = firstString(record.use);
  if (use) card.use = use;
  const price = firstString(record.price);
  if (price) card.price = price;
  const ammunition = firstString(record.ammunition);
  if (ammunition) card.ammunition = ammunition;
  if (compared && firstString(compared.text)) {
    card.compare = { against: firstString(compared.against) ?? '', changes: strings(compared.changes) ?? [],
      text: firstString(compared.text) ?? '' };
  }
  return card;
}

/** A sheet's totals, each with where it comes from. */
export function gearTotals(value: unknown): RpgGearTotal[] {
  return (Array.isArray(value) ? value : []).flatMap((entry) => {
    const row = recordValue(entry);
    const label = firstString(row?.label);
    if (!row || !label) return [];
    const from = (Array.isArray(row.from) ? row.from : []).flatMap((source) => {
      const part = recordValue(source);
      const name = firstString(part?.name);
      return part && name ? [{ name, amount: firstString(part.amount) ?? '' }] : [];
    });
    const next = firstString(row.next);
    return [{ label, total: firstString(row.total) ?? '', from, ...(next ? { next } : {}) }];
  });
}
