import { Button, Text } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { newFormKey } from './musicText';
import { isUnfinished, useHeard, useRefresh, useRequests } from './useMusic';

/** What the music model heard in the recording that leads. Until it has listened, the chat model can't suit words to it. */
export function HeardSound({ versionId, engine }: { versionId: string; engine: EngineView }) {
  const refresh = useRefresh();
  const heard = useHeard(versionId);
  const reading = useRequests().data?.find((request) => request.operation === 'analyze' && request.source_version_id === versionId)?.takes[0];
  const listen = useMutation({
    mutationFn: () => musicClient.submit({ operation: 'analyze', source_version_id: versionId, form_key: newFormKey() }, 1),
    onSettled: refresh,
  });
  if (!heard.data) return null;
  if (heard.data.style) {
    return (
      <details className="music-heard-sound">
        <summary>What the music model last heard in it</summary>
        <Text size="xs">{heard.data.style}</Text>
      </details>
    );
  }
  if (!engine.info.operations.includes('analyze')) return null;
  if (reading && isUnfinished(reading)) return <Text size="xs" role="status">{reading.stage || 'The music model listens to the recording when its turn comes.'}</Text>;
  return (
    <>
      <Text size="xs">The music model hasn’t listened to this recording yet, so lyrics from the chat model can’t be written to suit it. You can have it listen first.</Text>
      <div className="music-actions"><Button size="compact-sm" variant="light" loading={listen.isPending} onClick={() => listen.mutate()}>Listen to it now</Button></div>
      {listen.error ? <Text size="xs" role="alert">{errorText(listen.error)}</Text>
        : reading?.state === 'failed' ? <Text size="xs" role="alert">{reading.error_message || 'The recording couldn’t be read.'}</Text> : null}
    </>
  );
}
