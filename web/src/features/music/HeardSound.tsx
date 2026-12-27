import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { EditedText } from './EditedText';
import { newFormKey } from './musicText';
import { isUnfinished, useHeard, useRefresh, useRequests } from './useMusic';

/** How the recording that leads sounds, in the words that songs following it are made from. The owner may correct them. */
export function HeardSound({ versionId, engine }: { versionId: string; engine: EngineView }) {
  const refresh = useRefresh();
  const heard = useHeard(versionId).data;
  const reading = useRequests().data?.find((request) => request.operation === 'analyze' && request.source_version_id === versionId)?.takes[0];
  const listen = useMutation({
    mutationFn: () => musicClient.submit({ operation: 'analyze', source_version_id: versionId, describe_anew: true, form_key: newFormKey() }, 1),
    onSettled: refresh,
  });
  if (!heard) return null;
  const listening = reading && isUnfinished(reading);
  const mayListen = engine.info.operations.includes('analyze');
  const start = () => { if (!heard.edited || window.confirm('Listen again? What the music model hears replaces your own description.')) listen.mutate(); };
  const how = (
    <>
      {listening ? <Text size="xs" role="status">{reading.stage || 'The music model listens to the recording when its turn comes.'}</Text>
        : mayListen ? <div className="music-actions"><Button size="compact-sm" variant="light" loading={listen.isPending} onClick={start}>{heard.saved ? 'Listen again' : 'Listen to it now'}</Button></div> : null}
      {listen.error ? <Text size="xs" role="alert">{errorText(listen.error)}</Text>
        : reading?.state === 'failed' ? <Text size="xs" role="alert">{reading.error_message || 'The recording couldn’t be read.'}</Text> : null}
    </>
  );
  if (heard.style) {
    return (
      <details className="music-known">
        <summary>{heard.edited ? 'How it sounds, in your words' : heard.saved ? 'How it sounds, as the music model heard it' : 'How it sounds, by the style it was made with'}</summary>
        <div>
          <Text size="xs" className="music-quiet">{heard.saved ? 'Every song that follows the recording is made from this description. Correct what is wrong, or write your own.' : 'The music model hasn’t listened to it yet, and does so for the first song that follows it. Save your own description to have that used instead.'}</Text>
          <EditedText key={versionId} label="How the recording sounds" rows={5} maxLength={4_000} value={heard.style} onSave={(style) => musicClient.describe(versionId, style)} />
          {how}
        </div>
      </details>
    );
  }
  return mayListen ? (
    <>
      <Text size="xs">The music model hasn’t listened to this recording yet, so lyrics from the chat model can’t be written to suit it. You can have it listen first.</Text>
      {how}
    </>
  ) : null;
}
