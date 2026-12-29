import { useState } from 'react';
import { rpgTalkClient, type RpgSetAside } from './api/rpgTalkClient';
import type { RpgWaitingCard, RpgWaitingPreview } from './rpgWaiting';
import './RpgWaitingStrip.css';

interface RpgWaitingStripProps {
  /** A turn is on its way: its answer may change what waits. */
  busy: boolean;
  onChanged: () => void;
  onPlay: (command: string, card?: Record<string, unknown>) => void;
  sessionId: string;
  waiting?: RpgWaitingPreview;
}

function Choice({ busy, card, onPlay }: { busy: boolean; card: RpgWaitingCard; onPlay: RpgWaitingStripProps['onPlay'] }) {
  return (
    <button className="rpg-waiting-choice" type="button" disabled={busy || Boolean(card.refused)} title={card.refused || undefined}
      onClick={() => onPlay(card.command, card.card)}>
      {card.label}
    </button>
  );
}

/** Above the box: the question the game asked, with its answers, or else what is left to do of the player's own line.
 * A question goes first; the acts are offered once it is answered or let go of. */
export function RpgWaitingStrip({ busy, onChanged, onPlay, sessionId, waiting }: RpgWaitingStripProps) {
  const [dropping, setDropping] = useState(false);
  const [error, setError] = useState('');
  if (!waiting) return null;
  const { acts, question } = waiting;
  const blocked = busy || dropping;

  const letGo = async (what: RpgSetAside) => {
    setDropping(true);
    setError('');
    try {
      setError(await rpgTalkClient.setAside(sessionId, what));
    } catch {
      setError('That could not be done just now.');
    } finally {
      setDropping(false);
      onChanged();
    }
  };

  return (
    <section className="rpg-waiting-strip" aria-label={question ? 'The game asked' : 'Still to do'}>
      <div className="rpg-waiting-row">
        <p className="rpg-waiting-text" title={question?.line ? `You said: ${question.line}` : undefined}>
          {question ? question.text : 'Still to do'}
        </p>
        <button className="rpg-waiting-drop" type="button" disabled={blocked} onClick={() => void letGo(question ? 'question' : 'acts')}>
          {question ? 'Never mind' : 'Let go'}
        </button>
      </div>
      {question?.choices.length ? (
        <div className="rpg-waiting-choices">
          {question.choices.map((card, index) => <Choice busy={blocked} card={card} key={`${index}:${card.label}`} onPlay={onPlay} />)}
        </div>
      ) : null}
      {!question && acts.length ? (
        <ol className="rpg-waiting-choices">
          {acts.map((act, index) => (
            <li key={`${index}:${act.said}`}><Choice busy={blocked} card={act.card} onPlay={onPlay} /></li>
          ))}
        </ol>
      ) : null}
      {question && acts.length ? (
        <p className="rpg-waiting-after">Then: {acts.map((act) => act.said).join('; ')}</p>
      ) : null}
      {error ? <p className="rpg-waiting-error" role="alert">{error}</p> : null}
    </section>
  );
}
