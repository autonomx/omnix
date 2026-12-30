import type { RpgCompanionAway } from './rpgCompanion';

/** A companion who isn't with the hero: where they are as far as the hero knows, and how they were when last seen. */
export function RpgCompanionAwayNote({ away, withGear = false }: { away: RpgCompanionAway; withGear?: boolean }) {
  return (
    <div className="rpg-companion-away">
      {away.where ? <p>{away.where}</p> : null}
      {away.seen ? (
        <>
          <p>{away.seen.when}</p>
          {away.seen.lines.length ? <ul>{away.seen.lines.map((line) => <li key={line}>{line}</li>)}</ul> : null}
          {withGear && away.seen.gear.length ? (
            <ul aria-label="Worn and in hand when last seen">
              {away.seen.gear.map((worn) => <li key={worn.name}>{worn.name}{worn.lent ? ' (yours, lent)' : ''}</li>)}
            </ul>
          ) : null}
        </>
      ) : null}
      <p>{away.now}</p>
    </div>
  );
}
