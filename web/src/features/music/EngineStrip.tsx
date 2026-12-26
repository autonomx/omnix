import { useMutation } from '@tanstack/react-query';
import { errorText, musicClient, type EngineView } from './api/musicClient';
import { EnginePicker } from './EnginePicker';
import { GearIcon } from './icons';
import { useRefresh } from './useMusic';

/** The states in which music has the graphics card, so that chat replies come without a voice. */
const HOLDS_THE_CARD = new Set(['holding', 'loading', 'ready', 'making']);
const COMING_BACK = new Set(['leaving', 'restoring']);

/** Where the engine stands, the model that is used, and the way to stop a song. */
export function EngineStrip({ engine }: { engine: EngineView | undefined }) {
  const refresh = useRefresh();
  const stop = useMutation({ mutationFn: () => musicClient.stopTheSong(), onSettled: refresh });
  if (!engine) return null;
  const { state, message } = engine.health;
  const busy = HOLDS_THE_CARD.has(state);
  const back = COMING_BACK.has(state);
  const tone = busy ? 'busy' : state === 'off' ? 'off' : '';
  const short = state === 'making' ? 'Making a song' : busy ? 'Music has the GPU' : back ? 'Voice coming back' : state === 'off' ? 'Music service off' : 'GPU Ready';
  const standing = busy ? '' : back ? 'The voice is coming back.'
    : state === 'off' ? message || 'The music service is off. It starts with the first song.' : `${engine.info.label} starts when a song is asked for.`;
  return (
    <div className="music-standing">
      <div className="music-standing-row">
        <span className={`music-state ${tone}`}><span className="music-dot" aria-hidden="true" />{short}</span>
        <EnginePicker loaded={busy} standing={standing} />
        <a className="music-outline icon round" href="/settings?category=voice-audio" aria-label="Music settings" title="Music settings"><GearIcon /></a>
      </div>
      {busy ? (
        <div className="music-engine" role="status">
          <span>{state === 'making' ? 'A song is being made.' : 'Music has the graphics card.'} Until it is done, a chat reply may appear as text only.</span>
          <button type="button" className="music-outline" disabled={stop.isPending} onClick={() => stop.mutate()}>Stop the song</button>
        </div>
      ) : null}
      {stop.isError ? <span role="alert">{errorText(stop.error)}</span> : null}
    </div>
  );
}
