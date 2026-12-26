import { Text } from '@mantine/core';
import { useState } from 'react';
import type { EngineView } from './api/musicClient';
import type { SoundChoice } from './sound';
import { SongPicker } from './SongPicker';
import { UploadForm } from './UploadForm';
import { useProjects, useStyles } from './useMusic';

function LearntStyle({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const styles = (useStyles().data?.styles ?? []).filter((style) => style.state === 'ready' && (style.fits || style.id === value));
  // A style that was chosen and deleted since stays visible, so that it can be taken away.
  if (!styles.length && !value) return null;
  return (
    <label>Your style<select value={value} onChange={(event) => onChange(event.currentTarget.value)}>
      <option value="">None</option>
      {value && !styles.some((style) => style.id === value) ? <option value={value}>A style that is gone</option> : null}
      {styles.map((style) => <option key={style.id} value={style.id}>{style.fits ? style.name : `${style.name} (made for ${style.engine_label})`}</option>)}
    </select></label>
  );
}

/** The two ways to say how a song should sound: a learnt style, and a recording. */
export function SoundFields({ value, onChange, engine }: { value: SoundChoice; onChange: (value: Partial<SoundChoice>) => void; engine: EngineView | undefined }) {
  const [uploading, setUploading] = useState(false);
  const [note, setNote] = useState('');
  const projects = useProjects();
  if (!engine) return null;
  return (
    <>
      {engine.info.styles || value.trainedStyle ? <LearntStyle value={value.trainedStyle} onChange={(trainedStyle) => onChange({ trainedStyle })} /> : null}
      {engine.info.sounds_like || value.likeVersion ? (
        <div className="music-like">
          <SongPicker label="Make it sound like" title={value.likeTitle} onPick={(song) => onChange({ likeVersion: song?.versionId ?? '', likeTitle: song?.title ?? '' })} />
          <Text size="xs" className="music-quiet">The song leans towards the recording’s sound: its instruments, mix and way of performing, not its melody or words. A singer may come out sounding like the one in the recording, so use a voice only if its owner agrees.{' '}
            {uploading ? null : <button type="button" className="music-link" onClick={() => { setNote(''); setUploading(true); }}>Upload a recording</button>}</Text>
          {note ? <Text size="xs" role="status">{note}</Text> : null}
        </div>
      ) : null}
      {uploading ? <UploadForm engine={engine} projects={projects.data ?? []} projectId="" onDone={(sent) => { setUploading(false); setNote(sent ? 'The recording is being read in. Choose it here once it is in your library.' : ''); }} /> : null}
    </>
  );
}
