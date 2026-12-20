import { useQuery } from '@tanstack/react-query';
import { rpgChatterClient, type RpgChatterView } from './api/rpgChatterClient';

export function chatterQueryKey(sessionId: string) {
  return ['feature', 'rpg', 'chatter', sessionId] as const;
}

/** The card's last conversations, and what the settings show of chatter. */
export function useRpgChatterView(sessionId: string): RpgChatterView | undefined {
  return useQuery({
    queryKey: chatterQueryKey(sessionId),
    queryFn: () => rpgChatterClient.view(sessionId),
    enabled: Boolean(sessionId),
    retry: false,  // the card stands without it, and asks again at the next turn
  }).data;
}
