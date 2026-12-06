import { useEffect, useState } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { speakResponse } from './rpgVoices';
import { RpgAutoplaySwitch, RpgSpeakButton } from './RpgSpeakButton';
import './RpgVoicesPanel.css';

type Cast = components['schemas']['RpgVoiceCastResponse'];
type CastRow = Cast['cast'][number];

function selectedSessionId(): string {
  try {
    return window.localStorage.getItem('omnix:rpg:selected-session-id')?.trim() ?? '';
  } catch {
    return '';
  }
}

/**
 * The Voices panel (evolution roadmap EV-13): the narrator and everyone who has spoken, each with their voice, a
 * preview and a choice of any voice offered (the library for one who may clone voices, as a story's writer has); and
 * whether new lines are read by themselves. Only the castable voices are ever given to someone automatically.
 */
export function RpgVoicesPanel() {
  const sessionId = selectedSessionId();
  const [cast, setCast] = useState<Cast | null>(null);
  const [status, setStatus] = useState<{ text: string; tone: 'done' | 'error' } | null>(null);
  const [saving, setSaving] = useState<ReadonlySet<string>>(new Set());

  useEffect(() => {
    if (!sessionId) return;
    void api.GET('/api/rpg/sessions/{session_id}/voices', { params: { path: { session_id: sessionId } } })
      .then(({ data }) => setCast((data as Cast | undefined) ?? null))
      .catch(() => setStatus({ text: 'The voices could not be loaded.', tone: 'error' }));
  }, [sessionId]);

  const choose = async (speakerId: string, name: string, voiceId: string) => {
    setSaving((current) => new Set(current).add(speakerId));
    try {
      const { data, error } = await api.PUT('/api/rpg/sessions/{session_id}/voices/{speaker_id}', {
        params: { path: { session_id: sessionId, speaker_id: speakerId } }, body: { voice_id: voiceId },
      });
      if (error || !data) {
        setStatus({ text: 'That voice cannot be chosen.', tone: 'error' });
        return;
      }
      setCast(data as Cast);
      setStatus({ text: `${name}'s voice chosen.`, tone: 'done' });
    } catch {
      setStatus({ text: 'The voice could not be saved. Try again.', tone: 'error' });
    } finally {
      setSaving((current) => {
        const next = new Set(current);
        next.delete(speakerId);
        return next;
      });
    }
  };

  if (!sessionId) return <p className="rpg-voices-empty">Start a campaign to hear its voices.</p>;
  const voices = cast?.voices ?? [];
  const rows = cast?.cast ?? [];
  // Parts given a voice automatically that share one (a part with no voice yet shares nothing).
  const given = rows.filter((row) => row.chosen_by !== 'player' && voices.some((voice) => voice.voice_id === row.voice_id));
  const sharing = given.length > new Set(given.map((row) => row.voice_id)).size;
  return (
    <section className="rpg-voices" aria-label="Voices">
      <div className="rpg-voices-reading">
        <div>
          <strong>Read the story aloud</strong>
          <span>Each new line in its speaker&apos;s voice, as it arrives.</span>
        </div>
        <RpgAutoplaySwitch />
      </div>
      <p className="rpg-voices-intro">
        Everyone who has spoken in this campaign, and the voice they speak in. Pick another voice to change it.
      </p>
      {sharing ? (
        <p className="rpg-voices-note">
          Only {voices.filter((voice) => voice.castable).length} voices are given out automatically, so some parts
          share one. Choose a voice to tell them apart.
        </p>
      ) : null}
      {status ? <p className={`rpg-voices-status rpg-voices-status-${status.tone}`} role="status">{status.text}</p> : null}
      {cast || status ? null : <p className="rpg-voices-empty">Loading the cast…</p>}
      <ul className="rpg-voices-cast">
        {rows.map((row) => (
          <CastMember key={row.speaker_id} onChoose={(voiceId) => void choose(row.speaker_id, row.name, voiceId)}
            row={row} saving={saving.has(row.speaker_id)} sessionId={sessionId} voices={voices} />
        ))}
      </ul>
    </section>
  );
}

const TAGS = {
  auto: { label: 'Matched to the part', tone: 'auto' },
  none: { label: 'Not cast', tone: 'none' },
  player: { label: 'Your choice', tone: 'player' },
} as const;

function CastMember({ onChoose, row, saving, sessionId, voices }: {
  onChoose: (voiceId: string) => void; row: CastRow; saving: boolean; sessionId: string; voices: Cast['voices'];
}) {
  const known = voices.some((voice) => voice.voice_id === row.voice_id);
  const tag = TAGS[!known ? 'none' : row.chosen_by === 'player' ? 'player' : 'auto'];
  const id = `rpg-voice-${row.speaker_id}`;
  const preview = `voice-preview:${row.speaker_id}`;
  return (
    <li aria-busy={saving} className="rpg-voices-member" data-narrator={row.speaker_id === 'narrator' ? 'true' : undefined}>
      <span aria-hidden="true" className="rpg-voices-badge">{row.name.replace(/^The\s+/i, '').charAt(0).toUpperCase()}</span>
      <div className="rpg-voices-who">
        <label htmlFor={id}>{row.name}</label>
        <span className={`rpg-voices-tag rpg-voices-tag-${tag.tone}`}>{saving ? 'Saving…' : tag.label}</span>
      </div>
      <div className="rpg-voices-choice">
        <select id={id} value={known ? row.voice_id : ''} onChange={(event) => onChoose(event.currentTarget.value)}>
          {known ? null : <option disabled value="">Choose a voice</option>}
          <VoiceOptions label="Cast automatically" voices={voices.filter((voice) => voice.castable)} />
          <VoiceOptions label="Your library" voices={voices.filter((voice) => !voice.castable)} />
        </select>
        <RpgSpeakButton lineKey={preview} speaker={row.name} what="voice"
          onPlay={() => void speakResponse(sessionId, [{ speakerId: row.speaker_id, text: `This is the voice of ${row.name}.` }],
            [preview])} />
      </div>
    </li>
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
