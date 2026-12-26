/**
 * A reply that can't be spoken because a song is being made (the Music Studio's plan, section 7): the text stands, and
 * this notice says that the voice is back after the song and can stop it. The page that asked for the speech reports
 * the refusal with a way to ask again; the notice goes away once the voice is back.
 */
import { useEffect, useState, useSyncExternalStore } from 'react';
import { voiceApiClient } from './api/voiceClient';

/** What the gateway answers, or sends on the socket, while a song has the graphics card. */
export const MUSIC_HAS_GPU = 'music_has_gpu';
/** The same answer's HTTP status. */
export const SONG_IN_THE_WAY_STATUS = 423;
const POLL_MS = 3000;

type Refused = { speakAgain: () => void };

let refused: Refused | null = null;
const listeners = new Set<() => void>();

function set(next: Refused | null): void {
  refused = next;
  listeners.forEach((listener) => listener());
}

/** Speech was refused for a song. `speakAgain` runs if the listener stops the song. */
export function speechWaitsForSong(speakAgain: () => void): void {
  set({ speakAgain });
}

/** Whoever asked for the speech asked for something else. */
export function forgetSpeechWaitingForSong(): void {
  if (refused) set(null);
}

function useRefused(): Refused | null {
  return useSyncExternalStore((listener) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  }, () => refused, () => null);
}

export function useSpeechWaitsForSong(): boolean {
  return useRefused() !== null;
}

export function VoiceSongNotice({ className }: { className?: string }) {
  const waiting = useRefused();
  const [stopping, setStopping] = useState(false);

  useEffect(() => forgetSpeechWaitingForSong, []);  // the page was left: nothing is spoken on another one

  useEffect(() => {
    if (!waiting) {
      setStopping(false);
      return undefined;
    }
    let over = false;
    const look = async () => {
      const song = await voiceApiClient.voiceSong().catch(() => null);
      if (over || !song || song.away) return;
      set(null);
      // Without the button the reader has moved on by now: only a song they stopped is followed by the speech.
      if (stopping) waiting.speakAgain();
    };
    const timer = window.setInterval(() => void look(), POLL_MS);
    if (stopping) void voiceApiClient.stopVoiceSong().catch(() => null).then(() => { if (!over) return look(); });
    return () => {
      over = true;
      window.clearInterval(timer);
    };
  }, [stopping, waiting]);

  if (!waiting) return null;
  return (
    <p className={className} role="status">
      {stopping ? 'Stopping the song. The voice is on its way back. ' : 'A song is being made. The voice is back after this song. '}
      <button disabled={stopping} onClick={() => setStopping(true)} type="button">Stop the song</button>
    </p>
  );
}
