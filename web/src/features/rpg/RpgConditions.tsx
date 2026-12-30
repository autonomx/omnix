import type { RpgConditionPreview } from './rpgUiTypes';
import './RpgPlayerRail.css';

/** What hurts or ails someone, a grave illness first and said plainly (disease-and-medicine.md, 9). */
export function Conditions({ of, rows }: { of: string; rows?: RpgConditionPreview[] }) {
  if (!rows?.length) return null;
  const says = (row: RpgConditionPreview) => Boolean(row.grave) && /gravely ill/i.test(row.label);
  const grave = rows.some((row) => row.grave) && !rows.some(says); // said once: the label may say it itself
  return (
    <span className="rpg-conditions" role="group" aria-label={`What ails ${of}`}>
      {grave ? <strong className="rpg-conditions-grave">Gravely ill</strong> : null}
      {rows.map((row, index) => (says(row)
        ? <strong className="rpg-conditions-grave" key={`${index}-${row.label}`}>{row.label}</strong>
        : <span key={`${index}-${row.label}`}>{row.label}</span>))}
    </span>
  );
}
