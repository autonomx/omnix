import { useMutation, useQuery } from '@tanstack/react-query';
import { useState, type Dispatch, type SetStateAction } from 'react';
import { errorText, musicClient, musicKeys } from './api/musicClient';
import { withDraft, type CreateForm, type DraftPart } from './createForm';
import { newFormKey } from './musicText';
import { presetIn } from './presets';

/** Has the chat model write the song or its lyrics into the form, one at a time, and can put back what stood there. */
export function useSongDraft(form: CreateForm, setForm: Dispatch<SetStateAction<CreateForm>>, language: string) {
  const [before, setBefore] = useState<{ form: CreateForm; part: DraftPart } | null>(null);
  const draft = useQuery({
    queryKey: musicKeys.draft(form.draftId),
    queryFn: () => musicClient.draft(form.draftId),
    enabled: Boolean(form.draftId),
    refetchInterval: (query) => (query.state.status !== 'error' && ['waiting', 'making'].includes(query.state.data?.state ?? 'waiting') ? 1_000 : false),
  });
  const keep = (part: DraftPart) => setBefore(form.lyrics || (part === 'song' && form.style) ? { form: { ...form, draftId: '' }, part } : null);
  const written = form.draftId && draft.data?.state === 'ready' ? draft.data.draft : null;
  if (written) {
    // Taken into the form as soon as it is there; the form as it was can be put back.
    keep(form.draftPart);
    setForm(withDraft(form, written));
  }
  const ask = useMutation({
    mutationFn: (part: DraftPart) => musicClient.startDraft(part === 'lyrics'
      ? { form_key: newFormKey(), part, description: form.lyricsIdea.trim(), style: form.style.trim(), language, instrumental: false }
      : { form_key: newFormKey(), part, description: form.description.trim(), style: presetIn(form.style)?.style ?? '', language: form.instrumental ? '' : language, instrumental: form.instrumental }),
    onSuccess: (started, part) => setForm((current) => ({ ...current, draftId: started.id, draftPart: part })),
  });
  const drafting = Boolean(form.draftId) && !draft.isError && ['waiting', 'making'].includes(draft.data?.state ?? 'waiting');
  const problem = (part: DraftPart): string => {
    if (ask.isError) return ask.variables === part ? errorText(ask.error) : '';
    if (!form.draftId || form.draftPart !== part) return '';
    return draft.isError ? errorText(draft.error) : draft.data?.state === 'failed' ? draft.data.message : '';
  };
  return {
    keep,
    ask: (part: DraftPart) => ask.mutate(part),
    cancel: () => { musicClient.cancelDraft(form.draftId).catch(() => undefined); setForm((current) => ({ ...current, draftId: '' })); },
    putBack: () => {
      if (!before) return;
      setForm((current) => ({ ...(before.part === 'lyrics' ? { ...current, lyrics: before.form.lyrics } : before.form), key: newFormKey() }));
      setBefore(null);
    },
    busy: drafting || ask.isPending,
    asking: (part: DraftPart) => ask.isPending && ask.variables === part,
    drafting: (part: DraftPart) => drafting && form.draftPart === part,
    making: draft.data?.state === 'making',
    canPutBack: (part: DraftPart) => before?.part === part,
    problem,
  };
}

export type SongDrafting = ReturnType<typeof useSongDraft>;
