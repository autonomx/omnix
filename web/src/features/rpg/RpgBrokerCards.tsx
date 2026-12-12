import { firstArray, firstString, recordValue } from './rpgUiRecords';
import type { RpgQuestActionHandler } from './RpgQuestLog';
import type { RpgSession } from './rpgUiTypes';
import './RpgBrokerCards.css';

/** A listing on a broker's board, as last seen. */
export interface RpgBrokerJob {
  id: string;
  title: string;
  notice?: string;
  /** What scouting would learn, for a member holding the broker's intel perk. */
  intel?: string;
  grade: string;
  taken: boolean;
}

/** A job the hero holds through a broker. */
export interface RpgBrokerHeld {
  id: string;
  title: string;
  reportable: boolean;
  owed: boolean;
}

/** What can be asked of a broker now: a turn the card plays. */
export interface RpgBrokerAsk {
  request: string;
  label: string;
  command: string;
  card: Record<string, unknown>;
}

/** A broker of paid work the hero knows (docs/rpg/design/guilds-and-fixers.md, 17), in its world's own words. */
export interface RpgBrokerCard {
  id: string;
  name: string;
  words: Record<string, string>;
  here: boolean;
  member: boolean;
  grade?: string;
  standing?: string;
  promotion?: string;
  jobs: RpgBrokerJob[];
  previews: string[];
  held: RpgBrokerHeld[];
  requests: RpgBrokerAsk[];
}

function words(value: unknown): Record<string, string> {
  const row = recordValue(value) ?? {};
  return Object.fromEntries(Object.entries(row).filter((entry): entry is [string, string] => typeof entry[1] === 'string'));
}

/** The player view's ``brokers``: each broker the hero knows, its board and what can be asked of it. */
export function buildBrokerCards(session: RpgSession | undefined): RpgBrokerCard[] {
  if (!session) return [];
  return firstArray((session as Record<string, unknown>).brokers).flatMap((row) => {
    const card = recordValue(row);
    const id = firstString(card?.id);
    if (!card || !id) return [];
    const board = recordValue(card.board);
    return [{
      id,
      name: firstString(card.name) ?? 'A broker',
      words: words(card.words),
      here: card.here === true,
      member: card.member === true,
      grade: firstString(card.grade),
      standing: firstString(card.standing),
      promotion: firstString(card.promotion),
      jobs: firstArray(board?.jobs).flatMap((item) => {
        const job = recordValue(item);
        const jobId = firstString(job?.job_id);
        return job && jobId ? [{
          id: jobId, title: firstString(job.title) ?? 'A job', notice: firstString(job.notice), intel: firstString(job.intel),
          grade: firstString(job.label, job.grade) ?? '', taken: Boolean(firstString(job.taken)),
        }] : [];
      }),
      previews: firstArray(board?.previews).flatMap((item) => {
        const title = firstString(recordValue(item)?.title);
        return title ? [title] : [];
      }),
      held: firstArray(card.held).flatMap((item) => {
        const held = recordValue(item);
        const heldId = firstString(held?.job_id);
        return held && heldId ? [{
          id: heldId, title: firstString(held.title) ?? 'A job', reportable: held.reportable === true, owed: held.owed === true,
        }] : [];
      }),
      requests: firstArray(card.requests).flatMap((item) => {
        const request = recordValue(item);
        const action = recordValue(request?.card);
        const label = firstString(request?.label);
        const command = firstString(request?.command);
        return request && action && label && command
          ? [{ request: firstString(request.request) ?? '', label, command, card: action }] : [];
      }),
    }];
  });
}

interface RpgBrokerCardsProps {
  cards: RpgBrokerCard[];
  /** Plays a request as a turn, as the quest log's actions are. */
  onRequest?: RpgQuestActionHandler;
}

/** The brokers' cards above the quest log: standing told in words, the board as last seen, and what to ask. */
export function RpgBrokerCards({ cards, onRequest }: RpgBrokerCardsProps) {
  if (!cards.length) return null;
  return (
    <section className="rpg-broker-cards" aria-label="Work for hire">
      <h4>Work for hire</h4>
      {cards.map((card) => {
        const word = (key: string, fallback: string) => card.words[key] || fallback;
        return (
          <article className="rpg-broker-card" key={card.id} aria-label={card.name}>
            <header>
              <strong>{card.name}</strong>
              {card.here ? <span className="rpg-broker-card-tag">Here</span> : null}
            </header>
            {card.member ? (
              <p>
                {word('grade', 'Grade')}: <strong>{card.grade}</strong>
                {card.standing ? <span className="rpg-broker-card-standing"> ({card.standing})</span> : null}
              </p>
            ) : <p className="rpg-broker-card-standing">Not {word('member', 'a member')}.</p>}
            {card.promotion ? <p className="rpg-broker-card-promotion">Promotion: {card.promotion}</p> : null}
            {card.jobs.length ? (
              <ul className="rpg-broker-card-jobs" aria-label={word('board', 'board')}>
                {card.jobs.map((job) => (
                  <li key={job.id} data-taken={job.taken || undefined}>
                    <strong>{job.title}</strong>
                    {job.grade ? <span className="rpg-broker-card-grade">{job.grade}</span> : null}
                    {job.taken ? <span className="rpg-broker-card-grade">taken</span> : null}
                    {job.notice ? <p>{job.notice}</p> : null}
                    {job.intel ? <p className="rpg-broker-card-intel">{job.intel}</p> : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {card.previews.length ? (
              <p className="rpg-broker-card-previews">Above your {word('grade', 'grade')}: {card.previews.join('; ')}</p>
            ) : null}
            {card.held.length ? (
              <ul className="rpg-broker-card-held" aria-label="Held">
                {card.held.map((job) => (
                  <li key={job.id}>
                    {job.title}
                    {job.reportable ? <span className="rpg-broker-card-grade">ready to {word('report', 'report')}</span> : null}
                    {job.owed ? <span className="rpg-broker-card-grade">payment owed</span> : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {card.requests.length && onRequest ? (
              <div className="rpg-broker-card-requests">
                {card.requests.map((request) => (
                  <button key={String(request.card.target_id)} type="button" onClick={() => onRequest(request.command, request.card)}>
                    {request.label}
                  </button>
                ))}
              </div>
            ) : null}
          </article>
        );
      })}
    </section>
  );
}
