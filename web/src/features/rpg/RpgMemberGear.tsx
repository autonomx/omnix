import type { RpgLoadoutActionRequest } from './api/rpgSessionClient';
import type { RpgPartyMemberPreview } from './rpgUiTypes';

type Apply = (request: RpgLoadoutActionRequest) => void;

/** How a member is armed, in the server's words, and one press to hand over what would serve them better (party.md, 5). */
export function RpgMemberArming({ member, onApply }: { member: RpgPartyMemberPreview; onApply?: Apply }) {
  const { arming, npcId } = member;
  if (!arming) return null;
  return (
    <span className="rpg-party-arming">
      {arming.line}
      {arming.itemName && npcId && onApply ? (
        <button
          aria-label={`Hand ${member.name} the ${arming.itemName}`}
          className="rpg-secondary-button"
          onClick={() => onApply({ action: 'hand', item_name: arming.itemName, target: npcId })}
          type="button"
        >
          Hand it over
        </button>
      ) : null}
    </span>
  );
}

const PICKS: Array<{ pick: string; label: string }> = [
  { pick: 'hit', label: '+1 to hit' },
  { pick: 'health', label: '+2 health' },
  { pick: 'harder', label: 'Strikes harder' },
  { pick: 'check', label: '+1 on what they help with' },
];
const LEARNS: Record<string, string> = { harder: 'to strike harder' };

/** A member's waiting path pick (party.md, 5): the player picks on the card, or lets them choose from now on. */
export function RpgMemberPicks({ member, npcId, onApply }: { member: RpgPartyMemberPreview; npcId: string; onApply: Apply }) {
  const open = PICKS.filter(({ pick }) => (member.canPick ?? ['hit', 'health']).includes(pick));
  const choose = (pick: string, words: string) => onApply({ action: 'grow', choice: `member:${npcId}:${pick}`, ability_name: words });
  return (
    <span className="rpg-party-learn" role="group" aria-label={`${member.name} has something to learn`}>
      <span>Something to learn{member.learn && member.learn > 1 ? ` (${member.learn})` : ''}</span>
      {open.map(({ pick, label }) => (
        <button
          className="rpg-secondary-button"
          key={pick}
          onClick={() => choose(pick, `${member.name} learns ${LEARNS[pick] ?? label}`)}
          type="button"
        >
          {label}
        </button>
      ))}
      <button className="rpg-secondary-button" onClick={() => choose('let', `I let ${member.name} choose what to learn`)} type="button">
        Let them choose
      </button>
      {member.canLearn?.map((power) => (
        <button
          className="rpg-secondary-button"
          key={power.id}
          onClick={() => choose(`power:${power.id}`, `${member.name} learns ${power.name}`)}
          title={power.lines.join(' ')}
          type="button"
        >
          {power.name}
        </button>
      ))}
    </span>
  );
}
