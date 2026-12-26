import { Button } from '@mantine/core';
import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { useRefresh } from './useMusic';
import './EngineCredits.css';

/** The states in which music has the graphics card, so that chat replies come without a voice. */
const HOLDS_THE_CARD = new Set(['holding', 'loading', 'ready', 'making']);

/** Where the engine stands, and the way to stop it. */
export function EngineStrip({ engine }: { engine: EngineView | undefined }) {
  if (!engine) return null;
  return <div className="music-standing"><Standing engine={engine} /><EngineCredits engine={engine} /></div>;
}

/** The links that engines' licences ask for on the pages where songs are made and played. */
export function EngineCredits({ engine }: { engine: EngineView }) {
  if (!engine.credits.length) return null;
  return <div className="music-credits">Songs made with {engine.credits.map((credit, index) => <span key={credit.url}>{index ? ', ' : ''}<a href={credit.url} target="_blank" rel="noopener noreferrer">{credit.text}</a></span>)}</div>;
}

function Standing({ engine }: { engine: EngineView }) {
  const refresh = useRefresh();
  const stop = useMutation({ mutationFn: () => musicClient.stopTheSong(), onSettled: refresh });
  const { state, message } = engine.health;
  if (HOLDS_THE_CARD.has(state)) {
    return (
      <div className="music-engine busy" role="status">
        <span>{state === 'making' ? 'A song is being made.' : 'Music has the graphics card.'} Until it is done, a chat reply may appear as text only.</span>
        <Button size="compact-sm" variant="light" loading={stop.isPending} onClick={() => stop.mutate()}>Stop the song</Button>
        {stop.isError ? <span role="alert">{errorText(stop.error)}</span> : null}
      </div>
    );
  }
  if (state === 'leaving' || state === 'restoring') return <div className="music-engine" role="status">The voice is coming back.</div>;
  return <div className="music-engine" role="status">{state === 'off' ? message || 'The music service is off. It starts with the first song.' : `${engine.info.label} starts when a song is asked for.`}</div>;
}
