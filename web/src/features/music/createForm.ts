import type { CreateSong, DraftInput, SongDraft } from './api/musicClient';
import { newFormKey, secondsFrom } from './musicText';
import { noSound, recordingLeads, soundInputs, soundProblem, type SoundChoice } from './sound';

/** What the chat model is asked to write: the whole song, or its lyrics alone. */
export type DraftPart = NonNullable<DraftInput['part']>;

/** The Create form as typed. It is kept in the browser, so that leaving the page doesn't lose a song's words. */
export interface CreateForm extends SoundChoice {
  key: string;
  /** Which half of the page is open: the chat model writes the words, or the owner does. */
  mode: 'describe' | 'write';
  /** How many takes to make at once. */
  takes: number;
  description: string;
  title: string;
  projectId: string;
  style: string;
  lyrics: string;
  /** What the chat model is to write lyrics about. */
  lyricsIdea: string;
  language: string;
  instrumental: boolean;
  tempo: string;
  musicalKey: string;
  timeSignature: '' | '2' | '3' | '4' | '6';
  length: string;
  /** The draft that is being written. */
  draftId: string;
  draftPart: DraftPart;
  /** The last request this form made. */
  sent: string;
}

const STORED_AS = 'omnix.music.create.v1';

/** As many as one request can make at once. */
export const MOST_TAKES = 8;

export function emptyForm(takes = 2): CreateForm {
  return {
    key: newFormKey(), mode: 'describe', takes, description: '', title: '', projectId: '', style: '', lyrics: '', lyricsIdea: '', language: '', instrumental: false,
    tempo: '', musicalKey: '', timeSignature: '', length: '', draftId: '', draftPart: 'song', sent: '', ...noSound,
  };
}

export function loadForm(): CreateForm {
  try {
    const stored = JSON.parse(localStorage.getItem(STORED_AS) ?? 'null') as Partial<CreateForm> | null;
    // A form from before there were two halves opens on the half its words are in.
    return { ...emptyForm(), ...(stored?.lyrics || stored?.style ? { mode: 'write' as const } : {}), ...stored };
  } catch {
    return emptyForm();
  }
}

export function storeForm(form: CreateForm): void {
  try {
    localStorage.setItem(STORED_AS, JSON.stringify(form));
  } catch {
    // No storage: the form lasts as long as the page.
  }
}

export function withDraft(form: CreateForm, draft: SongDraft): CreateForm {
  if (form.draftPart === 'lyrics') return { ...form, draftId: '', key: newFormKey(), lyrics: draft.lyrics };
  return {
    ...form, mode: 'write', draftId: '', key: newFormKey(), title: draft.title, style: draft.style,
    lyrics: form.instrumental ? form.lyrics : draft.lyrics, tempo: draft.tempo ? String(draft.tempo) : '',
    musicalKey: draft.musical_key, timeSignature: draft.time_signature as CreateForm['timeSignature'],
  };
}

/** What keeps the form from being sent, in words for the owner; empty when nothing does. */
export function formProblem(form: CreateForm, limits: { style: number; lyrics: number; longest: number }): string {
  if (!form.instrumental && !form.lyrics.trim()) return 'Write some lyrics, or choose Instrumental.';
  const sound = soundProblem(form.style, form);
  if (sound) return sound;
  if (form.instrumental && !form.style.trim() && !recordingLeads(form)) return 'Describe the style.';
  if (form.style.length > limits.style) return `The style can have at most ${limits.style} characters.`;
  if (!form.instrumental && form.lyrics.length > limits.lyrics) return `The lyrics can have at most ${limits.lyrics} characters.`;
  const tempo = Number(form.tempo);
  if (form.tempo.trim() && !(tempo >= 30 && tempo <= 300)) return 'The tempo is between 30 and 300 beats a minute.';
  if (form.length.trim()) {
    const seconds = secondsFrom(form.length);
    if (seconds === null || seconds < 10) return 'Write the length as minutes and seconds, such as 3:20. The shortest is 0:10.';
    if (seconds > limits.longest) return `A song can be at most ${Math.floor(limits.longest / 60)}:${String(limits.longest % 60).padStart(2, '0')} long.`;
  }
  return '';
}

export function songFrom(form: CreateForm, language: string): CreateSong {
  return {
    operation: 'create', form_key: form.key, title: form.title.trim(), project_id: form.projectId || null,
    lyrics: form.instrumental ? '' : form.lyrics.trim(), language: form.instrumental ? '' : language, instrumental: form.instrumental,
    tempo: form.tempo.trim() ? Number(form.tempo) : null, musical_key: form.musicalKey.trim(), time_signature: form.timeSignature,
    length_seconds: form.length.trim() ? secondsFrom(form.length) : null, ...soundInputs(form.style, form),
  };
}
