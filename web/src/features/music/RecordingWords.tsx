import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type HeardSound } from './api/musicClient';
import { EditedText } from './EditedText';
import { useHeard, useRefresh } from './useMusic';

/** Has speech recognition write down what is sung in an upload, and says how that goes. */
export function ReadWords({ versionId, heard }: { versionId: string; heard: HeardSound }) {
  const refresh = useRefresh();
  const read = useMutation({ mutationFn: () => musicClient.readWords(versionId), onSettled: refresh });
  const stop = useMutation({ mutationFn: () => musicClient.stopReadingWords(versionId), onSettled: refresh });
  const busy = heard.words_state === 'waiting' || heard.words_state === 'making';
  const start = () => { if (!heard.words || window.confirm('Read the words again? What is heard replaces the words that are there.')) read.mutate(); };
  const problem = read.error ?? stop.error;
  return (
    <>
      <div className="music-actions">
        {busy ? (
          <>
            <Text size="sm" role="status">{heard.words_state === 'making' ? 'Reading the words…' : 'The words are read when their turn comes…'}</Text>
            <Button size="compact-sm" variant="subtle" loading={stop.isPending} onClick={() => stop.mutate()}>Cancel</Button>
          </>
        ) : <Button size="compact-sm" variant="light" loading={read.isPending} onClick={start}>{heard.words ? 'Read the words again' : 'Read the words'}</Button>}
        {heard.words_state === 'failed' ? <Button size="compact-sm" variant="subtle" loading={stop.isPending} onClick={() => stop.mutate()}>Put away</Button> : null}
      </div>
      {problem ? <Text size="xs" role="alert">{errorText(problem)}</Text> : heard.words_state === 'failed' ? <Text size="xs" role="alert">{heard.words_message}</Text> : null}
    </>
  );
}

/** The words of the chosen recording, and whether the chat model writes new ones the way they are written. */
export function RecordingWords({ versionId, like, onLike }: { versionId: string; like: boolean; onLike: (like: boolean) => void }) {
  const heard = useHeard(versionId).data;
  if (!heard || (!heard.words && !heard.can_change_words)) return null;
  const lines = heard.words.split('\n').length;
  return (
    <>
      <details className="music-known">
        <summary>{heard.words ? `Its words (${lines === 1 ? 'one line' : `${lines} lines`})` : 'Its words aren’t known yet'}</summary>
        <div>
          {heard.can_change_words ? (
            <>
              <Text size="xs" className="music-quiet">Omnix can write down what is sung. It mishears some words, most where several people sing together, so correct them, or paste the real lyrics.</Text>
              <EditedText key={versionId} label="Words of the recording" rows={Math.min(12, Math.max(4, lines))} maxLength={8_000} value={heard.words} placeholder={'[Verse 1]\nThe mill road is quiet tonight'}
                onSave={(lyrics) => musicClient.changeVersion(versionId, { lyrics: lyrics.trim() })} />
              <ReadWords versionId={versionId} heard={heard} />
            </>
          ) : <pre>{heard.words}</pre>}
        </div>
      </details>
      <label className="music-check"><input type="checkbox" checked={like} disabled={!like && !heard.words} onChange={(event) => onLike(event.currentTarget.checked)} />
        <span>Write in the style of these words<small>{heard.words || like ? 'The chat model takes on who speaks, the tone, the rhymes and how the chorus comes back, and writes new lines about your subject.' : 'Read or paste the recording’s words first.'}</small></span></label>
    </>
  );
}
