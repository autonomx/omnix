import { useState } from 'react';
import type { RpgLoadoutActionRequest } from './api/rpgSessionClient';
import { TotalRow } from './RpgCharacterStatsCard';
import type { RpgCompanionSheet } from './rpgCompanion';
import { RpgCompanionAwayNote } from './RpgCompanionAway';
import { Conditions } from './RpgConditions';
import { RpgMemberPicks } from './RpgMemberGear';
import type { RpgGearTotal, RpgPartyMemberPreview } from './rpgUiTypes';
import './RpgCompanion.css';

type CompanionTab = 'status' | 'stats' | 'growth';
type Companion = RpgPartyMemberPreview & { companion: RpgCompanionSheet };

const TABS: Array<{ id: CompanionTab; label: string }> = [
  { id: 'status', label: 'Status' },
  { id: 'stats', label: 'Stats' },
  { id: 'growth', label: 'Growth' },
];

interface RpgCompanionCharacterProps {
  isApplying?: boolean;
  member: Companion;
  onApply?: (request: RpgLoadoutActionRequest) => void;
}

/** Who a companion is: how they stand, how they fight, and what they have learned (after-hollowmere-plan.md, 8). */
export function RpgCompanionCharacter({ isApplying = false, member, onApply }: RpgCompanionCharacterProps) {
  const [tab, setTab] = useState<CompanionTab>('status');
  return (
    <section aria-label={member.name} className="rpg-card rpg-companion">
      <div aria-label={`${member.name}'s tabs`} className="rpg-tabs" role="tablist">
        {TABS.map(({ id, label }) => (
          <button
            aria-controls={`rpg-companion-${id}-panel`}
            aria-selected={tab === id}
            className={tab === id ? 'active' : undefined}
            id={`rpg-companion-${id}-tab`}
            key={id}
            onClick={() => setTab(id)}
            role="tab"
            type="button"
          >
            {label}
          </button>
        ))}
      </div>
      <div aria-labelledby={`rpg-companion-${tab}-tab`} className="rpg-companion-panel" id={`rpg-companion-${tab}-panel`} role="tabpanel">
        {tab === 'status' ? <Status member={member} /> : null}
        {tab === 'stats' ? <Stats member={member} /> : null}
        {tab === 'growth' ? <Growth isApplying={isApplying} member={member} onApply={onApply} /> : null}
      </div>
    </section>
  );
}

function Status({ member }: { member: Companion }) {
  const { away, purpose } = member.companion;
  return (
    <>
      <p>{member.role}</p>
      {purpose ? <p>{purpose}</p> : null}
      {away ? <RpgCompanionAwayNote away={away} /> : (
        <>
          <p>Health {member.hp}</p>
          {member.down ? <p>Unconscious</p> : null}
          {member.body ? <p>{member.body}</p> : null}
          <Conditions of={member.name} rows={member.conditions} />
          {member.waiting ? <p>Waiting here, as you asked</p> : null}
        </>
      )}
      {member.bond ? <p>{member.bond}</p> : null}
      {member.romance ? <p>{member.romance}</p> : null}
      {member.wage ? <p>Hireling · {member.wage}</p> : null}
    </>
  );
}

function Stats({ member }: { member: Companion }) {
  const { away, checks, checksNote, fights, level } = member.companion;
  return (
    <>
      {level !== undefined ? <p>{away ? `Level ${level} when you parted` : `Level ${level}`}</p> : null}
      {away ? <p>{away.now}</p> : null}
      {fights.length ? <Totals label="In a fight" rows={fights} /> : null}
      {checks.length ? <Totals label="Checks they help with" rows={checks} /> : null}
      {checksNote ? <p>{checksNote}</p> : null}
    </>
  );
}

function Totals({ label, rows }: { label: string; rows: RpgGearTotal[] }) {
  return (
    <>
      <div className="rpg-section-heading"><p className="eyebrow">{label}</p></div>
      <div aria-label={label} className="rpg-attribute-list" role="group">
        {rows.map((row) => <TotalRow key={row.label} row={row} />)}
      </div>
    </>
  );
}

function Growth({ isApplying, member, onApply }: { isApplying: boolean; member: Companion; onApply?: RpgCompanionCharacterProps['onApply'] }) {
  const { away, nextPick, picks } = member.companion;
  return (
    <>
      {picks.length ? (
        <ul aria-label="Learned so far" className="rpg-companion-picks">
          {picks.map((pick) => <li key={`${pick.level}-${pick.gives}`}><span>Level {pick.level}</span> {pick.gives}</li>)}
        </ul>
      ) : <p>{away && !away.seen ? away.now : 'Nothing learned on the road yet.'}</p>}
      {!away && !isApplying && member.learn && member.npcId && onApply ? (
        <RpgMemberPicks member={member} npcId={member.npcId} onApply={onApply} />
      ) : null}
      {nextPick !== undefined ? <p>Learns something next at level {nextPick}</p> : null}
      {member.powers?.length ? (
        <>
          <div className="rpg-section-heading"><p className="eyebrow">Powers</p></div>
          <ul className="rpg-companion-picks">
            {member.powers.map((power) => (
              <li key={power.id}>
                <strong>{power.name}</strong>{power.usedToday ? ' (spent until dawn)' : ''}
                {power.lines.map((line) => <p key={line}>{line}</p>)}
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </>
  );
}
