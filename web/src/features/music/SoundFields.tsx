import { Text } from '@mantine/core';
import { useQuery } from '@tanstack/react-query';
import { useEffect, useId, useState } from 'react';
import { ApiError } from '../../api/errors';
import { musicClient, musicKeys, type EngineView } from './api/musicClient';
import { HeardSound } from './HeardSound';
import { RecordingWords } from './RecordingWords';
import { hasRecording, recordingLeads, type SoundChoice } from './sound';
import { SongPicker } from './SongPicker';
import { UploadForm } from './UploadForm';
import { isUnfinished, useProjects, useStyles } from './useMusic';

const READING_MS = 2_000;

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

/** An upload that is being read in chooses itself once it is in the library. Returns why it couldn't. */
function useReadIn({ likeRequest }: SoundChoice, onChange: (value: Partial<SoundChoice>) => void): string {
  const [failed, setFailed] = useState('');
  const { data, error } = useQuery({
    queryKey: musicKeys.request(likeRequest), queryFn: () => musicClient.request(likeRequest), enabled: Boolean(likeRequest),
    refetchInterval: READING_MS, retry: false,
  });
  useEffect(() => {
    if (!likeRequest) return;
    const take = data?.takes[0];
    const gone = error instanceof ApiError && error.status === 404;
    if (take?.version_id) {
      setFailed('');
      onChange({ likeVersion: take.version_id, likeRequest: '' });
    } else if (gone || (data && (!take || !isUnfinished(take)))) {
      setFailed((!gone && take?.error_message) || 'The recording wasn’t read in. Upload it again.');
      onChange({ likeRequest: '', likeTitle: '' });
    }
    // Only an answer changes something: `onChange` is another one at every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [likeRequest, data, error]);
  return likeRequest ? '' : failed;
}

interface SoundFieldsProps {
  value: SoundChoice;
  onChange: (value: Partial<SoundChoice>) => void;
  engine: EngineView | undefined;
  instrumental: boolean;
  /** Whether the chat model can write lyrics here, which may then take after the recording's. */
  drafts?: boolean;
}

/** How a song should sound besides its style text: a learnt style, a recording with what it is to lead, and who sings. */
export function SoundFields({ value, onChange, engine, instrumental, drafts = false }: SoundFieldsProps) {
  const [uploading, setUploading] = useState(false);
  const failed = useReadIn(value, onChange);
  const group = useId();
  const projects = useProjects();
  if (!engine) return null;
  const chosen = hasRecording(value);
  const lead = (soundFrom: SoundChoice['soundFrom'], label: string, about: string) => (
    <label className="music-check"><input type="radio" name={group} checked={value.soundFrom === soundFrom} onChange={() => onChange({ soundFrom })} /><span>{label}<small>{about}</small></span></label>
  );
  return (
    <>
      {engine.info.styles || value.trainedStyle ? <LearntStyle value={value.trainedStyle} onChange={(trainedStyle) => onChange({ trainedStyle })} /> : null}
      {engine.info.sounds_like || chosen ? (
        <div className="music-like">
          <SongPicker label="Make it sound like" title={value.likeRequest ? `${value.likeTitle} (being read in)` : value.likeTitle}
            onPick={(song) => onChange({ likeVersion: song?.versionId ?? '', likeTitle: song?.title ?? '', likeRequest: '', likeWords: false })} />
          {value.likeRequest ? <Text size="xs" role="status">The recording is being read in. It is used as soon as it is in your library.</Text> : null}
          {failed ? <Text size="xs" role="alert">{failed}</Text> : null}
          {chosen ? (
            <div className="music-leads" role="radiogroup" aria-label="What leads the sound">
              <span>What leads the sound?</span>
              {lead('recording', 'The recording', 'The music model listens to it and follows what it hears. Your style text isn’t used.')}
              {lead('style', 'My style text', 'The song follows your words and only leans towards the recording.')}
            </div>
          ) : null}
          {value.likeVersion && recordingLeads(value) ? <HeardSound versionId={value.likeVersion} engine={engine} /> : null}
          {value.likeVersion && drafts && !instrumental ? <RecordingWords versionId={value.likeVersion} like={value.likeWords} onLike={(likeWords) => onChange({ likeWords })} /> : null}
          <Text size="xs" className="music-quiet">The song takes on the recording’s sound: its instruments, mix and way of performing, not its melody or words. To keep the tune, open the recording in your library and make a cover of it. A singer may come out sounding like the one in the recording, so use a voice only if its owner agrees.{' '}
            {uploading ? null : <button type="button" className="music-link" onClick={() => setUploading(true)}>Upload a recording</button>}</Text>
        </div>
      ) : null}
      {instrumental ? null : (
        <>
          <label>Singer<select value={value.singer} onChange={(event) => onChange({ singer: event.currentTarget.value as SoundChoice['singer'] })}>
            <option value="">{recordingLeads(value) ? 'As the music model hears it' : 'As the style says'}</option>
            <option value="male">A man</option>
            <option value="female">A woman</option>
          </select></label>
          {recordingLeads(value) && !value.singer ? <Text size="xs" className="music-quiet">The music model can mistake a man for a woman, or the other way round. Choose the singer to be sure what it is asked for.</Text> : null}
        </>
      )}
      {uploading ? (
        <UploadForm engine={engine} projects={projects.data ?? []} projectId="" onDone={(request, title) => {
          setUploading(false);
          if (request) onChange({ likeVersion: '', likeRequest: request.id, likeTitle: request.title || title, likeWords: false });
        }} />
      ) : null}
    </>
  );
}
