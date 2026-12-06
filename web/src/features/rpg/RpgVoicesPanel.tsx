import { useEffect, useState } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { speakResponse, useVoiceAutoplay } from './rpgVoices';

type Cast = components['schemas']['RpgVoiceCastResponse'];

function selectedSessionId(): string {
  try {
    return window.localStorage.getItem('omnix:rpg:selected-session-id')?.trim() ?? '';
  } catch {
    return '';
  }
}

/**
 * The Voices panel (evolution roadmap EV-13): the narrator and everyone who has spoken, each with their voice, a
 * preview and a choice of any voice in the library (as a story's writer has); and whether responses play by
 * themselves. Only the castable voices are ever given to someone automatically.
 */
export function RpgVoicesPanel() {
  const sessionId = selectedSessionId();
  const [cast, setCast] = useState<Cast | null>(null);
  const [autoplay, setAutoplay] = useVoiceAutoplay();
  const [status, setStatus] = useState('');

  useEffect(() => {
    if (!sessionId) return;
    void api.GET('/api/rpg/sessions/{session_id}/voices', { params: { path: { session_id: sessionId } } })
      .then(({ data }) => setCast((data as Cast | undefined) ?? null))
      .catch(() => setStatus('The voices could not be loaded.'));
  }, [sessionId]);

  const choose = async (speakerId: string, voiceId: string) => {
    const { data, error } = await api.PUT('/api/rpg/sessions/{session_id}/voices/{speaker_id}', {
      params: { path: { session_id: sessionId, speaker_id: speakerId } }, body: { voice_id: voiceId },
    });
    if (error || !data) {
      setStatus('That voice cannot be chosen.');
      return;
    }
    setCast(data as Cast);
    setStatus('Voice chosen.');
  };

  if (!sessionId) return <p>Start a campaign to hear its voices.</p>;
  const voices = cast?.voices ?? [];
  return (
    <section className="rpg-voices" aria-label="Voices">
      <label>
        <input checked={autoplay} type="checkbox" onChange={(event) => setAutoplay(event.currentTarget.checked)} /> Read
        each new line aloud when it is ready
      </label>
      {status ? <p role="status">{status}</p> : null}
      <ul className="rpg-voices-cast">
        {(cast?.cast ?? []).map((row) => {
          const known = voices.some((voice) => voice.voice_id === row.voice_id);
          const tag = !known ? 'Not cast' : row.chosen_by === 'player' ? 'Your choice' : 'Matched to the part';
          return (
            <li key={row.speaker_id}>
              <label htmlFor={`rpg-voice-${row.speaker_id}`}>{row.name}</label>
              <span className="rpg-voices-tag">{tag}</span>
              <select id={`rpg-voice-${row.speaker_id}`} value={known ? row.voice_id : ''}
                onChange={(event) => void choose(row.speaker_id, event.currentTarget.value)}>
                {known ? null : <option disabled value="">Choose a voice</option>}
                <VoiceOptions label="Cast automatically" voices={voices.filter((voice) => voice.castable)} />
                <VoiceOptions label="Your library" voices={voices.filter((voice) => !voice.castable)} />
              </select>
              <button type="button" onClick={() => void speakResponse(sessionId, [{ speakerId: row.speaker_id, text: `This is the voice of ${row.name}.` }])}>
                Preview
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function VoiceOptions({ label, voices }: { label: string; voices: Cast['voices'] }) {
  if (!voices.length) return null;
  return (
    <optgroup label={label}>
      {voices.map((voice) => (
        <option key={voice.voice_id} value={voice.voice_id}>{voice.name}{voice.description ? ` — ${voice.description}` : ''}</option>
      ))}
    </optgroup>
  );
}
