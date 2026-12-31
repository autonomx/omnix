import type { ReactNode } from 'react';
import type { RpgLoadoutActionRequest } from './api/rpgSessionClient';
import { ItemCardRows } from './RpgItemPanel';
import { SlotFigure } from './RpgLoadoutPanels';
import type { RpgCompanionSheet, RpgCompanionSlot, RpgCompanionThing } from './rpgCompanion';
import { RpgCompanionAwayNote } from './RpgCompanionAway';
import type { RpgPartyMemberPreview } from './rpgUiTypes';
import './RpgCompanion.css';

type Apply = (request: RpgLoadoutActionRequest) => void;

const PLACES: Record<RpgCompanionSlot, { name: string; empty: string }> = {
  weapon: { name: 'Weapon', empty: 'Nothing in hand' },
  armour: { name: 'Armour', empty: 'No armour' },
  trinket: { name: 'Trinket', empty: 'Nothing worn' },
};

interface RpgCompanionPackProps {
  isApplying?: boolean;
  member: RpgPartyMemberPreview & { companion: RpgCompanionSheet };
  onApply?: Apply;
}

/** What a companion wears and holds, and what in the hero's pack would serve them (after-hollowmere-plan.md, 8). */
export function RpgCompanionPack({ isApplying = false, member, onApply }: RpgCompanionPackProps) {
  const { companion, name, npcId } = member;
  if (companion.away) {
    return (
      <section aria-label={`What ${name} carries`} className="rpg-card rpg-companion">
        <RpgCompanionAwayNote away={companion.away} withGear />
      </section>
    );
  }
  const send = companion.canChange && npcId && onApply ? onApply : undefined;
  return (
    <section aria-label={`What ${name} carries`} className="rpg-card rpg-companion">
      <Heading words="Worn and in hand" />
      <ul className="rpg-companion-things">
        {companion.places.map(({ slot, thing }) => (
          <li key={slot}>
            {thing ? (
              <Thing eyebrow={PLACES[slot].name} note={thing.lent ? 'yours, lent' : 'their own'} thing={thing}>
                {thing.lent && send ? (
                  <button
                    aria-label={`Take back ${thing.name}`}
                    className="rpg-secondary-button"
                    disabled={isApplying}
                    onClick={() => send({ action: 'take_back', item_name: thing.name, target: npcId })}
                    type="button"
                  >
                    Take back
                  </button>
                ) : null}
              </Thing>
            ) : (
              <div className="rpg-companion-empty"><p className="eyebrow">{PLACES[slot].name}</p><p>{PLACES[slot].empty}</p></div>
            )}
          </li>
        ))}
      </ul>
      {companion.spare.length ? (
        <>
          <Heading words="Their own, put by" />
          <ul className="rpg-companion-things">
            {companion.spare.map((thing, index) => (
              <li key={thing.itemId ?? `${index}-${thing.name}`}><Thing eyebrow={PLACES[thing.slot].name} note="their own" thing={thing} /></li>
            ))}
          </ul>
        </>
      ) : null}
      <Heading words="From your pack" />
      {companion.fromPack.length ? (
        <ul className="rpg-companion-things">
          {companion.fromPack.map((offer, index) => (
            <li key={offer.itemId ?? `${index}-${offer.name}`}>
              <Thing eyebrow={PLACES[offer.slot].name} note={offer.better ? 'better' : ''} thing={offer}>
                <p className="rpg-companion-change">{offer.change}</p>
                {send ? (
                  <button
                    aria-label={`Hand ${name} the ${offer.name}`}
                    className="rpg-secondary-button"
                    disabled={isApplying}
                    onClick={() => send({ action: 'hand', item_name: offer.name, target: npcId })}
                    type="button"
                  >
                    Hand over
                  </button>
                ) : null}
              </Thing>
            </li>
          ))}
        </ul>
      ) : <p className="rpg-companion-line">Nothing you carry fits them.</p>}
      {!companion.canChange && companion.closed ? <p className="rpg-companion-line">{companion.closed}</p> : null}
    </section>
  );
}

function Heading({ words }: { words: string }) {
  return <div className="rpg-section-heading"><p className="eyebrow">{words}</p></div>;
}

interface ThingProps {
  children?: ReactNode;
  eyebrow: string;
  note: string;
  thing: RpgCompanionThing;
}

function Thing({ children, eyebrow, note, thing }: ThingProps) {
  return (
    <article aria-label={thing.name} className="rpg-companion-thing">
      <span className="rpg-item-slot-icon" aria-hidden="true">{thing.look ? <SlotFigure look={thing.look} /> : null}</span>
      <div>
        <p className="eyebrow">{eyebrow}{note ? <span className="rpg-companion-note"> · {note}</span> : null}</p>
        <h4>{thing.name}</h4>
        {thing.card ? <dl><ItemCardRows card={thing.card} /></dl> : null}
        {children}
      </div>
    </article>
  );
}
