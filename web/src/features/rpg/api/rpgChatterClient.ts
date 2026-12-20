import { unwrap } from '../../../api/http';
import { api } from './gateway';
import type { components } from './generated';

/** Two people talking near the hero, in passing (docs/rpg/design/npc-chatter.md): it changes nothing. */
export type RpgChatterConversation = components['schemas']['RpgChatterConversation'];
export type RpgChatterAnswer = components['schemas']['RpgChatterResponse'];
export type RpgChatterNow = components['schemas']['RpgChatterNowResponse'];
export type RpgChatterView = components['schemas']['RpgChatterViewResponse'];

const at = (sessionId: string) => ({ params: { path: { session_id: sessionId } } });

export const rpgChatterClient = {
  /** One conversation, or why there is none. */
  async make(sessionId: string, signal?: AbortSignal): Promise<RpgChatterAnswer> {
    return await unwrap(api.POST('/api/rpg/sessions/{session_id}/chatter', { ...at(sessionId), signal })) as RpgChatterAnswer;
  },
  /** Read before each line: whether something came first, and the campaign's revision. */
  async now(sessionId: string, signal?: AbortSignal): Promise<RpgChatterNow> {
    return await unwrap(api.GET('/api/rpg/sessions/{session_id}/chatter/now', { ...at(sessionId), signal })) as RpgChatterNow;
  },
  async view(sessionId: string): Promise<RpgChatterView> {
    return await unwrap(api.GET('/api/rpg/sessions/{session_id}/chatter', at(sessionId))) as RpgChatterView;
  },
};
