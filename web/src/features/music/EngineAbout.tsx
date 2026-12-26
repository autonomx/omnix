import { EngineCredits } from './EngineStrip';
import { useEngine } from './useMusic';

/** Which engine makes the songs, under what licence, and what that licence asks of the owner. */
export function EngineAbout() {
  const engine = useEngine().data;
  if (!engine?.info.licence) return null;
  return (
    <div className="music-about">
      <strong>Music engine: {engine.info.label}</strong>
      <span>Licence: {engine.info.licence}</span>
      <ul>{engine.info.licence_notes.map((note) => <li key={note}>{note}</li>)}</ul>
      <EngineCredits engine={engine} />
    </div>
  );
}
