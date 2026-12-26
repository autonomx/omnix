import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { errorText, musicClient, type EngineView, type MusicStyle } from './api/musicClient';
import { StylesIcon } from './icons';
import { newFormKey, sizeText } from './musicText';
import { SongList, type PickedSong } from './SongPicker';
import { useRefresh, useStyles } from './useMusic';

/** A recording chosen to teach, how it sounds, and whether the owner has confirmed it may teach. */
interface Teacher extends PickedSong { confirmed: boolean }

function TeacherRow({ teacher, limit, onChange, onRemove }: { teacher: Teacher; limit: number; onChange: (values: Partial<Teacher>) => void; onRemove: () => void }) {
  return (
    <li className="music-teacher" aria-label={teacher.title}>
      <div className="music-take-head"><b>{teacher.title}</b><span className="music-take-actions"><Button size="compact-sm" variant="subtle" onClick={onRemove} aria-label={`Leave out ${teacher.title}`}>Leave out</Button></span></div>
      <label>How it sounds<input value={teacher.style} maxLength={limit} placeholder="Slow folk, fingerpicked guitar, low male voice" onChange={(event) => onChange({ style: event.currentTarget.value })} /></label>
      <label className="music-check"><input type="checkbox" checked={teacher.confirmed} onChange={(event) => onChange({ confirmed: event.currentTarget.checked })} />I confirm this for “{teacher.title}”</label>
    </li>
  );
}

function LearnForm({ engine, wording, fewest, most, onDone }: { engine: EngineView; wording: string; fewest: number; most: number; onDone: () => void }) {
  const refresh = useRefresh();
  const [name, setName] = useState('');
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [again, setAgain] = useState('');
  const key = useRef(newFormKey());
  const learn = useMutation({
    mutationFn: () => musicClient.learnStyle({
      form_key: key.current, name: name.trim(), songs: teachers.map((each) => ({ version_id: each.versionId, caption: each.style.trim(), confirmed: each.confirmed })),
    }),
    onSuccess: () => { refresh(); onDone(); },
  });
  const change = (next: Teacher[]) => { key.current = newFormKey(); learn.reset(); setTeachers(next); };
  const add = (song: PickedSong) => {
    const there = teachers.some((each) => each.versionId === song.versionId);
    setAgain(there ? `“${song.title}” is already chosen.` : '');
    if (!there) change([...teachers, { ...song, confirmed: false }]);
  };
  const problem = teachers.length < fewest ? `Choose at least ${fewest} recordings.`
    : teachers.length > most ? `Choose at most ${most} recordings.`
      : teachers.some((each) => !each.style.trim()) ? 'Say how each recording sounds.'
        : teachers.some((each) => !each.confirmed) ? 'Confirm each recording, or leave it out.'
          : !name.trim() ? 'Give the style a name.' : '';
  return (
    <section className="music-form" aria-label="Teach a style">
      <label>Name of the style<input value={name} maxLength={80} placeholder="My band" onChange={(event) => { key.current = newFormKey(); setName(event.currentTarget.value); }} /></label>
      <Text size="sm">Choose {fewest} to {most} recordings that share the sound you want.</Text>
      <SongList label="Recordings to learn from" onPick={add} />
      {again ? <Text size="xs" role="status">{again}</Text> : null}
      {teachers.length ? (
        <>
          <Text size="xs">{wording} Being allowed to cover a recording isn’t enough. Your confirmation is kept with the style.</Text>
          <ul className="music-teachers">
            {teachers.map((teacher) => <TeacherRow key={teacher.versionId} teacher={teacher} limit={engine.info.style_limit}
              onChange={(values) => change(teachers.map((each) => (each === teacher ? { ...each, ...values } : each)))} onRemove={() => change(teachers.filter((each) => each !== teacher))} />)}
          </ul>
        </>
      ) : null}
      <div className="music-actions">
        <Button size="compact-md" disabled={Boolean(problem)} loading={learn.isPending} onClick={() => learn.mutate()}>Learn this style</Button>
        <Button size="compact-md" variant="subtle" onClick={onDone}>Close</Button>
        {problem ? <Text size="xs">{problem}</Text> : null}
      </div>
      {learn.error ? <Text size="xs" role="alert">{errorText(learn.error)}</Text> : null}
    </section>
  );
}

