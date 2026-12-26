import { Button, Text } from '@mantine/core';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { errorText, musicClient, musicKeys, type EngineView } from './api/musicClient';
import { emptyForm, formProblem, loadForm, songFrom, storeForm, withDraft, type CreateForm } from './createForm';
import { languageName, newFormKey } from './musicText';
import { useRefresh } from './useMusic';

const SECTIONS = ['Verse', 'Pre-Chorus', 'Chorus', 'Bridge', 'Outro'];
const KEYS = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'].flatMap((note) => [`${note} major`, `${note} minor`]);
const TIME_SIGNATURES = { '': 'Any', 2: '2/4', 3: '3/4', 4: '4/4', 6: '6/8' } as const;

function Count({ text, limit }: { text: string; limit: number }) {
  return <small className={text.length > limit ? 'music-count over' : 'music-count'}>{text.length} / {limit}</small>;
}

/** A new song: described for the chat model to write, or written here. Nothing is made before "Make two takes". */
export function CreateSongForm({ engine, error }: { engine: EngineView | undefined; error: unknown }) {
  const refresh = useRefresh();
  const [form, setForm] = useState<CreateForm>(loadForm);
  const [before, setBefore] = useState<CreateForm | null>(null);
  const [note, setNote] = useState('');
  const lyricsBox = useRef<HTMLTextAreaElement>(null);
  const sent = useRef('');
  useEffect(() => { storeForm(form); }, [form]);

  const change = (values: Partial<CreateForm>) => { setNote(''); setForm((current) => ({ ...current, ...values, key: newFormKey() })); };
  const language = form.language || engine?.settings.language || 'en';

  const draft = useQuery({
    queryKey: musicKeys.draft(form.draftId),
    queryFn: () => musicClient.draft(form.draftId),
    enabled: Boolean(form.draftId),
    refetchInterval: (query) => (query.state.status !== 'error' && ['waiting', 'making'].includes(query.state.data?.state ?? 'waiting') ? 1_000 : false),
  });
  const written = form.draftId && draft.data?.state === 'ready' ? draft.data.draft : null;
  if (written) {
    // Taken into the form as soon as it is there; the form as it was can be put back.
    setBefore(form.style || form.lyrics ? { ...form, draftId: '' } : null);
    setForm(withDraft(form, written));
  }
  const drafting = Boolean(form.draftId) && !draft.isError && ['waiting', 'making'].includes(draft.data?.state ?? 'waiting');
  const ask = useMutation({
    mutationFn: () => musicClient.startDraft({ form_key: newFormKey(), description: form.description.trim(), language: form.instrumental ? '' : language, instrumental: form.instrumental }),
    onSuccess: (started) => setForm((current) => ({ ...current, draftId: started.id })),
  });
  const stopDraft = () => { musicClient.cancelDraft(form.draftId).catch(() => undefined); setForm((current) => ({ ...current, draftId: '' })); };

  const submit = useMutation({
    mutationFn: () => musicClient.submit(songFrom(form, language)),
    onSuccess: (request) => {
      if (request.id === sent.current) {
        // The same form again is the same request. A person who presses on wants the song once more.
        setNote('You already asked for this song. Press again to have it made once more.');
        setForm((current) => ({ ...current, key: newFormKey() }));
      }
      sent.current = request.id;
      refresh();
    },
  });

  const projects = useQuery({ queryKey: musicKeys.projects, queryFn: () => musicClient.projects() });
  const limits = { style: engine?.info.style_limit ?? 512, lyrics: engine?.info.lyrics_limit ?? 4_096, longest: engine?.info.longest_seconds ?? 240 };
  const problem = formProblem(form, limits);
  const blank = !form.style && !form.lyrics;

  const addSection = (name: string) => {
    const box = lyricsBox.current;
    const at = box?.selectionStart ?? form.lyrics.length;
    const head = form.lyrics.slice(0, at).replace(/\s+$/, '');
    const tag = `${head ? `${head}\n\n` : ''}[${name}]\n`;
    change({ lyrics: tag + form.lyrics.slice(at).replace(/^\n+/, '') });
    requestAnimationFrame(() => { box?.focus(); box?.setSelectionRange(tag.length, tag.length); });
  };

  return (
    <form className="music-form" aria-label="New song" onSubmit={(event) => { event.preventDefault(); if (!problem) submit.mutate(); }}>
      {error ? <Text size="sm" role="alert">{errorText(error)}</Text> : null}
      <fieldset className="music-describe">
        <legend>Describe it</legend>
        <textarea aria-label="Describe the song" rows={3} maxLength={4_000} value={form.description} placeholder="A slow country song about leaving home, female voice"
          onChange={(event) => { const description = event.currentTarget.value; setForm((current) => ({ ...current, description })); }} />
        <div className="music-actions">
          {drafting ? <><Text size="sm" role="status">{draft.data?.state === 'making' ? 'Writing the song…' : 'Waiting for the chat model…'}</Text><Button size="compact-sm" variant="subtle" onClick={stopDraft}>Cancel</Button></>
            : <Button size="compact-sm" variant="light" loading={ask.isPending} disabled={form.description.trim().length < 3} onClick={() => ask.mutate()}>Write style and lyrics</Button>}
          {before ? <Button size="compact-sm" variant="subtle" onClick={() => { setForm({ ...before, key: newFormKey() }); setBefore(null); }}>Put back what I had</Button> : null}
        </div>
        {draft.data?.state === 'failed' && form.draftId ? <Text size="xs" role="alert">{draft.data.message}</Text> : null}
        {ask.isError || (draft.isError && form.draftId) ? <Text size="xs" role="alert">{errorText(ask.error ?? draft.error)}</Text> : null}
      </fieldset>

      <fieldset className="music-write">
        <legend>Write it</legend>
        <label>Title<input value={form.title} maxLength={200} placeholder="Untitled" onChange={(event) => change({ title: event.currentTarget.value })} /></label>
        <label><span className="music-label">Style<Count text={form.style} limit={limits.style} /></span>
          <textarea aria-label="Style" rows={3} value={form.style} placeholder="Country ballad, warm acoustic guitar, brushed drums, female voice, close and dry" onChange={(event) => change({ style: event.currentTarget.value })} />
        </label>
        <label className="music-check"><input type="checkbox" checked={form.instrumental} onChange={(event) => change({ instrumental: event.currentTarget.checked })} />Instrumental</label>
        {form.instrumental ? null : (
          <div className="music-lyrics">
            <span className="music-label"><label htmlFor="music-lyrics">Lyrics</label><Count text={form.lyrics} limit={limits.lyrics} /></span>
            <div className="music-sections" role="group" aria-label="Add a section">
              {SECTIONS.map((name) => <button key={name} type="button" onClick={() => addSection(name)}>+ {name}</button>)}
            </div>
            <textarea id="music-lyrics" ref={lyricsBox} rows={14} value={form.lyrics} placeholder={'[Verse 1]\nThe mill road is quiet tonight'} onChange={(event) => change({ lyrics: event.currentTarget.value })} />
          </div>
        )}
        <div className="music-row">
          {form.instrumental ? null : (
            <label>Language<select value={language} onChange={(event) => change({ language: event.currentTarget.value })}>
              {(engine?.info.languages.length ? engine.info.languages : [language]).map((code) => <option key={code} value={code}>{languageName(code)}</option>)}
            </select></label>
          )}
          <label>Length<input value={form.length} inputMode="numeric" placeholder={form.instrumental ? '2:00' : 'From the lyrics'} onChange={(event) => change({ length: event.currentTarget.value })} /></label>
          <label>Tempo<input value={form.tempo} inputMode="numeric" placeholder="Any" onChange={(event) => change({ tempo: event.currentTarget.value })} /></label>
          <label>Key<input value={form.musicalKey} list="music-keys" maxLength={20} placeholder="Any" onChange={(event) => change({ musicalKey: event.currentTarget.value })} /></label>
          <datalist id="music-keys">{KEYS.map((key) => <option key={key} value={key} />)}</datalist>
          <label>Time signature<select value={form.timeSignature} onChange={(event) => change({ timeSignature: event.currentTarget.value as CreateForm['timeSignature'] })}>
            {(['', '2', '3', '4', '6'] as const).map((value) => <option key={value} value={value}>{TIME_SIGNATURES[value]}</option>)}
          </select></label>
          {projects.data?.length ? (
            <label>Project<select value={form.projectId} onChange={(event) => change({ projectId: event.currentTarget.value })}>
              <option value="">None</option>{projects.data.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select></label>
          ) : null}
        </div>
      </fieldset>

      <div className="music-actions">
        <Button type="submit" disabled={Boolean(problem)} loading={submit.isPending}>Make two takes</Button>
        <Button variant="subtle" onClick={() => { setBefore(blank ? null : { ...form, draftId: '' }); setForm(emptyForm()); }}>Clear</Button>
        {problem && !blank ? <Text size="xs">{problem}</Text> : null}
      </div>
      {note ? <Text size="xs" role="status">{note}</Text> : null}
      {submit.isError ? <Text size="xs" role="alert">{errorText(submit.error)}</Text> : null}
    </form>
  );
}
