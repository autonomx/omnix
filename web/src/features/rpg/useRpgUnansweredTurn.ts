import { useEffect, useRef } from 'react';
import { discardRpgTurnUiSubmission, forgetRpgSessionRead, useRpgTurnUiEntries } from './rpgTurnUiStore';
import type { RpgStoryMessagePreview } from './rpgUiTypes';

/** When the campaign is read again after a turn got no answer: the gateway may still have been resolving it. */
const REREAD_AFTER_MS = [2000, 5000, 15_000, 30_000, 60_000];

/**
 * A turn whose answer was lost (play-screen-look.md, 7.2) may still be taken, now or a little later. The campaign is
 * read again until a new turn with the player's own words is in it; then that turn stands in the log in place of the
 * line that got no answer, and `onTaken` runs.
 */
export function useRpgUnansweredTurn(
  sessionId: string, read: readonly RpgStoryMessagePreview[], reread: () => unknown, onTaken: () => void,
): void {
  const lost = useRpgTurnUiEntries(sessionId).filter((entry) => entry.failure === 'unknown' && entry.tone === 'player').at(-1);
  const lostId = lost?.submissionId;
  const known = useRef<{ lostId: string; turns: Set<string | undefined> } | null>(null);
  if (lostId && known.current?.lostId !== lostId) {
    known.current = { lostId, turns: new Set(read.map((message) => message.interactionId)) };
  }
  const taken = Boolean(lost) && read.some((message) => message.tone === 'player'
    && !known.current?.turns.has(message.interactionId) && message.text.trim() === lost?.text.trim());
  const latest = useRef({ reread, onTaken });
  useEffect(() => { latest.current = { reread, onTaken }; });

  useEffect(() => {
    if (!lostId) return undefined;
    if (taken) {
      discardRpgTurnUiSubmission(sessionId, lostId);
      latest.current.onTaken();
      return undefined;
    }
    const timers = REREAD_AFTER_MS.map((after) => window.setTimeout(() => {
      forgetRpgSessionRead(sessionId);
      void latest.current.reread();
    }, after));
    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [lostId, sessionId, taken]);
}
