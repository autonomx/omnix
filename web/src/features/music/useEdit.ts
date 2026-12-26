import { useMutation } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { musicClient, type SongRequest } from './api/musicClient';
import { newFormKey } from './musicText';
import { useRefresh } from './useMusic';

type WithoutKey<T> = T extends unknown ? Omit<T, 'form_key'> : never;
export type SongEdit = WithoutKey<SongRequest>;

/** Sends an edit. The same edit sent twice in a row is one request; once more asks for it again, and says so. */
export function useEdit(done = 'Two takes are on their way.') {
  const refresh = useRefresh();
  const last = useRef({ edit: '', key: '' });
  const answered = useRef('');
  const [note, setNote] = useState('');
  const send = useMutation({
    mutationFn: (edit: SongEdit) => {
      const text = JSON.stringify(edit);
      if (text !== last.current.edit) last.current = { edit: text, key: newFormKey() };
      return musicClient.submit({ ...edit, form_key: last.current.key } as SongRequest);
    },
    onMutate: () => setNote(''),
    onSuccess: (request) => {
      if (request.id === answered.current) {
        last.current = { edit: '', key: '' };
        setNote('You already asked for this. Press again to have it made once more.');
      } else setNote(done);
      answered.current = request.id;
      refresh();
    },
  });
  /** What was sent is settled: the same edit is a new request from now on. */
  const forget = () => { last.current = { edit: '', key: '' }; };
  return { send, note, forget };
}
