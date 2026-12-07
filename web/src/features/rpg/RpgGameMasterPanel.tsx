import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { RpgDirectorPanel } from './RpgDirectorPanel';
import { RpgGameMasterDirections } from './RpgGameMasterDirections';
import './RpgGameMasterPanel.css';

type GameMasterEntry = components['schemas']['RpgGameMasterEntry'];
type GameMasterResponse = components['schemas']['RpgGameMasterResponse'];
type GameMasterDirection = components['schemas']['RpgGameMasterDirection'];

const DIRECTIONS_REFRESH_MS = 15_000;

function selectedSessionId(): string {
  if (typeof window === 'undefined') return '';
  try {
    return window.localStorage.getItem('omnix:rpg:selected-session-id')?.trim() ?? '';
  } catch {
    return '';
  }
}

const USUAL = 'usual';

const WISH_SAID: Record<string, (value: string) => string> = {
  pace: (value) => `a ${value} pace`,
  danger: (value) => `${value} danger`,
  tone: (value) => `a ${value} tone`,
  focus: () => 'more of them',
};

function wishSaid(kind: string, value: string): string {
  if (value === USUAL) return `the usual ${kind}`;
  return (WISH_SAID[kind] ?? (() => value))(value);
}

// How the player may steer the story (rules/direction.py WISHES): each kind's choices, "as usual" taking a wish back.
const DIRECTIONS: Array<{ kind: string; label: string; options: Array<{ value: string; label: string }> }> = [
  { kind: 'pace', label: 'Pace', options: [{ value: 'slower', label: 'Slower' }, { value: USUAL, label: 'As usual' }, { value: 'faster', label: 'Faster' }] },
  { kind: 'danger', label: 'Danger', options: [{ value: 'less', label: 'Safer' }, { value: USUAL, label: 'As usual' }, { value: 'more', label: 'Riskier' }] },
  { kind: 'tone', label: 'Tone', options: [
    { value: 'lighter', label: 'Lighter' }, { value: USUAL, label: 'As usual' }, { value: 'darker', label: 'Darker' }, { value: 'stranger', label: 'Stranger' },
  ] },
];

interface RpgGameMasterPanelProps {
  /** After a wish was noted (a turn): the story as it left it. */
  onApplied?: () => void;
}

/**
 * The game master (evolution roadmap EV-0), as at a table: ask it about the campaign, tell it how you want the story to
 * go, and write your own quests (director-quests.md). A question changes nothing, and an answer that would tell a
 * secret is withheld; a wish, the game master's offer or your own choice, is noted as a turn that takes no time.
 */
