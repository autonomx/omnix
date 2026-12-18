import { useRef, useState } from 'react';
import { PersonBadge } from './figures/PersonBadge';
import { RpgAroundYou } from './RpgAroundYou';
import type { RpgTalkThread } from './api/rpgTalkClient';
import { QuestProgress } from './RpgQuestLog';
import { RpgSurvivalCard, survivalIsPressing } from './RpgSurvivalCard';
import type { RpgLoadoutActionRequest } from './api/rpgSessionClient';
import type { RpgHeroSummaryPreview, RpgPartyMemberPreview, RpgQuestPreview, RpgStatPreview, RpgSurvivalPreview } from './rpgUiTypes';
import './RpgVisualAssets.css';
import './RpgPlayerRail.css';

const HERO_ART_SRC = '/rpg/hero-alyndra.svg';

interface RpgPlayerRailProps {
  activeQuests: RpgQuestPreview[];
  className?: string;
  heroStats: RpgStatPreview[];
  heroSummary: RpgHeroSummaryPreview;
  /** Opens the character's growth tree, where the points waiting are spent. */
  onOpenLevelChoice?: () => void;
  onOpenQuests?: () => void;
  /** Sends a structured action (a member's path pick, party.md, 5) as its turn. */
  onApplyLoadoutAction?: (request: RpgLoadoutActionRequest) => void;
  onSelectCommand?: (command: string) => void;
  partyMembers: RpgPartyMemberPreview[];
  /** The live campaign, for the "Around you" strip (ambient-talk.md, 5); none for a preview. */
  sessionId?: string;
  onJoinTalk?: (thread: RpgTalkThread, addressee: string) => void;
  onPlayTalk?: (thread: RpgTalkThread) => void;
  survival: RpgSurvivalPreview;
}

// Not named beside the story: ended, set aside by the player (Q-19), or not yet offered.
const offTheGoalLine = ['completed', 'failed', 'abandoned', 'expired', 'inactive', 'held'];

/** The quests to name beside the story: every one under way, else the first still open. */
export function currentGoals(quests: RpgQuestPreview[]): RpgQuestPreview[] {
  const open = quests.filter((quest) => !quest.archived && !offTheGoalLine.includes(quest.status?.toLowerCase() ?? ''));
  const underWay = open.filter((quest) => quest.status?.toLowerCase() === 'active');
  return underWay.length ? underWay : open.slice(0, 1);
}

/** The hero at a glance: how they stand, what they are after, and what needs attention now. The rest is on the bar. */
export function RpgPlayerRail({
  activeQuests,
  className,
  heroStats,
  heroSummary,
  onOpenLevelChoice,
  onOpenQuests,
  onApplyLoadoutAction,
  onSelectCommand,
  partyMembers,
  sessionId,
  onJoinTalk,
  onPlayTalk,
  survival,
}: RpgPlayerRailProps) {
  const railClassName = className ? `rpg-left-rail ${className}` : 'rpg-left-rail';
  const heroAvatarClassName = heroSummary.source === 'preview'
    ? 'rpg-avatar rpg-hero-avatar rpg-hero-avatar-art'
    : 'rpg-avatar rpg-hero-avatar';
  const goals = currentGoals(activeQuests);

  return (
    <aside className={railClassName} aria-label="Player, party, and quests" id="rpg-hero-column">
      <section className="rpg-card rpg-hero-card" aria-label="Your hero">
        <div className="rpg-hero-summary">
          <div className={heroAvatarClassName} aria-hidden="true">
            {heroSummary.source === 'preview' ? <img src={HERO_ART_SRC} alt="" loading="lazy" /> : heroSummary.avatar}
          </div>
          <div>
            <h3>{heroSummary.name}</h3>
            <p>{heroSummary.subtitle}</p>
          </div>
        </div>
        <div className="rpg-stat-stack">
          {heroStats.map((stat) => (
            <div className="rpg-stat-row" key={stat.label}>
              <span>{stat.label}</span>
              <RpgCountedValue value={stat.value} />
              <span className={`rpg-meter rpg-meter-${stat.tone}`} role="img" aria-label={`${stat.label} ${stat.value}`}>
                <span style={{ width: `${stat.percent}%` }} />
              </span>
            </div>
          ))}
          <div className="rpg-stat-row rpg-stat-row-xp">
            <span>XP</span>
            <RpgCountedValue value={heroSummary.xpLabel} />
            <span className="rpg-meter rpg-meter-xp" role="img" aria-label={`XP ${heroSummary.xpLabel}`}>
              <span style={{ width: `${heroSummary.xpPercent}%` }} />
            </span>
          </div>
        </div>
        <p className="rpg-hero-coin"><span>Purse</span> <RpgCountedValue value={heroSummary.gold} /></p>
        {heroSummary.load ? (
          <p className="rpg-hero-coin" title="Trade goods carried, in bulk: a pack animal or a cart carries more">
            <span>Load</span> <strong>{heroSummary.load}</strong>
          </p>
        ) : null}
        {heroSummary.pointsWaiting > 0 ? (
          <button className="rpg-level-choice-button" disabled={!onOpenLevelChoice} onClick={onOpenLevelChoice} type="button">
            {heroSummary.pointsWaiting === 1 ? '1 point to spend' : `${heroSummary.pointsWaiting} points to spend`}
          </button>
        ) : null}
      </section>

      {sessionId ? <RpgAroundYou onJoin={onJoinTalk} onPlay={onPlayTalk} sessionId={sessionId} /> : null}

      {survivalIsPressing(survival) ? <RpgSurvivalCard onSelectCommand={onSelectCommand} survival={survival} /> : null}

      {goals.length ? <GoalList goals={goals} onOpenQuests={onOpenQuests} /> : null}

      {partyMembers.length ? (
        <section className="rpg-card rpg-party-card" aria-label="Party members">
          <p className="eyebrow">Party</p>
          <div className="rpg-list-stack">
            {partyMembers.map((member) => (
              <article className="rpg-party-line" key={member.name}>
                <strong>{member.look ? <PersonBadge look={member.look} seed={member.npcId ?? member.name} /> : null}{member.name}</strong>
                <span>{member.hp}</span>
                {member.bond ? <span className="rpg-party-bond">{member.bond}</span> : null}
                {member.romance ? <span className="rpg-party-romance">{member.romance}</span> : null}
                {member.down ? <span className="rpg-party-down">Unconscious</span> : null}
                {member.body ? <span className="rpg-party-body">{member.body}</span> : null}
                {member.waiting ? <span className="rpg-party-waiting">Waiting at {member.waiting}</span> : null}
                {member.gear?.map((worn) => (
                  <span className="rpg-party-gear" key={worn.slot}>
                    {worn.name}{worn.lent ? ' (yours)' : ''}
                    {worn.lent && member.npcId && onApplyLoadoutAction ? (
                      <button
                        className="rpg-secondary-button"
                        onClick={() => onApplyLoadoutAction({ action: 'take_back', item_name: worn.name, target: member.npcId })}
                        type="button"
                      >
                        Take back
                      </button>
                    ) : null}
                  </span>
                ))}
                {member.learn && member.npcId && onApplyLoadoutAction ? (
                  <PathPicks member={member} npcId={member.npcId} onApply={onApplyLoadoutAction} />
                ) : null}
                {member.wage ? <span className="rpg-party-wage" aria-label={`Hireling, paid ${member.wage}`}>Hireling · {member.wage}</span> : null}
                {member.offer ? (
                  <button
                    className="rpg-secondary-button rpg-party-offer"
                    disabled={!onSelectCommand}
                    onClick={() => onSelectCommand?.(`I ask ${member.name} to join my party.`)}
                    type="button"
                  >
                    Keep {member.name} on, unpaid
                  </button>
                ) : null}
              </article>
            ))}
          </div>
        </section>
      ) : null}
    </aside>
  );
}

