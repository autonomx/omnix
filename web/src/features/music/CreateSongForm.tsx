import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { emptyForm, formProblem, loadForm, songFrom, storeForm, type CreateForm } from './createForm';
import { DraftActions } from './DraftActions';
import { newFormKey } from './musicText';
import { KeyField, LanguageField, TempoField, TimeSignatureField } from './songFields';
import { SoundFields } from './SoundFields';
import { useProjects, useRefresh } from './useMusic';
import { useSongDraft } from './useSongDraft';

const SECTIONS = ['Verse', 'Pre-Chorus', 'Chorus', 'Bridge', 'Outro'];

function Count({ text, limit }: { text: string; limit: number }) {
  return <small className={text.length > limit ? 'music-count over' : 'music-count'}>{text.length} / {limit}</small>;
}

/** A new song: described for the chat model to write, or written here. Nothing is made before "Make two takes". */
export function CreateSongForm({ engine, error }: { engine: EngineView | undefined; error: unknown }) {
  const refresh = useRefresh();
  const [form, setForm] = useState<CreateForm>(loadForm);
  const [note, setNote] = useState('');
  const lyricsBox = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { storeForm(form); }, [form]);

  const change = (values: Partial<CreateForm>) => { setNote(''); setForm((current) => ({ ...current, ...values, key: newFormKey() })); };
  const language = form.language || engine?.settings.language || 'en';
  const projects = useProjects();
  // The form is kept in the browser, where its project may outlive the one in the library.
  const projectId = projects.data && !projects.data.some((project) => project.id === form.projectId) ? '' : form.projectId;

  const drafts = useSongDraft(form, setForm, language);

  const submit = useMutation({
    mutationFn: () => musicClient.submit(songFrom({ ...form, projectId }, language)),
    onSuccess: (request) => {
      // The same form again is the same request. A person who presses on wants the song once more.
      const again = request.id === form.sent;
      if (again) setNote('You already asked for this song. Press again to have it made once more.');
      setForm((current) => ({ ...current, sent: request.id, key: again ? newFormKey() : current.key }));
    },
    // Also after an error: the project may have been deleted elsewhere.
    onSettled: refresh,
  });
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
        <Text size="xs" className="music-quiet">Say what you want in a sentence, and the chat model fills in the rest for you to change.</Text>
        <textarea aria-label="Describe the song" rows={3} maxLength={4_000} value={form.description} placeholder="A slow country song about leaving home, female voice"
          onChange={(event) => { const description = event.currentTarget.value; setForm((current) => ({ ...current, description })); }} />
        <DraftActions part="song" label="Write style and lyrics" idea={form.description} drafts={drafts} />
      </fieldset>

      <fieldset className="music-write">
        <legend>Write it</legend>
        <label>Title<input value={form.title} maxLength={200} placeholder="Untitled" onChange={(event) => change({ title: event.currentTarget.value })} /></label>
        <label><span className="music-label">Style<Count text={form.style} limit={limits.style} /></span>
          <textarea aria-label="Style" rows={3} value={form.style} placeholder="Country ballad, warm acoustic guitar, brushed drums, female voice, close and dry" onChange={(event) => change({ style: event.currentTarget.value })} />
        </label>
        <label className="music-check chip"><input type="checkbox" checked={form.instrumental} onChange={(event) => change({ instrumental: event.currentTarget.checked })} />Instrumental</label>
        {form.instrumental ? null : (
          <div className="music-lyrics">
            <span className="music-label"><label htmlFor="music-lyrics">Lyrics</label><Count text={form.lyrics} limit={limits.lyrics} /></span>
            <textarea aria-label="What the lyrics are about" rows={2} maxLength={4_000} value={form.lyricsIdea} placeholder="Say what they are about, and the chat model writes them: leaving home at dawn, a hopeful chorus"
              onChange={(event) => { const lyricsIdea = event.currentTarget.value; setForm((current) => ({ ...current, lyricsIdea })); }} />
            <DraftActions part="lyrics" label="Write lyrics" idea={form.lyricsIdea} drafts={drafts} />
            <div className="music-sections" role="group" aria-label="Add a section">
              {SECTIONS.map((name) => <button key={name} type="button" onClick={() => addSection(name)}>+ {name}</button>)}
            </div>
            <textarea id="music-lyrics" ref={lyricsBox} rows={10} value={form.lyrics} placeholder={'[Verse 1]\nThe mill road is quiet tonight'} onChange={(event) => change({ lyrics: event.currentTarget.value })} />
          </div>
        )}
        <b className="music-part-name">Details</b>
        <div className="music-row">
          {form.instrumental ? null : <LanguageField value={language} onChange={(value) => change({ language: value })} engine={engine} />}
          <label>Length<input value={form.length} inputMode="numeric" placeholder={form.instrumental ? '2:00' : 'From the lyrics'} onChange={(event) => change({ length: event.currentTarget.value })} /></label>
          <TempoField value={form.tempo} onChange={(tempo) => change({ tempo })} />
          <KeyField value={form.musicalKey} onChange={(musicalKey) => change({ musicalKey })} />
          <TimeSignatureField value={form.timeSignature} onChange={(value) => change({ timeSignature: value as CreateForm['timeSignature'] })} />
          {projects.data?.length ? (
            <label>Project<select value={projectId} onChange={(event) => change({ projectId: event.currentTarget.value })}>
              <option value="">None</option>{projects.data.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
            </select></label>
          ) : null}
        </div>
        {engine?.info.may_end_early && form.length.trim() ? <Text size="xs">{engine.info.label} ends a song where its music ends, so it can be shorter than you ask.</Text> : null}
        <SoundFields value={form} onChange={change} engine={engine} />
      </fieldset>

      <div className="music-actions music-submit">
        <Button type="submit" size="md" disabled={Boolean(problem)} loading={submit.isPending}>Make two takes</Button>
        <Button variant="subtle" onClick={() => { drafts.keep('song'); setForm(emptyForm()); }}>Clear</Button>
        {problem && !blank ? <Text size="xs">{problem}</Text> : null}
      </div>
      {note ? <Text size="xs" role="status">{note}</Text> : null}
      {submit.isError ? <Text size="xs" role="alert">{errorText(submit.error)}</Text> : null}
    </form>
  );
}
