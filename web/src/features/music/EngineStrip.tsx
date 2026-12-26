import { Button } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { SongCredits } from '../../shared/SongCredits';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { EnginePicker } from './EnginePicker';
import { useRefresh } from './useMusic';

/** The states in which music has the graphics card, so that chat replies come without a voice. */
const HOLDS_THE_CARD = new Set(['holding', 'loading', 'ready', 'making']);

/** Where the engine stands, the way to stop it, and the model that is used. */
export function EngineStrip({ engine }: { engine: EngineView | undefined }) {
  if (!engine) return null;
  return (
    <div className="music-standing">
      <Standing engine={engine} />
      <EnginePicker loaded={HOLDS_THE_CARD.has(engine.health.state)} />
      <SongCredits credits={engine.credits} />
    </div>
  );
}

function Standing({ engine }: { engine: EngineView }) {
  const refresh = useRefresh();
  const stop = useMutation({ mutationFn: () => musicClient.stopTheSong(), onSettled: refresh });
  const { state, message } = engine.health;
  if (HOLDS_THE_CARD.has(state)) {
    return (
      <div className="music-engine busy" role="status">
        <span className="music-dot" aria-hidden="true" />
        <span>{state === 'making' ? 'A song is being made.' : 'Music has the graphics card.'} Until it is done, a chat reply may appear as text only.</span>
        <Button size="compact-sm" variant="light" loading={stop.isPending} onClick={() => stop.mutate()}>Stop the song</Button>
        {stop.isError ? <span role="alert">{errorText(stop.error)}</span> : null}
      </div>
    );
  }
  if (state === 'leaving' || state === 'restoring') return <div className="music-engine" role="status"><span className="music-dot" aria-hidden="true" />The voice is coming back.</div>;
  return <div className={state === 'off' ? 'music-engine off' : 'music-engine'} role="status"><span className="music-dot" aria-hidden="true" /><span>{state === 'off' ? message || 'The music service is off. It starts with the first song.' : `${engine.info.label} starts when a song is asked for.`}</span></div>;
}
