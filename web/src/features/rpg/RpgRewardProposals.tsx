import type { RpgRewardsProposal } from './api/rpgWorldPlaySectionsClient';
import { effectRow, factEffectText, type NameOf } from './rpgPlaySectionFields';
import { promiseText } from './rpgRewardFields';
import { asRecords } from './rpgValues';

/** What World Forge says each quest's rewards are, for the author to read before any of it is in their draft
 * (docs/rpg/design/after-hollowmere-plan.md, 5). */
export function RpgRewardProposals({ proposals, name, onKeep, onLeave }: {
  proposals: RpgRewardsProposal[];
  name: NameOf;
  onKeep: (kept: RpgRewardsProposal[]) => void;
  onLeave: (left: RpgRewardsProposal) => void;
}) {
  const whole = proposals.filter((row) => row.proposal);
  return (
    <section className="rpg-reward-proposals" aria-label="What World Forge says the rewards are">
      <p>Nothing here is in your draft yet. Keep what is right; every part can be changed afterwards, under Quests and Consequences.</p>
      {proposals.map((row) => (
        <article key={row.quest_id} aria-label={name(row.quest_id)}>
          <h3>{name(row.quest_id)}</h3>
          {row.proposal ? (
            <ul>
              {asRecords(row.proposal.promises).map((promise, index) => (
                <li key={index}>“{String(promise.line)}”: {promiseText(promise, name, asRecords(row.proposal?.sets))}{promise.step || promise.ending ? ', for one way of ending it' : ''}</li>
              ))}
              {asRecords(row.proposal.fact_effects).map((effect, index) => (
                <li key={`effect-${index}`}>What comes of it: {factEffectText(effectRow(effect), name)}</li>
              ))}
            </ul>
          ) : null}
          {row.refused ? <p>Left without a kind, for you to say: {row.refused}</p> : null}
          <div className="rpg-play-toolbar">
            {row.proposal ? <button className="rpg-secondary-button" type="button" onClick={() => onKeep([row])}>Keep</button> : null}
            <button className="rpg-secondary-button" type="button" onClick={() => onLeave(row)}>{row.proposal ? 'Leave out' : 'Close'}</button>
          </div>
        </article>
      ))}
      {whole.length > 1 ? <button className="rpg-primary-button" type="button" onClick={() => onKeep(whole)}>Keep all {whole.length}</button> : null}
    </section>
  );
}
