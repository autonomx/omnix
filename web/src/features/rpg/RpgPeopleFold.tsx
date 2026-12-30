import { useState } from 'react';
import type { RpgPersonHerePreview } from './rpgUiTypes';
import './RpgPeopleFold.css';

/** How many of the people here a list shows before it folds the rest (after-hollowmere-plan.md, 7). */
export const PEOPLE_SHOWN = 8;

export interface RpgPeopleFoldState {
  /** Whom the list shows now: the first of them, or everyone the box finds. */
  shown: RpgPersonHerePreview[];
  /** How many are folded away when it is closed. */
  more: number;
  open: boolean;
  sought: string;
  setOpen: (open: boolean) => void;
  setSought: (sought: string) => void;
}

/** The people here with the rest folded away. The game sends them in the order that matters to the hero. Companions take
 * none of the places, and nobody with something for the hero, nor `keep` (whom the hero is talking to), is folded away. */
export function useRpgPeopleFold(people: RpgPersonHerePreview[], keep = ''): RpgPeopleFoldState {
  const [open, setOpen] = useState(false);
  const [sought, setSought] = useState('');
  const others = people.filter((person) => !person.companion);
  const lastForYou = others.reduce((last, person, index) => (person.forYou ? index : last), -1);
  const first = new Set(others.slice(0, Math.max(PEOPLE_SHOWN, lastForYou + 1)));
  const kept = people.filter((person) => person.companion || first.has(person) || (keep && person.id === keep));
  const more = people.length - kept.length;
  const words = sought.trim().toLocaleLowerCase();
  const found = words ? people.filter((person) => `${person.name}\n${person.trade ?? ''}`.toLocaleLowerCase().includes(words)) : people;
  return {
    shown: open && more ? found : kept, more, open: open && more > 0, sought, setSought,
    setOpen: (next) => { setOpen(next); setSought(''); },
  };
}

/** "and 17 more", which opens the rest with a box to find someone by name or trade. Nothing when nobody is folded. */
export function RpgPeopleMore({ fold, role }: { fold: RpgPeopleFoldState; role?: 'menuitem' }) {
  if (!fold.more) return null;
  return (
    <div className="rpg-people-more" role={role ? 'none' : undefined}>
      {fold.open ? (
        <input aria-label="Find someone here by name or trade" autoComplete="off" onChange={(event) => fold.setSought(event.target.value)}
          placeholder="Find by name or trade" type="search" value={fold.sought} />
      ) : null}
      {fold.open && !fold.shown.length ? <p role="status">Nobody here goes by that name or trade.</p> : null}
      <button aria-expanded={role ? undefined : fold.open} className="rpg-people-more-button" onClick={() => fold.setOpen(!fold.open)} role={role} type="button">
        {fold.open ? 'Show fewer' : `and ${fold.more} more`}
      </button>
    </div>
  );
}
