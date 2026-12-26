/** Whether the player is listening to a song of the journal's, so that the scene's music gives way to it. */
import { useSyncExternalStore } from 'react';

let listening = false;
const listeners = new Set<() => void>();

export function setListening(now: boolean): void {
  if (listening === now) return;
  listening = now;
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useListening(): boolean {
  return useSyncExternalStore(subscribe, () => listening, () => false);
}