export function RpgGameMasterPanel({ onApplied }: RpgGameMasterPanelProps = {}) {
  const sessionId = selectedSessionId();
  const [entries, setEntries] = useState<GameMasterEntry[]>([]);
  const [wishes, setWishes] = useState<Record<string, string>>({});
  const [directions, setDirections] = useState<GameMasterDirection[]>([]);
  const [noting, setNoting] = useState('');
  const [question, setQuestion] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [noted, setNoted] = useState('');

  const load = useCallback((isActive: () => boolean = () => true) => {
    if (!sessionId) return;
    void api.GET('/api/rpg/sessions/{session_id}/game-master', { params: { path: { session_id: sessionId } } })
      .then(({ data }) => {
        if (!isActive()) return;
        const response = data as GameMasterResponse | undefined;
        setEntries((response?.entries ?? []) as GameMasterEntry[]);
        setWishes(response?.wishes ?? {});
        setDirections((response?.directions ?? []) as GameMasterDirection[]);
      })
      .catch(() => undefined);
  }, [sessionId]);

  useEffect(() => {
    let active = true;
    load(() => active);
    return () => { active = false; };
  }, [load]);

  // A direction waiting is answered by a turn played while the panel stays open: look again now and then. Only the
  // directions and wishes are read again (an answer asked meanwhile is not overwritten by an older log), and each
  // look, answered or failed, arms the next.
  const waiting = directions.some((direction) => direction.status === 'waiting');
  const [looks, setLooks] = useState(0);
  useEffect(() => {
    if (!waiting || !sessionId) return undefined;
    let active = true;
    const timer = window.setTimeout(() => {
      void api.GET('/api/rpg/sessions/{session_id}/game-master', { params: { path: { session_id: sessionId } } })
        .then(({ data }) => {
          if (!active || !data) return;
          const response = data as GameMasterResponse;
          setWishes(response.wishes ?? {});
          setDirections((response.directions ?? []) as GameMasterDirection[]);
        })
        .catch(() => undefined)
        .finally(() => { if (active) setLooks((count) => count + 1); });
    }, DIRECTIONS_REFRESH_MS);
    return () => { active = false; window.clearTimeout(timer); };
  }, [looks, sessionId, waiting]);

  const ask = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const asked = question.trim();
    if (!asked || !sessionId) return;
    setPending(true);
    setError('');
    try {
      const { data, error: failed } = await api.POST('/api/rpg/sessions/{session_id}/game-master', {
        params: { path: { session_id: sessionId } },
        body: { question: asked },
      });
      const entry = (data as GameMasterResponse | undefined)?.entry;
      if (failed || !entry) {
        setError('The game master could not answer just now.');
        return;
      }
      setEntries((rows) => [entry as GameMasterEntry, ...rows]);
      setQuestion('');
    } finally {
      setPending(false);
    }
  };

  const confirmWish = async (wish: { kind: string; value: string }) => {
    if (!sessionId || noting) return;
    const said = wishSaid(wish.kind, wish.value);
    setNoting(wish.kind);
    try {
      const { error: failed } = await api.POST('/api/rpg/sessions/{session_id}/turn', {
        params: { path: { session_id: sessionId } },
        body: { command: `Note: ${said}.`, preference: wish },
      });
      setNoted(failed ? 'The wish could not be noted.' : `Noted: ${said}.`);
      if (!failed) {
        setWishes((held) => {
          const next = { ...held, [wish.kind]: wish.value };
          if (wish.value === USUAL) delete next[wish.kind];
          return next;
        });
        onApplied?.();
      }
    } finally {
      setNoting('');
    }
  };

  if (!sessionId) {
    return <p className="rpg-gm-empty">Start a campaign to talk to its game master.</p>;
  }
  return (
    <div className="rpg-gm-panel">
      <section aria-labelledby="rpg-gm-direct-title" className="rpg-gm-direct">
        <h3 id="rpg-gm-direct-title">Direct the story</h3>
        {DIRECTIONS.map((direction) => {
          const current = wishes[direction.kind] ?? USUAL;
          return (
            <div aria-label={direction.label} className="rpg-gm-direct-row" key={direction.kind} role="group">
              <span>{direction.label}</span>
              {direction.options.map((option) => (
                <button
                  aria-pressed={current === option.value}
                  disabled={Boolean(noting) || current === option.value}
                  key={option.value}
                  onClick={() => void confirmWish({ kind: direction.kind, value: option.value })}
                  type="button"
                >
                  {option.label}
                </button>
              ))}
            </div>
          );
        })}
        <RpgGameMasterDirections
          directions={directions}
          onChanged={() => { load(); onApplied?.(); }}
          sessionId={sessionId}
        />
      </section>
      <RpgDirectorPanel sessionId={sessionId} />
      <form className="rpg-gm-ask" onSubmit={(event) => void ask(event)}>
        <label htmlFor="rpg-gm-question">Ask the game master</label>
        <div className="rpg-gm-ask-row">
          <input
            id="rpg-gm-question"
            maxLength={1000}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="What is going on here? What could I do next?"
            value={question}
          />
          <button disabled={pending || !question.trim()} type="submit">{pending ? 'Asking…' : 'Ask'}</button>
        </div>
      </form>
      {error ? <p className="rpg-gm-error" role="alert">{error}</p> : null}
      {noted ? <p className="rpg-gm-noted" role="status">{noted}</p> : null}
      <ol className="rpg-gm-log" aria-label="Your questions to the game master">
        {entries.map((entry) => (
          <li key={entry.id}>
            <p className="rpg-gm-question"><strong>You:</strong> {entry.question}</p>
            <p className={entry.withheld ? 'rpg-gm-answer rpg-gm-withheld' : 'rpg-gm-answer'}>
              <strong>Game master:</strong> {entry.answer}
            </p>
            {entry.wish ? (
              <button className="rpg-gm-wish" onClick={() => void confirmWish(entry.wish as { kind: string; value: string })} type="button">
                Note: {wishSaid(entry.wish.kind, entry.wish.value)}?
              </button>
            ) : null}
          </li>
        ))}
      </ol>
    </div>
  );
}
