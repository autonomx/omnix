import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';
import { musicClient, musicKeys, type MusicRequest, type MusicTake } from './api/musicClient';

const UNFINISHED_MS = 2_000;
const ENGINE_MS = 5_000;

export const isUnfinished = (take: MusicTake): boolean => take.state === 'waiting' || take.state === 'making';

const anyUnfinished = (requests: MusicRequest[] | undefined): boolean => Boolean(requests?.some((request) => request.takes.some(isUnfinished)));

/** The requests with takes to listen to or wait for, asked for again while one is being made. */
export function useRequests(songId = '') {
  return useQuery({
    queryKey: [...musicKeys.requests, songId],
    queryFn: () => musicClient.requests(songId),
    refetchInterval: (query) => (anyUnfinished(query.state.data) ? UNFINISHED_MS : false),
  });
}

/** The engine and where it stands. */
export function useEngine(busy = false) {
  return useQuery({ queryKey: musicKeys.engine, queryFn: () => musicClient.engine(), refetchInterval: busy ? ENGINE_MS : 6 * ENGINE_MS });
}

/** Ask again for everything the studio shows, after something was changed. */
export function useRefresh(): () => void {
  const queryClient = useQueryClient();
  return useCallback(() => { void queryClient.invalidateQueries({ queryKey: musicKeys.all }); }, [queryClient]);
}