function StyleRow({ style }: { style: MusicStyle }) {
  const refresh = useRefresh();
  const rename = useMutation({ mutationFn: (name: string) => musicClient.renameStyle(style.id, name), onSettled: refresh });
  const now = useMutation({ mutationFn: () => musicClient.learnNow(style.id), onSettled: refresh });
  const remove = useMutation({ mutationFn: () => musicClient.deleteStyle(style.id), onSettled: refresh });
  const running = style.state === 'waiting' || style.state === 'making';
  const error = rename.error ?? now.error ?? remove.error;
  const ask = running ? `Stop learning “${style.name}”? What was learnt so far is lost.` : `Delete the style “${style.name}”? Songs made with it stay.`;
  const status = style.state === 'waiting' ? style.stage || 'Waiting' : style.state === 'making' ? style.stage || 'Learning' : style.state === 'failed' ? style.error_message || 'This style couldn’t be learnt.'
    : [style.fits ? 'Ready' : `Made for ${style.engine_label}, which isn’t the engine in use`, sizeText(style.byte_size)].join(' · ');
  return (
    <li className={`music-take ${style.state}`} aria-label={style.name}>
      <div className="music-take-head">
        <b>{style.name}</b><small role={running ? 'status' : undefined}>{status}</small>
        <span className="music-take-actions">
          {style.state === 'waiting' && style.waits_for === 'quiet' ? <Button size="compact-sm" variant="light" loading={now.isPending} onClick={() => now.mutate()} title="Doesn’t wait for the quiet minutes: chat replies come without a voice while Omnix learns">Learn it now</Button> : null}
          <Button size="compact-sm" variant="subtle" color="red" loading={remove.isPending} onClick={() => { if (window.confirm(ask)) remove.mutate(); }}>{running ? 'Stop' : 'Delete'}</Button>
        </span>
      </div>
      {style.state === 'making' ? <progress aria-label={`${style.name} progress`} max={1} value={style.progress} /> : null}
      <details>
        <summary>Learnt from {style.songs.length} recordings</summary>
        <label>Name<input key={style.name} defaultValue={style.name} maxLength={80} onBlur={(event) => { const name = event.currentTarget.value.trim(); if (name && name !== style.name) rename.mutate(name); }} /></label>
        <ul>{style.songs.map((song, place) => <li key={song.version_id ?? place}>{song.title}: <small>{song.caption}. Confirmed on {new Date(song.confirmed_at).toLocaleDateString()}.</small></li>)}</ul>
      </details>
      {error ? <Text size="xs" role="alert">{errorText(error)}</Text> : null}
    </li>
  );
}

/** The styles Omnix has learnt from the owner's own recordings, and the way to teach another. */
export function Styles({ engine }: { engine: EngineView | undefined }) {
  const list = useStyles();
  const [teaching, setTeaching] = useState(false);
  const problem = list.error ? <Text size="sm" role="alert">{errorText(list.error)}</Text> : null;
  if (!list.data || !engine) return problem;
  const { styles, wording, fewest_songs: fewest, most_songs: most } = list.data;
  return (
    <section className="music-songs" aria-label="Styles">
      {problem}
      <Text size="sm" className="music-lead">A style is learnt from recordings you choose. Pick it for a new song or a cover, and the song leans towards their sound. Learning runs on this computer and takes the graphics card for a while: until it is done, chat replies may appear as text only.</Text>
      {teaching ? <LearnForm engine={engine} wording={wording} fewest={fewest} most={most} onDone={() => setTeaching(false)} />
        : <div><Button size="compact-md" onClick={() => setTeaching(true)}>Teach a style</Button></div>}
      {styles.length ? <ul className="music-takes">{styles.map((style) => <StyleRow key={style.id} style={style} />)}</ul> : teaching ? null : <div className="music-empty"><StylesIcon /><Text size="sm">No styles yet.</Text></div>}
    </section>
  );
}
