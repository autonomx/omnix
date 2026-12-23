import type { RpgPlaceStatePreview } from './rpgPlaces';
import './RpgPlaceState.css';

/** The scene heading's words for a damaged, closed or ruined place (building-and-places.md, section 14). */
export function RpgPlaceState({ state }: { state: RpgPlaceStatePreview }) {
  const when = [state.since, state.why ? `after ${state.why}` : ''].filter(Boolean).join(', ');
  return (
    <p aria-label="How this place stands" className="rpg-place-state" data-condition={state.condition} role="note">
      <strong>{state.label}</strong>
      {when ? <span> {when}</span> : null}
      {state.line ? <span className="rpg-place-state-line">{state.line}</span> : null}
    </p>
  );
}