/**
 * The goals beside the story, one row a quest under way. A row opens in place to show the quest whole: who gave it,
 * where it leads, how far along it is, what it promises; its actions stay in the quest log, one click away.
 */
function GoalList({ goals, onOpenQuests }: { goals: RpgQuestPreview[]; onOpenQuests?: () => void }) {
  const [openKey, setOpenKey] = useState<string | null>(null);
  return (
    <section className="rpg-card rpg-goal-card" aria-label={goals.length > 1 ? 'Current goals' : 'Current goal'}>
      <p className="eyebrow">{goals.length > 1 ? `Goals · ${goals.length}` : 'Goal'}</p>
      <ul className="rpg-goal-list">
        {goals.map((goal, index) => {
          const key = goal.id ?? `${index}:${goal.title}`;
          const open = openKey === key;
          const detailsId = `rpg-goal-details-${index}`;
          return (
            <li className="rpg-goal-item" data-open={open || undefined} key={key}>
              <button
                aria-controls={detailsId}
                aria-expanded={open}
                className="rpg-goal-button"
                onClick={() => setOpenKey(open ? null : key)}
                type="button"
              >
                <strong>{goal.title}</strong>
                {goal.detail ? <span>{goal.detail}</span> : null}
              </button>
              {open ? (
                <div className="rpg-goal-details" id={detailsId}>
                  {goal.giver ? <p>From <strong>{goal.giver}</strong></p> : null}
                  {goal.places?.length ? <p>{goal.places.join(' · ')}</p> : null}
                  <QuestProgress quest={goal} />
                  {goal.rewards?.length ? <p><span className="rpg-goal-label">Reward</span> {goal.rewards.join(', ')}</p> : null}
                  {onOpenQuests ? (
                    <button className="rpg-goal-open-log" onClick={onOpenQuests} type="button">Open in quest log</button>
                  ) : null}
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

const PICKS: Array<{ pick: string; label: string }> = [
  { pick: 'hit', label: '+1 to hit' },
  { pick: 'health', label: '+2 health' },
  { pick: 'let', label: 'Let them choose' },
];

/** A member's waiting path pick (party.md, 5): the player picks on the card, or lets them choose from now on. */
function PathPicks({ member, npcId, onApply }: {
  member: RpgPartyMemberPreview;
  npcId: string;
  onApply: (request: RpgLoadoutActionRequest) => void;
}) {
  return (
    <span className="rpg-party-learn" role="group" aria-label={`${member.name} has something to learn`}>
      <span>Something to learn{member.learn && member.learn > 1 ? ` (${member.learn})` : ''}</span>
      {PICKS.map(({ pick, label }) => (
        <button
          className="rpg-secondary-button"
          key={pick}
          onClick={() => onApply({ action: 'grow', choice: `member:${npcId}:${pick}`, ability_name: pick === 'let' ? `I let ${member.name} choose what to learn` : `${member.name} learns ${label}` })}
          type="button"
        >
          {label}
        </button>
      ))}
    </span>
  );
}

/**
 * A hero's number: when it changes after the rail first shows it, the new value pops once (play-screen-look.md, 2.7).
 * Keyed by its value, so each change plays again; the first value shown is history and does not move.
 */
export function RpgCountedValue({ value }: { value: string | number }) {
  const first = useRef(value);
  const changed = value !== first.current;
  return <strong key={String(value)} className={changed ? 'motion-count' : undefined}>{value}</strong>;
}
