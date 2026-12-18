import { useEffect, useRef, useState } from 'react';
import { STORYTELLER_WRITING } from './rpgTurnEntries';
import type { RpgTurnUiEntry } from './rpgTurnEntries';

/** How long an outcome stays in the region, and how many it holds at once. */
const KEEP_MS = 8000;
const MAX_HELD = 3;

export interface RpgOutcome {
  /** The submission and the kind: one announcement each, however often the screen renders. */
  key: string;
  text: string;
}

/**
 * What a screen reader is told about the turns now in the store (play-screen-look.md, 7.2, Q-598): the narration when
 * it is final, a refusal or failure in words. Sending says nothing: the player knows what they sent.
 */
export function rpgTurnOutcomes(entries: readonly RpgTurnUiEntry[]): RpgOutcome[] {
  const outcomes: RpgOutcome[] = [];
  for (const entry of entries) {
    if (entry.status === 'failed' && entry.tone !== 'player') {
      outcomes.push({ key: `${entry.submissionId}:failed`, text: `Your turn was not taken. ${entry.text}` });
    } else if (entry.status === 'complete' && entry.messageKind === 'narration' && entry.text && entry.text !== STORYTELLER_WRITING) {
      outcomes.push({ key: `${entry.submissionId}:final`, text: entry.text });
    }
  }
  return outcomes;
}

/**
 * The one announcer (Q-598, Q-617): a visually hidden status region. Each outcome is appended as its own node, in the
 * order it came, so two arriving together are both read; one already said is never said again, and the outcomes on
 * screen when it mounts are history, not news. A node leaves after a few seconds.
 */
export function RpgAnnouncer({ entries }: { entries: readonly RpgTurnUiEntry[] }) {
  const said = useRef<Set<string> | null>(null);
  const [held, setHeld] = useState<RpgOutcome[]>([]);
  const outcomes = rpgTurnOutcomes(entries);
  const signature = outcomes.map((outcome) => outcome.key).join('|');

  useEffect(() => {
    if (!said.current) {
      said.current = new Set(outcomes.map((outcome) => outcome.key));
      return;
    }
    const fresh = outcomes.filter((outcome) => !said.current?.has(outcome.key));
    if (!fresh.length) return;
    for (const outcome of fresh) said.current.add(outcome.key);
    setHeld((current) => [...current, ...fresh].slice(-MAX_HELD));
  }, [signature]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!held.length) return undefined;
    const timer = window.setTimeout(() => setHeld((current) => current.slice(1)), KEEP_MS);
    return () => window.clearTimeout(timer);
  }, [held]);

  return (
    <div aria-live="polite" className="rpg-announcer visually-hidden" role="status">
      {held.map((outcome) => <p key={outcome.key}>{outcome.text}</p>)}
    </div>
  );
}
