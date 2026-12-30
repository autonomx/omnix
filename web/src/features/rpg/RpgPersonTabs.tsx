import { useEffect, useRef, type KeyboardEvent, type ReactNode } from 'react';
import { PersonBadge } from './figures/PersonBadge';
import type { RpgPartyMemberPreview } from './rpgUiTypes';
import './RpgPersonTabs.css';

interface RpgPersonTabsProps {
  /** The panel of the person chosen: theirs, or the hero's. */
  children: ReactNode;
  members: RpgPartyMemberPreview[];
  onPick: (npcId: string) => void;
  /** The companion chosen; '' for the hero. */
  person: string;
}

const keyOf = (npcId: string) => npcId || 'you';

/** The companion chosen, while they are of the party; one who has left gives the panel back to the hero. */
export function companionChosen(members: RpgPartyMemberPreview[], person: string): RpgPartyMemberPreview | undefined {
  return person ? members.find((member) => member.npcId === person && member.companion) : undefined;
}

/** A row of names over the Inventory and Character panels: You, then each companion. With no companions there is no row. */
export function RpgPersonTabs({ children, members, onPick, person }: RpgPersonTabsProps) {
  const buttons = useRef<Record<string, HTMLButtonElement | null>>({});
  const companions = members.filter((member) => member.npcId && member.companion);
  const shown = companions.length > 0;
  const people = [{ id: '', name: 'You', look: undefined as RpgPartyMemberPreview['look'] },
    ...companions.map((member) => ({ id: member.npcId ?? '', name: member.name, look: member.look }))];
  const chosen = people.some((one) => one.id === person) ? person : '';

  useEffect(() => {
    // Whoever is chosen is in sight, in a row longer than the panel is wide.
    buttons.current[keyOf(chosen)]?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
  }, [chosen, shown]);
  if (!shown) return <>{children}</>;

  const move = (event: KeyboardEvent, at: number) => {
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: people.length - 1 }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    const next = people[(to + people.length) % people.length];
    onPick(next.id);
    buttons.current[keyOf(next.id)]?.focus();
  };

  return (
    <>
      <div aria-label="Whose" className="rpg-tabs rpg-person-tabs" role="tablist">
        {people.map((one, at) => (
          <button
            aria-controls="rpg-person-panel"
            aria-selected={one.id === chosen}
            className={one.id === chosen ? 'active' : undefined}
            id={`rpg-person-tab-${keyOf(one.id)}`}
            key={one.id}
            onClick={() => onPick(one.id)}
            onKeyDown={(event) => move(event, at)}
            ref={(button) => { buttons.current[keyOf(one.id)] = button; }}
            role="tab"
            tabIndex={one.id === chosen ? 0 : -1}
            type="button"
          >
            {one.look ? <PersonBadge look={one.look} seed={one.id} /> : null}
            {one.name}
          </button>
        ))}
      </div>
      <div aria-labelledby={`rpg-person-tab-${keyOf(chosen)}`} className="rpg-person-panel" id="rpg-person-panel" role="tabpanel">
        {children}
      </div>
    </>
  );
}
