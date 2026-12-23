import type { RpgBuildOfferPreview, RpgWorkHerePreview } from './rpgPlaces';

/** The work to be done where the hero is, beside the people here (building-and-places.md, 14): who pays for each, what
 * it still lacks, and its buttons, which play their reading as a turn. */
export function RpgWorksHere({ onCardAction, onSelectCommand, works }: {
  onCardAction?: (command: string, card: Record<string, unknown>) => void;
  onSelectCommand: (command: string) => void;
  works?: RpgWorkHerePreview[];
}) {
  if (!works?.length) return null;
  const play = ({ card, command }: RpgBuildOfferPreview) => (
    card && onCardAction ? onCardAction(command, card) : onSelectCommand(command));
  return (
    <section className="rpg-here-asks" aria-label="Work to be done here">
      <p className="eyebrow">Work to be done here</p>
      {works.map((work) => (
        <div key={work.id} className="rpg-here-ask">
          <p><strong>{work.name}</strong>: {[work.far, work.waits].filter(Boolean).join(', ')}.</p>
          {work.pays ? <p className="rpg-here-ask-note">Paid by {work.pays}.</p> : null}
          {work.coin || work.goods ? (
            <p className="rpg-here-ask-note">Still lacks {[work.coin, work.goods].filter(Boolean).join(', ')}.</p>
          ) : null}
          {work.offers.length ? (
            <div role="group" className="rpg-here-list" aria-label={`What you can do for ${work.name}`}>
              {work.offers.map((offer) => (
                <button key={offer.label} onClick={() => play(offer)} title={offer.command} type="button">{offer.label}</button>
              ))}
            </div>
          ) : null}
        </div>
      ))}
    </section>
  );
}
