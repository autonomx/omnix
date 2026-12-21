import { unwrap } from '../../../api/http';
import { api } from './gateway';
import type { components } from './generated';

/** Overheard conversations' lines by id, or the "Around you" strip (docs/rpg/design/ambient-talk.md, 5). */
export type RpgTalkLinesResponse = components['schemas']['RpgTalkLinesResponse'];

export interface RpgTalkLine {
  speaker: string;
  text: string;
}

/** A thread as the strip and the journal show it: who, where, when, the gist, its marks and its lines' state. */
export interface RpgTalkThread {
  id: string;
  place: string;
  place_name: string;
  minute: number;
  kind: string;
  speakers: { id: string; name: string }[];
  lead_speaker: string;
  gist: string;
  learns: boolean;
  /** A live pointer at work someone would offer the hero. */
  work: boolean;
  /** The lead noted from it, as it stands now: pending, a story, lapsed; empty when none was noted. */
  lead: string;
  /** written: its lines are stored; pending: its writer may still write them; gist: none will come. */
  state: 'written' | 'pending' | 'gist';
  lines: RpgTalkLine[];
  /** In the journal: whether it gave the hero something. */
  gave?: boolean;
  /** Two of a plan's people (undertakings.md, 8): the hero may listen closer, a turn. */
  listen?: boolean;
  /** They lowered their voices: nothing was heard, and it can't be joined. */
  hushed?: boolean;
}

/** Whom the hero listens closer to: a thread's two, or the two chatter showed lowering their voices. */
export interface RpgListenTarget {
  conversation_id?: string;
  speakers?: string[];
}

/** The listening turn's fixed line (the server uses its own, whatever is sent). */
export const LISTEN_COMMAND = 'You listen closer.';

export interface RpgAroundYouState {
  shown?: boolean;
  threads?: RpgTalkThread[];
  /** A shortened turn reply left the lines out: read them by id. */
  lines_dropped?: boolean;
  /** A shortened turn reply left the strip out: read it again. */
  dropped?: boolean;
}

/** The strip as the last turn's reply carried it (section 5), read once in place of asking again: only by the read
 * the turn's own refresh makes, moments later. Kept longer, it could outlive a turn made elsewhere (the map's travel,
 * the grid), so a strip not read within ``KEPT_MS`` is let go and read afresh. */
const KEPT_MS = 5000;
const fromTheTurn = new Map<string, { strip: RpgAroundYouState; at: number }>();

/** Keep the strip a turn's reply carried, whole: a shortened one (lines or strip left out) is read again instead. */
export function keepAroundYou(sessionId: string, state: unknown): void {
  const strip = state as RpgAroundYouState | null | undefined;
  if (!sessionId) return;
  if (strip && Array.isArray(strip.threads) && !strip.lines_dropped && !strip.dropped) {
    fromTheTurn.set(sessionId, { strip, at: Date.now() });
  }
  else fromTheTurn.delete(sessionId);
}

export const rpgTalkClient = {
  async aroundYou(sessionId: string): Promise<RpgAroundYouState> {
    const kept = fromTheTurn.get(sessionId);
    fromTheTurn.delete(sessionId);
    if (kept && Date.now() - kept.at < KEPT_MS) {  // the turn's reply had it: no second read (a pending thread is
      return kept.strip;                           // read again by the strip's poll)
    }
    const response = await unwrap(api.GET('/api/rpg/sessions/{session_id}/talk-lines', {
      params: { path: { session_id: sessionId }, query: { ids: '' } },
    })) as RpgTalkLinesResponse;
    return (response.around_you ?? {}) as RpgAroundYouState;
  },

  /** Listening closer is a turn (undertakings.md, 8): the hero's check, then one more fact, or being noticed. Why it
   * couldn't be taken, in the game's words, or "" when it was. */
  async listen(sessionId: string, target: RpgListenTarget): Promise<string> {
    const { error } = await api.POST('/api/rpg/sessions/{session_id}/turn', {
      params: { path: { session_id: sessionId } },
      body: { command: LISTEN_COMMAND, undertaking: { move: 'listen', ...target } },
    });
    if (!error) return '';
    const detail = (error as { detail?: unknown }).detail;
    return typeof detail === 'string' && detail ? detail : 'There is nothing there to listen to just now.';
  },

  async overheard(sessionId: string): Promise<RpgTalkThread[]> {
    const response = await unwrap(api.GET('/api/rpg/sessions/{session_id}/overheard', {
      params: { path: { session_id: sessionId } },
    }));
    return ((response as { overheard?: unknown[] }).overheard ?? []) as RpgTalkThread[];
  },
};
